"""Check that the displayed release example stays synchronized with validation."""

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
README = (ROOT / "README.md").read_text(encoding="utf-8")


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
