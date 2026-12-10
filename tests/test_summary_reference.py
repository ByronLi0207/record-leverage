"""Check exported return levels against a pairwise L-moment calculation."""

import csv
from itertools import combinations
import math
from pathlib import Path
from statistics import mean

import pytest

from record_leverage.cli import main


def _gumbel_return_level(values: list[float], period: int) -> float:
    # Half the average pairwise distance is the second sample L-moment.
    n = len(values)
    l2 = sum(abs(first - second) for first, second in combinations(values, 2)) / (n * (n - 1))
    scale = l2 / math.log(2)
    location = mean(values) - 0.5772156649015329 * scale
    return location - scale * math.log(-math.log1p(-1 / period))


def test_summary_gumbel_agrees_with_pairwise_reference(tmp_path: Path) -> None:
    source = Path(__file__).resolve().parents[1] / "examples" / "annual-river-peaks.csv"
    target = tmp_path / "summary.csv"
    period = 50
    assert main([
        str(source), "--column", "peak_m3s", "--station-column", "station",
        "--year-column", "water_year", "--period", str(period), "--draws", "99",
        "--seed", "17", "--summary-csv", str(target),
    ]) == 0

    with source.open(newline="", encoding="utf-8") as file:
        observations = list(csv.DictReader(file))
    with target.open(newline="", encoding="utf-8") as file:
        reports = {row["station"]: row for row in csv.DictReader(file) if row["model"] == "gumbel-lmom"}

    assert reports.keys() == {"NORTH-FORK", "WEST-FORK"}
    for station, report in reports.items():
        values = [
            float(row["peak_m3s"].replace(",", ""))
            for row in observations
            if row["station"] == station
        ]
        with_record = _gumbel_return_level(values, period)
        values.remove(max(values))
        without_record = _gumbel_return_level(values, period)
        assert float(report["return_level_with_record"]) == pytest.approx(with_record, rel=1e-12)
        assert float(report["return_level_without_record"]) == pytest.approx(without_record, rel=1e-12)
        assert float(report["difference"]) == pytest.approx(with_record - without_record, rel=1e-12)
