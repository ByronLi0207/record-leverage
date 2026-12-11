"""Reproduce calibration and support checks requested in the first review."""

from __future__ import annotations

from collections.abc import Sequence
import csv
import json
import math
from pathlib import Path
from typing import Any

import numpy as np

from record_leverage.core import fit_lmom_batch, gev_ppf, score_samples
from validation.study import (
    ALPHA,
    BLOCKS,
    EVALUATION_RUNS,
    REFERENCE_RUNS,
    SEED,
    SHAPE_GRID,
    SHAPE_MIDPOINTS,
    STRESS_SHAPE,
    BoolArray,
    FloatArray,
    draw_gev,
    summarize_indicators,
)

HERE = Path(__file__).resolve().parent
PERIOD = (50,)
STATISTICS = ("D50", "max", "gap")
LEGACY_SEED = 26012021
LEGACY_DRAWS = 9_999
LEGACY_EVALUATION = 160_000
REPLICATED_BANKS = 24
BANK_EVALUATION = 6_000
ROUNDING_EVALUATION = 60_000
EMPIRICAL_TRAINING = 30_000
EMPIRICAL_EVALUATION = 24_000
REVIEW_SEED = 2026120201
CHUNK = 8_000
Row = dict[str, Any]


def rank_cutoff(reference: FloatArray, alpha: float = ALPHA) -> FloatArray:
    """Convert an inclusive finite-sample rank into a strict score cutoff."""
    if alpha >= 1:
        return np.full(reference.shape[1], -np.inf)
    possible_ranks = np.arange(1, len(reference) + 1) / (len(reference) + 1)
    count = int(np.searchsorted(possible_ranks, alpha, side="right"))
    if count == 0:
        return np.full(reference.shape[1], np.inf)
    upper_reference = np.where(np.isfinite(reference), reference, np.inf)
    return np.sort(upper_reference, axis=0)[len(reference) - count]


def above_cutoff(observed: FloatArray, cutoffs: FloatArray) -> BoolArray:
    return np.isfinite(observed) & (observed > cutoffs)


def threshold_alerts(
    references: Sequence[FloatArray], observed: FloatArray, alpha: float = ALPHA
) -> tuple[BoolArray, FloatArray]:
    """Apply the maximum-over-references rank rule at one predeclared level."""
    cutoffs = np.maximum.reduce([rank_cutoff(reference, alpha) for reference in references])
    return above_cutoff(observed, cutoffs), cutoffs


def support_status(samples: FloatArray, fits: FloatArray) -> tuple[BoolArray, BoolArray]:
    """Check whether a finite full-sample GEV fit contains every observation."""
    location, scale, shape = fits.T
    finite = np.isfinite(fits).all(axis=1) & (scale > 0)
    with np.errstate(divide="ignore", invalid="ignore", over="ignore"):
        margin = 1 + shape[:, None] * (samples - location[:, None]) / scale[:, None]
    contains = (margin > 0).all(axis=1)
    return finite & contains, finite & ~contains


def alarm_partition(alert: BoolArray, supported: BoolArray, violation: BoolArray) -> Row:
    return {
        "all_alerts": summarize_indicators(alert),
        "support_valid_alerts": summarize_indicators(alert & supported),
        "support_conflict_alerts": summarize_indicators(alert & violation),
        "alerts_without_finite_full_fit": summarize_indicators(alert & ~(supported | violation)),
        "support_conflict_among_alerts": summarize_indicators(violation[alert]) if alert.any() else None,
    }


def scores(
    rng: np.random.Generator, shape: float, total: int, model: str = "gev"
) -> FloatArray:
    return np.concatenate([
        score_samples(draw_gev(rng, shape, min(CHUNK, total - start), BLOCKS), PERIOD, model)
        for start in range(0, total, CHUNK)
    ])


def summarize_banks(replicates: list[Row]) -> Row:
    rates = np.asarray([row["rate"] for row in replicates])
    sd = rates.std(ddof=1)
    return {
        "replicates": replicates,
        "mean": float(rates.mean()),
        "min": float(rates.min()),
        "max": float(rates.max()),
        "sd_across_estimated_rates": float(sd),
        "mcse_across_banks_for_mean": float(sd / math.sqrt(len(rates))),
    }


def bank_uniforms(seed: int | np.random.SeedSequence) -> FloatArray:
    uniforms = np.random.default_rng(seed).random((LEGACY_DRAWS, BLOCKS))
    return np.maximum(uniforms, np.nextafter(0.0, 1.0))


def gev_grid_bank(uniforms: FloatArray) -> dict[float, FloatArray]:
    return {shape: score_samples(gev_ppf(uniforms, shape), PERIOD) for shape in SHAPE_GRID}


def fixed_and_independent_banks(seed: np.random.SeedSequence) -> Row:
    """Compare the legacy fixed bank with independently drawn banks."""
    fixed_uniforms = bank_uniforms(LEGACY_SEED)
    fixed_gumbel = score_samples(gev_ppf(fixed_uniforms, 0.0), PERIOD, "gumbel")
    fixed_grid = gev_grid_bank(fixed_uniforms)
    model_streams = iter(seed.spawn(4))
    results = {}
    for label, model, shape, reference in (
        ("gumbel", "gumbel", 0.0, fixed_gumbel),
        ("gev_positive_edge", "gev", SHAPE_GRID[-1], fixed_grid[SHAPE_GRID[-1]]),
    ):
        eval_rng = np.random.default_rng(next(model_streams))
        observed = scores(eval_rng, shape, LEGACY_EVALUATION, model)
        fixed_alert, cutoff = threshold_alerts([reference], observed)
        result = {
            "generating_shape": shape,
            "legacy_pointwise_D50_cutoff": float(cutoff[0]),
            "legacy_pointwise_D50": summarize_indicators(fixed_alert[:, 0]),
        }
        if model == "gev":
            grid_alert, grid_cutoff = threshold_alerts(list(fixed_grid.values()), observed)
            result["legacy_envelope_D50"] = summarize_indicators(grid_alert[:, 0])
            result["legacy_envelope_D50_cutoff"] = float(grid_cutoff[0])

        repeated_pointwise = []
        repeated_envelope = []
        for bank in next(model_streams).spawn(REPLICATED_BANKS):
            reference_seed, evaluation_seed = bank.spawn(2)
            uniforms = bank_uniforms(reference_seed)
            if model == "gev":
                envelope_refs = gev_grid_bank(uniforms)
                replicated_ref = envelope_refs[shape]
            else:
                replicated_ref = score_samples(gev_ppf(uniforms, 0.0), PERIOD, model)
            replicated_obs = scores(np.random.default_rng(evaluation_seed), shape, BANK_EVALUATION, model)
            alert, _ = threshold_alerts([replicated_ref], replicated_obs)
            repeated_pointwise.append(summarize_indicators(alert[:, 0]))
            if model == "gev":
                envelope_alert, _ = threshold_alerts(list(envelope_refs.values()), replicated_obs)
                repeated_envelope.append(summarize_indicators(envelope_alert[:, 0]))
        result["independent_banks_pointwise_D50"] = summarize_banks(repeated_pointwise)
        if repeated_envelope:
            result["independent_banks_envelope_D50"] = summarize_banks(repeated_envelope)
        results[label] = result

    count = math.floor(ALPHA * (LEGACY_DRAWS + 1))
    denominator = LEGACY_DRAWS + 1
    return {
        "legacy_seed": LEGACY_SEED,
        "draws_per_bank": LEGACY_DRAWS,
        "legacy_evaluation_per_model": LEGACY_EVALUATION,
        "independent_banks_per_model": REPLICATED_BANKS,
        "independent_evaluation_per_bank": BANK_EVALUATION,
        "iid_continuous_pointwise_theory": {
            "beta_shape_parameters": [count, denominator - count],
            "mean_conditional_probability": count / denominator,
            "sd_conditional_probability": math.sqrt(
                count * (denominator - count) / (denominator**2 * (denominator + 1))
            ),
        },
        "results": results,
    }


def paired_difference(first: BoolArray, second: BoolArray) -> Row:
    differences = first.astype(float) - second
    return {
        "difference": float(differences.mean()),
        "mcse": float(differences.std(ddof=1) / math.sqrt(len(differences))),
    }


def rounding_study(seed: np.random.SeedSequence) -> Row:
    with (HERE / "case.json").open(encoding="utf-8") as case_file:
        case = json.load(case_file)
    (row,) = (row for row in case["periods"] if row["period"] == PERIOD[0])
    parameters = {
        item["id"]: item["parameters_before"] for item in row["models"]
        if item["id"] in ("gumbel-lmom", "gev-lmom")
    }
    reported_decimals = 1

    def simulate(
        rng: np.random.Generator, count: int, model: str, shape: float,
    ) -> tuple[FloatArray, FloatArray]:
        location = parameters[f"{model}-lmom"]["location"]
        scale = parameters[f"{model}-lmom"]["scale"]
        continuous = []
        quantized = []
        for start in range(0, count, CHUNK):
            data = location + scale * draw_gev(rng, shape, min(CHUNK, count - start), BLOCKS)
            continuous.append(score_samples(data, PERIOD, model))
            rounded = np.round(data, decimals=reported_decimals)
            quantized.append(score_samples(rounded, PERIOD, model))
        return np.concatenate(continuous), np.concatenate(quantized)

    def assess(
        model: str, shape: float, reference: Sequence[tuple[FloatArray, FloatArray]],
        evaluation_seed: np.random.SeedSequence,
    ) -> Row:
        continuous_ref, rounded_ref = zip(*reference)
        continuous_obs, rounded_obs = simulate(
            np.random.default_rng(evaluation_seed), ROUNDING_EVALUATION, model, shape
        )
        continuous_alerts, _ = threshold_alerts(continuous_ref, continuous_obs)
        mismatched_alerts, _ = threshold_alerts(continuous_ref, rounded_obs)
        matched_alerts, _ = threshold_alerts(rounded_ref, rounded_obs)
        return {
            "generating_shape": shape,
            "generating_location_c": parameters[f"{model}-lmom"]["location"],
            "generating_scale_c": parameters[f"{model}-lmom"]["scale"],
            "continuous_D50": summarize_indicators(continuous_alerts[:, 0]),
            "rounded_vs_continuous_D50": summarize_indicators(mismatched_alerts[:, 0]),
            "rounded_vs_rounded_D50": summarize_indicators(matched_alerts[:, 0]),
            "rounded_minus_continuous_same_bank": paired_difference(
                mismatched_alerts[:, 0], continuous_alerts[:, 0]
            ),
            "matched_rounding_minus_continuous": paired_difference(
                matched_alerts[:, 0], continuous_alerts[:, 0]
            ),
        }

    gumbel_ref_seed, gumbel_eval_seed, gev_ref_seed, gev_short_seed, gev_long_seed = seed.spawn(5)
    gumbel_reference = simulate(np.random.default_rng(gumbel_ref_seed), LEGACY_DRAWS, "gumbel", 0.0)
    gev_ref_rng = np.random.default_rng(gev_ref_seed)
    gev_references = {
        shape: simulate(gev_ref_rng, LEGACY_DRAWS, "gev", shape) for shape in SHAPE_GRID
    }
    with (HERE / "kamloops-summer-maxima.csv").open(encoding="utf-8", newline="") as file:
        maxima = {
            float(row["maximum_c"]) for row in csv.DictReader(file) if row["complete_summer"].casefold() == "true"
        }
    return {
        "quantum_c": 10.0**-reported_decimals,
        "unique_complete_summer_maxima": len(maxima),
        "reference_draws_per_shape": LEGACY_DRAWS,
        "gumbel_pointwise": assess("gumbel", 0.0, [gumbel_reference], gumbel_eval_seed),
        "gev_short_tail_pointwise": assess("gev", STRESS_SHAPE, [gev_references[STRESS_SHAPE]], gev_short_seed),
        "gev_positive_edge_envelope": assess(
            "gev", SHAPE_GRID[-1], list(gev_references.values()), gev_long_seed
        ),
    }


def score_and_support(samples: FloatArray) -> tuple[FloatArray, BoolArray, BoolArray]:
    return score_samples(samples, PERIOD), *support_status(samples, fit_lmom_batch(samples))


def split_alerts(
    alerts: BoolArray, supported: BoolArray, violation: BoolArray
) -> dict[str, Row]:
    return {
        name: alarm_partition(alerts[:, column], supported, violation)
        for column, name in enumerate(STATISTICS)
    }


def original_grid_trials() -> tuple[dict[float, FloatArray], dict[float, FloatArray]]:
    """Replay the original grid in the same draw order, including discarded midpoints."""
    reference_seed, evaluation_seed, _ = np.random.SeedSequence(SEED).spawn(3)
    reference_rng = np.random.default_rng(reference_seed)
    evaluation_rng = np.random.default_rng(evaluation_seed)
    refs = {}
    observed = {}
    for shape in sorted((*SHAPE_GRID, *SHAPE_MIDPOINTS)):
        draws = draw_gev(reference_rng, shape, REFERENCE_RUNS, BLOCKS)
        trials = draw_gev(evaluation_rng, shape, EVALUATION_RUNS, BLOCKS)
        if shape in SHAPE_GRID:
            refs[shape] = score_samples(draws, PERIOD)
            observed[shape] = trials
    return refs, observed


def original_trials() -> Row:
    """Recover the original seeded null samples and the fixed-index shocks."""
    refs, observed = original_grid_trials()
    bank = list(refs.values())

    stationary = []
    for shape, samples in observed.items():
        measurements, supported, violation = score_and_support(samples)
        alerts, _ = threshold_alerts(bank, measurements)
        stationary.append({"shape": shape, "grid_envelope": split_alerts(alerts, supported, violation)})

    stresses = []
    for shock in (0.0, 4.0, 6.0):
        shifted = observed[STRESS_SHAPE].copy()
        shifted[:, BLOCKS // 2] += shock
        measurements, supported, violation = score_and_support(shifted)
        known_shape_alerts, _ = threshold_alerts([refs[STRESS_SHAPE]], measurements)
        grid_alerts, grid_cutoffs = threshold_alerts(bank, measurements)
        stresses.append({
            "shock_in_generating_scale_units": shock,
            "unsupported_sample": summarize_indicators(violation),
            "known_shape": split_alerts(known_shape_alerts, supported, violation),
            "grid_envelope": split_alerts(grid_alerts, supported, violation),
            "grid_envelope_D50_minus_max": paired_difference(grid_alerts[:, 0], grid_alerts[:, 1]),
            "grid_envelope_D50_minus_gap": paired_difference(grid_alerts[:, 0], grid_alerts[:, 2]),
        })
    return {
        "original_study_seed": SEED,
        "reference_draws_per_shape": REFERENCE_RUNS,
        "evaluation_per_shape_or_shock": EVALUATION_RUNS,
        "generating_shock_shape": STRESS_SHAPE,
        "shock_index_zero_based": BLOCKS // 2,
        "grid_score_cutoffs": dict(zip(STATISTICS, grid_cutoffs.tolist())),
        "grid_null": stationary,
        "paired_stress": stresses,
    }


def training_cutoffs(samples: FloatArray) -> tuple[FloatArray, FloatArray]:
    """Use equally sized upper tails, including ineligible trials in the denominator."""
    observed, supported, _ = score_and_support(samples)
    with_support_gate = np.where(supported[:, None] & np.isfinite(observed), observed, -np.inf)
    count = math.floor(ALPHA * (len(samples) + 1))
    gated_cutoff = np.sort(with_support_gate, axis=0)[len(samples) - count]
    return rank_cutoff(observed), gated_cutoff


def encode_cutoffs(cutoffs: FloatArray) -> dict[str, float | None]:
    return {name: float(value) if np.isfinite(value) else None for name, value in zip(STATISTICS, cutoffs)}


def empirical_equal_maximum_size(seed: np.random.SeedSequence) -> Row:
    """Match the largest nominal training size over one finite shape set."""
    training_shapes = sorted((*SHAPE_GRID, *SHAPE_MIDPOINTS))
    # Midpoints of the training intervals are unseen by the empirical calibration.
    holdouts = [round((a + b) / 2, 4) for a, b in zip(training_shapes, training_shapes[1:])]
    evaluation_shapes = sorted((*training_shapes, *holdouts))
    training_seed, evaluation_seed = seed.spawn(2)
    training_rng = np.random.default_rng(training_seed)
    evaluation_rng = np.random.default_rng(evaluation_seed)
    all_cutoffs = np.stack([
        training_cutoffs(draw_gev(training_rng, shape, EMPIRICAL_TRAINING, BLOCKS))
        for shape in training_shapes
    ])
    raw_cutoffs, support_cutoffs = all_cutoffs.max(axis=0)

    def assess(
        observed: FloatArray, supported: BoolArray, all_score_cutoff: FloatArray, gated_cutoff: FloatArray
    ) -> Row:
        alerts = above_cutoff(observed, all_score_cutoff)
        gated_alerts = above_cutoff(observed, gated_cutoff) & supported[:, None]
        return {
            name: {
                "all_scores": summarize_indicators(alerts[:, column]),
                "all_scores_with_valid_full_support": summarize_indicators(alerts[:, column] & supported),
                "only_supported_scores": summarize_indicators(gated_alerts[:, column]),
            }
            for column, name in enumerate(STATISTICS)
        }

    evaluated = []
    stress_sample = None
    for shape in evaluation_shapes:
        null = draw_gev(evaluation_rng, shape, EMPIRICAL_EVALUATION, BLOCKS)
        if shape == STRESS_SHAPE:
            stress_sample = null
        observed, supported, _ = score_and_support(null)
        evaluated.append({
            "shape": shape,
            "shape_used_in_calibration": shape in training_shapes,
            "results": assess(observed, supported, raw_cutoffs, support_cutoffs),
        })
    assert stress_sample is not None
    local_cutoffs = all_cutoffs[training_shapes.index(STRESS_SHAPE)]
    stresses = []
    for shock in (0.0, 4.0, 6.0):
        shifted = stress_sample.copy()
        shifted[:, BLOCKS // 2] += shock
        observed, supported, _ = score_and_support(shifted)
        stresses.append({
            "shock_in_generating_scale_units": shock,
            "grid": assess(observed, supported, raw_cutoffs, support_cutoffs),
            "known_shape": assess(observed, supported, *local_cutoffs),
        })
    return {
        "training_shapes": training_shapes,
        "training_runs_per_shape": EMPIRICAL_TRAINING,
        "evaluation_runs_per_shape_or_shock": EMPIRICAL_EVALUATION,
        "target_upper_tail_size_at_worst_training_shape": ALPHA,
        "training_shapes_at_max_cutoff": {
            label: dict(zip(STATISTICS, np.asarray(training_shapes)[np.argmax(all_cutoffs[:, i], axis=0)].tolist()))
            for i, label in enumerate(("all_scores", "only_supported_scores"))
        },
        "raw_score_cutoffs": encode_cutoffs(raw_cutoffs),
        "support_gated_score_cutoffs": encode_cutoffs(support_cutoffs),
        "evaluation_null": evaluated,
        "shocks_at_shape_minus_0_30": stresses,
    }


def main() -> None:
    bank_seed, rounding_seed, empirical_seed = np.random.SeedSequence(REVIEW_SEED).spawn(3)
    result = {
        "review_seed": REVIEW_SEED,
        "annual_blocks": BLOCKS,
        "return_period_years": PERIOD[0],
        "alpha": ALPHA,
        "reference_banks": fixed_and_independent_banks(bank_seed),
        "rounding": rounding_study(rounding_seed),
        "original_trials": original_trials(),
        "empirical_equal_maximum_size": empirical_equal_maximum_size(empirical_seed),
    }
    output = HERE / "review_study.json"
    output.write_text(json.dumps(result, indent=2, allow_nan=False) + "\n", encoding="utf-8")
    print(f"Review evidence written to {output.name}")


if __name__ == "__main__":
    main()
