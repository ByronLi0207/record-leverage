"""Measure fitted-level and held-out shift coverage for stationary and trend MLEs."""

from __future__ import annotations

import csv
from dataclasses import asdict, replace
import json
import math
from typing import Any

import numpy as np
from numpy.typing import NDArray

from record_leverage.core import Fit, fit_mle
from validation.build_case import (
    BOOTSTRAP_LEVEL,
    BOOTSTRAP_MIN_VALID,
    VALIDATION,
    percentile_interval,
    write_json,
)
from validation.interval_study import coverage_summary, draw

SEED = 20261202076
SERIES = 160
DRAWS = 199
PERIOD = 50
# Cross-check each outer sample's first bootstrap replicate with a cold fit.
CHECK_ATOL = 0.0005
FloatArray = NDArray[np.float64]


def generate(
    rng: np.random.Generator, count: int, fit: Fit, blocks: int, times: FloatArray | None,
) -> FloatArray:
    location = fit.location if times is None else fit.location + fit.slope * times
    return location + fit.scale * draw(rng, (count, blocks), fit.shape)


def fit_levels(
    values: FloatArray, times: FloatArray | None, start: Fit | None = None,
) -> tuple[float, float]:
    """Return q50 and its selected-record shift at the reference time zero."""
    try:
        full = fit_mle(values, times, warm_start=start)
        level = full.return_level(PERIOD)
    except (ValueError, RuntimeError, FloatingPointError):
        return math.nan, math.nan

    maximum = int(np.argmax(values))
    retained_times = None if times is None else np.delete(times, maximum)
    try:
        removed = fit_mle(np.delete(values, maximum), retained_times,
                          warm_start=full if start is not None else None)
        shift = level - removed.return_level(PERIOD)
    except (ValueError, RuntimeError, FloatingPointError):
        shift = math.nan
    return level, shift


def summarize(intervals: FloatArray, targets: FloatArray) -> dict[str, Any]:
    evaluated = np.isfinite(intervals).all(axis=1) & np.isfinite(targets)
    return {
        **coverage_summary(intervals, targets),
        "target_below_interval": int((evaluated & (targets < intervals[:, 0])).sum()),
        "target_above_interval": int((evaluated & (targets > intervals[:, 1])).sum()),
    }


def scenario(
    name: str, generating: Fit, times: FloatArray | None, blocks: int,
    seed: np.random.SeedSequence,
) -> dict[str, Any]:
    outer_rng, inner_rng, held_rng = (np.random.default_rng(key) for key in seed.spawn(3))
    outer = generate(outer_rng, SERIES, generating, blocks, times)
    held = generate(held_rng, SERIES, generating, blocks, times)
    held_shifts = np.array([fit_levels(row, times)[1] for row in held])
    level_bounds = np.full((SERIES, 2), np.nan)
    shift_bounds = np.full_like(level_bounds, np.nan)
    level_draws = shift_draws = valid_outer = 0
    differences = []
    comparisons = mismatches = 0
    for i, values in enumerate(outer):
        try:
            estimate = fit_mle(values, times)
        except (ValueError, RuntimeError, FloatingPointError):
            continue
        valid_outer += 1
        boot = generate(inner_rng, DRAWS, estimate, blocks, times)
        pairs = np.array([fit_levels(row, times, start=estimate) for row in boot])
        cold = np.asarray(fit_levels(boot[0], times))
        for value, peer in zip(pairs[0], cold, strict=True):
            comparisons += 1
            if math.isfinite(value) and math.isfinite(peer):
                difference = abs(float(value) - float(peer))
                differences.append(difference)
                mismatches += difference > CHECK_ATOL
            else:
                mismatches += math.isfinite(value) != math.isfinite(peer)
        # Use the cold comparison draw in the reported intervals.
        pairs[0] = cold
        levels, retained_levels, _ = percentile_interval(pairs[:, :1])
        shifts, retained_shifts, _ = percentile_interval(pairs[:, 1:])
        level_draws += retained_levels
        shift_draws += retained_shifts
        if levels is not None:
            level_bounds[i] = levels[0]
        if shifts is not None:
            shift_bounds[i] = shifts[0]

    level = generating.return_level(PERIOD)
    return {
        "scenario": name,
        "generating_fit": asdict(generating),
        "true_return_level": level,
        "valid_outer_fits": valid_outer,
        "finite_level_draws": level_draws,
        "finite_paired_draws": shift_draws,
        "warm_cold_check": {
            "statistics_compared": comparisons,
            "both_finite": len(differences),
            "absolute_tolerance_c": CHECK_ATOL,
            "disagreements": mismatches,
            "max_finite_difference_c": max(differences, default=None),
        },
        "percentile_level_interval": summarize(level_bounds, np.full(SERIES, level)),
        "paired_shift_predictive_range": summarize(shift_bounds, held_shifts),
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
        "heldout_series_per_scenario": SERIES,
        "bootstrap_draws_per_outer_fit": DRAWS,
        "nominal_level": BOOTSTRAP_LEVEL,
        "minimum_finite_bootstrap_fraction": BOOTSTRAP_MIN_VALID,
        "scenarios": results,
    })
    print(f"MLE interval study written to {output.name}")


if __name__ == "__main__":
    main()
