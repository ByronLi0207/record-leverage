"""Read one daily series and form coverage-checked blocks for the audit."""

from __future__ import annotations

from calendar import monthrange
from collections import Counter
from dataclasses import dataclass
from datetime import date
import math
from pathlib import Path
import re

from .data import _csv_records


_GROUPED_NUMBER = re.compile(r"[+-]?[0-9]{1,3}(?:,[0-9]{3})+(?:\.[0-9]+)?(?:[eE][+-]?[0-9]+)?")


@dataclass(frozen=True)
class DailyPeak:
    day: date
    value: float
    line: int


@dataclass(frozen=True)
class DailyBlock:
    year: int
    observed_days: int
    expected_days: int
    peak: DailyPeak | None


def _daily_value(cell: str, line: int, column: str) -> float:
    if "," in cell:
        if not _GROUPED_NUMBER.fullmatch(cell):
            raise ValueError(f"CSV line {line}, column {column!r}: invalid thousands grouping")
        cell = cell.replace(",", "")
    try:
        value = float(cell)
    except ValueError:
        value = math.nan
    if not math.isfinite(value):
        raise ValueError(f"CSV line {line}, column {column!r}: expected a finite number")
    return value


def read_daily_blocks(
    path: Path, date_column: str, value_column: str, season_months: tuple[int, int], min_coverage: float,
) -> list[DailyBlock]:
    """Use full calendar denominators and label each block by its ending year."""
    start, end = season_months
    wraps = start > end
    months = range(start, end + 1) if not wraps else (*range(start, 13), *range(1, end + 1))
    year_offsets = {month: int(wraps and month >= start) for month in months}
    if not 0 < min_coverage <= 1:
        raise ValueError("--min-coverage must be a number greater than 0 and at most 1")
    if date_column.strip().casefold() == value_column.strip().casefold():
        raise ValueError("--date-column and --column must name different columns")

    seen: dict[date, int] = {}
    counts: Counter[int] = Counter()
    peaks: dict[int, DailyPeak] = {}
    with path.open(newline="", encoding="utf-8-sig") as stream:
        records = (item for item in _csv_records(stream) if any(cell.strip() for cell in item[1]))
        header_line, header = next(records, (1, []))
        positions: dict[str, int] = {}
        for index, name in enumerate(header):
            normalized = name.strip().casefold()
            if not normalized:
                continue
            if normalized in positions:
                raise ValueError(f"CSV line {header_line}, column {index + 1}: duplicate header {name.strip()!r}")
            positions[normalized] = index
        for name in (date_column, value_column):
            if name.strip().casefold() not in positions:
                raise ValueError(f"CSV line {header_line}, column {name!r}: required header is missing")
        date_index = positions[date_column.strip().casefold()]
        value_index = positions[value_column.strip().casefold()]

        for line, row in records:
            if len(row) > len(header):
                raise ValueError(f"CSV line {line}, column {len(header) + 1}: unexpected field; quote thousands separators")
            for name, index in ((date_column, date_index), (value_column, value_index)):
                if index >= len(row):
                    raise ValueError(f"CSV line {line}, column {name!r}: field is missing")
            stamp = row[date_index].strip()
            try:
                day = date.fromisoformat(stamp)
                if day.isoformat() != stamp:
                    raise ValueError
            except ValueError as error:
                raise ValueError(f"CSV line {line}, column {date_column!r}: expected a date in YYYY-MM-DD format") from error
            if day in seen:
                raise ValueError(f"CSV line {line}, column {date_column!r}: duplicate date {day} (first on line {seen[day]})")
            seen[day] = line
            cell = row[value_index].strip()
            if not cell:
                continue
            value = _daily_value(cell, line, value_column)
            if day.month not in year_offsets:
                continue
            year = day.year + year_offsets[day.month]
            counts[year] += 1
            previous = peaks.get(year)
            if previous is None or value > previous.value or (value == previous.value and day < previous.day):
                peaks[year] = DailyPeak(day, value, line)

    if not seen:
        return []
    first, last = min(seen), max(seen)
    blocks = []
    for year in range(first.year, last.year + int(wraps) + 1):
        # A block overlaps the record if its first and last months bracket the span.
        if (year, end) < (first.year, first.month) or (year - int(wraps), start) > (last.year, last.month):
            continue
        expected = sum(monthrange(year - offset, month)[1] for month, offset in year_offsets.items())
        observed = counts[year]
        peak = peaks[year] if observed / expected >= min_coverage else None
        blocks.append(DailyBlock(year, observed, expected, peak))
    return blocks
