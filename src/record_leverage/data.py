"""Read a pinned daily station record or a user-supplied annual-maxima CSV."""

from __future__ import annotations

from collections.abc import Iterator
import csv
from dataclasses import dataclass
from datetime import date
from decimal import Decimal
import gzip
import hashlib
from itertools import pairwise
import json
import math
from pathlib import Path
import re
import sys
from typing import TextIO


_GROUPED_NUMBER = re.compile(r"[+-]?[1-9][0-9]{0,2}(?:,[0-9]{3})+(?:\.[0-9]+)?(?:[eE][+-]?[0-9]+)?")
_DECIMAL_COMMA_NUMBER = re.compile(r"[+-]?(?:[0-9]+(?:,[0-9]+)?|,[0-9]+)(?:[eE][+-]?[0-9]+)?")
_RAINFALL_PEAK_HEADER = re.compile(r"(?:max|maximum) 24 ?h rain(?:fall)? \(mm\)")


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


@dataclass(frozen=True)
class SampleRow:
    value: float
    line: int


@dataclass(frozen=True)
class AnnualPeak(SampleRow):
    year: int | None
    date: str | None
    qualifiers: str = ""
    units: str = ""
    source_line: int | None = None


@dataclass(frozen=True)
class AnnualPeakInput:
    groups: dict[str, list[AnnualPeak]]
    columns: dict[str, str]
    dropped_missing: list[dict[str, int | str]]


@dataclass(frozen=True)
class ExcludedPeak:
    station: str
    year: int
    date: str
    value: float | None
    units: str
    qualifiers: str
    source_line: int
    reason: str


@dataclass(frozen=True)
class ExpectedStation:
    name: str
    start_year: int
    end_year: int


def verify_station_member(source: Path, manifest: Path) -> bytes:
    """Decompress a station member and compare its bytes with the published snapshot pin."""
    expected = json.loads(manifest.read_text(encoding="utf-8"))["member_sha256"]
    with gzip.open(source, "rb") as stream:
        raw = stream.read()
    if hashlib.sha256(raw).hexdigest() != expected:
        raise ValueError("station member checksum differs from the frozen provenance")
    return raw


def summer_maxima(
    raw: bytes, first_year: int, last_year: int, *, keep_partial_maxima: bool = False,
) -> list[Summer]:
    """Return one row per June–August block, with partial peaks only if requested."""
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
        if full or (keep_partial_maxima and observed):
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
    return [row.value for row in read_sample_rows(path, column)]


def _csv_records(stream: TextIO, *, delimiter: str = ",") -> Iterator[tuple[int, list[str]]]:
    reader = csv.reader(stream, delimiter=delimiter, strict=True, skipinitialspace=True)
    start_line = 1
    try:
        for row in reader:
            yield start_line, row
            start_line = reader.line_num + 1
    except csv.Error as error:
        detail = str(error)
        if detail == "unexpected end of data":
            detail += ". Close quoted fields and double any quotes within them."
        raise ValueError(f"malformed CSV record starting on line {start_line}: {detail}") from error


def _csv_number(cell: str, line: int, column: str, *, decimal_comma: bool = False) -> float:
    if decimal_comma:
        if not _DECIMAL_COMMA_NUMBER.fullmatch(cell):
            raise ValueError(f"CSV line {line}, column {column!r}: expected a number with a decimal comma "
                             f"and no thousands separators, such as 1234,5 (got {cell!r}).")
        number = cell.replace(",", ".")
    else:
        if "," in cell and not _GROUPED_NUMBER.fullmatch(cell):
            raise ValueError(f"CSV line {line}, column {column!r}: invalid thousands grouping in {cell!r}. "
                             "Use a decimal point, as in 0.125. For thousands, quote the number and use groups of three "
                             'after a first group with no leading zeros, as in "1,250.5".')
        number = cell.replace(",", "")
    try:
        value = float(number)
    except ValueError:
        value = math.nan
    if not math.isfinite(value):
        raise ValueError(f"CSV line {line}, column {column!r}: expected a finite number, such as 1234.5")
    if value == 0:
        # The significand also works when the exponent is too large for Decimal.
        lost_precision = Decimal(number.lower().partition("e")[0]) != 0
    else:
        # Keep exact and round-trippable subnormals from floating-point exports.
        lost_precision = abs(value) < sys.float_info.min and Decimal(number) not in (
            Decimal(value), Decimal(str(value)),
        )
    if lost_precision:
        raise ValueError(f"CSV line {line}, column {column!r}: {cell!r} is too small to read without losing "
                         "precision. Use a smaller unit for all peaks before exporting.")
    # At this magnitude, rounding to a float can merge peaks one unit apart.
    if abs(value) >= 2**53 and Decimal(number) != value:
        raise ValueError(f"CSV line {line}, column {column!r}: {cell!r} cannot be represented exactly "
                         "as a floating-point number. Check the source values and subtract a common offset "
                         "exactly before exporting.")
    return value


def _csv_header(records: Iterator[tuple[int, list[str]]]) -> tuple[int, list[str], dict[str, int]]:
    header_line, header = next((item for item in records if any(cell.strip() for cell in item[1])), (1, []))
    positions: dict[str, int] = {}
    for position, name in enumerate(header):
        normalized = name.strip().casefold()
        if normalized in positions:
            raise ValueError(f"CSV line {header_line}, column {position + 1}: duplicate header "
                             f"{name.strip()!r}. Rename or remove the duplicate column.")
        positions[normalized] = position
    return header_line, header, positions


def _csv_column(positions: dict[str, int], line: int, name: str, option: str, label: str) -> int:
    index = positions.get(name.strip().casefold())
    if index is None:
        raise ValueError(f"CSV line {line}, column {name!r}: the header does not contain this column. "
                         f"Add it or use {option} to select the existing {label} column.")
    return index


def _csv_cell(row: list[str], index: int) -> str:
    return row[index].strip() if index < len(row) else ""


def _csv_year(cell: str, line: int, column: str) -> int:
    if not re.fullmatch(r"[0-9]{1,4}", cell) or int(cell) == 0:
        raise ValueError(f"CSV line {line}, column {column!r}: enter a whole year from 1 to 9999, such as 2020.")
    return int(cell)


def _sample_records(
    records: Iterator[tuple[int, list[str]]], header: list[str], value_index: int, flag_index: int | None,
    missing_rows: list[tuple[int, list[str]]] | None = None, *, decimal_comma: bool = False,
) -> Iterator[tuple[SampleRow, list[str]]]:
    width = len(header)
    column = header[value_index].strip()
    for line, row in records:
        if len(row) > width:
            if decimal_comma:
                raise ValueError(f"CSV line {line}, column {width + 1}: unexpected field. "
                                 "Remove extra fields or quote semicolons within text fields.")
            raise ValueError(f'CSV line {line}, column {width + 1}: unexpected field. '
                             'Remove extra fields or quote thousands separators, such as "1,500".')
        cell = _csv_cell(row, value_index)
        if not cell and not any(field.strip() for field in row):
            continue
        if flag_index is not None:
            flag = _csv_cell(row, flag_index).lower()
            if flag in {"false", "fail"}:
                continue
            if flag not in {"true", "pass"}:
                raise ValueError(f"CSV line {line}, column {header[flag_index].strip()!r}: "
                                 "enter TRUE or FALSE (or PASS or FAIL)")
        if not cell:
            if missing_rows is not None:
                missing_rows.append((line, row))
                continue
            raise ValueError(f"CSV line {line}, column {column!r}: missing peak. Enter a finite number. "
                             "If the peak is unavailable, use --drop-missing or drop this row. For annual peaks, "
                             "use --year-column to report gaps between observed years.")
        yield SampleRow(_csv_number(cell, line, column, decimal_comma=decimal_comma), line), row


def read_sample_rows(path: Path, column: str) -> list[SampleRow]:
    """Read retained maxima and their one-based starting lines in the source CSV."""
    try:
        with path.open(newline="", encoding="utf-8-sig") as stream:
            records = _csv_records(stream)
            line, header, positions = _csv_header(records)
            value_index = _csv_column(positions, line, column, "--column", "peak")
            return [peak for peak, _ in _sample_records(records, header, value_index,
                                                         positions.get("complete_summer"))]
    except ValueError as error:
        raise ValueError(f"{path}: {error}") from error


def read_annual_groups(
    path: Path, column: str, *, station_column: str | None, year_column: str | None, date_column: str | None,
    allow_slash_dates: bool = False, include_qualifiers: bool = False,
    screened_review: bool = False, allow_empty: bool = False,
) -> dict[str, list[AnnualPeak]]:
    """Read annual peaks in source order, with one retained peak per station and year."""
    return read_annual_peak_csv(
        path, column, station_column=station_column, year_column=year_column, date_column=date_column,
        allow_slash_dates=allow_slash_dates, include_qualifiers=include_qualifiers,
        screened_review=screened_review, allow_empty=allow_empty,
    ).groups


def read_annual_peak_csv(
    path: Path, column: str | None, *, station_column: str | None, year_column: str | None, date_column: str | None,
    allow_slash_dates: bool = False, include_qualifiers: bool = False,
    screened_review: bool = False, allow_empty: bool = False, drop_missing: bool = False,
    decimal_comma: bool = False,
) -> AnnualPeakInput:
    """Read peaks and report the selected source columns and any dropped blank peaks."""
    groups: dict[str, list[AnnualPeak]] = {}
    seen_years: dict[tuple[str, int], int] = {}
    missing_rows: list[tuple[int, list[str]]] = []
    dropped_missing: list[dict[str, int | str]] = []
    try:
        with path.open(newline="", encoding="utf-8-sig") as stream:
            records = _csv_records(stream, delimiter=";" if decimal_comma else ",")
            header_line, header, positions = _csv_header(records)
            if column is None:
                column = "maximum_c"
                if column not in positions:
                    aliases = [name.strip() for name in header
                               if _RAINFALL_PEAK_HEADER.fullmatch(" ".join(name.casefold().split()))]
                    if len(aliases) > 1:
                        choices = ", ".join(repr(name) for name in aliases)
                        raise ValueError(f"CSV line {header_line}: multiple rainfall peak columns ({choices}). "
                                         "Use --column to select one.")
                    if aliases:
                        column = aliases[0]
            value_index = _csv_column(positions, header_line, column, "--column", "peak")
            column = header[value_index].strip()
            flag_index = positions.get("complete_summer")
            qualifier_index = positions.get("qualifiers") if include_qualifiers else None
            if include_qualifiers and qualifier_index is None:
                raise ValueError(f"CSV line {header_line}, column 'qualifiers': missing header. "
                                 "Add it or use the screened peaks CSV from the screening script.")
            units_index = positions.get("flow_unit") if screened_review else None
            source_index = positions.get("source_line") if screened_review else None
            if screened_review and units_index is None:
                raise ValueError(f"CSV line {header_line}, column 'flow_unit': missing header. "
                                 "Add the source flow units or use the screened peaks CSV from the screening script.")
            columns = {"peak": column}
            indices = {}
            for name, option, label in (
                (station_column, "--station-column", "station"),
                (year_column, "--year-column", "year"),
                (date_column, "--date-column", "date"),
            ):
                if name is None:
                    continue
                index = _csv_column(positions, header_line, name, option, label)
                if index == value_index:
                    raise ValueError(f"CSV line {header_line}, column {index + 1} ({column!r}): this column is "
                                     f"already selected for peaks. Use {option} to select a different column.")
                indices[name] = index
                columns[label] = header[index].strip()
            for label, index in (("completeness", flag_index), ("qualifiers", qualifier_index)):
                if index is not None:
                    columns[label] = header[index].strip()
            for peak, row in _sample_records(
                records, header, value_index, flag_index, missing_rows if drop_missing else None,
                decimal_comma=decimal_comma,
            ):
                station = path.name
                if station_column is not None:
                    station = _csv_cell(row, indices[station_column])
                    if not station:
                        raise ValueError(f"CSV line {peak.line}, column {station_column!r}: missing station. "
                                         "Enter a station name or identifier.")
                year = None
                if year_column is not None:
                    year = _csv_year(_csv_cell(row, indices[year_column]), peak.line, columns["year"])
                    key = station, year
                    if key in seen_years:
                        raise ValueError(f"CSV line {peak.line}, column {year_column!r}: duplicate year {year} "
                                         f"for station {station!r} (first on line {seen_years[key]}). "
                                         "Keep one annual peak per station and year.")
                    seen_years[key] = peak.line
                stamp = None
                if date_column is not None:
                    stamp = _csv_cell(row, indices[date_column])
                    try:
                        peak_date = _annual_date(stamp, allow_slash_dates)
                    except ValueError as error:
                        formats = "YYYY-MM-DD format"
                        if allow_slash_dates:
                            formats = "YYYY-MM-DD, M/D/YYYY (month first), or YYYY/M/D"
                        raise ValueError(f"CSV line {peak.line}, column {date_column!r}: "
                                         f"enter a valid date in {formats}.") from error
                    if year is not None and peak_date.year not in (year, year - 1):
                        raise ValueError(f"CSV line {peak.line}, column {date_column!r}: {stamp} must fall in "
                                         f"the block-ending year {year} (column {year_column!r}) or the preceding "
                                         "calendar year. Check the peak date and the block-ending year.")
                    stamp = peak_date.isoformat()
                qualifiers = _csv_cell(row, qualifier_index) if qualifier_index is not None else ""
                units = _csv_cell(row, units_index) if units_index is not None else ""
                if units_index is not None and not units:
                    raise ValueError(f"CSV line {peak.line}, column 'flow_unit': enter the flow unit from the export.")
                source_line = None
                if source_index is not None and (cell := _csv_cell(row, source_index)):
                    if not re.fullmatch(r"[0-9]+", cell) or int(cell) == 0:
                        raise ValueError(f"CSV line {peak.line}, column 'source_line': enter the original CSV line "
                                         "as a positive integer or leave it blank.")
                    source_line = int(cell)
                groups.setdefault(station, []).append(
                    AnnualPeak(peak.value, peak.line, year, stamp, qualifiers, units, source_line)
                )
            for line, row in missing_rows:
                entry: dict[str, int | str] = {"csv_line": line}
                if year_column is not None and (cell := _csv_cell(row, indices[year_column])):
                    entry["year"] = _csv_year(cell, line, columns["year"])
                if station_column is not None and (station := _csv_cell(row, indices[station_column])):
                    if station not in groups:
                        raise ValueError(f"CSV line {line}, column {column!r}: station {station!r} has no retained "
                                         "peaks. Provide at least four annual peaks for this station or remove "
                                         "its rows from the export.")
                    entry["station"] = station
                dropped_missing.append(entry)
            if not groups and not allow_empty:
                line = missing_rows[0][0] if missing_rows else header_line
                raise ValueError(f"CSV line {line}, column {column!r}: no retained peaks. "
                                 "Add at least four finite annual peaks in time order.")
        if year_column is not None and date_column is not None:
            for station, peaks in groups.items():
                # Canonical ISO dates sort chronologically. Keep the peaks in source order.
                ordered = sorted(peaks, key=lambda peak: peak.year)
                for earlier, later in pairwise(ordered):
                    if later.date <= earlier.date:
                        raise ValueError(f"CSV line {later.line}, column {date_column!r}: station {station!r} "
                                         f"peak date {later.date} for block-ending year {later.year} must be later "
                                         f"than {earlier.date} for block-ending year {earlier.year} (line {earlier.line}). "
                                         f"Check the peak dates and block-ending years in column {year_column!r}.")
    except UnicodeDecodeError as error:
        raise ValueError(f"{path}: invalid UTF-8. Save the CSV as UTF-8 and retry.") from error
    except ValueError as error:
        raise ValueError(f"{path}: {error}") from error
    return AnnualPeakInput(groups, columns, dropped_missing)


def read_peak_exclusions(path: Path) -> list[ExcludedPeak]:
    """Read the screening script's log, keeping every original source row reference."""
    fields = ("station_id", "water_year", "peak_date", "peak_flow", "flow_unit", "qualifiers",
              "source_line", "exclusion_reason")
    excluded = []
    try:
        with path.open(newline="", encoding="utf-8-sig") as stream:
            records = _csv_records(stream)
            header_line, header, positions = _csv_header(records)
            width = len(header)
            for name in fields:
                if name not in positions:
                    raise ValueError(f"CSV line {header_line}, column {name!r}: missing header. "
                                     "Add it or use the exclusions CSV from the screening script.")
            for line, row in records:
                if not any(cell.strip() for cell in row):
                    continue
                if len(row) != width:
                    column = next((name for name, index in positions.items() if index == len(row)), width + 1)
                    raise ValueError(f'CSV line {line}, column {column!r}: match the header width and quote '
                                     'values with commas, such as "1,500".')
                station, year, stamp, flow, units, qualifiers, source_line, reason = (
                    _csv_cell(row, positions[name]) for name in fields
                )
                for name, value, fix in (
                    ("station_id", station, "Enter the original station ID."),
                    ("exclusion_reason", reason, "Enter why this peak was excluded."),
                    ("flow_unit", units or not flow, "Enter the unit from the source CSV."),
                ):
                    if not value:
                        raise ValueError(f"CSV line {line}, column {name!r}: missing value. {fix}")
                if not re.fullmatch(r"[0-9]{1,4}", year) or int(year) == 0:
                    raise ValueError(f"CSV line {line}, column 'water_year': enter a whole year from 1 to 9999.")
                if not re.fullmatch(r"[0-9]+", source_line) or int(source_line) == 0:
                    raise ValueError(f"CSV line {line}, column 'source_line': enter the original CSV line number "
                                     "as a positive integer.")
                value = _csv_number(flow, line, "peak_flow") if flow else None
                excluded.append(ExcludedPeak(station, int(year), stamp, value, units, qualifiers, int(source_line), reason))
    except UnicodeDecodeError as error:
        raise ValueError(f"{path}: invalid UTF-8. Save the CSV as UTF-8 and retry.") from error
    except ValueError as error:
        raise ValueError(f"{path}: {error}") from error
    return excluded


def read_station_roster(path: Path) -> dict[str, ExpectedStation]:
    """Read the station IDs, names and inclusive water years due for review."""
    fields = ("station_id", "station_name", "expected_start_wy", "expected_end_wy")
    stations = {}
    try:
        with path.open(newline="", encoding="utf-8-sig") as stream:
            records = _csv_records(stream)
            header_line, header, positions = _csv_header(records)
            width = len(header)
            for name in fields:
                if name not in positions:
                    raise ValueError(f"CSV line {header_line}, column {name!r}: missing header. "
                                     "Add it to the station roster.")
            for line, row in records:
                if not any(cell.strip() for cell in row):
                    continue
                if len(row) > width:
                    raise ValueError(f"CSV line {line}, column {width + 1}: unexpected field. "
                                     "Remove extra fields or quote station names that contain commas.")
                station, name, start, end = (_csv_cell(row, positions[field]) for field in fields)
                for field, value in (("station_id", station), ("station_name", name)):
                    if not value:
                        raise ValueError(f"CSV line {line}, column {field!r}: missing value. "
                                         "Enter the station ID and name.")
                if station in stations:
                    raise ValueError(f"CSV line {line}, column 'station_id': duplicate station {station!r}. "
                                     "Keep one roster row per station.")
                for field, value in (("expected_start_wy", start), ("expected_end_wy", end)):
                    if not re.fullmatch(r"[0-9]{1,4}", value) or int(value) == 0:
                        raise ValueError(f"CSV line {line}, column {field!r}: "
                                         "enter a whole water year from 1 to 9999, such as 2025.")
                start_year, end_year = int(start), int(end)
                if start_year > end_year:
                    raise ValueError(f"CSV line {line}, column 'expected_end_wy': {end_year} is before "
                                     f"expected_start_wy {start_year}. Enter the first water year before or "
                                     "equal to the last water year.")
                stations[station] = ExpectedStation(name, start_year, end_year)
            if not stations:
                raise ValueError(f"CSV line {header_line}, column 'station_id': no stations found. "
                                 "Add a row for each station due for review.")
    except UnicodeDecodeError as error:
        raise ValueError(f"{path}: invalid UTF-8. Save the CSV as UTF-8 and retry.") from error
    except ValueError as error:
        raise ValueError(f"{path}: {error}") from error
    return stations


def _annual_date(stamp: str, allow_slash_dates: bool) -> date:
    if allow_slash_dates:
        if match := re.fullmatch(r"([0-9]{1,2})/([0-9]{1,2})/([0-9]{4})", stamp):
            month, day, year = map(int, match.groups())
            return date(year, month, day)
        if match := re.fullmatch(r"([0-9]{4})/([0-9]{1,2})/([0-9]{1,2})", stamp):
            return date(*map(int, match.groups()))
    peak_date = date.fromisoformat(stamp)
    if peak_date.isoformat() != stamp:
        raise ValueError
    return peak_date
