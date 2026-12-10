"""Check that the displayed release example stays synchronized with validation."""

import json
from pathlib import Path
import re
import shlex

import pytest

from record_leverage.cli import main

ROOT = Path(__file__).resolve().parents[1]
README = (ROOT / "docs" / "results.md").read_text(encoding="utf-8")


def test_readme_examples_match_command_output(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str],
) -> None:
    monkeypatch.chdir(ROOT)
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    examples = re.findall(r"```sh\n(record-leverage [^\n]+)\n```\n\n```text\n(.*?)\n```",
                          readme, flags=re.DOTALL)
    assert len(examples) == 2
    for command, expected in examples:
        assert main(shlex.split(command)[1:]) == 0
        captured = capsys.readouterr()
        assert captured.err == ""
        assert captured.out == expected + "\n"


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
    lines = capsys.readouterr().out.splitlines()
    assert lines[2] == f"  Gumbel · L-moments: {gumbel_levels}"


def test_block_text_uses_block_units_and_describes_a_lower_limit(
    tmp_path: Path, capsys: pytest.CaptureFixture[str],
) -> None:
    source = tmp_path / "monthly-maxima.csv"
    source.write_text("maximum_c\n0\n101\n102\n103\n104\n105\n200\n1100\n")
    assert main([str(source), "--period", "50", "--draws", "19", "--seed", "1", "--text"]) == 0
    lines = capsys.readouterr().out.splitlines()
    assert lines[1] == "50-block return level, with the record and without it:"
    assert lines[3].endswith("[fitted lower limit is above the smallest observation]")


def test_archive_cli_requests_the_same_scan_as_the_page(capsys) -> None:
    case = json.loads((ROOT / "validation/case.json").read_text())
    periods = [("--period", format(row["period"], "g")) for row in case["periods"]]
    options = [token for pair in periods for token in pair]
    assert " ".join(options) + f" --seed {case['reference_seed']}" in README
    assert main([str(ROOT / "validation/kamloops-summer-maxima.csv"), *options,
                 "--seed", str(case["reference_seed"])]) == 0
    replay = json.loads(capsys.readouterr().out)
    for actual, expected in zip(replay["periods"], case["periods"], strict=True):
        assert actual["period"] == expected["period"]
        for key in ("gev_grid_max_p", "gev_bonferroni_p"):
            assert actual["calibration"][key] == expected["calibration"][key]


def test_readme_case_table_rounds_estimates_and_shifts_independently() -> None:
    case = json.loads((ROOT / "validation/case.json").read_text(encoding="utf-8"))
    period = next(row for row in case["periods"] if row["period"] == 50)
    rows = [line for line in README.splitlines() if line.startswith(("| Gumbel", "| GEV"))]
    assert len(rows) == len(period["models"])
    for text, model in zip(rows, period["models"]):
        _, before, after, shift, interval, paired = [part.strip() for part in text.strip("|").split("|")]
        assert before == f"{model['before']:.3f}"
        assert after == f"{model['after']:.3f}"
        assert shift == f"{model['delta']:+.3f}"
        if model["support_ok"]:
            lo, hi = model["interval"]
            assert interval == f"{lo:.1f}–{hi:.1f}"
            lo, hi = model["paired_shift_interval"]
            assert paired == f"{lo:.1f}–{hi:.1f}"
        else:
            assert "Withheld" in interval and "Withheld" in paired
            assert f"{model['endpoint_before']:.2f}°C" in README
    assert f"{case['record']['value']:.1f}°C" in README
    assert f"{period['calibration']['gev_grid_max_p']:.2%}" in README
    sensitivity = case["source_step_sensitivity"]
    with_step = next(row for row in sensitivity["periods"] if row["period"] == 50)
    assert str(sensitivity["step_year"]) in README
    assert f"{with_step['shift']:+.3f}°C" in README


def test_readme_simulated_rates_match_the_study_results() -> None:
    study = json.loads((ROOT / "validation/study_summary.json").read_text(encoding="utf-8"))
    rates = study["gumbel_50"]
    assert f"{rates['matched']['rate']:.2%}" in README
    assert f"{rates['arbitrary_year_reference']['rate']:.2%}" in README
    low, high = study["readme_numbers"]["range_known_shape_gev_D"]
    assert f"{low:.2%}–{high:.2%}" in README


def test_reported_power_and_support_counts_match_the_endpoint_replay() -> None:
    study = json.loads((ROOT / "validation/study_summary.json").read_text(encoding="utf-8"))
    four = next(row for row in study["power_gev_50"] if row["shock"] == 4)
    stress = json.loads((ROOT / "validation/stress_scope.json").read_text(encoding="utf-8"))
    replay = stress["shock_scope"]["original_reference_replay"]["additive_four_scale"]
    known = replay["known_shape"]["D50"]["support_conflict_among_alerts"]
    assert four["D50_support_conflicts"] == known["rejects"]
    assert four["D50_alerts"] == known["attempted"]
    assert f"{known['rejects']:,}" in README
    assert f"{known['attempted']:,}" in README


def test_readme_external_effects_match_the_prespecified_results() -> None:
    external = json.loads((ROOT / "validation/external_check.json").read_text())
    assert f"{external['first_year']}–{external['last_year']}" in README
    for station in external["stations"]:
        row, = station["historical_diagnostic"]["periods"]
        gev = next(model for model in row["models"] if model["id"] == "gev-lmom")
        assert f"{gev['delta']:+.3f}°C" in README


def test_readme_follow_up_rates_match_the_review_study() -> None:
    study = json.loads((ROOT / "validation/review_study.json").read_text(encoding="utf-8"))
    banks = study["reference_banks"]["results"]
    assert f"{banks['gumbel']['legacy_pointwise_D50']['rate']:.3%}" in README
    assert f"{banks['gev_positive_edge']['legacy_envelope_D50']['rate']:.3%}" in README
    for shock in study["empirical_equal_maximum_size"]["shocks_at_shape_minus_0_30"][1:]:
        for comparison in shock["grid"].values():
            for rule in ("all_scores", "only_supported_scores"):
                counts = comparison[rule]
                assert f"{counts['rejects']:,}/{counts['attempted']:,}" in README
