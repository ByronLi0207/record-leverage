import importlib.util
import json
from pathlib import Path

import numpy as np
import pytest

from record_leverage.core import Fit, fit_lmom, fit_mle, gev_ppf


def load_builder():
    path = Path(__file__).resolve().parents[1] / "validation/build_case.py"
    spec = importlib.util.spec_from_file_location("case_builder", path)
    assert spec is not None and spec.loader is not None
    builder = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(builder)
    return builder


def test_interval_withheld_when_fit_excludes_observations() -> None:
    builder = load_builder()
    result = builder.bootstrap_levels(Fit(0.0, 1.0, -0.2), (50,), "gev-lmom",
                                      np.full((9, 7), 0.5), None, support_ok=False)
    assert result == (None, 0, 0)


def test_gumbel_bootstrap_is_seeded_and_returns_ordered_bounds() -> None:
    builder = load_builder()
    u = np.random.default_rng(8).random((29, 15))
    fit = Fit(0.0, 1.0, 0.0)
    result = builder.bootstrap_levels(fit, (20, 50), "gumbel-lmom", u, None, support_ok=True)
    assert result == builder.bootstrap_levels(fit, (20, 50), "gumbel-lmom", u, None, support_ok=True)
    intervals, valid, total = result
    assert valid == total == 29
    assert all(lower < upper for lower, upper in intervals)
    assert intervals[1][1] > intervals[0][1]


@pytest.mark.parametrize("model_id", ["gumbel-lmom", "gev-trend"])
def test_paired_interval_refits_delete_each_replicates_maximum(model_id: str) -> None:
    builder = load_builder()
    uniforms = np.random.default_rng(4).random((19, 15))
    generating_fit = Fit(21.0, 1.1, 0.0, 0.2 if model_id == "gev-trend" else 0.0)
    times = np.linspace(-3, 1, uniforms.shape[1]) if model_id == "gev-trend" else None
    trend = 0.0 if times is None else generating_fit.slope * times
    samples = generating_fit.location + trend + generating_fit.scale * gev_ppf(uniforms, 0.0)
    assert len(set(np.argmax(samples, axis=1))) > 1
    pairs = []
    for sample in samples:
        omitted = int(np.argmax(sample))
        kept = np.delete(sample, omitted)
        if times is None:
            full, withheld = fit_lmom(sample, "gumbel"), fit_lmom(kept, "gumbel")
        else:
            full, withheld = fit_mle(sample, times), fit_mle(kept, np.delete(times, omitted))
        pairs.append([full.return_level(period) - withheld.return_level(period) for period in (20, 50)])
    summary = builder.bootstrap_case_intervals(generating_fit, (20, 50), model_id, uniforms, times,
                                               support_ok=True)
    assert summary["paired_shift_interval"] == pytest.approx(np.quantile(pairs, (0.025, 0.975), axis=0).T)
    assert summary["paired_bootstrap_valid"] == summary["paired_bootstrap_total"] == len(uniforms)


def test_paired_interval_is_withheld_for_invalid_generating_support() -> None:
    builder = load_builder()
    summary = builder.bootstrap_case_intervals(Fit(0.0, 1.0, -0.2), (50,), "gev-lmom",
                                               np.full((9, 7), 0.5), None, support_ok=False)
    assert summary["paired_shift_interval"] is None
    assert summary["paired_bootstrap_valid"] == summary["paired_bootstrap_total"] == 0


def test_independent_lmom_audits_all_fit_parameters_and_periods() -> None:
    builder = load_builder()
    sample = np.array([0, 1, 2, 2.2, 2.5, 3, 3.4, 4.3, 4.7, 8.1])
    checks = builder.compare_independent(sample, (20, 50))
    assert len(checks) == 24
    assert {check["quantity"] for check in checks} >= {
        "location", "scale", "shape", "q20", "q50", "upper_endpoint"
    }
    assert max(row["abs_error"] for row in checks) < 1e-5


def test_case_evidence_records_station_step_and_bootstrap_precision() -> None:
    root = Path(__file__).resolve().parents[1]
    case = json.loads((root / "validation/case.json").read_text(encoding="utf-8"))
    step = case["source_step_sensitivity"]
    assert step["step_year"] == 2013
    for fit in (step["full"], step["withheld"]):
        assert fit["log_likelihood"] >= fit["trend_only_log_likelihood"]
    estimate = next(row for row in step["periods"] if row["period"] == 50)
    assert estimate["shift"] == pytest.approx(estimate["full"] - estimate["withheld"])
    assert estimate["shift"] == pytest.approx(3.024, abs=0.002)
    precision = case["bootstrap"]["gumbel_50_seed_check"]
    draws = case["bootstrap"]["draws_by_estimator"]
    for count, check in precision["by_draw_count"].items():
        assert len(check["upper_endpoints_c"]) == len(precision["seeds"])
        assert check["span_c"] == pytest.approx(max(check["upper_endpoints_c"]) - min(check["upper_endpoints_c"]))
        assert int(count) in (399, draws["mle"], draws["lmom"])
    assert precision["by_draw_count"]["1599"]["span_c"] < precision["by_draw_count"]["399"]["span_c"]
    assert precision["by_draw_count"]["6399"]["span_c"] < precision["by_draw_count"]["1599"]["span_c"]


def test_archived_case_records_the_explicit_replay_seed() -> None:
    root = Path(__file__).resolve().parents[1]
    case = json.loads((root / "validation/case.json").read_text(encoding="utf-8"))
    assert case["reference_sampling"] == "fixed_seed"
    assert case["reference_seed"] == load_builder().REFERENCE_SEED


def test_paired_ranges_are_reported_only_for_supported_case_rows() -> None:
    root = Path(__file__).resolve().parents[1]
    case = json.loads((root / "validation/case.json").read_text(encoding="utf-8"))
    for period in case["periods"]:
        for model in period["models"]:
            interval = model["paired_shift_interval"]
            if model["support_ok"]:
                assert interval[0] < interval[1]
                assert 0 < model["paired_bootstrap_valid"] <= model["bootstrap_valid"]
                assert model["paired_bootstrap_total"] == model["bootstrap_total"]
            else:
                assert interval is None
                assert model["paired_bootstrap_total"] == 0


def test_coverage_summary_excludes_unreported_bounds_and_missing_targets() -> None:
    from validation.interval_study import coverage_summary

    bounds = np.array([[1.0, 3.0], [1.0, 3.0], [np.nan, np.nan], [1.0, 3.0]])
    coverage = coverage_summary(bounds, np.array([2.0, 4.0, 2.0, np.nan]))
    assert coverage["displayed"] == coverage["valid_target"] == 3
    assert coverage["evaluated"] == 2 and coverage["covered"] == 1
    assert coverage["coverage_given_display_and_valid_target"] == 0.5
    assert coverage["covered_per_attempt"] == 0.25
