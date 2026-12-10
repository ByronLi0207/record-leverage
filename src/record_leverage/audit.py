"""Fit and calibrate a maximum-deletion audit for one fixed sample."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import asdict, dataclass, replace
import math
from operator import index
import secrets
from typing import Any

import numpy as np
from numpy.typing import NDArray

from ._rounded_gumbel import RoundedGumbelRanks
from .core import (
    Fit, _gev_growth, _period_reduced_variate, _score_samples, fit_lmom, gev_ppf, rank_p, score_samples,
)

PERIODS = (20, 50, 100)
SHAPES = (-0.45, -0.30, -0.15, 0.0, 0.15, 0.30, 0.45)
DRAW_COUNT = 9_999
REFERENCE_SEED = 26012021
_MAX_JSON_SAFE_INTEGER = 2**53 - 1
_BIN_LIMIT = 2**52


@dataclass(frozen=True)
class RoundedReference:
    """Known latent location and scale, and a nearest-bin measurement rule."""

    quantum: float
    location: float
    scale: float
    origin: float = 0.0

    def __post_init__(self) -> None:
        for name in ("quantum", "location", "scale", "origin"):
            object.__setattr__(self, name, float(getattr(self, name)))
        if not all(map(math.isfinite, (self.quantum, self.location, self.scale, self.origin))):
            raise ValueError("rounding and reference parameters must be finite")
        if self.quantum <= 0 or self.scale <= 0:
            raise ValueError("rounding quantum and reference scale must be positive")
        location_in_bins = (self.location - self.origin) / self.quantum
        scale_in_bins = self.scale / self.quantum
        if abs(location_in_bins) >= _BIN_LIMIT or not 0 < scale_in_bins < math.inf:
            raise ValueError("reference location and scale cannot be represented in rounding bins")

    def _observed_bins(self, values: NDArray[np.float64]) -> NDArray[np.float64]:
        with np.errstate(over="ignore", invalid="ignore"):
            bins = np.rint((values - self.origin) / self.quantum)
            reconstructed = self.origin + self.quantum * bins
            magnitude = np.maximum(np.abs(values), max(abs(self.origin), self.quantum))
            tolerance = np.minimum(4 * np.finfo(float).eps * magnitude, self.quantum / 8)
            matches = (np.abs(bins) < _BIN_LIMIT) & (np.abs(values - reconstructed) <= tolerance)
        if not matches.all():
            raise ValueError("every observation must lie on the declared rounding grid")
        return bins

    def _simulated_bins(self, standard: NDArray[np.float64]) -> NDArray[np.float64]:
        with np.errstate(over="ignore", invalid="ignore"):
            location = (self.location - self.origin) / self.quantum
            scale = self.scale / self.quantum
            bins = np.rint(location + scale * standard)
        # Exact integer ordering is unavailable beyond the half-bin resolution.
        return np.where(np.abs(bins) < _BIN_LIMIT, bins, np.nan)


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
    unit: float = 1.0,
    coordinate_origin: float = 0.0,
    delta: float | None = None,
) -> dict[str, Any]:
    """Return the comparison at the common time coordinate zero.

    The fits and the sample can be expressed in a common relative coordinate.
    The two levels are restored to the input units separately.
    """
    def restore(value: float) -> float:
        return (value + coordinate_origin) * unit + origin

    before = restore(full.return_level(period))
    after = restore(withheld.return_level(period))
    if not all(map(math.isfinite, (before, after))):
        raise ValueError("return levels exceed the floating-point range")
    if delta is None:
        full_tail = replace(full, location=0.0).return_level(period)
        withheld_tail = replace(withheld, location=0.0).return_level(period)
        try:
            delta = math.fsum((full.location - withheld.location, full_tail, -withheld_tail))
        except OverflowError as error:
            raise ValueError("return-level shift exceeds the floating-point range") from error
    delta *= unit
    if not math.isfinite(delta):
        raise ValueError("return-level shift exceeds the floating-point range")

    def parameters(fit: Fit) -> dict[str, float]:
        return asdict(replace(fit, location=restore(fit.location), scale=fit.scale * unit,
                              slope=fit.slope * unit))

    return {
        "id": model_id,
        "label": label,
        "status": "ok",
        "reason": None,
        "before": before,
        "after": after,
        "delta": delta,
        "parameters_before": parameters(full),
        "parameters_after": parameters(withheld),
        "endpoint_before": _finite_value(restore(full.upper_endpoint())),
        "endpoint_after": _finite_value(restore(withheld.upper_endpoint())),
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
    measurement: RoundedReference | None,
    sample_unit: float,
) -> tuple[list[dict[str, Any]], list[float | None]]:
    """Fit one model independently and report unavailable comparisons explicitly."""
    origin = float(x.min())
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
    unit = sample_unit
    coordinate_origin = origin
    origin = 0.0
    if measurement is not None:
        unit = measurement.quantum
        origin = measurement.origin + coordinate_origin * unit
        coordinate_origin = 0.0
    comparisons = []
    statistics = []
    for period, score in zip(periods, scores):
        score = float(score)
        try:
            comparison = compare_fits(
                label, model_id, full, withheld, centered, omitted, period,
                origin=origin, unit=unit, coordinate_origin=coordinate_origin, delta=score * full.scale,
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
    seed: int | str | None = None,
    include_mismatched: bool = False,
    measurement: RoundedReference | None = None,
) -> dict[str, Any]:
    """Quantify leverage and its rank under named shape points.

    This audit assumes the sample, periods and grid were fixed in advance.
    Shape-wise ranks compare the observed maximum-deletion score with the same
    selection and fits simulated from each specified stationary iid model.
    The default draws a fresh, independent reference seed and returns it for
    replay. Finite-sample rank control averages over the data and reference
    sampling. A fixed seed reproduces the bank for a given configuration.
    Pass a nonnegative integer or its ASCII decimal text to replay. Seeds
    beyond the exact JSON integer range are returned as decimal strings.
    ``record_index`` addresses the supplied sequence. The optional mismatched
    rank illustrates a selection error and is excluded from calibration.
    A measurement rule assumes prespecified known latent location and scale.
    Observations and simulated series are scored in the same nearest bins.
    Rounded Gumbel ranks use integer cross-products to count tied scores.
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
        if seed is None:
            seed = secrets.randbits(53)
        elif isinstance(seed, str) and seed.isascii() and seed.isdecimal():
            seed = int(seed)
        else:
            seed = index(seed)
    except TypeError as error:
        raise ValueError("draws and random seed must be integers") from error
    if draws < 1 or seed < 0:
        raise ValueError("draws must be positive and the random seed must be nonnegative")

    measured = x if measurement is None else measurement._observed_bins(x)
    omitted = int(np.argmax(measured))
    minimum = float(measured.min())
    nonminimum = np.count_nonzero(measured != minimum)
    if nonminimum < 2:
        reason = ("all block maxima are equal" if nonminimum == 0
                  else "all maxima left after removing the record are equal")
        raise ValueError("neither Gumbel nor GEV yields a full and record-withheld comparison: "
                         f"{reason}. Provide a series with varied maxima after removing the record.")

    sample_unit = 1.0
    if measurement is None:
        # Rescale extreme magnitudes by a binary power while keeping
        # smaller nonzero observations away from the subnormal range.
        exponent = math.frexp(max(abs(minimum), abs(float(measured[omitted]))))[1]
        if not -512 <= exponent <= 512:
            unit = math.ldexp(1.0, exponent - 1)
            rescaled = measured / unit
            if np.all((measured == 0) | (np.abs(rescaled) >= 2.0**-512)):
                measured, sample_unit = rescaled, unit
            elif not math.isfinite(float(measured[omitted]) - minimum):
                raise ValueError("block maxima span exceeds the floating-point range. "
                                 "Check the values and use consistent units.")
    gumbel, gumbel_obs = _moment_comparisons(measured, omitted, periods, "gumbel", "Gumbel · L-moments",
                                            measurement, sample_unit)
    gev, gev_obs = _moment_comparisons(measured, omitted, periods, "gev", "GEV · L-moments",
                                      measurement, sample_unit)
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
    continuous_gumbel = gumbel_available and measurement is None
    gumbel_reference = np.empty((draws, columns)) if continuous_gumbel else None
    mismatched_reference = np.empty((draws, columns)) if continuous_gumbel and include_mismatched else None
    rounded = (RoundedGumbelRanks(measured, periods, mismatched=include_mismatched)
               if gumbel_available and measurement is not None else None)
    # The continuous quantile transforms preserve the order of the shared
    # uniforms. Sort once per batch when the original first row position
    # is not needed for the deliberately mismatched deletion.
    sort_uniforms = measurement is None and not include_mismatched
    reduced = _period_reduced_variate(periods)
    rng = np.random.default_rng(seed)
    batch_size = max(1, min(draws, 1_000_000 // x.size))
    for start in range(0, draws, batch_size):
        stop = min(start + batch_size, draws)
        uniforms = rng.random((stop - start, x.size))
        uniforms = np.maximum(uniforms, np.nextafter(0.0, 1.0))
        if sort_uniforms:
            uniforms.sort(axis=1)
        reduced_uniforms = gev_ppf(uniforms, 0.0)
        base_gumbel = (reduced_uniforms if measurement is None
                       else measurement._simulated_bins(reduced_uniforms))
        if rounded is not None:
            rounded.add(base_gumbel)
        if gumbel_reference is not None:
            gumbel_reference[start:stop] = _score_samples(
                base_gumbel, reduced, "gumbel", sorted_rows=sort_uniforms,
            )
        if mismatched_reference is not None:
            mismatched_reference[start:stop] = _score_samples(
                base_gumbel, reduced, "gumbel", selection="first",
            )
        if gev_reference is not None:
            for i, shape in enumerate(shape_grid):
                if shape == 0:
                    sample = base_gumbel
                else:
                    sample = _gev_growth(reduced_uniforms, shape)
                    if measurement is not None:
                        sample = measurement._simulated_bins(sample)
                gev_reference[i, start:stop] = _score_samples(
                    sample, reduced, "gev", sorted_rows=sort_uniforms,
                )

    rows = []
    for j, period in enumerate(periods):
        gev_score, gumbel_score = gev_obs[j], gumbel_obs[j]
        grid_p = [None] * len(shape_grid)
        grid_max_p = None
        if gev_reference is not None and gev_score is not None:
            grid_p = [float(rank_p(ref[:, j], gev_score)) for ref in gev_reference]
            grid_max_p = max(grid_p)
        gumbel_p = gumbel_invalid = None
        if rounded is not None:
            gumbel_invalid = rounded.matched_invalid
            if gumbel_score is not None:
                gumbel_p = (1 + gumbel_invalid + rounded.matched_upper[j]) / (draws + 1)
        elif gumbel_reference is not None:
            gumbel_invalid = int(np.count_nonzero(~np.isfinite(gumbel_reference[:, j])))
            if gumbel_score is not None:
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
                "gumbel_invalid_reference_fits": gumbel_invalid,
                "statistic_gev": gev_score,
                "statistic_gumbel": gumbel_score,
            },
        }
        if include_mismatched:
            rank = None
            if gumbel_score is not None:
                if rounded is not None and rounded.mismatched_upper is not None:
                    rank = (1 + rounded.mismatched_invalid + rounded.mismatched_upper[j]) / (draws + 1)
                elif mismatched_reference is not None:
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
    report = {
        "n": x.size,
        "record_index": omitted,
        "record_value": float(x[omitted]),
        "periods": rows,
        "reference_seed": seed if seed <= _MAX_JSON_SAFE_INTEGER else str(seed),
        "reference_sampling": sampling,
    }
    if measurement is not None:
        report["reference_measurement"] = {"kind": "nearest", **asdict(measurement)}
    return report
