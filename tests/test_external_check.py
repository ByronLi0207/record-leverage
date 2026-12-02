import gzip
from hashlib import sha256
import json
from pathlib import Path

from record_leverage.data import summer_maxima
from validation.external_check import EVALUATION_RUNS, FIRST_YEAR, LAST_YEAR, REFERENCE_RUNS


def test_external_results_match_the_prespecified_station_snapshots() -> None:
    root = Path(__file__).resolve().parents[1]
    manifest = json.loads((root / "data/external_provenance.json").read_text())
    evidence = json.loads((root / "validation/external_check.json").read_text())
    plan = (root / "validation/EXTERNAL_PLAN.md").read_bytes()
    original_plan, _, _ = plan.partition(b"\n## Archive identifier resolution")
    assert sha256(original_plan).hexdigest() == manifest["plan_before_identifier_resolution_sha256"]
    assert (evidence["first_year"], evidence["last_year"]) == (FIRST_YEAR, LAST_YEAR)
    assert evidence["reference_runs_per_shape"] == REFERENCE_RUNS
    assert evidence["evaluation_runs_per_scenario"] == EVALUATION_RUNS
    for item, result in zip(manifest["stations"], evidence["stations"], strict=True):
        member = gzip.decompress((root / "data" / item["snapshot"]).read_bytes())
        assert sha256(member).hexdigest() == item["member_sha256"]
        annual = summer_maxima(member, FIRST_YEAR, LAST_YEAR)
        complete = [summer for summer in annual if summer.complete_summer]
        hottest = max(complete, key=lambda summer: summer.maximum_c)
        assert result["climate_id"] == item["climate_id"]
        assert result["complete_summers"] == len(complete)
        assert result["observed_record"]["degrees_c"] == hottest.maximum_c
        assert result["observed_record"]["date"] == hottest.maximum_date.isoformat()
        scenarios = result["simulation"]["scenarios"]
        assert scenarios["close_three_quarters_of_gap"]["above_generating_endpoint"]["rejects"] == 0
        for scenario in scenarios.values():
            assert all(rule["attempted"] == EVALUATION_RUNS for rule in scenario.values())
