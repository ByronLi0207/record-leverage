"""Checks for the review study's comparison rules."""

import numpy as np
import pytest

from validation.review_study import alarm_partition, support_status, threshold_alerts
from validation.study import calibrate, pointwise_ranks


def test_support_classification_separates_unsupported_and_unfitted() -> None:
    samples = np.array([[0.0, 0.5], [0.0, 2.0], [0.0, 0.5]])
    fits = np.array([[0.0, 1.0, -0.75], [0.0, 1.0, -0.75], [np.nan, np.nan, np.nan]])
    valid, violation = support_status(samples, fits)
    np.testing.assert_array_equal(valid, [True, False, False])
    np.testing.assert_array_equal(violation, [False, True, False])
    counts = alarm_partition(np.array([True, True, False]), valid, violation)
    assert counts["support_valid_alerts"]["rejects"] == 1
    assert counts["support_conflict_alerts"]["rejects"] == 1
    assert counts["support_conflict_among_alerts"]["rate"] == 0.5
    assert counts["all_alerts"]["attempted"] == 3


def test_equal_budget_rejects_strictly_above_reference_ties() -> None:
    reference = np.array([[1.0], [2.0], [2.0], [3.0]])
    observed = np.array([[2.0], [2.5], [3.0], [3.5], [np.nan]])
    alerts, cutoffs = threshold_alerts([reference], observed, alpha=0.4)
    assert cutoffs.item() == 2.0
    np.testing.assert_array_equal(alerts, pointwise_ranks(reference, observed) <= 0.4)


def test_no_alert_is_possible_below_the_minimum_rank() -> None:
    reference = np.array([[1.0], [2.0], [3.0]])
    observed = np.array([[9.0]])
    alerts, cutoff = threshold_alerts([reference], observed, alpha=0.05)
    assert cutoff.item() == np.inf and not alerts.item()


def test_rank_threshold_includes_the_nominal_level() -> None:
    reference = np.arange(99, dtype=float)[:, None]
    observed = np.array([[70.5]])
    alerts, cutoffs = threshold_alerts([reference], observed, alpha=0.29)
    assert cutoffs.item() == 70.0
    np.testing.assert_array_equal(alerts, pointwise_ranks(reference, observed) <= 0.29)


def test_envelope_matches_inclusive_rank_with_failed_reference_scores() -> None:
    references = [
        np.array([[0.0, 10.0], [2.0, 8.0], [3.0, 7.0], [np.nan, 6.0]]),
        np.array([[10.0, 16.0], [6.0, np.nan], [6.0, 12.0], [7.0, 13.0]]),
    ]
    observed = np.array([[6.0, 8.0], [8.0, 16.0], [13.0, 18.0], [np.nan, np.inf]])
    alerts, cutoffs = threshold_alerts(references, observed, alpha=0.4)
    np.testing.assert_array_equal(cutoffs, [7.0, 16.0])
    np.testing.assert_array_equal(alerts, calibrate(references, observed) <= 0.4)


def test_a_support_gate_keeps_the_original_attempted_denominator() -> None:
    alerts = np.array([True, False, False])
    valid = np.array([True, False, False])
    violations = np.array([False, True, False])
    result = alarm_partition(alerts, valid, violations)
    assert result["support_valid_alerts"]["rate"] == pytest.approx(1 / 3)
    assert result["support_conflict_among_alerts"]["rate"] == 0
