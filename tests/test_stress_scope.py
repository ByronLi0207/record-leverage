import json
from pathlib import Path

import numpy as np

from validation.calibration_scope import ROUNDING_SEED, SEED as CALIBRATION_SEED
from validation.interval_study import SEED as INTERVAL_SEED
from validation.stress_scope import MATCHED_BUDGET_SEED, REPLICATION_SEED, close_endpoint_gap


def test_gap_contraction_is_positive_and_keeps_observations_in_support() -> None:
    endpoint = 3.0
    baseline = np.array([-2.0, 1.0, np.nextafter(endpoint, -np.inf)])
    shifted = close_endpoint_gap(baseline, endpoint, 0.75)
    np.testing.assert_allclose(shifted[:2], [1.75, 2.5])
    assert np.all(shifted >= baseline)
    assert np.all(shifted < endpoint)


def test_archived_stress_separates_true_and_fitted_support() -> None:
    root = Path(__file__).resolve().parents[1]
    evidence = json.loads((root / "validation/stress_scope.json").read_text())
    replay = evidence["shock_scope"]["original_reference_replay"]
    original = replay["additive_four_scale"]
    assert original["outside_generating_support"]["rejects"] == 5_089
    assert original["known_shape"]["D50"]["support_conflict_among_alerts"]["rejects"] == 1_572
    assert original["known_shape"]["D50"]["all_alerts"]["rejects"] == 5_263
    assert original["default_grid"]["D50"]["all_alerts"]["rejects"] == 0
    for tested in (replay, evidence["shock_scope"]["independent_reference_replication"]):
        for alternative in tested["within_support_alternatives"]:
            assert alternative["outside_generating_support"]["rejects"] == 0


def test_endpoint_comparison_has_a_common_training_budget_and_fresh_trials() -> None:
    root = Path(__file__).resolve().parents[1]
    evidence = json.loads((root / "validation/stress_scope.json").read_text())
    matched = evidence["shock_scope"]["matched_known_shape_budget"]
    settings = matched["settings"]
    assert settings["reference_draws"] > settings["evaluation_trials"]
    training = matched["training_alert_counts"]
    assert training["D50"] == training["max"] == 2_999
    assert matched["unperturbed"]["D50"]["attempted"] == settings["evaluation_trials"]
    for scenario in matched["within_support_alternatives"]:
        assert scenario["outside_generating_support"]["rejects"] == 0
        assert scenario["max"]["attempted"] == settings["evaluation_trials"]


def test_partial_summer_sensitivity_preserves_primary_sample() -> None:
    root = Path(__file__).resolve().parents[1]
    evidence = json.loads((root / "validation/stress_scope.json").read_text())
    station = evidence["station_step_scope"]
    assert station["complete_only"]["sample_counts"] == {
        "full": 70, "record_withheld": 69, "at_or_after_step": 8, "at_or_after_step_withheld": 7,
    }
    assert station["with_observed_partial_maxima"]["sample_counts"] == {
        "full": 73, "record_withheld": 72, "at_or_after_step": 11, "at_or_after_step_withheld": 10,
    }
    assert [row["year"] for row in station["observed_partial_maxima"]] == [2019, 2020, 2022]


def test_independent_validation_experiments_use_distinct_seed_roots() -> None:
    seeds = (CALIBRATION_SEED, ROUNDING_SEED, INTERVAL_SEED, REPLICATION_SEED, MATCHED_BUDGET_SEED)
    assert len(set(seeds)) == len(seeds)
    states = {
        tuple(np.random.SeedSequence(seed, spawn_key=(family, stream)).generate_state(4))
        for seed in seeds for family in (1, 2) for stream in (0, 1, 2)
    }
    assert len(states) == 6 * len(seeds)
