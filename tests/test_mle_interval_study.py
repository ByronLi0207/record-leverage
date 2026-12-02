import json
import math

import numpy as np
import pytest

from record_leverage.core import Fit
from validation import calibration_scope, interval_study, mle_interval_study as study


def test_coverage_studies_use_distinct_root_seeds() -> None:
    assert len({study.SEED, interval_study.SEED, calibration_scope.SEED}) == 3


def test_trend_shift_deletes_its_record_time_at_the_same_reference(monkeypatch) -> None:
    full = Fit(30, 1, 0, slope=2)
    removed = Fit(27, 1, 0, slope=-1)
    values = np.array([3.0, 8.0, 5.0, 2.0])
    times = np.array([-2.0, -1.0, 0.0, 1.0])
    estimates = iter((full, removed))
    calls = []

    def fake_fit(sample, design, *, warm_start):
        calls.append((sample.tolist(), design.tolist(), warm_start))
        return next(estimates)

    monkeypatch.setattr(study, "fit_mle", fake_fit)
    level, shift = study.fit_levels(values, times, start=full)
    assert level == pytest.approx(full.return_level(study.PERIOD))
    assert shift == pytest.approx(3.0)
    assert calls == [
        (values.tolist(), times.tolist(), full),
        ([3.0, 5.0, 2.0], [-2.0, 0.0, 1.0], full),
    ]


def test_removed_fit_failure_still_yields_full_level(monkeypatch) -> None:
    full = Fit(30, 1, 0)

    def fake_fit(sample, design, *, warm_start):
        if len(sample) < 4:
            raise ValueError("withheld fit failed")
        return full

    monkeypatch.setattr(study, "fit_mle", fake_fit)
    q50, shift = study.fit_levels(np.arange(4.0), None)
    assert q50 == pytest.approx(full.return_level(study.PERIOD))
    assert math.isnan(shift)


def test_coverage_summary_separates_both_miss_directions() -> None:
    intervals = np.array([[0.0, 1.0], [1.0, 2.0], [3.0, 4.0], [np.nan, np.nan]])
    result = study.summarize(intervals, np.array([-0.1, 1.5, 5.0, 3.0]))
    assert result["evaluated"] == 3
    assert result["covered"] == 1
    assert result["target_below_interval"] == 1
    assert result["target_above_interval"] == 1


def test_scenario_summary_serializes_portably(monkeypatch) -> None:
    monkeypatch.setattr(study, "SERIES", 2)
    monkeypatch.setattr(study, "DRAWS", 3)
    result = study.scenario("smoke", Fit(0, 1, -0.1), None, 30, np.random.SeedSequence(9876))
    assert json.loads(json.dumps(result, allow_nan=False))["warm_cold_check"]["statistics_compared"] == 4
