"""Read a pinned daily station record or a user-supplied annual-maxima CSV."""

from __future__ import annotations

import csv
from dataclasses import dataclass
from datetime import date
import gzip
import hashlib
import json
import math
from pathlib import Path
import re


@dataclass(frozen=True)
class Summer:
    year: int
    available_days: int
    estimated_days: int
    complete_summer: bool
    maximum_c: float | None = None
    maximum_date: date | None = None
    maximum_flag: str = ""
    maximum_source_climate_id: str = ""


def verify_station_member(source: Path, manifest: Path) -> bytes:
    """Decompress a station member and compare its bytes with the published snapshot pin."""
    expected = json.loads(manifest.read_text(encoding="utf-8"))["member_sha256"]
    with gzip.open(source, "rb") as stream:
        raw = stream.read()
    if hashlib.sha256(raw).hexdigest() != expected:
        raise ValueError("station member checksum differs from the frozen provenance")
    return raw


def summer_maxima(raw: bytes, first_year: int, last_year: int) -> list[Summer]:
    """Return one audit row per June–August block in the inclusive window."""
    if first_year > last_year:
        raise ValueError("first_year must not exceed last_year")
    lines = raw.decode("utf-8").splitlines()
    header = re.search(r"Missing:\s+(-?\d+(?:\.\d+)?)", lines[0]) if lines else None
    if header is None:
        raise ValueError("station header lacks the missing-value marker")
    missing = float(header[1])
    summer: dict[int, dict[date, tuple[float, str, str]]] = {
        year: {} for year in range(first_year, last_year + 1)
    }
    for line_number, line in enumerate(lines, start=1):
        if line.startswith("#") or not line.strip():
            continue
        try:
            year, month, day = map(int, line.split()[:3])
        except ValueError as error:
            raise ValueError(f"invalid date fields on station line {line_number}") from error
        if year not in summer or not 6 <= month <= 8:
            continue
        stamp = date(year, month, day)
        if stamp in summer[year]:
            raise ValueError(f"duplicate daily reading on {stamp}")
        value = float(line[13:22])
        if not math.isfinite(value):
            raise ValueError(f"nonfinite daily reading on {stamp}")
        summer[year][stamp] = value, line[22:27].strip(), line[51:58].strip()

    maxima = []
    for year, days in summer.items():
        observed = [(day, *reading) for day, reading in sorted(days.items()) if reading[0] != missing]
        count = len(observed)
        estimated = sum("e" in flag.lower() for _, _, flag, _ in observed)
        full = count == (date(year, 9, 1) - date(year, 6, 1)).days
        if full:
            day, value, flag, source_id = max(observed, key=lambda reading: reading[1])
            maxima.append(Summer(year, count, estimated, full, value, day, flag, source_id))
        else:
            maxima.append(Summer(year, count, estimated, full))
    return maxima


def write_maxima(path: Path, summers: list[Summer]) -> None:
    """Write complete and excluded summers together in chronological order."""
    with path.open("w", newline="", encoding="utf-8") as stream:
        writer = csv.writer(stream, lineterminator="\n")
        writer.writerow(("year", "available_days", "estimated_days", "complete_summer",
                         "maximum_c", "maximum_date", "maximum_flag", "maximum_source_climate_id"))
        for row in summers:
            writer.writerow((row.year, row.available_days, row.estimated_days,
                             str(row.complete_summer).upper(), row.maximum_c, row.maximum_date,
                             row.maximum_flag, row.maximum_source_climate_id))


def read_sample(path: Path, column: str) -> list[float]:
    """Read a named numeric column, respecting an optional completeness flag."""
    with path.open(newline="", encoding="utf-8-sig") as stream:
        reader = csv.DictReader(stream)
        if reader.fieldnames is None or column not in reader.fieldnames:
            raise ValueError(f"CSV does not contain column {column!r}")
        has_completeness = "complete_summer" in reader.fieldnames
        values = []
        for row in reader:
            line = reader.line_num
            if has_completeness:
                complete = row["complete_summer"]
                if complete is None:
                    raise ValueError(f"missing completeness flag on CSV line {line}")
                normalized = complete.strip().lower()
                if normalized == "false":
                    continue
                if normalized != "true":
                    raise ValueError(f"invalid completeness flag on CSV line {line}")
            try:
                value = float(row[column])
            except (TypeError, ValueError) as error:
                raise ValueError(f"invalid {column!r} value on CSV line {line}") from error
            if not math.isfinite(value):
                raise ValueError(f"nonfinite {column!r} value on CSV line {line}")
            values.append(value)
    return values
