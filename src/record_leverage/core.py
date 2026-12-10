"""Generalized extreme-value fits and selection-matched deletion scores.

Shape is parameterized by 1 + shape * (x - location) / scale, the opposite
sign convention from scipy.stats.genextreme's shape argument.
"""
from __future__ import annotations

from dataclasses import dataclass
from fractions import Fraction
import math

import numpy as np
from numpy.typing import ArrayLike, NDArray
from scipy.optimize import minimize
from scipy.special import gammaln

FloatArray = NDArray[np.float64]

_LOG_2 = math.log(2.0)
_LOG_3 = math.log(3.0)
_EULER = float(np.euler_gamma)
_MLE_BOUNDS = (-0.5, 0.5)
_MLE_LOG_SCALE_BOUNDS = (-12.0, 8.0)
_MLE_SUPPORT_MARGIN = 1e-8
_SUPPORT_ROUNDOFF = 8 * np.finfo(float).eps


def _period_reduced_variate(periods: ArrayLike) -> FloatArray:
    periods = np.asarray(periods, dtype=float)
    if np.any(~np.isfinite(periods) | (periods <= 1)):
        raise ValueError("Return periods must be finite and greater than one.")
    return -np.log(-np.log1p(-1 / periods))


def _gev_growth(reduced: ArrayLike, shape: ArrayLike) -> FloatArray:
    reduced, shape = np.broadcast_arrays(
        np.asarray(reduced, dtype=float), np.asarray(shape, dtype=float)
    )
    nonzero = shape != 0
    # Avoid zero times an infinite reduced variate at a Gumbel endpoint.
    with np.errstate(over="ignore", invalid="ignore"):
        argument = np.multiply(shape, reduced, out=np.zeros_like(reduced), where=nonzero)
        result = np.divide(
            np.expm1(argument), shape, out=reduced.copy(), where=nonzero
        )
    return result


def gev_ppf(probabilities: ArrayLike, shape: ArrayLike) -> FloatArray:
    """Return unit-location, unit-scale GEV quantiles using broadcasting."""
    probabilities = np.asarray(probabilities, dtype=float)
    shape = np.asarray(shape, dtype=float)
    if np.any(~np.isfinite(probabilities) | (probabilities < 0) | (probabilities > 1)):
        raise ValueError("GEV probabilities must lie in [0, 1].")
    if np.any(~np.isfinite(shape)):
        raise ValueError("GEV shape must be finite.")
    with np.errstate(divide="ignore"):
        reduced = -np.log(-np.log(probabilities))
    return _gev_growth(reduced, shape)


@dataclass(frozen=True)
class Fit:
    """GEV parameters, with location at time t equal to location + slope * t."""

    location: float
    scale: float
    shape: float
    slope: float = 0.0

    def __post_init__(self) -> None:
        if not all(map(math.isfinite, (self.location, self.scale, self.shape, self.slope))):
            raise ValueError("GEV parameters must be finite.")
        if self.scale <= 0:
            raise ValueError("GEV scale must be positive.")

    def return_level(self, period: float, time: float = 0.0) -> float:
        """Return the quantile at exceedance probability 1 / period and time t."""
        if not math.isfinite(time):
            raise ValueError("Return-level time must be finite.")
        reduced = _period_reduced_variate(period)
        return self.location + self.slope * time + self.scale * float(
            _gev_growth(reduced, self.shape)
        )

    def upper_endpoint(self, time: float = 0.0) -> float:
        """Return the finite upper endpoint for negative shape, or infinity."""
        if not math.isfinite(time):
            raise ValueError("Endpoint time must be finite.")
        if self.shape >= 0:
            return math.inf
        return self.location + self.slope * time - self.scale / self.shape

    def support_contains(self, value: float, time: float = 0.0) -> bool:
        """Check the strict support condition for a finite observation."""
        if not (math.isfinite(value) and math.isfinite(time)):
            return False
        if self.shape == 0:
            return True
        residual = float(value) - self.location - self.slope * float(time)
        product = self.shape * (residual / self.scale)
        if math.isfinite(product) and abs(1 + product) > _SUPPORT_ROUNDOFF:
            return product > -1
        return _exact_support_factor(self, value, time) > 0


def _exact_support_factor(fit: Fit, value: float, time: float) -> Fraction:
    """Resolve an ambiguous support sign from the encoded floating-point inputs."""
    residual = Fraction(float(value)) - Fraction(float(fit.location))
    residual -= Fraction(float(fit.slope)) * Fraction(float(time))
    return 1 + Fraction(float(fit.shape)) * residual / Fraction(float(fit.scale))


def _minimum_sample_size(model: str) -> int:
    if model == "gev":
        return 3
    if model == "gumbel":
        return 2
    raise ValueError("The model must be 'gev' or 'gumbel'.")


def _matrix(samples: ArrayLike, minimum: int) -> FloatArray:
    samples = np.asarray(samples, dtype=float)
    if samples.ndim != 2 or samples.shape[1] < minimum:
        raise ValueError(f"Samples must be a matrix with at least {minimum} columns.")
    return samples


def _expm1_ratio(value: FloatArray) -> FloatArray:
    return np.divide(
        np.expm1(value), value, out=np.ones_like(value), where=value != 0
    )


def _gev_lskew(shape: FloatArray) -> FloatArray:
    return 2 * (_LOG_3 / _LOG_2) * (
        _expm1_ratio(_LOG_3 * shape) / _expm1_ratio(_LOG_2 * shape)
    ) - 3


def _shape_from_lskew(lskew: FloatArray) -> FloatArray:
    # Restrict the numerical inverse to the interval where the L-moment
    # equations are evaluated. Sufficient accuracy near both endpoints
    # is limited by the sample floating-point L-skew itself.
    lower = np.full_like(lskew, -64.0)
    upper = np.full_like(lskew, np.nextafter(1.0, 0.0))
    fitted = (lskew > _gev_lskew(lower)) & (lskew < _gev_lskew(upper))
    for _ in range(49):
        middle = 0.5 * (lower + upper)
        move_lower = _gev_lskew(middle) < lskew
        lower = np.where(move_lower, middle, lower)
        upper = np.where(move_lower, upper, middle)
    return np.where(fitted, 0.5 * (lower + upper), np.nan)


def _lmom_fit_sorted(samples: FloatArray, model: str) -> FloatArray:
    """Fit finite sorted samples in common local coordinates when possible."""
    n = samples.shape[1]
    fit = np.full((samples.shape[0], 3), np.nan)
    eligible = np.isfinite(samples).all(axis=1) & (samples[:, 0] < samples[:, -1])
    if not np.any(eligible):
        return fit
    sorted_samples = samples[eligible]
    origin = sorted_samples[:, 0]
    with np.errstate(over="ignore", invalid="ignore", divide="ignore"):
        shifted = sorted_samples - origin[:, None]
        i = np.arange(n, dtype=float)
        weights = i / (n - 1)
        lm1 = np.mean(shifted, axis=1)
        lm2 = np.einsum("ij,j->i", shifted, (2 * weights - 1) / n)
        if model == "gev":
            lm3 = np.einsum(
                "ij,j->i", shifted, (6 * weights * (i - 1) / (n - 2) - 6 * weights + 1) / n
            )
            shape = _shape_from_lskew(lm3 / lm2)
        else:
            shape = np.zeros_like(lm2)
        # A local expansion of log Gamma(1 - shape) keeps its first-order
        # term accurate as shape tends to zero.
        log_gamma = np.where(
            np.abs(shape) < 1e-4,
            shape * (_EULER + shape * (math.pi**2 / 12 + shape * 1.2020569031595943 / 3)),
            gammaln(1 - shape),
        )
        scale = lm2 * np.exp(-log_gamma) / (_LOG_2 * _expm1_ratio(shape * _LOG_2))
        mean_offset = scale * np.divide(
            np.expm1(log_gamma),
            shape,
            out=np.full_like(shape, _EULER),
            where=shape != 0,
        )
        location = origin + (lm1 - mean_offset)
    ok = np.isfinite(location) & np.isfinite(scale) & (scale > 0) & np.isfinite(shape)
    fit[np.flatnonzero(eligible)[ok]] = np.column_stack((location, scale, shape))[ok]
    return fit


def fit_lmom_batch(samples: ArrayLike, model: str = "gev") -> FloatArray:
    """Fit each sample row by L-moments, returning location, scale, shape.

    Invalid, constant, or numerically unrepresentable rows have NaN
    parameters. A finite L-moment estimate remains a result when its
    model support excludes an observation.
    """
    matrix = _matrix(samples, _minimum_sample_size(model))
    return _lmom_fit_sorted(np.sort(matrix, axis=1), model)


def fit_lmom(values: ArrayLike, model: str = "gev") -> Fit:
    """Fit a one-dimensional sample and retain any support conflict."""
    values = np.asarray(values, dtype=float)
    minimum = _minimum_sample_size(model)
    if values.ndim != 1 or values.size < minimum or np.any(~np.isfinite(values)):
        raise ValueError(f"Provide at least {minimum} finite values in a one-dimensional sample.")
    fitted = fit_lmom_batch(values[None, :], model)[0]
    if np.any(~np.isfinite(fitted)):
        raise ValueError("Cannot fit L-moments to these values.")
    return Fit(*map(float, fitted))


def score_samples(
    samples: ArrayLike,
    periods: ArrayLike,
    model: str = "gev",
    selection: str = "max",
) -> FloatArray:
    """Return signed standardized deletions, standardized maximum, and gap.

    One column per return period precedes the two baselines. The full
    location and scale standardize the maximum, while the full scale
    standardizes the top-two gap and the fitted return-level differences.
    The 'first' deletion calibrates the deliberately mismatched comparator.
    Maximal ties are interchangeable in a stationary fit.
    """
    samples = _matrix(samples, _minimum_sample_size(model) + 1)
    periods = np.asarray(periods, dtype=float)
    if periods.ndim != 1 or periods.size == 0:
        raise ValueError("Provide one or more return periods as a vector.")
    reduced = _period_reduced_variate(periods)
    if selection not in ("max", "first"):
        raise ValueError("The selection must be 'max' or 'first'.")
    return _score_samples(samples, reduced, model, selection)


def _score_samples(
    samples: FloatArray,
    reduced: FloatArray,
    model: str,
    selection: str = "max",
    *,
    sorted_rows: bool = False,
) -> FloatArray:
    # Center both fits at the sample minimum to preserve small contrasts and
    # ensure that permutations of a sample use identical local coordinates.
    minimum = samples[:, :1] if sorted_rows else samples.min(axis=1, keepdims=True)
    with np.errstate(over="ignore", invalid="ignore"):
        centered = samples - minimum
    centered[~np.isfinite(samples).all(axis=1)] = np.nan
    ordered = centered if sorted_rows else np.sort(centered, axis=1)
    full = _lmom_fit_sorted(ordered, model)
    withheld = ordered[:, :-1] if selection == "max" else np.sort(centered[:, 1:], axis=1)
    deleted = _lmom_fit_sorted(withheld, model)
    location, scale, shape = full.T
    other_location, other_scale, other_shape = deleted.T
    with np.errstate(over="ignore", invalid="ignore", divide="ignore"):
        left = _gev_growth(reduced[None, :], shape[:, None])
        right = _gev_growth(reduced[None, :], other_shape[:, None])
        difference = ((location - other_location) / scale)[:, None] + left - (
            other_scale / scale
        )[:, None] * right
        maximum = (ordered[:, -1] - location) / scale
        gap = (ordered[:, -1] - ordered[:, -2]) / scale
    scores = np.column_stack((difference, maximum, gap))
    scores[~np.isfinite(scores)] = np.nan
    return scores


def rank_p(reference: ArrayLike, observed: float) -> float:
    """Compute an upper-tail rank p-value with ties counted against rejection.

    Failed reference scores count as positive infinity. An invalid observed
    score has no p-value. The denominator includes the observed sample.
    """
    reference = np.asarray(reference, dtype=float)
    if reference.ndim != 1 or reference.size == 0:
        raise ValueError("Provide a nonempty vector of reference scores.")
    if not math.isfinite(observed):
        return math.nan
    upper_tail = np.count_nonzero(~np.isfinite(reference) | (reference >= observed))
    return (1 + upper_tail) / (1 + reference.size)


def gev_log_likelihood(
    fit: Fit, values: ArrayLike, times: ArrayLike | None = None
) -> float:
    """Return the GEV log likelihood, or negative infinity outside support."""
    values = np.asarray(values, dtype=float)
    if values.ndim != 1 or np.any(~np.isfinite(values)):
        raise ValueError("Values must be a finite vector.")
    if times is not None:
        times = np.asarray(times, dtype=float)
        if times.shape != values.shape or np.any(~np.isfinite(times)):
            raise ValueError("Provide finite times matching the values.")
    shape = fit.shape
    with np.errstate(over="ignore", divide="ignore", invalid="ignore"):
        residuals = values - fit.location
        if times is not None:
            residuals = residuals - fit.slope * times
        standard = residuals / fit.scale
        if shape != 0.0:
            product = shape * standard
            ambiguous = (np.abs(1 + product) <= _SUPPORT_ROUNDOFF) | ~np.isfinite(product)
            if np.any((product <= -1) & ~ambiguous):
                return -math.inf
            log_support = np.log1p(product)
            for i in np.flatnonzero(ambiguous):
                factor = _exact_support_factor(fit, values[i], 0.0 if times is None else times[i])
                if factor <= 0:
                    return -math.inf
                log_support[i] = (math.log1p(float(factor - 1)) if 0.5 < factor < 2
                                  else math.log(factor.numerator) - math.log(factor.denominator))
            standard = log_support / shape
        log_densities = -math.log(fit.scale) - (1 + shape) * standard - np.exp(-standard)
    if np.any(~np.isfinite(log_densities)):
        return -math.inf
    return float(log_densities.sum())


def _model_terms(
    parameters: FloatArray, sample: FloatArray, times: FloatArray | None
) -> tuple[float, FloatArray, FloatArray, FloatArray]:
    location, log_scale, shape = parameters[:3]
    residuals = sample - location
    if times is not None:
        residuals = residuals - parameters[3] * times
    inv_scale = math.exp(-log_scale)
    standard = residuals * inv_scale
    support = 1 + shape * standard
    support_jac = np.column_stack(
        (np.full_like(standard, -shape * inv_scale), -shape * standard, standard)
    )
    if times is not None:
        support_jac = np.column_stack((support_jac, -shape * inv_scale * times))
    return inv_scale, standard, support, support_jac


def _likelihood(
    parameters: FloatArray, sample: FloatArray, times: FloatArray | None
) -> tuple[float, FloatArray]:
    _, log_scale, shape = parameters[:3]
    inv_scale, standard, support, support_jac = _model_terms(parameters, sample, times)
    bad = np.minimum(support - _MLE_SUPPORT_MARGIN, 0)
    if np.any(bad < 0):
        # This extension is used only for infeasible optimizer proposals.
        return 1e12 + 1e8 * float(bad @ bad), 2e8 * (bad @ support_jac)

    product = shape * standard
    small = np.abs(product) < 1e-4
    a = np.empty_like(standard)
    da = np.empty_like(standard)
    u = product[small]
    z = standard[small]
    a[small] = z * (1 + u * (-0.5 + u * (1 / 3 + u * (-0.25 + u / 5))))
    da[small] = z**2 * (-0.5 + u * (2 / 3 + u * (-0.75 + u * (0.8 - u * 5 / 6))))
    a[~small] = np.log1p(product[~small]) / shape
    da[~small] = (standard[~small] / support[~small] - a[~small]) / shape
    # Extend the exponential linearly only far beyond attainable good
    # likelihoods, so optimizer proposals cannot overflow.
    exponential_derivative = np.exp(np.minimum(-a, 100.0))
    exponential = exponential_derivative * (1 + np.maximum(-a - 100.0, 0.0))
    multiplier = 1 + shape - exponential_derivative
    scaled = multiplier / support
    gradient = np.array([
        -inv_scale * scaled.mean(),
        1 - np.mean(scaled * standard),
        np.mean(a + multiplier * da),
    ])
    if times is not None:
        gradient = np.append(gradient, -inv_scale * np.mean(scaled * times))
    loss = log_scale + np.mean((1 + shape) * a + exponential)
    return float(loss), gradient


def _integer_coordinates(values: FloatArray) -> list[int]:
    # Binary64 denominators are powers of two, so a common denominator
    # preserves the encoded coordinates exactly, including one-ULP residuals.
    ratios = [float(value).as_integer_ratio() for value in values]
    denominator = max(divisor for _, divisor in ratios)
    return [numerator * (denominator // divisor) for numerator, divisor in ratios]


def _lower_support_contacts(values: FloatArray, times: FloatArray) -> int:
    """Count the most observations on any affine line below every value."""
    lowest: dict[int, tuple[int, int]] = {}
    for time, value in zip(_integer_coordinates(times), _integer_coordinates(values)):
        current = lowest.get(time)
        if current is None or value < current[0]:
            lowest[time] = (value, 1)
        elif value == current[0]:
            lowest[time] = (value, current[1] + 1)

    def turn(a: tuple[int, int, int], b: tuple[int, int, int], c: tuple[int, int, int]) -> int:
        return (b[0] - a[0]) * (c[1] - b[1]) - (b[1] - a[1]) * (c[0] - b[0])

    hull: list[tuple[int, int, int]] = []
    for time in sorted(lowest):
        point = (time, *lowest[time])
        # Keep collinear points so each hull edge retains its full count.
        while len(hull) >= 2 and turn(hull[-2], hull[-1], point) < 0:
            hull.pop()
        hull.append(point)
    contacts = largest = hull[0][2] + hull[1][2]
    for a, b, c in zip(hull, hull[1:], hull[2:]):
        contacts = contacts + c[2] if turn(a, b, c) == 0 else b[2] + c[2]
        largest = max(largest, contacts)
    return largest


def fit_mle(
    values: ArrayLike,
    times: ArrayLike | None = None,
    *,
    shape: float | None = None,
    warm_start: Fit | None = None,
) -> Fit:
    """Fit a support-constrained GEV with shape bounded to [-0.5, 0.5].

    The optional time covariate is centered and scaled internally. The fit
    reports location at the caller's time zero and slope in the caller's units.
    Supplying shape fixes it within the same bounds for likelihood profiling.
    A supplied feasible warm start competes with the deterministic starts.
    Shape-free trend fits also try a start at the positive shape boundary.
    The largest observed log likelihood wins among converged candidates.
    A perfectly linear trend and scale collapse along a lower supporting line
    at positive shape raise ValueError. So does a fit at the numerical scale floor.
    """
    values = np.asarray(values, dtype=float)
    if (
        values.ndim != 1 or values.size < 3 or np.any(~np.isfinite(values))
        or np.min(values) == np.max(values)
    ):
        raise ValueError("Provide at least three finite values with nonzero variation.")
    if shape is not None and not _MLE_BOUNDS[0] <= shape <= _MLE_BOUNDS[1]:
        raise ValueError("A fixed shape must lie in [-0.5, 0.5].")
    shape_bounds = _MLE_BOUNDS if shape is None else (shape, shape)
    scaled_times = None
    if times is not None:
        times = np.asarray(times, dtype=float)
        if (
            times.shape != values.shape or np.any(~np.isfinite(times))
            or np.min(times) == np.max(times)
        ):
            raise ValueError("Provide finite, nonconstant times matching the values.")
        contacts = _lower_support_contacts(values, times)
        if contacts == values.size:
            raise ValueError("GEV likelihood is unbounded for a perfectly linear trend.")
    else:
        contacts = int(np.count_nonzero(values == values.min()))
    # At shape ξ > 0, k contacts contribute -k log(scale), while observations
    # strictly above the line contribute (n-k) log(scale)/ξ as scale vanishes.
    if shape_bounds[1] > (values.size - contacts) / contacts:
        raise ValueError("GEV likelihood is unbounded at positive shape along a lower supporting line.")

    center = float(np.median(values))
    span = float(np.max(np.abs(values - center)))
    if not math.isfinite(span) or span <= 0:
        raise ValueError("The range of the values cannot be represented.")
    sample = (values - center) / span

    slope = 0.0
    residual = sample
    if times is not None:
        time_origin = float(times.min()) / 2 + float(times.max()) / 2
        time_span = float(np.max(np.abs(times - time_origin)))
        scaled_times = (times - time_origin) / time_span
        centered_time = scaled_times - np.mean(scaled_times)
        slope = float(
            np.dot(centered_time, sample) / np.dot(centered_time, centered_time)
        )
        residual = sample - slope * scaled_times
    try:
        start_fit = fit_lmom(residual, "gumbel")
    except ValueError:
        # Scaling and subtraction can round tiny residual differences to zero.
        start_fit = Fit(float(np.mean(residual)), 0.1, 0.0)
    bounds = [(None, None), _MLE_LOG_SCALE_BOUNDS, shape_bounds]
    log_scale_min, log_scale_max = _MLE_LOG_SCALE_BOUNDS
    if times is not None:
        bounds.append((None, None))

    def support_constraint(params: FloatArray) -> FloatArray:
        return _model_terms(params, sample, scaled_times)[2] - _MLE_SUPPORT_MARGIN

    def support_jacobian(params: FloatArray) -> FloatArray:
        return _model_terms(params, sample, scaled_times)[3]

    constraint = {
        "type": "ineq",
        "fun": support_constraint,
        "jac": support_jacobian,
    }

    def optimize(start: FloatArray) -> tuple[float, Fit, bool] | None:
        if np.any(support_constraint(start) <= 0):
            return None
        initial_loss, _ = _likelihood(start, sample, scaled_times)
        result = minimize(
            _likelihood, start, args=(sample, scaled_times), jac=True,
            method="SLSQP", bounds=bounds, constraints=[constraint],
            options={"ftol": 1e-11, "maxiter": 120},
        )
        if (
            not result.success or np.any(~np.isfinite(result.x))
            or not math.isfinite(result.fun) or result.fun > initial_loss + 1e-8
            or np.any(support_constraint(result.x) < 0)
        ):
            return None
        location, log_scale, fitted_shape = result.x[:3]
        fitted_location = center + span * float(location)
        fitted_slope = 0.0
        if times is not None:
            fitted_slope = span * float(result.x[3]) / time_span
            fitted_location -= fitted_slope * time_origin
        try:
            fitted = Fit(fitted_location, span * math.exp(log_scale), float(fitted_shape), fitted_slope)
        except ValueError:
            return None
        log_likelihood = gev_log_likelihood(fitted, values, times)
        if not math.isfinite(log_likelihood):
            return None
        at_scale_floor = log_scale <= log_scale_min + 1e-8
        return log_likelihood, fitted, at_scale_floor

    successes = []
    if warm_start is not None:
        warm_shape = warm_start.shape if shape is None else shape
        warm_location = warm_start.location
        if times is not None:
            warm_location += warm_start.slope * time_origin
        warm = [
            (warm_location - center) / span,
            math.log(warm_start.scale) - math.log(span),
            warm_shape,
        ]
        if times is not None:
            warm.append(warm_start.slope * time_span / span)
        if (
            log_scale_min <= warm[1] <= log_scale_max
            and _MLE_BOUNDS[0] <= warm[2] <= _MLE_BOUNDS[1]
            and all(map(math.isfinite, warm))
        ):
            candidate = optimize(np.asarray(warm, dtype=float))
            if candidate is not None:
                successes.append(candidate)

    initial_shapes = (0.0, -0.20, 0.20) if shape is None else (shape,)
    if shape is None and times is not None:
        initial_shapes += (_MLE_BOUNDS[1],)
    for initial_shape in initial_shapes:
        extent = float(np.max(-initial_shape * (residual - start_fit.location)))
        scale = max(start_fit.scale, 1.05 * extent, math.exp(log_scale_min))
        start = [start_fit.location, math.log(scale), initial_shape]
        if times is not None:
            start.append(slope)
        fitted = optimize(np.asarray(start, dtype=float))
        if fitted is not None:
            successes.append(fitted)
    if not successes:
        raise ValueError("Support-constrained GEV optimization failed to converge.")
    _, best, at_scale_floor = max(successes, key=lambda candidate: candidate[0])
    if at_scale_floor:
        raise ValueError("GEV likelihood fit reached the numerical scale floor.")
    return best
