import json
import math
from pathlib import Path

import numpy as np
import pytest

from record_leverage.core import Fit
from validation import calibration_scope, interval_study, mle_interval_study as study


def test_coverage_studies_use_distinct_root_seeds() -> None:
    assert len({study.SEED, interval_study.SEED, calibration_scope.SEED}) == 3


def test_bootstrap_fit_retains_the_time_design_and_the_zero_reference(monkeypatch) -> None:
    full = Fit(30, 1, 0, slope=2)
    values = np.array([3.0, 8.0, 5.0, 2.0])
    times = np.array([-2.0, -1.0, 0.0, 1.0])
    calls = []

    def fake_fit(sample, design, *, warm_start):
        calls.append((sample.tolist(), design.tolist(), warm_start))
        return full

    monkeypatch.setattr(study, "fit_mle", fake_fit)
    level = study.fit_level(values, times, start=full)
    assert level == pytest.approx(full.return_level(study.PERIOD))
    assert calls == [(values.tolist(), times.tolist(), full)]


def test_bootstrap_fit_failure_returns_a_missing_level(monkeypatch) -> None:
    full = Fit(30, 1, 0)

    def fake_fit(sample, design, *, warm_start):
        raise ValueError("fit failed")

    monkeypatch.setattr(study, "fit_mle", fake_fit)
    assert math.isnan(study.fit_level(np.arange(4.0), None, start=full))


def test_coverage_summary_separates_both_miss_directions() -> None:
    intervals = np.array([[0.0, 1.0], [1.0, 2.0], [3.0, 4.0], [np.nan, np.nan]])
    result = study.summarize(intervals, np.array([-0.1, 1.5, 5.0, 3.0]))
    assert result["evaluated"] == 3
    assert result["covered"] == 1
    assert result["target_below_interval"] == 1
    assert result["target_above_interval"] == 1


def test_scenario_summary_serializes_portably(monkeypatch) -> None:
    monkeypatch.setattr(study, "SERIES", 2)
    monkeypatch.setattr(study, "DRAWS", 3)
    result = study.scenario("smoke", Fit(0, 1, -0.1), None, 30, np.random.SeedSequence(9876))
    serialized = json.loads(json.dumps(result, allow_nan=False))
    assert set(serialized["level_intervals"]) == set(study.METHODS)
    assert serialized["paired_differences_vs_percentile"]["basic"]["evaluated_by_both"] == 2


def test_interval_candidates_reflect_and_adjust_quantiles() -> None:
    draws = np.arange(100.0)
    intervals, retained = study.level_intervals(75.0, draws)
    assert retained == 100
    assert intervals["percentile"] == pytest.approx([2.475, 96.525])
    assert intervals["basic"] == pytest.approx([53.475, 147.525])
    assert np.all(intervals["bias_corrected"] > intervals["percentile"])


def test_bias_correction_uses_midrank_and_finite_draw_guard() -> None:
    bounds, retained = study.level_intervals(10.0, np.array([0.0] * 3 + [10.0] * 4 + [20.0] * 3))
    assert retained == 10
    assert bounds["bias_corrected"] == pytest.approx(bounds["percentile"])
    assert study.level_intervals(10.0, np.array([10.0] * 8 + [np.nan] * 2)) == ({}, 8)


def test_paired_comparison_excludes_missing_bounds() -> None:
    baseline = np.array([[1, 3], [1, 3], [4, 5], [np.nan, np.nan]], dtype=float)
    candidate = np.array([[3, 4], [1, 3], [1, 3], [1, 3]], dtype=float)
    result = study.paired_comparison(candidate, baseline, np.full(4, 2.0))
    assert result == {
        "evaluated_by_both": 3,
        "candidate_only_covered": 1,
        "percentile_only_covered": 1,
        "coverage_difference": 0.0,
        "difference_mcse": pytest.approx(1 / np.sqrt(3)),
    }


def test_reported_coverage_matches_generated_counts() -> None:
    validation = Path(__file__).resolve().parents[1] / "validation"
    archive = json.loads((validation / "mle_interval_study.json").read_text())
    report = (validation / "MLE_INTERVAL_STUDY.md").read_text()
    designs = {"stationary_case_shape": "Stationary case fit", "trend_case_shape": "Trend case fit",
               "trend_short_tail": "Short-tail trend"}
    methods = {"percentile": "Percentile", "basic": "Basic", "bias_corrected": "Median-bias corrected"}
    for scenario in archive["scenarios"]:
        for method, counts in scenario["level_intervals"].items():
            rate = counts["coverage_given_display_and_valid_target"]
            row = (
                f"| {designs[scenario['scenario']]} | {methods[method]} | "
                f"{counts['covered']} / {counts['evaluated']} ({rate:.1%}) | "
                f"{100 * counts['conditional_mcse']:.1f} | {counts['target_below_interval']} | "
                f"{counts['target_above_interval']} | {counts['median_width_c']:.2f} |"
            )
            assert row in report


@pytest.mark.parametrize(
    ("filename", "start", "end"),
    [
        ("results.md", "### Kamloops case", "### Numerical and simulation checks"),
        ("index.html", '<figcaption id="return-caption">', "</figcaption>"),
    ],
    ids=["results-guide", "figure-caption"],
)
def test_case_discloses_likelihood_coverage_and_miss_direction(filename: str, start: str, end: str) -> None:
    root = Path(__file__).resolve().parents[1]
    archive = json.loads((root / "validation/mle_interval_study.json").read_text(encoding="utf-8"))
    percentile = [scenario["level_intervals"]["percentile"] for scenario in archive["scenarios"]]
    rates = [row["covered"] / row["evaluated"] for row in percentile]
    above = sum(row["target_above_interval"] for row in percentile)
    misses = sum(row["evaluated"] - row["covered"] for row in percentile)
    coverage = f"{100 * min(rates):.0f}–{max(rates):.0%}"

    page = (root / "docs" / filename).read_text(encoding="utf-8")
    note = page.split(start, 1)[1].split(end, 1)[0]
    period = archive["return_period"]
    assert f"GEV likelihood percentile intervals covered the true {period}-year level in {coverage}" in note
    assert f"above the upper bound in {above} of {misses} misses" in note
