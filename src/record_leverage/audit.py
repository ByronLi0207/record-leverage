"""Fit and calibrate a maximum-deletion audit for one fixed sample."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import asdict
import math
from typing import Any

import numpy as np
from numpy.typing import NDArray

from .core import Fit, fit_lmom, gev_ppf, rank_p, score_samples

PERIODS = (20, 50, 100)
SHAPES = (-0.45, -0.30, -0.15, 0.0, 0.15, 0.30, 0.45)
DRAW_COUNT = 9_999
REFERENCE_SEED = 26012021


def _all_supported(fit: Fit, values: NDArray[np.float64], times: NDArray[np.float64] | None) -> bool:
    if times is None:
        return all(fit.support_contains(float(value)) for value in values)
    return all(fit.support_contains(float(value), float(time)) for value, time in zip(values, times))


def compare_fits(
    label: str,
    model_id: str,
    full: Fit,
    withheld: Fit,
    values: NDArray[np.float64],
    omitted: int,
    period: float,
    times: NDArray[np.float64] | None = None,
) -> dict[str, Any]:
    """Return the comparison at the common time coordinate zero."""
    before = full.return_level(period)
    after = withheld.return_level(period)
    return {
        "id": model_id,
        "label": label,
        "before": before,
        "after": after,
        "delta": before - after,
        "parameters_before": asdict(full),
        "parameters_after": asdict(withheld),
        "endpoint_before": full.upper_endpoint() if full.shape < 0 else None,
        "endpoint_after": withheld.upper_endpoint() if withheld.shape < 0 else None,
        "support_ok": _all_supported(full, values, times),
        "withheld_support_ok": _all_supported(
            withheld, np.delete(values, omitted), None if times is None else np.delete(times, omitted)
        ),
    }


def analyze(
    values: Sequence[float] | NDArray[np.float64],
    periods: Sequence[float] = PERIODS,
    grid: Sequence[float] = SHAPES,
    *,
    draws: int = DRAW_COUNT,
    seed: int = REFERENCE_SEED,
) -> dict[str, Any]:
    """Quantify leverage and its rank under named shape points.

    This audit assumes the sample, periods and grid were fixed in advance.
    Shape-wise ranks compare the observed maximum-deletion score with the same
    selection and fits simulated from each specified stationary iid model.
    """
    x = np.asarray(values, dtype=float)
    periods = tuple(float(period) for period in periods)
    shape_grid = tuple(float(shape) for shape in grid)
    if x.ndim != 1 or x.size < 4 or not np.isfinite(x).all():
        raise ValueError("provide at least four finite maxima in order")
    if not periods or len(set(periods)) != len(periods) or not all(
        math.isfinite(period) and period > 1 for period in periods
    ):
        raise ValueError("periods must be distinct finite numbers greater than one")
    if not shape_grid or len(set(shape_grid)) != len(shape_grid) or not all(
        math.isfinite(shape) and shape < 1 for shape in shape_grid
    ):
        raise ValueError("shape grid must contain distinct finite values below one")
    if draws < 1 or seed < 0:
        raise ValueError("draws must be positive and the random seed must be nonnegative")

    omitted = int(np.argmax(x))
    kept = np.delete(x, omitted)
    gumbel = (fit_lmom(x, "gumbel"), fit_lmom(kept, "gumbel"))
    gev = (fit_lmom(x, "gev"), fit_lmom(kept, "gev"))
    gumbel_obs = score_samples(x[None, :], periods, "gumbel")[0]
    gev_obs = score_samples(x[None, :], periods, "gev")[0]

    # Shared uniforms across shape points stabilize the sensitivity comparison.
    # Bound memory in the sample dimension for user-supplied inputs.
    columns = len(periods) + 2
    gev_reference = np.empty((len(shape_grid), draws, columns))
    matched = np.empty((draws, columns))
    arbitrary = np.empty_like(matched)
    rng = np.random.default_rng(seed)
    batch_size = max(1, min(draws, 1_000_000 // x.size))
    for start in range(0, draws, batch_size):
        stop = min(start + batch_size, draws)
        uniforms = rng.random((stop - start, x.size))
        uniforms = np.maximum(uniforms, np.nextafter(0.0, 1.0))
        base_gumbel = gev_ppf(uniforms, 0.0)
        matched[start:stop] = score_samples(base_gumbel, periods, "gumbel")
        arbitrary[start:stop] = score_samples(base_gumbel, periods, "gumbel", selection="first")
        for i, shape in enumerate(shape_grid):
            sample = base_gumbel if shape == 0 else gev_ppf(uniforms, shape)
            gev_reference[i, start:stop] = score_samples(sample, periods, "gev")

    rows = []
    for j, period in enumerate(periods):
        grid_p = [float(rank_p(ref[:, j], gev_obs[j])) for ref in gev_reference]
        rows.append({
            "period": period,
            "models": [
                compare_fits("Gumbel · L-moments", "gumbel-lmom", *gumbel, x, omitted, period),
                compare_fits("GEV · L-moments", "gev-lmom", *gev, x, omitted, period),
            ],
            "calibration": {
                "grid_shapes": list(shape_grid),
                "gev_grid_p": grid_p,
                "gev_grid_max_p": max(grid_p),
                "gumbel_p": float(rank_p(matched[:, j], gumbel_obs[j])),
                "naive_p": float(rank_p(arbitrary[:, j], gumbel_obs[j])),
                "reference_draws": draws,
                "resolution": 1.0 / (draws + 1),
                "gev_invalid_reference_fits": [
                    int(np.count_nonzero(~np.isfinite(ref[:, j]))) for ref in gev_reference
                ],
                "gumbel_invalid_reference_fits": int(np.count_nonzero(~np.isfinite(matched[:, j]))),
                "statistic_gev": float(gev_obs[j]),
                "statistic_gumbel": float(gumbel_obs[j]),
            },
        })
    scan_p = min(1.0, len(rows) * min(row["calibration"]["gev_grid_max_p"] for row in rows))
    for row in rows:
        row["calibration"]["gev_bonferroni_p"] = scan_p
    return {
        "n": x.size,
        "record_index": omitted,
        "record_value": float(x[omitted]),
        "periods": rows,
        "reference_seed": seed,
    }
