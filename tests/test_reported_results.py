"""Check printed comparisons and numerical agreement with the archived case."""

import json
import shlex
from dataclasses import asdict
from pathlib import Path

import pytest

from record_leverage import fit_lmom
from record_leverage.cli import main
from record_leverage.data import read_sample
from validation.study import read_published_summary

ROOT = Path(__file__).resolve().parents[1]


def test_json_guide_identifies_fits_with_and_without_record(capsys: pytest.CaptureFixture[str]) -> None:
    guide = (ROOT / "docs/results.md").read_text(encoding="utf-8")
    source = ROOT / "validation/kamloops-summer-maxima.csv"
    assert main([str(source), "--period", "20", "--draws", "19", "--seed", "17", "--json"]) == 0
    model = json.loads(capsys.readouterr().out)["periods"][0]["models"][0]

    peaks = read_sample(source, "maximum_c")
    with_record = fit_lmom(peaks, model="gumbel")
    peaks.remove(max(peaks))
    without_record = fit_lmom(peaks, model="gumbel")

    for label, field, fit in (
        ("Record included", "before", with_record),
        ("Record removed", "after", without_record),
    ):
        parameters = f"parameters_{field}"
        assert f"| {label} | `{field}` | `{parameters}` |" in guide
        assert model[field] == pytest.approx(fit.return_level(20))
        assert model[parameters] == pytest.approx(asdict(fit))
    assert model["delta"] == pytest.approx(with_record.return_level(20) - without_record.return_level(20))


def test_station_guide_json_includes_record_year_date_and_gaps(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str],
) -> None:
    guide = (ROOT / "docs/results.md").read_text(encoding="utf-8")
    (command,) = (
        shlex.split(line)
        for line in guide.splitlines()
        if line.startswith("record-leverage ") and line.endswith(" --details")
    )
    assert command[0] == "record-leverage"
    monkeypatch.chdir(ROOT)
    assert main(command[1:]) == 0

    stations = json.loads(capsys.readouterr().out)["stations"]
    west = next(station for station in stations if station["station"] == "WEST-FORK")
    assert (west["record_year"], west["record_date"], west["missing_years"]) == (2021, "2020-11-16", [2017])


@pytest.mark.parametrize(("scale", "gumbel_levels"), [
    (1e-6, "9.84e-06 and 4.20e-06, change +5.65e-06"),
    (1e20, "9.84e+20 and 4.20e+20, change +5.65e+20"),
])
def test_text_shows_extreme_magnitudes(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], scale: float, gumbel_levels: str,
) -> None:
    source = tmp_path / "maxima.csv"
    source.write_text("maximum_c\n" + "\n".join(str(scale * value) for value in (0, 1, 2, 6)) + "\n")
    assert main([str(source), "--period", "50", "--draws", "19", "--seed", "1", "--text"]) == 0
    assert f"Gumbel · L-moments: {gumbel_levels}" in capsys.readouterr().out


def test_block_text_uses_block_units_and_describes_a_lower_limit(
    tmp_path: Path, capsys: pytest.CaptureFixture[str],
) -> None:
    source = tmp_path / "monthly-maxima.csv"
    source.write_text("maximum_c\n0\n101\n102\n103\n104\n105\n200\n1100\n")
    assert main([str(source), "--period", "50", "--draws", "19", "--seed", "1", "--text"]) == 0
    summary = capsys.readouterr().out
    assert summary.startswith("50-block return levels")
    assert "Fit with the record: lower limit 19.6039" in summary
    assert "descriptive only" in summary


def test_cli_flags_record_withheld_support_conflict(tmp_path: Path, capsys) -> None:
    source = tmp_path / "annual.csv"
    source.write_text("peak_m3s\n1\n11\n12\n13\n16\n", encoding="utf-8")
    args = [str(source), "--column", "peak_m3s", "--period", "50", "--draws", "99", "--seed", "17"]

    assert main(args) == 0
    summary = capsys.readouterr()
    assert summary.err == ""
    assert "change +2.99 (descriptive only)" in summary.out
    assert "Fit without the record: upper limit 12.984" in summary.out
    assert "Fit with the record: upper limit" not in summary.out

    assert main([*args, "--json"]) == 0
    models = json.loads(capsys.readouterr().out)["periods"][0]["models"]
    gumbel, gev = models
    assert gumbel["status"] == "ok"
    assert gev["status"] == "descriptive"
    assert gev["support_ok"] is True and gev["withheld_support_ok"] is False
    assert "Fit without the record: upper limit 12.984" in gev["reason"]
    assert gev["endpoint_after"] == pytest.approx(12.984, abs=0.001)
    assert gev["delta"] == pytest.approx(2.99, abs=0.005)


def test_cli_replays_archived_comparisons_and_reference_ranks(capsys) -> None:
    case = json.loads((ROOT / "validation/case.json").read_text(encoding="utf-8"))
    periods = [("--period", format(row["period"], "g")) for row in case["periods"]]
    options = [token for pair in periods for token in pair]
    source = str(ROOT / "validation/kamloops-summer-maxima.csv")
    args = [source, "--seed", str(case["reference_seed"])]
    assert main([*args, *options, "--json"]) == 0
    replay = json.loads(capsys.readouterr().out)
    for actual, expected in zip(replay["periods"], case["periods"], strict=True):
        assert actual["period"] == expected["period"]
        for key in ("gev_grid_max_p", "gev_bonferroni_p"):
            assert actual["calibration"][key] == expected["calibration"][key]
        for model, archived in zip(actual["models"], expected["models"][:2], strict=True):
            assert model["id"] == archived["id"]
            for key in ("before", "after", "delta"):
                assert model[key] == pytest.approx(archived[key])
        gev = actual["models"][1]
        assert gev["status"] == "descriptive"
        assert gev["support_ok"] is False
        assert gev["withheld_support_ok"] is True
    assert replay["record_csv_line"] == 72

    assert main([*args, "--period", "50", "--text"]) == 0
    summary = capsys.readouterr().out
    assert "change +1.14 (descriptive only)" in summary
    assert "Fit with the record: upper limit 44.2167" in summary
    assert "largest GEV rank 0.9555" in summary
    assert "each series' signed change (with minus without) by its full-fit scale" in summary


def test_kamloops_guide_reports_lmoment_level_coverage() -> None:
    guide = (ROOT / "docs/results.md").read_text(encoding="utf-8")
    case = guide.split("### Kamloops case", 1)[1].split("### Numerical and simulation checks", 1)[0]
    archive = json.loads((ROOT / "validation/interval_study.json").read_text(encoding="utf-8"))

    assert "Among displayed L-moment percentile intervals" in case
    for scenario in archive["scenarios"]:
        counts = scenario["percentile_level_interval"]
        covered, evaluated = counts["covered"], counts["evaluated"]
        design = "Gumbel series"
        if scenario["model"] == "gev":
            shape = f"{scenario['shape']:+.2f}".replace("-", "−")
            design = f"GEV series at ξ = {shape}"
        assert f"{covered:,} of {evaluated:,} {design} ({covered / evaluated:.1%})" in case
    assert f"{archive['bootstrap_draws_per_outer_fit']:,} bootstrap draws per fit" in case


def test_reported_power_and_support_counts_match_the_endpoint_replay() -> None:
    study = read_published_summary()
    four = next(row for row in study["power_gev_50"] if row["shock"] == 4)
    stress = json.loads((ROOT / "validation/stress_scope.json").read_text(encoding="utf-8"))
    replay = stress["shock_scope"]["original_reference_replay"]["additive_four_scale"]
    known = replay["known_shape"]["D50"]["support_conflict_among_alerts"]
    assert four["D50_support_conflicts"] == known["rejects"]
    assert four["D50_alerts"] == known["attempted"]
