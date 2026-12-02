"""Fit and calibrate a maximum-deletion audit for one fixed sample."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import asdict, replace
import math
from operator import index
import secrets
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
    *,
    origin: float = 0.0,
    delta: float | None = None,
) -> dict[str, Any]:
    """Return the comparison at the common time coordinate zero.

    The fits and the sample can be expressed relative to a common origin.
    The two levels are then restored to the input coordinates separately.
    """
    before = full.return_level(period) + origin
    after = withheld.return_level(period) + origin
    if not all(map(math.isfinite, (before, after))):
        raise ValueError("return levels exceed the floating-point range")
    if delta is None:
        full_tail = replace(full, location=0.0).return_level(period)
        withheld_tail = replace(withheld, location=0.0).return_level(period)
        try:
            delta = math.fsum((full.location - withheld.location, full_tail, -withheld_tail))
        except OverflowError as error:
            raise ValueError("return-level shift exceeds the floating-point range") from error
    if not math.isfinite(delta):
        raise ValueError("return-level shift exceeds the floating-point range")
    return {
        "id": model_id,
        "label": label,
        "status": "ok",
        "reason": None,
        "before": before,
        "after": after,
        "delta": delta,
        "parameters_before": asdict(replace(full, location=full.location + origin)),
        "parameters_after": asdict(replace(withheld, location=withheld.location + origin)),
        "endpoint_before": _finite_value(full.upper_endpoint() + origin),
        "endpoint_after": _finite_value(withheld.upper_endpoint() + origin),
        "support_ok": _all_supported(full, values, times),
        "withheld_support_ok": _all_supported(
            withheld, np.delete(values, omitted), None if times is None else np.delete(times, omitted)
        ),
    }


def _finite_value(value: float) -> float | None:
    return float(value) if math.isfinite(value) else None


def _unavailable(model_id: str, label: str, reason: str) -> dict[str, Any]:
    return {
        "id": model_id,
        "label": label,
        "status": "unavailable",
        "reason": reason,
        **dict.fromkeys((
            "before", "after", "delta", "parameters_before", "parameters_after",
            "endpoint_before", "endpoint_after", "support_ok", "withheld_support_ok",
        )),
    }


def _moment_comparisons(
    x: NDArray[np.float64],
    omitted: int,
    periods: tuple[float, ...],
    model: str,
    label: str,
) -> tuple[list[dict[str, Any]], list[float | None]]:
    """Fit one model independently and report unavailable comparisons explicitly."""
    origin = float(x[0])
    with np.errstate(over="ignore", invalid="ignore"):
        centered = x - origin
    model_id = f"{model}-lmom"
    sample = "full-sample"
    try:
        full = fit_lmom(centered, model)
        sample = "record-withheld"
        withheld = fit_lmom(np.delete(centered, omitted), model)
    except ValueError as error:
        failed = [_unavailable(model_id, label, f"{sample} fit: {error}") for _ in periods]
        return failed, [None] * len(periods)

    scores = score_samples(centered[None, :], periods, model)[0, : len(periods)]
    comparisons = []
    statistics = []
    for period, score in zip(periods, scores):
        score = float(score)
        try:
            comparison = compare_fits(
                label, model_id, full, withheld, centered, omitted, period,
                origin=origin, delta=score * full.scale,
            )
        except ValueError as error:
            comparison = _unavailable(model_id, label, str(error))
            statistics.append(None)
        else:
            statistics.append(score)
        comparisons.append(comparison)
    return comparisons, statistics


def analyze(
    values: Sequence[float] | NDArray[np.float64],
    periods: Sequence[float] = PERIODS,
    grid: Sequence[float] = SHAPES,
    *,
    draws: int = DRAW_COUNT,
    seed: int | None = None,
    include_mismatched: bool = False,
) -> dict[str, Any]:
    """Quantify leverage and its rank under named shape points.

    This audit assumes the sample, periods and grid were fixed in advance.
    Shape-wise ranks compare the observed maximum-deletion score with the same
    selection and fits simulated from each specified stationary iid model.
    The default draws a fresh, independent reference seed and returns it for
    replay. Finite-sample rank control averages over the data and reference
    sampling. A fixed seed reproduces the bank for a given configuration.
    ``record_index`` addresses the supplied sequence. The optional mismatched
    rank illustrates a selection error and is excluded from calibration.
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
    sampling = "fresh_random" if seed is None else "fixed_seed"
    try:
        draws = index(draws)
        # Use a seed that can be represented exactly by JavaScript as well as Python.
        seed = secrets.randbits(53) if seed is None else index(seed)
    except TypeError as error:
        raise ValueError("draws and random seed must be integers") from error
    if draws < 1 or seed < 0:
        raise ValueError("draws must be positive and the random seed must be nonnegative")

    omitted = int(np.argmax(x))
    gumbel, gumbel_obs = _moment_comparisons(x, omitted, periods, "gumbel", "Gumbel · L-moments")
    gev, gev_obs = _moment_comparisons(x, omitted, periods, "gev", "GEV · L-moments")
    gumbel_available = any(score is not None for score in gumbel_obs)
    gev_available = any(score is not None for score in gev_obs)
    if not (gumbel_available or gev_available):
        raise ValueError(
            "neither Gumbel nor GEV yields a full and record-withheld comparison: "
            f"Gumbel {gumbel[0]['reason']}; GEV {gev[0]['reason']}"
        )

    # Shared uniforms across shape points stabilize the sensitivity comparison.
    # Bound memory in the sample dimension for user-supplied inputs.
    columns = len(periods) + 2
    gev_reference = np.empty((len(shape_grid), draws, columns)) if gev_available else None
    gumbel_reference = np.empty((draws, columns)) if gumbel_available else None
    mismatched_reference = np.empty((draws, columns)) if gumbel_available and include_mismatched else None
    rng = np.random.default_rng(seed)
    batch_size = max(1, min(draws, 1_000_000 // x.size))
    for start in range(0, draws, batch_size):
        stop = min(start + batch_size, draws)
        uniforms = rng.random((stop - start, x.size))
        uniforms = np.maximum(uniforms, np.nextafter(0.0, 1.0))
        base_gumbel = gev_ppf(uniforms, 0.0)
        if gumbel_reference is not None:
            gumbel_reference[start:stop] = score_samples(base_gumbel, periods, "gumbel")
        if mismatched_reference is not None:
            mismatched_reference[start:stop] = score_samples(
                base_gumbel, periods, "gumbel", selection="first"
            )
        if gev_reference is not None:
            for i, shape in enumerate(shape_grid):
                sample = base_gumbel if shape == 0 else gev_ppf(uniforms, shape)
                gev_reference[i, start:stop] = score_samples(sample, periods, "gev")

    rows = []
    for j, period in enumerate(periods):
        gev_score, gumbel_score = gev_obs[j], gumbel_obs[j]
        grid_p = [None] * len(shape_grid)
        grid_max_p = None
        if gev_reference is not None and gev_score is not None:
            grid_p = [float(rank_p(ref[:, j], gev_score)) for ref in gev_reference]
            grid_max_p = max(grid_p)
        gumbel_p = None
        if gumbel_reference is not None and gumbel_score is not None:
            gumbel_p = float(rank_p(gumbel_reference[:, j], gumbel_score))
        row = {
            "period": period,
            "models": [gumbel[j], gev[j]],
            "calibration": {
                "grid_shapes": list(shape_grid),
                "gev_grid_p": grid_p,
                "gev_grid_max_p": grid_max_p,
                "gumbel_p": gumbel_p,
                "reference_draws": draws,
                "resolution": 1.0 / (draws + 1),
                "gev_invalid_reference_fits": (
                    [None] * len(shape_grid) if gev_reference is None else [
                        int(np.count_nonzero(~np.isfinite(ref[:, j]))) for ref in gev_reference
                    ]
                ),
                "gumbel_invalid_reference_fits": (
                    None if gumbel_reference is None
                    else int(np.count_nonzero(~np.isfinite(gumbel_reference[:, j])))
                ),
                "statistic_gev": gev_score,
                "statistic_gumbel": gumbel_score,
            },
        }
        if include_mismatched:
            rank = None
            if mismatched_reference is not None and gumbel_score is not None:
                rank = float(rank_p(mismatched_reference[:, j], gumbel_score))
            row["demonstration"] = {"gumbel_mismatched_rank": rank, "valid_for_alerts": False}
        rows.append(row)
    valid_p = [
        row["calibration"]["gev_grid_max_p"] for row in rows
        if row["calibration"]["gev_grid_max_p"] is not None
    ]
    # Retain all prespecified periods in the multiplicity factor. An unavailable
    # period contributes no alert and cannot make any other rank less conservative.
    scan_p = min(1.0, len(rows) * min(valid_p)) if valid_p else None
    for row in rows:
        row["calibration"]["gev_bonferroni_p"] = scan_p
    return {
        "n": x.size,
        "record_index": omitted,
        "record_value": float(x[omitted]),
        "periods": rows,
        "reference_seed": seed,
        "reference_sampling": sampling,
    }
