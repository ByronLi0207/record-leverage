"""Checks for the calibration and simulation aggregation used in the study."""

from __future__ import annotations

import math

import numpy as np
import pytest

from validation.study import (
    SHAPE_GRID,
    SHAPE_MIDPOINTS,
    calibrate,
    compact_summary,
    failure_counts,
    pointwise_ranks,
    scan_p,
    simulate,
    summarize_indicators,
)


def test_vectorized_ranks_match_scalar_inclusive_ranks() -> None:
    from record_leverage.core import rank_p

    reference = np.array([[1.0, 4.0], [2.0, np.nan], [2.0, 7.0]])
    observed = np.array([[2.0, 7.0], [3.0, 9.0], [np.nan, 0.0]])
    got = pointwise_ranks(reference, observed)
    expected = np.array([
        [rank_p(reference[:, j], value) for j, value in enumerate(row)]
        for row in observed
    ])
    np.testing.assert_allclose(got, expected)
    np.testing.assert_allclose(
        got, [[0.75, 0.75], [0.25, 0.5], [np.nan, 1.0]], equal_nan=True
    )


def test_grid_envelope_takes_columnwise_maximum_of_component_ranks() -> None:
    observed = np.array([[3.0, 3.0], [1.0, np.nan]])
    small = np.array([[0.0, 4.0], [2.0, 0.0]])
    large = np.array([[3.0, 1.0], [5.0, 2.0]])
    got = calibrate([small, large], observed)
    np.testing.assert_allclose(got, [[1.0, 2 / 3], [1.0, np.nan]], equal_nan=True)


def test_scan_applies_multiplicity_factor_and_preserves_full_failure() -> None:
    p = np.array([[0.04, 0.02, 0.1], [np.nan, 0.30, 0.60], [np.nan] * 3])
    np.testing.assert_allclose(scan_p(p), [0.06, 0.90, np.nan], equal_nan=True)


def test_summaries_use_attempts_and_keep_failed_fits_out_of_rejects() -> None:
    stats = summarize_indicators(np.array([True, False, False, False]))
    assert stats == {
        "attempted": 4,
        "rejects": 1,
        "rate": 0.25,
        "mcse": pytest.approx(math.sqrt(0.25 * 0.75 / 4)),
        "wilson_lower": pytest.approx(0.04558726),
        "wilson_upper": pytest.approx(0.69935816),
    }


def test_support_collision_is_separate_from_fit_failure() -> None:
    values = np.array([[0.0, 3.0, 5.0], [0.0, 1.0, 2.0], [1.0, 1.0, 1.0]])
    fits = np.array([[2.0, 1.0, -0.5], [2.0, 1.0, 0.0], [np.nan] * 3])
    assert failure_counts(values, fits) == {
        "full_fit_failures": 1,
        "full_support_violations": 1,
    }


def test_small_study_retains_every_attempt_and_exports_both_reference_types() -> None:
    rates, references, examples = simulate(reference_runs=19, evaluation_runs=20)
    summary = compact_summary(rates, examples, reference_runs=19, evaluation_runs=20)
    stationary = [row for row in rates if row["scenario"].startswith("stationary")]
    assert all(row["attempted"] == 20 for row in rates)
    assert all(row["attempted"] == 19 for row in references)
    assert {row["generating_shape"] for row in stationary} == set(SHAPE_GRID + SHAPE_MIDPOINTS)
    assert set(summary["gumbel_50"]) == {"matched", "arbitrary_year_reference"}
    for shock in summary["power_gev_50"]:
        assert shock["D50_support_conflicts"] <= shock["D50_alerts"] <= 20
