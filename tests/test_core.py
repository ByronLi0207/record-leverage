"""Numerical, algebraic, and support checks for the diagnostic."""
from __future__ import annotations

import csv
import math
from pathlib import Path

from record_leverage.core import (
    Fit,
    fit_lmom,
    fit_lmom_batch,
    fit_mle,
    gev_log_likelihood,
    gev_ppf,
    rank_p,
    score_samples,
)

import numpy as np
import pytest
from scipy.stats import genextreme

PERIODS = (20, 50, 100)


@pytest.mark.parametrize("shape", (-0.6, -0.1, -1e-11, 0.0, 1e-11, 0.23, 0.6))
def test_gev_quantile_matches_scipy_convention(shape: float) -> None:
    probabilities = np.array([0.0, 0.001, 0.25, 0.5, 0.98, 0.99999, 1.0])
    np.testing.assert_allclose(
        gev_ppf(probabilities, shape),
        genextreme.ppf(probabilities, -shape),
        rtol=2e-12,
        atol=2e-12,
    )


@pytest.mark.parametrize("probability", (math.nan, math.inf, -0.01, 1.001))
def test_ppf_rejects_invalid_probabilities(probability: float) -> None:
    with pytest.raises(ValueError, match="probabilit"):
        gev_ppf(probability, 0.0)


def test_fit_endpoints_move_with_location_and_are_open() -> None:
    bounded = Fit(location=5.0, scale=2.0, shape=-0.25, slope=0.25)
    assert bounded.upper_endpoint(time=2.0) == 13.5
    assert bounded.support_contains(13.49, time=2.0)
    assert not bounded.support_contains(13.5, time=2.0)
    assert not bounded.support_contains(math.nan)
    assert Fit(5.0, 2.0, 0.25).upper_endpoint() == math.inf
    assert not Fit(5.0, 2.0, 0.25).support_contains(-3.0)
    assert Fit(5.0, 2.0, 0.25).support_contains(-2.99)


@pytest.mark.parametrize("shape", [-0.5, 0.5])
def test_support_and_density_at_location_when_endpoint_rounds_to_location(shape: float) -> None:
    fit = Fit(1.0, 2**-55, shape)
    assert fit.support_contains(1.0)
    assert gev_log_likelihood(fit, [1.0]) == pytest.approx(-math.log(fit.scale) - 1)


def test_support_resolves_binary64_cancellation_at_a_finite_endpoint() -> None:
    fit = Fit(0.0, 0.1, -0.01)
    # The quotient -scale/shape rounds down to 10, which is still in support.
    assert fit.upper_endpoint() == 10.0
    assert fit.support_contains(10.0)
    assert math.isfinite(gev_log_likelihood(fit, [10.0]))
    assert not fit.support_contains(np.nextafter(10.0, math.inf))
    assert gev_log_likelihood(fit, [np.nextafter(10.0, math.inf)]) == -math.inf


def test_support_keeps_a_time_displacement_smaller_than_location_spacing() -> None:
    fit = Fit(1.0, 2**-55, 0.5, slope=1.0)
    t_inside, t_outside = fit.scale, 2 * fit.scale
    assert fit.support_contains(1.0, t_inside)
    assert not fit.support_contains(1.0, t_outside)
    a = math.log(0.5) / fit.shape
    assert gev_log_likelihood(fit, [1.0], [t_inside]) == pytest.approx(
        -math.log(fit.scale) - (1 + fit.shape) * a - math.exp(-a)
    )
    assert gev_log_likelihood(fit, [1.0], [t_outside]) == -math.inf


def test_return_level_uses_requested_time_and_extreme_period() -> None:
    fit = Fit(location=2.0, scale=3.0, shape=0.0, slope=0.4)
    period = 1e100
    assert fit.return_level(period, time=-1.5) == pytest.approx(
        2.0 - 0.6 + 3.0 * math.log(period)
    )
    with pytest.raises(ValueError, match="period"):
        fit.return_level(1.0)


def test_lmom_of_uniform_grid_and_invalid_rows() -> None:
    sample = np.arange(1.0, 9.0)
    gumbel = fit_lmom(sample, "gumbel")
    expected_lscale = float(np.mean([b - a for a in sample for b in sample if b > a])) / 2
    assert gumbel.scale == pytest.approx(expected_lscale / math.log(2.0))
    assert gumbel.location + np.euler_gamma * gumbel.scale == pytest.approx(4.5)

    batch = fit_lmom_batch(np.stack([sample, np.zeros(8), np.full(8, math.nan)]))
    scalar = fit_lmom(sample)
    np.testing.assert_allclose(batch[0], [scalar.location, scalar.scale, scalar.shape])
    assert np.isnan(batch[1:]).all()
    with pytest.raises(ValueError, match="[Ll].moment"):
        fit_lmom(np.zeros(8))
    with pytest.raises(ValueError, match="finite"):
        fit_lmom([0.0, 1.0, math.nan])


def test_model_and_selection_names_are_checked() -> None:
    with pytest.raises(ValueError, match="model"):
        fit_lmom([0.0, 1.0, 2.0, 3.0], "gaussian")
    with pytest.raises(ValueError, match="selection"):
        score_samples([[0.0, 1.0, 2.0, 3.0]], PERIODS, selection="minimum")


def test_representable_lskew_near_lower_limit_still_fits() -> None:
    fitted = fit_lmom([0.0, 1.0, 1.0 + 1e-15])
    assert fitted.shape < -48
    assert fitted.scale > 0


@pytest.mark.parametrize("model", ("gumbel", "gev"))
def test_batch_scores_match_separate_refits_with_tied_maxima(model: str) -> None:
    values = np.array([6.0, 1.0, 8.0, 3.0, 4.0, 8.0, 5.0, 2.0])
    for selection, missing in (("max", 2), ("first", 0)):
        full = fit_lmom(values, model)
        withheld = fit_lmom(np.delete(values, missing), model)
        expected = [
            (full.return_level(period) - withheld.return_level(period)) / full.scale
            for period in PERIODS
        ]
        expected += [(8.0 - full.location) / full.scale, 0.0]
        scores = score_samples(values[None, :], PERIODS, model, selection)
        np.testing.assert_allclose(scores[0], expected, atol=2e-12)
        transformed = score_samples((405.0 + 1.75 * values)[None, :], PERIODS, model, selection)
        np.testing.assert_allclose(transformed, scores, atol=2e-12)


def test_bad_withheld_fit_does_not_invalidate_full_sample_baselines() -> None:
    samples = [[0.0, 0.0, 0.0, 0.0, 1.0], [0.0, 1.0, 2.0, 3.0, math.nan]]
    actual = score_samples(samples, PERIODS, "gumbel")
    assert np.isnan(actual[0, :3]).all()
    assert np.isfinite(actual[0, 3:]).all()
    assert np.isnan(actual[1]).all()


def test_paired_computation_is_stable_with_a_large_common_offset() -> None:
    values = np.arange(8.0)[None, :] / 8
    original = score_samples(values, PERIODS)
    shifted = score_samples(values + 2**48, PERIODS)
    np.testing.assert_allclose(shifted, original, atol=1e-12)


@pytest.mark.parametrize("model", ("gumbel", "gev"))
def test_permuting_a_stationary_sample_preserves_exact_ties(model: str) -> None:
    samples = [[1, 2, 2, 3, 7], [7, 1, 2, 2, 3]]
    scores = score_samples(samples, [50], model)
    np.testing.assert_array_equal(scores[0], scores[1])
    assert rank_p(np.repeat(scores[0, 0], 999), scores[1, 0]) == 1


def test_lmom_gumbel_affine_identity_and_ranks() -> None:
    n = 70
    samples = np.random.default_rng(1410).gumbel(size=(40, n))
    fitted = fit_lmom_batch(samples, "gumbel")
    w = (samples.max(axis=1) - samples.mean(axis=1)) / fitted[:, 1]
    scores = score_samples(samples, PERIODS, "gumbel")
    for index, period in enumerate(PERIODS):
        a = -math.log(-math.log1p(-1.0 / period)) - np.euler_gamma
        coefficient = 1.0 / (n - 1) + n * a / ((n - 1) * (n - 2) * math.log(2.0))
        expected = coefficient * w - 2.0 * a / (n - 2)
        np.testing.assert_allclose(scores[:, index], expected, atol=1e-12)
        np.testing.assert_array_equal(np.argsort(scores[:, index]), np.argsort(w))


def test_monte_carlo_rank_counts_ties_and_failed_references() -> None:
    assert rank_p([0.0, 2.0, 2.0, math.nan], 2.0) == 4 / 5
    assert rank_p([0.0, 2.0, 2.0, math.nan], 3.0) == 2 / 5
    assert rank_p([np.nextafter(2.0, 0.0), 2.0, np.nextafter(2.0, math.inf)], 2.0) == 3 / 4
    assert rank_p([0.0, math.inf, -math.inf], 3.0) == 3 / 4
    assert math.isnan(rank_p([0.0], math.nan))
    with pytest.raises(ValueError, match="reference"):
        rank_p([], 1.0)


def test_support_constrained_mle_compares_with_reference() -> None:
    sample = genextreme.rvs(0.21, loc=19.0, scale=2.5, size=130, random_state=2468)
    fitted = fit_mle(sample)
    assert all(fitted.support_contains(value) for value in sample)
    independent_shape, independent_loc, independent_scale = genextreme.fit(sample)
    independent = genextreme.logpdf(sample, independent_shape, independent_loc, independent_scale)
    actual = genextreme.logpdf(sample, -fitted.shape, fitted.location, fitted.scale)
    assert float(actual.sum()) >= float(independent.sum()) - 1e-6


def test_fixed_shape_profile_matches_full_fit_at_its_shape() -> None:
    times = np.linspace(-1.0, 1.0, 85)
    sample = 15.0 + 0.5 * times + genextreme.rvs(0.12, size=times.size, random_state=379)
    best = fit_mle(sample, times)
    profile = fit_mle(sample, times, shape=best.shape)
    assert profile.shape == best.shape
    assert gev_log_likelihood(profile, sample, times) == pytest.approx(
        gev_log_likelihood(best, sample, times), abs=1e-7
    )
    assert gev_log_likelihood(best, sample, times) == pytest.approx(float(genextreme.logpdf(
        sample, -best.shape, best.location + best.slope * times, best.scale
    ).sum()), abs=1e-9)
    unsupported = Fit(0.0, 1.0, -0.25)
    assert gev_log_likelihood(unsupported, [0.0, 4.0]) == -math.inf
    with pytest.raises(ValueError, match="[Ss]hape"):
        fit_mle(sample, shape=0.6)


def test_warm_start_cannot_replace_a_better_deterministic_candidate() -> None:
    sample = [33.152, 33.986, 33.797, 33.850, 35.090, 39.486, 38.786, 39.844,
              38.048, 40.385, 38.562, 33.667, 34.725, 33.978, 38.267]
    times = np.linspace(-7, 0.2, len(sample))
    cold = fit_mle(sample, times)
    warm = fit_mle(sample, times, warm_start=Fit(37, 2, -0.15, 0.25))
    assert gev_log_likelihood(warm, sample, times) >= gev_log_likelihood(cold, sample, times) - 1e-8
    assert warm.return_level(50) >= 52.865


def test_stationary_mle_also_compares_a_poor_warm_start() -> None:
    sample = [0, 1, 2, 3, 4, 7]
    cold = fit_mle(sample)
    warm = fit_mle(sample, warm_start=Fit(14.0, 0.05, -0.5))
    assert gev_log_likelihood(warm, sample) >= gev_log_likelihood(cold, sample) - 1e-8


def test_shape_free_trend_compares_positive_boundary_candidate() -> None:
    sample = [2.6, 3.7, 0.6, 0.4, 0.8, 2.6, 1.4]
    times = np.arange(len(sample))
    profile = fit_mle(sample, times, shape=0.5)
    cold = fit_mle(sample, times)
    assert gev_log_likelihood(profile, sample, times) == pytest.approx(-10.227742376484734, abs=1e-8)
    assert gev_log_likelihood(cold, sample, times) >= gev_log_likelihood(profile, sample, times) - 1e-8
    assert cold.return_level(50) == pytest.approx(7.4853, abs=0.0001)


def test_location_trend_estimation_respects_time_specific_support() -> None:
    times = np.linspace(-1.0, 1.0, 120)
    noise = genextreme.rvs(0.15, size=times.size, random_state=855)
    sample = 20.0 + 2.7 * times + 0.7 * noise
    fitted = fit_mle(sample, times)
    assert 2.2 < fitted.slope < 3.1
    assert all(fitted.support_contains(value, time) for value, time in zip(sample, times))
    with pytest.raises(ValueError, match="times"):
        fit_mle(sample, np.zeros(times.size))
    with pytest.raises(ValueError, match="values"):
        fit_mle([0.0, 0.0, 0.0, 0.0])


@pytest.mark.parametrize("shape", [None, 0.0, -0.25, 0.25])
def test_exact_linear_trend_has_unbounded_likelihood(shape: float | None) -> None:
    times = np.arange(10.0)
    sample = 5.0 + 2.0 * times
    with pytest.raises(ValueError, match="unbounded.*perfectly linear"):
        fit_mle(sample, times, shape=shape)


def test_nearly_linear_trend_with_an_interior_scale_remains_fittable() -> None:
    times = np.arange(10.0)
    sample = 5.0 + 2.0 * times
    sample[4] += 1e-3
    fitted = fit_mle(sample, times, shape=0.0)
    assert fitted.scale == pytest.approx(1e-4, rel=1e-3)
    assert fitted.slope == pytest.approx(2.0, abs=1e-5)


def test_nearly_linear_trend_cannot_report_the_numerical_scale_floor() -> None:
    times = np.arange(10.0)
    sample = 5.0 + 2.0 * times
    sample[4] = np.nextafter(sample[4], math.inf)
    with pytest.raises(ValueError, match="numerical scale floor"):
        fit_mle(sample, times, shape=0.0)


@pytest.mark.parametrize("shape", [None, 0.5])
@pytest.mark.parametrize("with_times", [False, True])
def test_mle_rejects_unbounded_positive_shape_with_multiple_lower_contacts(
    shape: float | None, with_times: bool,
) -> None:
    sample = np.array([0.0] * 5 + [0.1] * 2)
    times = np.arange(len(sample)) if with_times else None
    small_scale = gev_log_likelihood(Fit(0.0, 1e-40, 0.5), sample, times)
    large_scale = gev_log_likelihood(Fit(0.0, 1e-5, 0.5), sample, times)
    assert small_scale > large_scale + 80
    with pytest.raises(ValueError, match="unbounded.*lower supporting"):
        fit_mle(sample, times, shape=shape)
    assert fit_mle(sample, times, shape=0.0).scale > 0


def test_trend_collapse_can_follow_a_sloping_lower_line_with_repeated_times() -> None:
    times = np.array([0.0, 0.0, 2.0, 2.0, 4.0, 5.0, 5.0])
    sample = 2 * times + np.array([0.0] * 5 + [0.125] * 2)
    with pytest.raises(ValueError, match="unbounded.*lower supporting"):
        fit_mle(sample, times)


@pytest.mark.parametrize(("offset", "multiplier"), [(1e6, 1.0), (0.0, 315576000.0)])
def test_kamloops_trend_preserves_predictions_under_time_origin_and_unit_changes(
    offset: float, multiplier: float,
) -> None:
    path = Path(__file__).resolve().parents[1] / "validation/kamloops-summer-maxima.csv"
    with path.open(encoding="utf-8", newline="") as file:
        rows = [row for row in csv.DictReader(file) if row["complete_summer"] == "TRUE"]
    sample = np.array([float(row["maximum_c"]) for row in rows])
    times = (np.array([int(row["year"]) for row in rows]) - 2021) / 10
    baseline = fit_mle(sample, times)
    adjusted_times = offset + multiplier * times
    changed = fit_mle(sample, adjusted_times)
    assert changed.slope * multiplier == pytest.approx(baseline.slope, abs=3e-6)
    assert changed.return_level(50, offset) == pytest.approx(baseline.return_level(50), abs=3e-6)
    assert gev_log_likelihood(changed, sample, adjusted_times) == pytest.approx(
        gev_log_likelihood(baseline, sample, times), abs=1e-8
    )
    assert all(changed.support_contains(float(x), float(t)) for x, t in zip(sample, adjusted_times))
    warm_start = Fit(
        baseline.location - baseline.slope * offset / multiplier,
        baseline.scale, baseline.shape, baseline.slope / multiplier,
    )
    refit = fit_mle(sample, adjusted_times, warm_start=warm_start)
    assert refit.return_level(50, offset) == pytest.approx(baseline.return_level(50), abs=3e-6)
