import json
from pathlib import Path
import secrets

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
    assert report["reference_sampling"] == "fresh_random"
    assert 0 <= report["reference_seed"] < 2**53
    assert report["periods"][0]["calibration"]["reference_draws"] == 19
    assert main([str(sample), "--column", "absent"]) == 2
    assert "does not contain" in capsys.readouterr().err


@pytest.mark.parametrize("values", [[0, 0, 1, 2], [0, 1, 1, 2]])
def test_cli_keeps_gumbel_when_record_withheld_gev_fails(
    values: list[int], tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    sample = tmp_path / "ties.csv"
    sample.write_text("x\n" + "\n".join(map(str, values)) + "\n")
    assert main([str(sample), "--column", "x", "--period", "50", "--draws", "19", "--seed", "1"]) == 0
    report = json.loads(capsys.readouterr().out)
    row = report["periods"][0]
    gumbel, gev = row["models"]
    assert gumbel["status"] == "ok" and gumbel["delta"] is not None
    assert row["calibration"]["gumbel_p"] is not None
    assert gev["status"] == "unavailable" and "record-withheld" in gev["reason"]
    assert gev["before"] is None and gev["delta"] is None
    cal = row["calibration"]
    assert cal["gev_grid_p"] == [None] * len(cal["grid_shapes"])
    assert cal["gev_grid_max_p"] is cal["gev_bonferroni_p"] is cal["statistic_gev"] is None


@pytest.mark.parametrize("scale", [1, 8])
def test_audit_keeps_signed_shift_after_large_representable_translation(scale: int) -> None:
    values = np.array([0, 2, 4, 8, 12, 14], dtype=float)
    baseline = analyze(values, [50], [0], draws=99, seed=10)["periods"][0]
    translated = analyze(scale * values + 1e16, [50], [0], draws=99, seed=10)["periods"][0]
    for fitted, moved, key in zip(
        baseline["models"], translated["models"], ("statistic_gumbel", "statistic_gev")
    ):
        assert moved["delta"] == pytest.approx(scale * fitted["delta"], rel=0, abs=1e-12)
        score = translated["calibration"][key]
        assert score == pytest.approx(baseline["calibration"][key], rel=0, abs=1e-12)
        assert moved["delta"] == score * moved["parameters_before"]["scale"]


def test_default_uses_new_seed_and_explicit_seed_replays_same_reference(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    seeds = iter([444, 555])
    monkeypatch.setattr(secrets, "randbits", lambda bits: next(seeds))
    first, second = (analyze(VALUES, [50], [0], draws=19) for _ in range(2))
    assert [result["reference_seed"] for result in (first, second)] == [444, 555]
    assert first["reference_sampling"] == second["reference_sampling"] == "fresh_random"
    replay = analyze(VALUES, [50], [0], draws=19, seed=first["reference_seed"])
    assert replay["reference_sampling"] == "fixed_seed"
    assert first["periods"] == replay["periods"]


def test_cli_fails_when_both_models_are_unavailable(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    sample = tmp_path / "ties.csv"
    sample.write_text("x\n0\n0\n0\n2\n")
    assert main([str(sample), "--column", "x", "--draws", "9"]) == 2
    output = capsys.readouterr()
    assert output.out == ""
    assert "neither Gumbel nor GEV" in output.err


@pytest.mark.parametrize("kwargs", [{"draws": 1.5}, {"seed": 1.5}])
def test_audit_requires_integer_draws_and_seed(kwargs: dict[str, float]) -> None:
    with pytest.raises(ValueError, match="must be integers"):
        analyze(VALUES, [50], [0], **kwargs)


def test_cli_record_identifies_source_line_after_filtering(tmp_path: Path, capsys) -> None:
    sample = tmp_path / "peaks.csv"
    sample.write_text('x,complete_summer,note\n4,true,\n9,false,\n\n5,true,\n6,true,\n7,true,"one\ntwo"\n')
    assert main([str(sample), "--column", "x", "--period", "50", "--draws", "19", "--seed", "2"]) == 0
    report = json.loads(capsys.readouterr().out)
    assert report["record_index"] == 3
    assert report["record_csv_line"] == 7
    assert report["record_value"] == 7


def test_mismatched_rank_is_an_explicit_demonstration(tmp_path: Path, capsys) -> None:
    sample = tmp_path / "peaks.csv"
    sample.write_text("x\n" + "\n".join(map(str, VALUES)) + "\n")
    args = [str(sample), "--column", "x", "--period", "50", "--draws", "49", "--seed", "2"]
    assert main(args) == 0
    report = json.loads(capsys.readouterr().out)
    period = report["periods"][0]
    assert "naive_p" not in period["calibration"]
    assert "demonstration" not in period
    assert main([*args, "--show-mismatched"]) == 0
    with_demo = json.loads(capsys.readouterr().out)["periods"][0]
    assert with_demo["calibration"] == period["calibration"]
    assert with_demo["demonstration"]["valid_for_alerts"] is False
    assert 0 < with_demo["demonstration"]["gumbel_mismatched_rank"] <= 1
