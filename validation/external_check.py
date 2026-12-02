"""Evaluate the prespecified external station cases from frozen CanHomT members."""

from __future__ import annotations

import gzip
from hashlib import sha256
import json
from pathlib import Path
from collections.abc import Sequence

import numpy as np

from record_leverage import analyze, fit_mle, score_samples
from record_leverage.data import summer_maxima
from validation.build_case import write_json
from validation.review_study import above_cutoff, rank_cutoff
from validation.stress_scope import close_endpoint_gap
from validation.study import Row, draw_gev, summarize_indicators

ROOT = Path(__file__).resolve().parents[1]
FIRST_YEAR, LAST_YEAR = 1961, 2023
MIN_COMPLETE = 40
PERIOD = (50,)
REFERENCE_RUNS = 8_191
EVALUATION_RUNS = 6_000
SEED = 202612020704
ALPHA = 0.05


def simulated_alerts(
    shape: float, n: int, grid: Sequence[float],
    reference_stream: np.random.SeedSequence, evaluation_stream: np.random.SeedSequence,
) -> Row:
    """Compare two calibrated rules on common independent, perturbed samples."""
    reference_rng = np.random.default_rng(reference_stream)
    cutoffs = {
        xi: rank_cutoff(score_samples(draw_gev(reference_rng, xi, REFERENCE_RUNS, n), PERIOD), ALPHA)[0]
        for xi in dict.fromkeys((*grid, shape))
    }
    known_cutoff = cutoffs[shape]
    grid_cutoff = max(cutoffs[xi] for xi in grid)
    baseline = draw_gev(np.random.default_rng(evaluation_stream), shape, EVALUATION_RUNS, n)
    block = n // 2
    endpoint = -1 / shape if shape < 0 else None

    scenarios = {"unperturbed": baseline}
    additive = baseline.copy()
    additive[:, block] += 4
    scenarios["add_four_scale_units"] = additive
    if endpoint is not None:
        supported = baseline.copy()
        supported[:, block] = close_endpoint_gap(baseline[:, block], endpoint, 0.75)
        scenarios["close_three_quarters_of_gap"] = supported

    results = {}
    for name, values in scenarios.items():
        scores = score_samples(values, PERIOD)[:, 0]
        violations = (values >= endpoint).any(axis=1) if endpoint is not None else np.zeros(len(values), dtype=bool)
        results[name] = {
            "known_shape": summarize_indicators(above_cutoff(scores, known_cutoff)),
            "default_grid": summarize_indicators(above_cutoff(scores, grid_cutoff)),
            "above_generating_endpoint": summarize_indicators(violations),
        }
    return {"perturbed_block_zero_based": block, "upper_endpoint": endpoint, "scenarios": results}


def station_check(station: Row, stream: np.random.SeedSequence) -> Row:
    path = ROOT / "data" / station["snapshot"]
    raw = gzip.decompress(path.read_bytes())
    if len(raw) != station["member_bytes"] or sha256(raw).hexdigest() != station["member_sha256"]:
        raise ValueError(f"Frozen member verification failed for {station['station']}")
    summers = summer_maxima(raw, FIRST_YEAR, LAST_YEAR)
    retained = [row for row in summers if row.complete_summer]
    if len(retained) < MIN_COMPLETE:
        raise ValueError(f"Fewer than {MIN_COMPLETE} complete summers for {station['station']}.")

    observation_stream, reference_stream, evaluation_stream = stream.spawn(3)
    reference_seed = int(np.random.default_rng(observation_stream).integers(0, 2**53))
    values = [row.maximum_c for row in retained]
    observed = analyze(values, PERIOD, draws=REFERENCE_RUNS, seed=reference_seed)
    fit = fit_mle(values)
    record = retained[observed["record_index"]]
    grid = observed["periods"][0]["calibration"]["grid_shapes"]
    return {
        "station": station["station"],
        "climate_id": station["climate_id"],
        "complete_summers": len(retained),
        "excluded_years": [row.year for row in summers if not row.complete_summer],
        "observed_record": {"date": record.maximum_date.isoformat(), "degrees_c": record.maximum_c},
        "historical_diagnostic": observed,
        "stationary_mle_generating_shape": fit.shape,
        "simulation": simulated_alerts(fit.shape, len(values), grid, reference_stream, evaluation_stream),
    }


def main() -> None:
    manifest = json.loads((ROOT / "data/external_provenance.json").read_text(encoding="utf-8"))
    stations = manifest["stations"]
    streams = np.random.SeedSequence(SEED).spawn(len(stations))
    checks = [station_check(station, stream) for station, stream in zip(stations, streams, strict=True)]
    output = ROOT / "validation/external_check.json"
    write_json(output, {
        "first_year": FIRST_YEAR, "last_year": LAST_YEAR, "reference_runs_per_shape": REFERENCE_RUNS,
        "evaluation_runs_per_scenario": EVALUATION_RUNS, "nominal_level": ALPHA, "seed": SEED,
        "stations": checks,
    })
    print(f"External station sensitivity results written to {output.name}")


if __name__ == "__main__":
    main()
