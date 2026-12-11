"""Read one daily series and form coverage-checked blocks for the audit."""

from __future__ import annotations

from calendar import monthrange
from collections import Counter
from dataclasses import dataclass
from datetime import date, datetime
from pathlib import Path
import re

from .data import _csv_number, _csv_records


_COMPACT_TIMESTAMP = re.compile(r"[0-9]{8} [0-9]{4}")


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


def read_daily_blocks(
    path: Path, date_column: str, value_column: str, season_months: tuple[int, int], min_coverage: float,
    *, date_format: str = "iso", missing_value: str | None = None, decimal_comma: bool = False,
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
        delimiter = ";" if decimal_comma else ","
        records = (item for item in _csv_records(stream, delimiter=delimiter) if any(cell.strip() for cell in item[1]))
        header_line, header = next(records, (1, []))
        positions: dict[str, int] = {}
        for index, name in enumerate(header):
            normalized = name.strip().casefold()
            if not normalized:
                continue
            if normalized in positions:
                raise ValueError(f"CSV line {header_line}, column {index + 1}: duplicate header {name.strip()!r}")
            positions[normalized] = index
        for name, option in ((date_column, "--date-column"), (value_column, "--column")):
            if name.strip().casefold() not in positions:
                raise ValueError(f"CSV line {header_line}, column {name!r}: required header is missing. "
                                 f"Use {option} with the name in the file or rename the header.")
        date_index = positions[date_column.strip().casefold()]
        value_index = positions[value_column.strip().casefold()]

        for line, row in records:
            if len(row) > len(header):
                if decimal_comma:
                    raise ValueError(f"CSV line {line}, column {len(header) + 1}: unexpected field. "
                                     "Remove extra fields or quote semicolons within text fields.")
                raise ValueError(f"CSV line {line}, column {len(header) + 1}: unexpected field; quote thousands separators")
            for name, index in ((date_column, date_index), (value_column, value_index)):
                if index >= len(row):
                    raise ValueError(f"CSV line {line}, column {name!r}: field is missing. "
                                     "Include a date and leave the value blank for a missing reading.")
            stamp = row[date_index].strip()
            expected = "YYYY-MM-DD format"
            try:
                if date_format == "mdy":
                    expected = "M/D/YYYY format (month first)"
                    day = datetime.strptime(stamp, "%m/%d/%Y").date()
                elif date_format == "ymd-hm":
                    expected = "YYYYMMDD HHMM format (24-hour time)"
                    if not _COMPACT_TIMESTAMP.fullmatch(stamp):
                        raise ValueError
                    day = datetime.strptime(stamp, "%Y%m%d %H%M").date()
                else:
                    day = date.fromisoformat(stamp)
                    if day.isoformat() != stamp:
                        raise ValueError
            except ValueError as error:
                hint = ""
                if date_format == "iso":
                    if "/" in stamp:
                        hint = " Use --date-format mdy for month-first dates."
                    elif _COMPACT_TIMESTAMP.fullmatch(stamp):
                        hint = " Use --date-format ymd-hm for YYYYMMDD HHMM timestamps."
                raise ValueError(f"CSV line {line}, column {date_column!r}: expected a date in {expected}.{hint}") from error
            if day in seen:
                raise ValueError(f"CSV line {line}, column {date_column!r}: duplicate date {day} (first on line {seen[day]})")
            seen[day] = line
            if day.month not in year_offsets:
                continue
            cell = row[value_index].strip()
            if not cell or cell == missing_value:
                continue
            try:
                value = _csv_number(cell, line, value_column, decimal_comma=decimal_comma)
            except ValueError as error:
                raise ValueError(f"{path}: {error}") from error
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
