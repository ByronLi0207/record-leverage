"""Compare three bootstrap level intervals for stationary and trend GEV MLEs."""

from __future__ import annotations

import csv
from dataclasses import asdict, replace
import json
import math
from typing import Any

import numpy as np
from numpy.typing import NDArray
from scipy.special import ndtr, ndtri

from record_leverage.core import Fit, fit_mle
from validation.build_case import (
    BOOTSTRAP_LEVEL,
    BOOTSTRAP_MIN_VALID,
    VALIDATION,
    write_json,
)
from validation.interval_study import coverage_summary, draw

SEED = 20261202077
SERIES = 160
DRAWS = 119
PERIOD = 50
METHODS = ("percentile", "basic", "bias_corrected")
FloatArray = NDArray[np.float64]


def generate(
    rng: np.random.Generator, count: int, fit: Fit, blocks: int, times: FloatArray | None,
) -> FloatArray:
    location = fit.location if times is None else fit.location + fit.slope * times
    return location + fit.scale * draw(rng, (count, blocks), fit.shape)


def fit_level(values: FloatArray, times: FloatArray | None, start: Fit) -> float:
    """Refit one bootstrap sample and evaluate the level at time zero."""
    try:
        return fit_mle(values, times, warm_start=start).return_level(PERIOD)
    except (ValueError, RuntimeError, FloatingPointError):
        return math.nan


def level_intervals(estimate: float, draws: FloatArray) -> tuple[dict[str, FloatArray], int]:
    """Form the three nominal intervals from the same finite bootstrap estimates."""
    valid = draws[np.isfinite(draws)]
    if len(valid) < BOOTSTRAP_MIN_VALID * len(draws) or len(valid) == 0 or not math.isfinite(estimate):
        return {}, len(valid)
    alpha = 1 - BOOTSTRAP_LEVEL
    probabilities = np.array([alpha / 2, 1 - alpha / 2])
    percentile = np.quantile(valid, probabilities)
    basic = 2 * estimate - percentile[::-1]
    midrank = (np.count_nonzero(valid < estimate) + 0.5 * np.count_nonzero(valid == estimate)) / len(valid)
    half_draw = 0.5 / len(valid)
    bias = ndtri(np.clip(midrank, half_draw, 1 - half_draw))
    corrected = np.quantile(valid, ndtr(2 * bias + ndtri(probabilities)))
    return {"percentile": percentile, "basic": basic, "bias_corrected": corrected}, len(valid)


def summarize(intervals: FloatArray, targets: FloatArray) -> dict[str, Any]:
    displayed = np.isfinite(intervals).all(axis=1)
    evaluated = displayed & np.isfinite(targets)
    widths = intervals[displayed, 1] - intervals[displayed, 0]
    return {
        **coverage_summary(intervals, targets),
        "target_below_interval": int((evaluated & (targets < intervals[:, 0])).sum()),
        "target_above_interval": int((evaluated & (targets > intervals[:, 1])).sum()),
        "median_width_c": float(np.median(widths)) if len(widths) else None,
    }


def paired_comparison(candidate: FloatArray, baseline: FloatArray, targets: FloatArray) -> dict[str, Any]:
    """Use fitting series that yield both intervals to compare coverage indicators."""
    evaluated = np.isfinite(candidate).all(axis=1) & np.isfinite(baseline).all(axis=1) & np.isfinite(targets)
    target = targets[evaluated]
    c_lo, c_hi = candidate[evaluated].T
    b_lo, b_hi = baseline[evaluated].T
    c_covered = (c_lo <= target) & (target <= c_hi)
    b_covered = (b_lo <= target) & (target <= b_hi)
    delta = c_covered.astype(float) - b_covered
    n = len(delta)
    return {
        "evaluated_by_both": n,
        "candidate_only_covered": int((delta > 0).sum()),
        "percentile_only_covered": int((delta < 0).sum()),
        "coverage_difference": float(delta.mean()) if n else None,
        "difference_mcse": float(delta.std(ddof=1) / math.sqrt(n)) if n > 1 else None,
    }


def scenario(
    name: str, generating: Fit, times: FloatArray | None, blocks: int,
    seed: np.random.SeedSequence,
) -> dict[str, Any]:
    outer_rng, inner_rng = (np.random.default_rng(key) for key in seed.spawn(2))
    outer = generate(outer_rng, SERIES, generating, blocks, times)
    bounds = {method: np.full((SERIES, 2), np.nan) for method in METHODS}
    level_draws = valid_outer = 0
    for i, values in enumerate(outer):
        try:
            estimate = fit_mle(values, times)
        except (ValueError, RuntimeError, FloatingPointError):
            continue
        valid_outer += 1
        boot = generate(inner_rng, DRAWS, estimate, blocks, times)
        levels = np.array([fit_level(row, times, estimate) for row in boot])
        intervals, retained = level_intervals(estimate.return_level(PERIOD), levels)
        level_draws += retained
        for method, interval in intervals.items():
            bounds[method][i] = interval

    level = generating.return_level(PERIOD)
    targets = np.full(SERIES, level)
    return {
        "scenario": name,
        "generating_fit": asdict(generating),
        "true_return_level": level,
        "valid_outer_fits": valid_outer,
        "finite_level_draws": level_draws,
        "level_intervals": {method: summarize(values, targets) for method, values in bounds.items()},
        "paired_differences_vs_percentile": {
            method: paired_comparison(bounds[method], bounds["percentile"], targets)
            for method in METHODS if method != "percentile"
        },
    }


def main() -> None:
    case = json.loads((VALIDATION / "case.json").read_text(encoding="utf-8"))
    with (VALIDATION / "kamloops-summer-maxima.csv").open(newline="", encoding="utf-8") as source:
        years = np.array([int(row["year"]) for row in csv.DictReader(source)
                          if row["complete_summer"].upper() == "TRUE"])
    times = (years - case["reference_year"]) / 10
    models = next(period["models"] for period in case["periods"] if period["period"] == PERIOD)
    by_id = {model["id"]: Fit(**model["parameters_before"]) for model in models}
    stationary = by_id["gev-mle"]
    trend = by_id["gev-trend"]
    settings = (
        ("stationary_case_shape", stationary, None),
        ("trend_case_shape", trend, times),
        ("trend_short_tail", replace(trend, shape=-0.45), times),
    )
    streams = np.random.SeedSequence(SEED).spawn(len(settings))
    results = []
    for (name, fit, design), stream in zip(settings, streams, strict=True):
        results.append(scenario(name, fit, design, len(years), stream))
        print(f"MLE interval study completed {name}", flush=True)
    output = VALIDATION / "mle_interval_study.json"
    write_json(output, {
        "seed": SEED,
        "reference_year": case["reference_year"],
        "reference_time": 0,
        "return_period": PERIOD,
        "annual_blocks": len(years),
        "outer_series_per_scenario": SERIES,
        "bootstrap_draws_per_outer_fit": DRAWS,
        "nominal_level": BOOTSTRAP_LEVEL,
        "minimum_finite_bootstrap_fraction": BOOTSTRAP_MIN_VALID,
        "methods": METHODS,
        "scenarios": results,
    })
    print(f"MLE interval study written to {output.name}")


if __name__ == "__main__":
    main()
