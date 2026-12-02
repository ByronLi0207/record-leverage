"""Check pointwise level and paired-shift coverage on independent series."""

from __future__ import annotations

import math
from typing import Any

import numpy as np
from numpy.typing import NDArray

from record_leverage.core import Fit, fit_lmom_batch, gev_ppf
from validation.build_case import (
    BOOTSTRAP_LEVEL,
    lmom_bootstrap_statistics,
    percentile_interval,
    write_json,
    VALIDATION,
)
from validation.review_study import support_status

# Study-wide seed is distinct from calibration_scope's root seed.
SEED = 2026120203
SERIES = 1200
BLOCKS = 70
DRAWS = 799
PERIOD = 50
SCENARIOS = (("gumbel", 0.0), ("gev", -0.3), ("gev", 0.3))


def coverage_summary(
    intervals: NDArray[np.float64], targets: NDArray[np.float64],
) -> dict[str, float | int | None]:
    displayed = np.isfinite(intervals).all(axis=1)
    valid_target = np.isfinite(targets)
    evaluated = displayed & valid_target
    covered = evaluated & (intervals[:, 0] <= targets) & (targets <= intervals[:, 1])
    n, k = int(evaluated.sum()), int(covered.sum())
    rate = k / n if n else None
    return {
        "attempted": len(targets), "displayed": int(displayed.sum()),
        "valid_target": int(valid_target.sum()), "evaluated": n, "covered": k,
        "coverage_given_display_and_valid_target": rate,
        "covered_per_attempt": k / len(targets),
        "conditional_mcse": None if rate is None else math.sqrt(rate * (1 - rate) / n),
    }


def draw(
    rng: np.random.Generator, size: tuple[int, ...], shape: float | NDArray[np.float64],
) -> NDArray[np.float64]:
    uniforms = np.maximum(rng.random(size), np.nextafter(0.0, 1.0))
    return gev_ppf(uniforms, shape)


def simulate(model: str, shape: float, seed: np.random.SeedSequence) -> dict[str, Any]:
    outer, boot, heldout = (np.random.default_rng(stream) for stream in seed.spawn(3))
    observations = draw(outer, (SERIES, BLOCKS), shape)
    future_series = draw(heldout, (SERIES, BLOCKS), shape)
    _, future_shifts = lmom_bootstrap_statistics(future_series, (PERIOD,), model)
    parameters = fit_lmom_batch(observations, model)
    location, scale, fitted_shape = parameters.T
    valid_generation, _ = support_status(observations, parameters)
    level_bounds = np.full((SERIES, 2), np.nan)
    shift_bounds = np.full((SERIES, 2), np.nan)
    selected = np.flatnonzero(valid_generation)

    for start in range(0, len(selected), 24):
        rows = selected[start:start + 24]
        unit = draw(boot, (len(rows), DRAWS, BLOCKS), fitted_shape[rows, None, None])
        simulated = location[rows, None, None] + scale[rows, None, None] * unit
        levels, shifts = lmom_bootstrap_statistics(simulated.reshape(-1, BLOCKS), (PERIOD,), model)
        for row, draw_levels, draw_shifts in zip(rows, levels.reshape(-1, DRAWS, 1),
                                               shifts.reshape(-1, DRAWS, 1), strict=True):
            for bounds, stats in ((level_bounds, draw_levels), (shift_bounds, draw_shifts)):
                interval, _, _ = percentile_interval(stats)
                if interval is not None:
                    bounds[row] = interval[0]

    q50 = Fit(0.0, 1.0, shape).return_level(PERIOD)
    return {
        "model": model, "shape": shape, "true_return_level": q50,
        "support_valid_generating_fits": int(valid_generation.sum()),
        "percentile_level_interval": coverage_summary(level_bounds, np.full(SERIES, q50)),
        "paired_shift_predictive_range": coverage_summary(shift_bounds, future_shifts[:, 0]),
    }


def main() -> None:
    streams = np.random.SeedSequence(SEED).spawn(len(SCENARIOS))
    result = {
        "seed": SEED, "outer_series_per_scenario": SERIES, "annual_blocks": BLOCKS,
        "bootstrap_draws_per_outer_fit": DRAWS, "return_period": PERIOD,
        "nominal_level": BOOTSTRAP_LEVEL,
        "generating_location": 0.0, "generating_scale": 1.0,
        "scenarios": [simulate(model, shape, stream) for (model, shape), stream
                      in zip(SCENARIOS, streams, strict=True)],
    }
    out = VALIDATION / "interval_study.json"
    write_json(out, result)
    print(f"Interval study written to {out.name}")


if __name__ == "__main__":
    main()
