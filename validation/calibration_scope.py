"""Stress the finite shape grid, observation rounding, and shock comparisons."""

from __future__ import annotations

import json
from math import comb
from pathlib import Path

import numpy as np

from record_leverage.core import gev_ppf, score_samples
from validation.review_study import (
    CHUNK,
    LEGACY_DRAWS,
    LEGACY_SEED,
    PERIOD,
    above_cutoff,
    bank_uniforms,
    paired_difference,
    rank_cutoff,
    scores,
)
from validation.study import (
    ALPHA,
    BLOCKS,
    SHAPE_GRID,
    SHAPE_MIDPOINTS,
    FloatArray,
    Row,
    draw_gev,
    summarize_indicators,
)

HERE = Path(__file__).resolve().parent
SEED = 2026120202
ROUNDING_SEED = 52614
EDGE_EVALUATION = 60_000
ROUNDING_EVALUATION = 50_000
POWER_TRAINING = 30_000
POWER_EVALUATION = 24_000
EDGE_AT = (-0.50, -0.49, -0.475, -0.45, -0.425, -0.30, 0.0, 0.30, 0.425,
           0.44, 0.45, 0.46, 0.47, 0.475, 0.48, 0.49, 0.50)
EXTENDED_GRID = (-0.49, *SHAPE_GRID, 0.49)
SHOCK_SHAPES = (-0.30, 0.0, 0.30, 0.45)
SHOCKS = (0.0, 4.0, 6.0)
STATISTICS = ("D50", "max", "gap", "trimmed_max")


def gumbel_record_order(samples: FloatArray) -> FloatArray:
    """Rank D50 through its monotone rational form on rounded integer bins."""
    ordered = np.sort(samples, axis=1)
    relative = ordered - ordered[:, :1]
    n = samples.shape[1]
    numerator = n * relative[:, -1] - relative.sum(axis=1)
    total_pair_gaps = relative @ (2 * np.arange(n) - n + 1)
    with np.errstate(divide="ignore", invalid="ignore"):
        ratio = numerator / total_pair_gaps
    return np.where((relative[:, -2] > 0) & np.isfinite(ratio), ratio, np.nan)


def trimmed_maximum(samples: FloatArray) -> FloatArray:
    """Standardize the maximum by unbiased, upper-trim-one L1 and L2."""
    ordered = np.sort(samples, axis=1)
    n = samples.shape[1]
    relative = ordered - ordered[:, :1]
    below = np.arange(n)
    above = n - 1 - below
    l1 = relative @ (above / comb(n, 2))
    l2_weights = below * above - above * (above - 1) // 2
    l2 = relative @ (l2_weights / (2 * comb(n, 3)))
    with np.errstate(divide="ignore", invalid="ignore"):
        standardized = (relative[:, -1] - l1) / l2
    return np.where((l2 > 0) & np.isfinite(standardized), standardized, np.nan)


def shape_scope(reference_seed: np.random.SeedSequence, eval_seed: np.random.SeedSequence) -> Row:
    references = []
    for name, uniforms in (("archived", bank_uniforms(LEGACY_SEED)),
                           ("independent", bank_uniforms(reference_seed))):
        by_shape = {
            shape: float(rank_cutoff(score_samples(gev_ppf(uniforms, shape), PERIOD))[0])
            for shape in EXTENDED_GRID
        }
        references.append({
            "bank": name,
            "default_cutoff": max(by_shape[shape] for shape in SHAPE_GRID),
            "default_maximizing_shape": max(SHAPE_GRID, key=by_shape.__getitem__),
            "extended_cutoff": max(by_shape.values()),
            "extended_maximizing_shape": max(EXTENDED_GRID, key=by_shape.__getitem__),
        })
    results = []
    for shape, stream in zip(EDGE_AT, eval_seed.spawn(len(EDGE_AT))):
        observed = scores(np.random.default_rng(stream), shape, EDGE_EVALUATION)[:, 0]
        comparison = []
        for bank in references:
            default = above_cutoff(observed, bank["default_cutoff"])
            extended = above_cutoff(observed, bank["extended_cutoff"])
            comparison.append({
                "bank": bank["bank"],
                "default": summarize_indicators(default),
                "extended_endpoints": summarize_indicators(extended),
                "extended_minus_default": paired_difference(extended, default),
            })
        results.append({"shape": shape, "comparisons": comparison})
    return {
        "default_grid": list(SHAPE_GRID),
        "extended_endpoints_grid": list(EXTENDED_GRID),
        "reference_draws_per_shape": LEGACY_DRAWS,
        "archived_reference_seed": LEGACY_SEED,
        "reference_banks": references,
        "trials_by_generating_shape": results,
    }


def rounding_scope() -> Row:
    case = json.loads((HERE / "case.json").read_text(encoding="utf-8"))
    (period,) = (period for period in case["periods"] if period["period"] == PERIOD[0])
    (fit,) = (row for row in period["models"] if row["id"] == "gumbel-lmom")
    location, scale = (fit["parameters_before"][key] for key in ("location", "scale"))
    ref_seed, eval_seed = np.random.SeedSequence(ROUNDING_SEED).spawn(2)
    ref_x = np.random.default_rng(ref_seed).gumbel(size=(LEGACY_DRAWS, BLOCKS))
    obs_x = np.random.default_rng(eval_seed).gumbel(size=(ROUNDING_EVALUATION, BLOCKS))
    continuous_cutoff = float(rank_cutoff(gumbel_record_order(ref_x)[:, None])[0])
    baseline = above_cutoff(gumbel_record_order(obs_x), continuous_cutoff)

    def compare(quantum_over_scale: float, phase: float) -> Row:
        def rounded(samples: FloatArray) -> FloatArray:
            return gumbel_record_order(np.rint(samples / quantum_over_scale + phase))

        reference, observed = rounded(ref_x), rounded(obs_x)
        matched_cutoff = float(rank_cutoff(reference[:, None])[0])
        mismatched = above_cutoff(observed, continuous_cutoff)
        matched = above_cutoff(observed, matched_cutoff)
        return {
            "quantum_over_scale": quantum_over_scale,
            "phase": phase,
            "observation_rank_unavailable": int(np.count_nonzero(~np.isfinite(observed))),
            "reference_rank_unavailable": int(np.count_nonzero(~np.isfinite(reference))),
            "rounded_against_continuous": summarize_indicators(mismatched),
            "rounded_against_matched": summarize_indicators(matched),
            "matched_minus_mismatched": paired_difference(matched, mismatched),
        }

    quantum = 0.1
    return {
        "seed": ROUNDING_SEED,
        "reference_draws": LEGACY_DRAWS,
        "continuous_against_continuous": summarize_indicators(baseline),
        "kamloops_gumbel_nuisance_c": {"location": location, "scale": scale, "quantum": quantum},
        "kamloops_alignment": compare(quantum / scale, (location / quantum) % 1),
        "dimensionless_stress": [
            compare(ratio, phase)
            for ratio in (1.0, quantum / 0.03)
            for phase in (0.0, 0.25, 0.5, 0.75)
        ],
    }


def comparison_scores(samples: FloatArray) -> FloatArray:
    return np.column_stack((score_samples(samples, PERIOD), trimmed_maximum(samples)))


def cutoff_by_statistic(cutoff: FloatArray) -> dict[str, float]:
    return dict(zip(STATISTICS, cutoff.tolist()))


def equal_target_power(train: np.random.SeedSequence, evaluate: np.random.SeedSequence) -> Row:
    shapes = sorted((*SHAPE_GRID, *SHAPE_MIDPOINTS))
    by_shape = {
        shape: rank_cutoff(comparison_scores(draw_gev(np.random.default_rng(stream), shape, POWER_TRAINING, BLOCKS)))
        for shape, stream in zip(shapes, train.spawn(len(shapes)))
    }
    cutoff = np.maximum.reduce(list(by_shape.values()))

    def rates(observed: FloatArray, limit: FloatArray) -> Row:
        alerts = above_cutoff(observed, limit)
        return {
            "by_statistic": {name: summarize_indicators(alerts[:, i]) for i, name in enumerate(STATISTICS)},
            "D50_minus_trimmed_max": paired_difference(alerts[:, 0], alerts[:, -1]),
        }

    # Offset the evaluation shapes inside each calibration gap. Also evaluate
    # at the training points on fresh data and keep those checks labeled.
    holdouts = [round((a + b) / 2, 4) for a, b in zip(shapes, shapes[1:])]
    evaluation_shapes = sorted((*shapes, *holdouts))
    null, power = [], []
    for shape, stream in zip(evaluation_shapes, evaluate.spawn(len(evaluation_shapes))):
        rng = np.random.default_rng(stream)
        trials = draw_gev(rng, shape, POWER_EVALUATION, BLOCKS)
        observed = np.concatenate([
            comparison_scores(part) for part in np.array_split(trials, (len(trials) + CHUNK - 1) // CHUNK)
        ])
        null.append({"shape": shape, "on_training_grid": shape in shapes, **rates(observed, cutoff)})
        if shape in SHOCK_SHAPES:
            for shock in SHOCKS:
                shifted = trials.copy()
                shifted[:, BLOCKS // 2] += shock
                measured = observed if shock == 0 else comparison_scores(shifted)
                power.append({
                    "shape": shape,
                    "shock_in_scale_units": shock,
                    "finite_grid": rates(measured, cutoff),
                    "known_shape": rates(measured, by_shape[shape]),
                })
    return {
        "calibration_shapes": shapes,
        "training_per_shape": POWER_TRAINING,
        "target_worst_case_size": ALPHA,
        "cutoffs": cutoff_by_statistic(cutoff),
        "shock_index_zero_based": BLOCKS // 2,
        "null": null,
        "paired_shocks": power,
    }


def main() -> None:
    reference, edge, train, evaluate = np.random.SeedSequence(SEED).spawn(4)
    result = {
        "seed": SEED,
        "sample_size": BLOCKS,
        "return_period": PERIOD[0],
        "alpha": ALPHA,
        "shape_scope": shape_scope(reference, edge),
        "rounding_scope": rounding_scope(),
        "empirical_equal_target_power": equal_target_power(train, evaluate),
    }
    path = HERE / "calibration_scope.json"
    path.write_text(json.dumps(result, indent=2, allow_nan=False) + "\n", encoding="utf-8")
    print(f"Calibration scope results written to {path.name}")


if __name__ == "__main__":
    main()
