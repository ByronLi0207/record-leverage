import json
from pathlib import Path

import numpy as np
import pytest

from record_leverage.audit import analyze
from record_leverage.cli import main


VALUES = [33.8, 35.4, 36.1, 34.2, 35.7, 36.8, 35.0, 34.8, 37.4, 41.3]


def test_seeded_audit_reports_grid_and_common_period_adjustment() -> None:
    report = analyze(VALUES, periods=[20, 50], grid=[-0.2, 0, 0.2], draws=99, seed=1)
    assert report == analyze(VALUES, periods=[20, 50], grid=[-0.2, 0, 0.2], draws=99, seed=1)
    assert report["record_index"] == 9
    rows = report["periods"]
    for row in rows:
        cal = row["calibration"]
        assert cal["grid_shapes"] == [-0.2, 0, 0.2]
        assert cal["gev_grid_max_p"] == max(cal["gev_grid_p"])
        assert cal["resolution"] == 0.01
    assert rows[0]["calibration"]["gev_bonferroni_p"] == min(
        1, 2 * min(row["calibration"]["gev_grid_max_p"] for row in rows)
    )


def test_fit_comparison_is_affine_equivariant_and_breaks_record_ties_first() -> None:
    report = analyze([*VALUES, VALUES[-1]], [50], [0.0], draws=99, seed=3)
    shifted = analyze([11 + 1.8 * x for x in [*VALUES, VALUES[-1]]], [50], [0.0], draws=99, seed=3)
    assert report["record_index"] == 9
    row, transformed = report["periods"][0], shifted["periods"][0]
    for low, high in zip(row["models"], transformed["models"]):
        assert high["before"] == pytest.approx(11 + 1.8 * low["before"])
        assert high["delta"] == pytest.approx(1.8 * low["delta"])
        assert high["support_ok"] == low["support_ok"]
    assert row["calibration"]["gev_grid_p"] == transformed["calibration"]["gev_grid_p"]


@pytest.mark.parametrize("periods,grid,draws", [([1], [0], 9), ([20, 20], [0], 9),
                                                 ([20], [np.nan], 9), ([20], [0], 0)])
def test_invalid_audit_settings(periods: list[int], grid: list[float], draws: int) -> None:
    with pytest.raises(ValueError):
        analyze(VALUES, periods, grid, draws=draws)


def test_cli_writes_portable_json(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    sample = tmp_path / "sample.csv"
    sample.write_text("x\n" + "\n".join(map(str, VALUES)) + "\n")
    assert main([str(sample), "--column", "x", "--period", "50", "--draws", "19"]) == 0
    report = json.loads(capsys.readouterr().out)
    assert report["n"] == 10
    assert report["periods"][0]["calibration"]["reference_draws"] == 19
    assert main([str(sample), "--column", "absent"]) == 2
    assert "does not contain" in capsys.readouterr().err
