"""Reproduce the short-tail shock and audit two additional sensitivities."""

from __future__ import annotations

import numpy as np

from record_leverage.core import fit_mle, score_samples
from record_leverage.data import Summer, summer_maxima, verify_station_member
from validation.build_case import (
    FIRST_YEAR,
    LAST_YEAR,
    REFERENCE_YEAR,
    REPO,
    SOURCE_STEP_YEAR,
    VALIDATION,
    source_step_sensitivity,
    write_json,
)
from validation.review_study import (
    PERIOD,
    above_cutoff,
    paired_difference,
    rank_cutoff,
    score_and_support,
    split_alerts,
)
from validation.study import (
    ALPHA,
    BLOCKS,
    EVALUATION_RUNS,
    REFERENCE_RUNS,
    SEED,
    SHAPE_GRID,
    SHAPE_MIDPOINTS,
    STRESS_SHAPE,
    FloatArray,
    Row,
    draw_gev,
    summarize_indicators,
)

REPLICATION_SEED = 202612020503
REPLICATION_TRIALS = 24_000
MATCHED_BUDGET_SEED = 202612020604
MATCHED_BUDGET_REFERENCE_RUNS = 59_999
ADDITIVE_SHOCK = 4.0
GAP_FRACTIONS = (0.50, 0.75)


def close_endpoint_gap(values: FloatArray, endpoint: float, fraction: float) -> FloatArray:
    """Close a fixed proportion of the remaining distance to an open endpoint."""
    shifted = values + fraction * (endpoint - values)
    return np.minimum(shifted, np.nextafter(endpoint, -np.inf))


def original_trials() -> tuple[dict[float, FloatArray], FloatArray]:
    """Replay the archive's reference and evaluation streams in their draw order."""
    reference, evaluate, _ = np.random.SeedSequence(SEED).spawn(3)
    reference_rng, evaluation_rng = np.random.default_rng(reference), np.random.default_rng(evaluate)
    refs = {}
    baseline = None
    for shape in sorted((*SHAPE_GRID, *SHAPE_MIDPOINTS)):
        null = draw_gev(reference_rng, shape, REFERENCE_RUNS, BLOCKS)
        observations = draw_gev(evaluation_rng, shape, EVALUATION_RUNS, BLOCKS)
        if shape in SHAPE_GRID:
            refs[shape] = score_samples(null, PERIOD)
        if shape == STRESS_SHAPE:
            baseline = observations
    assert baseline is not None
    return refs, baseline


def independent_trials() -> tuple[dict[float, FloatArray], FloatArray]:
    """Generate a new bank and independent evaluation samples."""
    reference, evaluate = np.random.SeedSequence(REPLICATION_SEED).spawn(2)
    refs = {
        shape: score_samples(draw_gev(np.random.default_rng(stream), shape, REFERENCE_RUNS, BLOCKS), PERIOD)
        for shape, stream in zip(SHAPE_GRID, reference.spawn(len(SHAPE_GRID)), strict=True)
    }
    return refs, draw_gev(np.random.default_rng(evaluate), STRESS_SHAPE, REPLICATION_TRIALS, BLOCKS)


def shock_scope(refs: dict[float, FloatArray], baseline: FloatArray) -> Row:
    """Compare detections on the same trials before and after perturbation."""
    known_cutoff = rank_cutoff(refs[STRESS_SHAPE])
    grid_cutoff = np.maximum.reduce([rank_cutoff(ref) for ref in refs.values()])
    endpoint = -1.0 / STRESS_SHAPE
    index = BLOCKS // 2

    def describe(samples: FloatArray) -> Row:
        measurements, supported, violation = score_and_support(samples)
        known = above_cutoff(measurements, known_cutoff)
        grid = above_cutoff(measurements, grid_cutoff)
        return {
            "outside_generating_support": summarize_indicators(np.any(samples >= endpoint, axis=1)),
            "perturbed_block_is_record": summarize_indicators(samples.argmax(axis=1) == index),
            "known_shape": split_alerts(known, supported, violation),
            "default_grid": split_alerts(grid, supported, violation),
            "known_shape_D50_minus_maximum": paired_difference(known[:, 0], known[:, 1]),
            "default_grid_D50_minus_maximum": paired_difference(grid[:, 0], grid[:, 1]),
        }

    additive = baseline.copy()
    additive[:, index] += ADDITIVE_SHOCK
    alternatives = []
    for fraction in GAP_FRACTIONS:
        shifted = baseline.copy()
        shifted[:, index] = close_endpoint_gap(baseline[:, index], endpoint, fraction)
        alternatives.append({
            "gap_fraction_closed": fraction,
            **describe(shifted),
        })
    return {
        "unperturbed": describe(baseline),
        "additive_four_scale": describe(additive),
        "within_support_alternatives": alternatives,
    }


def matched_known_shape_budget() -> Row:
    """Target the same upper-tail false-alert budget with a larger independent bank."""
    train_seed, test_seed = np.random.SeedSequence(MATCHED_BUDGET_SEED).spawn(2)
    training = draw_gev(np.random.default_rng(train_seed), STRESS_SHAPE, MATCHED_BUDGET_REFERENCE_RUNS, BLOCKS)
    scores = score_samples(training, PERIOD)[:, :2]
    cutoffs = rank_cutoff(scores)
    training_counts = above_cutoff(scores, cutoffs).sum(axis=0)
    baseline = draw_gev(np.random.default_rng(test_seed), STRESS_SHAPE, REPLICATION_TRIALS, BLOCKS)
    endpoint = -1.0 / STRESS_SHAPE
    block = BLOCKS // 2

    def assess(sample: FloatArray) -> tuple[Row, np.ndarray]:
        alerts = above_cutoff(score_samples(sample, PERIOD)[:, :2], cutoffs)
        return {
            "D50": summarize_indicators(alerts[:, 0]),
            "max": summarize_indicators(alerts[:, 1]),
            "D50_minus_maximum": paired_difference(alerts[:, 0], alerts[:, 1]),
            "outside_generating_support": summarize_indicators(np.any(sample >= endpoint, axis=1)),
        }, alerts

    null, null_alerts = assess(baseline)
    alternatives = []
    for fraction in GAP_FRACTIONS:
        shifted = baseline.copy()
        shifted[:, block] = close_endpoint_gap(baseline[:, block], endpoint, fraction)
        alternative, shock_alerts = assess(shifted)
        excess = (shock_alerts.astype(float) - null_alerts).dot([1, -1])
        alternatives.append({
            "gap_fraction_closed": fraction,
            **alternative,
            "D50_minus_maximum_change_from_null": {
                "difference": float(np.mean(excess)),
                "mcse": float(np.std(excess, ddof=1) / np.sqrt(len(excess))),
            },
        })
    return {
        "settings": {"seed": MATCHED_BUDGET_SEED, "reference_draws": MATCHED_BUDGET_REFERENCE_RUNS,
                     "evaluation_trials": REPLICATION_TRIALS, "target_level": ALPHA},
        "thresholds": dict(zip(("D50", "max"), cutoffs.tolist())),
        "training_alert_counts": dict(zip(("D50", "max"), training_counts.tolist())),
        "unperturbed": null,
        "within_support_alternatives": alternatives,
    }


def station_step_scope() -> Row:
    """Repeat the source-step fit treating available-day maxima as a sensitivity case."""
    raw = verify_station_member(REPO / "data/kamloops-tmax.txt.gz", REPO / "data/provenance.json")
    summers = summer_maxima(raw, FIRST_YEAR, LAST_YEAR, keep_partial_maxima=True)
    complete = [row for row in summers if row.complete_summer]
    with_partial = [row for row in summers if row.maximum_c is not None]

    def contrast(sample: list[Summer]) -> Row:
        values = np.asarray([row.maximum_c for row in sample], dtype=float)
        years = np.asarray([row.year for row in sample], dtype=int)
        times = (years - REFERENCE_YEAR) / 10
        record_index = int(np.argmax(values))
        keep = np.arange(len(sample)) != record_index
        fits = (fit_mle(values, times), fit_mle(values[keep], times[keep]))
        partition = years >= SOURCE_STEP_YEAR
        return {
            "sample_counts": {
                "full": len(sample), "record_withheld": int(keep.sum()),
                "at_or_after_step": int(partition.sum()),
                "at_or_after_step_withheld": int((partition & keep).sum()),
            },
            "record_year": int(years[record_index]),
            **source_step_sensitivity(values, years, record_index, fits),
        }

    return {
        "reference_year": REFERENCE_YEAR,
        "observed_partial_maxima": [
            {"year": row.year, "available_days": row.available_days,
             "peak_c": row.maximum_c, "peak_date": row.maximum_date.isoformat()}
            for row in with_partial if not row.complete_summer and row.maximum_date is not None
        ],
        "complete_only": contrast(complete),
        "with_observed_partial_maxima": contrast(with_partial),
    }


def main() -> None:
    output = VALIDATION / "stress_scope.json"
    write_json(output, {
        "shock_scope": {
            "settings": {
                "generating_shape": STRESS_SHAPE, "generating_location": 0.0,
                "generating_scale": 1.0, "generating_endpoint": -1.0 / STRESS_SHAPE,
                "annual_blocks": BLOCKS, "perturbed_block_zero_based": BLOCKS // 2,
                "return_period_years": PERIOD[0], "nominal_alert_level": ALPHA,
                "default_shape_grid": SHAPE_GRID, "reference_draws_per_shape": REFERENCE_RUNS,
                "original_seed": SEED, "replication_seed": REPLICATION_SEED,
                "additive_shock_in_scale_units": ADDITIVE_SHOCK,
            },
            "original_reference_replay": shock_scope(*original_trials()),
            "independent_reference_replication": shock_scope(*independent_trials()),
            "matched_known_shape_budget": matched_known_shape_budget(),
        },
        "station_step_scope": station_step_scope(),
    })
    print(f"Stress and one-station sensitivity results written to {output.name}")


if __name__ == "__main__":
    main()
