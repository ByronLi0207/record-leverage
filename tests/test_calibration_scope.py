from itertools import combinations

import numpy as np
import pytest

from record_leverage.core import score_samples
from validation.calibration_scope import gumbel_record_order, trimmed_maximum


def test_trimmed_maximum_matches_explicit_subsample_averages() -> None:
    sample = np.array([0.5, 3.0, -2.0, 0.0, 8.0])
    location = np.mean([min(pair) for pair in combinations(sample, 2)])
    scale = np.mean([
        (ordered[1] - ordered[0]) / 2
        for triple in combinations(sample, 3)
        for ordered in [sorted(triple)]
    ])
    expected = (max(sample) - location) / scale
    assert trimmed_maximum(sample[None, :]).item() == pytest.approx(expected)
    assert trimmed_maximum((12 + 5 * sample)[None, :]).item() == pytest.approx(expected)


def test_scores_with_zero_trimmed_spread_or_constant_deleted_sample_are_invalid() -> None:
    samples = np.array([[0.0, 0.0, 0.0, 3.0], [0.0, 0.0, 2.0, 3.0]])
    for statistic in (trimmed_maximum, gumbel_record_order):
        out = statistic(samples)
        assert np.isnan(out[0])
        assert np.isfinite(out[1])


def test_gumbel_record_order_is_equivalent_to_the_50_year_rank() -> None:
    samples = np.random.default_rng(951).gumbel(size=(30, 10))
    standard = score_samples(samples, [50], "gumbel")[:, 0]
    observed = gumbel_record_order(samples)
    np.testing.assert_array_equal(np.argsort(observed), np.argsort(standard))
    rounded = np.array([[0.0, 0.0, 1.0, 2.0], [3.0, 3.0, 8.0, 13.0]])
    assert gumbel_record_order(rounded)[0] == gumbel_record_order(rounded)[1]
