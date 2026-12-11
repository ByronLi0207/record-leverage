"""Export return-level comparisons with the context needed to share them."""

from collections.abc import Sequence
import csv
from html import escape
from importlib.metadata import version
import json
from math import isfinite
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import TextIO

from .data import ExcludedPeak, _annual_date
from .summary_csv import _REFERENCE_KEYS, format_missing_years


_COLUMNS = (
    "Station", "Return period", "Model", "With record", "Without record",
    "Change", "Change (%)", "Units", "Fit status", "Fit note", "Reference rank",
    "Data source", "Input file", "First year", "Last year", "Peaks used", "Missing years",
    "Record", "Record year", "Record date", "Record CSV line", "Seed",
)
_MAPPING_COLUMNS = ("Peak column", "Station column", "Year column", "Date column")
_STATUS = {"ok": "OK", "descriptive": "Descriptive only", "unavailable": "Unavailable"}
_MD_INLINE_ESCAPES = str.maketrans({marker: f"\\{marker}" for marker in "`*_~[]"})
_SCREENED_COLUMNS = (
    "Row type", "Station", "Return period", "Model", "With record", "Without record",
    "Change", "Change (%)", "Units", "Fit status", "Fit note", "Reference rank", "Data source", "Input file",
    "First year", "Last year", "Peaks used", "Missing years",
    "Peak", "Water year", "Peak date", "Qualifier", "Record CSV line", "Source CSV line", "Reason", "Seed",
)
_QUALIFIER_MEANINGS = {
    "UNKNOWNREGULATION": "Regulation or diversion affected this peak to an unknown degree.",
    "MAXDAILYMEAN": "The value is a maximum daily mean.",
}


def _rows(reports: Sequence[dict], metadata: dict) -> list[dict]:
    rows = []
    for report in reports:
        station = {
            **metadata,
            "Station": report["station"],
            "First year": report["sample_start_year"],
            "Last year": report["sample_end_year"],
            "Peaks used": report["n"],
            "Missing years": format_missing_years(report["missing_years"], ", "),
            "Record": report["record_value"],
            "Record year": report.get("record_year"),
            "Record date": report.get("record_date"),
            "Record CSV line": report["record_csv_line"],
            "Qualifier": report.get("record_qualifiers"),
            "Seed": report["reference_seed"],
        }
        for period in report["periods"]:
            calibration = period["calibration"]
            for model in period["models"]:
                without, change = model["after"], model["delta"]
                percent = None
                if without and change is not None:
                    ratio = 100 * (change / without)
                    if isfinite(ratio):
                        percent = ratio
                rows.append({
                    **station,
                    "Return period": period["period"],
                    "Model": model["label"].replace(" · L-moments", " (L-moments)"),
                    "With record": model["before"],
                    "Without record": without,
                    "Change": change,
                    "Change (%)": percent,
                    "Fit status": _STATUS[model["status"]],
                    "Fit note": model.get("reason"),
                    "Reference rank": calibration[_REFERENCE_KEYS[model["id"]]],
                })
    return rows


def _md_cell(value: object) -> str:
    if value is None:
        return "—"
    if isinstance(value, float):
        return f"{value:.6g}"
    return escape(" ".join(str(value).splitlines()), quote=False).replace("\\", "\\\\").replace("|", r"\|")


def _qualifier_codes(text: str | None) -> set[str]:
    return {code.strip().upper() for code in (text or "").split(",")} - {""}


def _extra_exclusion_reason(row: dict) -> str:
    reason = row["Reason"]
    triggers = reason.removeprefix("Excluded qualifier: ")
    flags = _qualifier_codes(row["Qualifier"])
    if triggers != reason and flags and flags == _qualifier_codes(triggers):
        return ""
    return reason


def _write_markdown(
    stream: TextIO, rows: list[dict], settings: dict, exclusions: list[dict] | None,
    *, daily_blocks: Sequence[dict] = (),
) -> None:
    first = rows[0]
    units = _md_cell(first["Units"])
    print("# Record sensitivity handoff\n", file=stream)
    print(f"Source {_md_cell(first['Data source'])} · Input {_md_cell(first['Input file'])}", file=stream)
    names = ", ".join(f"{key.lower()} {_md_cell(settings[key])}" for key in _MAPPING_COLUMNS if key in settings)
    print(f"Replay with {names}.", file=stream)
    if "Input CSV format" in settings:
        print("Use `--decimal-comma` to replay the semicolon-delimited input.", file=stream)
    if daily := settings.get("Daily blocks"):
        start, end = daily["season_months"]
        print(f"Daily blocks use months {start}-{end}, minimum coverage {daily['min_coverage']!r}.", file=stream)
        date_format = daily.get("date_format")
        if date_format == "mdy":
            print("Use `--date-format mdy` to replay month-first input dates.", file=stream)
        elif date_format == "ymd-hm":
            print("Use `--date-format ymd-hm` to replay input dates in YYYYMMDD HHMM format.", file=stream)
        if "missing_value" in daily:
            marker = _md_cell(json.dumps(daily["missing_value"], ensure_ascii=False)).replace("`", r"\`")
            print(f"Daily missing value {marker} (option `--missing-value`).", file=stream)
    peaks = "retained peaks" if exclusions is not None else "peaks"
    print(f"Levels and {peaks} are in {units}. Both models use L-moments.", file=stream)
    measurement = settings["Reference measurement"]
    reference = "Continuous reference."
    if measurement["kind"] == "nearest":
        bins = ", ".join(f"{key} {measurement[key]!r}" for key in ("quantum", "location", "scale", "origin"))
        reference = f"Nearest bins ({bins})."
    shapes = " ".join(repr(shape) for shape in settings["GEV shapes"])
    fixed = settings["Seed mode"] == "Fixed"
    seed = f" Fixed seed {first['Seed']}." if fixed else ""
    replay = f"The reference uses {settings['Draws per shape']} draws per shape and GEV shapes {shapes}. {reference}{seed}"
    if exclusions is not None:
        print(f"Record Leverage version {settings['Version']}. {replay}", file=stream)
    period = f"Return period ({settings['Period unit']})"
    keys = ("Station", "Return period", "Model", "With record", "Without record",
            "Change (%)", "Fit status", "Reference rank")
    header = ("Station", period, *keys[2:])
    print("\n| " + " | ".join(header) + " |", file=stream)
    print("| " + " | ".join("---" for _ in header) + " |", file=stream)
    for row in rows:
        values = dict(row, Model=row["Model"].removesuffix(" (L-moments)"))
        print("| " + " | ".join(_md_cell(values[key]) for key in keys) + " |", file=stream)
    print("\nChange (%) uses the level without the record as its baseline. A dash marks an unavailable value.",
          file=stream)
    print("OK means both fits passed the support check. Reference ranks compare the scale-adjusted change "
          "with simulated changes under stationary, independent blocks.", file=stream)
    print("The GEV reference rank is the largest across the tested shapes.", file=stream)
    if exclusions is None:
        print(f"\n{replay}", file=stream)
    print("\nPeaks by station\n", file=stream)
    stations = {row["Station"]: row for row in rows}
    for row in stations.values():
        span = f", {row['First year']}–{row['Last year']}" if row["First year"] is not None else ""
        gaps = f" Missing {row['Missing years']}." if row["Missing years"] else ""
        year = f", year {row['Record year']}" if row["Record year"] is not None else ""
        stamp = f", {row['Record date']}" if row["Record date"] else ""
        seed = "" if fixed else f" Fresh reference seed {row['Seed']}."
        qualifier = ""
        if exclusions is not None:
            qualifier = f" Qualifier {_md_cell(row['Qualifier'])}." if row["Qualifier"] else " No qualifier recorded."
        print(f"- {_md_cell(row['Station'])} has {row['Peaks used']} peaks{span}. "
              f"Record {_md_cell(row['Record'])}{year}{stamp}, CSV line {row['Record CSV line']}.{qualifier}{gaps}{seed}",
              file=stream)
    if "Dropped blank peaks" in settings:
        dropped = settings["Dropped blank peaks"]
        label = "peak" if len(dropped) == 1 else "peaks"
        print(f"\nSkipped {len(dropped)} blank {label} with `--drop-missing`.\n", file=stream)
        for row in dropped:
            location = [f"CSV line {row['csv_line']}"]
            if "station" in row:
                station = _md_cell(row["station"]).translate(_MD_INLINE_ESCAPES)
                location.append(f"station {station}")
            if "year" in row:
                location.append(f"year {row['year']}")
            print(f"- {', '.join(location)}.", file=stream)
    if daily_blocks:
        print(f"\nDaily coverage: {first['Peaks used']} of {len(daily_blocks)} blocks retained.", file=stream)
        for block in daily_blocks:
            if not block["included"]:
                print(f"- Excluded block {block['year']}: "
                      f"{block['observed_days']}/{block['expected_days']} days present.", file=stream)
    if exclusions is not None:
        _write_exclusion_table(stream, exclusions, settings)
        if meanings := settings.get("Qualifier meanings"):
            print(file=stream)
            for code, meaning in meanings.items():
                print(f"- {code}. {meaning}", file=stream)
    notes = dict.fromkeys((row["Station"], row["Model"], row["Fit note"]) for row in rows if row["Fit note"])
    if notes:
        print("\nFit notes\n", file=stream)
        for station, model, note in notes:
            print(f"- {_md_cell(station)}, {model.removesuffix(' (L-moments)')}. {_md_cell(note)}", file=stream)


def _write_exclusion_table(stream: TextIO, exclusions: list[dict], settings: dict) -> None:
    print("\nExcluded peaks\n", file=stream)
    print(f"Screening log {_md_cell(settings['Screening log'])}. ", end="", file=stream)
    if not exclusions:
        print("No peaks were excluded.", file=stream)
        return
    print("Line numbers refer to the original source CSV.", file=stream)
    if units := settings.get("Screening log units"):
        print(f"Excluded peak values are in {_md_cell(units)}.", file=stream)
    unit_column = () if units else ("Units",)
    keys = ("Station", "Water year", "Peak date", "Peak", *unit_column, "Qualifier", "Source CSV line", "Reason")
    rows = [dict(row, Reason=_extra_exclusion_reason(row)) for row in exclusions]
    keys = tuple(key for key in keys if any(row[key] not in (None, "") for row in rows))
    labels = {"Units": "Peak units", "Reason": "Why excluded"}
    print("\n| " + " | ".join(labels.get(key, key) for key in keys) + " |", file=stream)
    print("| " + " | ".join("---" for _ in keys) + " |", file=stream)
    for row in rows:
        if stamp := row["Peak date"]:
            try:
                row["Peak date"] = _annual_date(stamp, allow_slash_dates=True).isoformat()
            except ValueError:
                # Keep the source text when the date of an excluded peak is uncertain.
                pass
        print("| " + " | ".join(_md_cell(row[key]) for key in keys) + " |", file=stream)


def _write_csv(stream: TextIO, rows: list[dict], settings: dict, *, screened: bool = False) -> None:
    column_order = _SCREENED_COLUMNS if screened else _COLUMNS
    columns = [key for key in column_order if any(row.get(key) not in (None, "") for row in rows)]
    fieldnames = columns if screened else [*columns, "Replay settings"]
    writer = csv.DictWriter(stream, fieldnames)
    writer.writeheader()
    seen = set()
    fixed = settings["Seed mode"] == "Fixed"
    for row in rows:
        values = {key: row.get(key) for key in columns}
        if not screened and not seen:
            values["Replay settings"] = json.dumps(settings, ensure_ascii=False)
        if (fixed and seen) or row["Station"] in seen:
            values["Seed"] = None
        writer.writerow(values)
        seen.add(row["Station"])


def _conclusion(rows: list[dict], period_unit: str) -> str:
    percent_rows = (row for row in rows if row["Change (%)"] is not None)
    largest = max(percent_rows, key=lambda row: abs(row["Change (%)"]), default=None)
    if largest is None:
        count = len({row["Station"] for row in rows})
        return f"No percent changes available for {count} series."
    model = largest["Model"].removesuffix(" (L-moments)")
    note = ", descriptive only" if largest["Fit status"] == "Descriptive only" else ""
    return (f"Largest percent change by magnitude is {largest['Change (%)']:+.6g}% at {largest['Station']} "
            f"({model}, {largest['Return period']:g} {period_unit}{note}).")


def write_handoff(
    path: Path, source: Path, reports: Sequence[dict], *, units: str, data_source: str,
    peak_column: str, station_column: str | None, year_column: str | None, date_column: str | None,
    exclusion_log: Path | None = None, exclusions: Sequence[ExcludedPeak] = (),
    decimal_comma: bool = False, dropped_missing: Sequence[dict[str, int | str]] | None = None,
) -> tuple[int, str]:
    """Write a handoff and return the row count and a short conclusion."""
    if path.is_symlink():
        raise ValueError(f"{path}: --handoff points to a symlink. Choose a regular output file.")
    path = path.parent.resolve() / path.name
    if path.exists() and (not path.is_file() or path.samefile(source)):
        raise ValueError(f"{path}: choose a regular --handoff file separate from the input CSV.")
    if exclusion_log is not None and path.exists() and path.samefile(exclusion_log):
        raise ValueError(f"{path}: choose a --handoff file separate from the exclusions CSV.")
    first = reports[0]
    calibration = first["periods"][0]["calibration"]
    settings = {
        key: column.strip() for key, column in zip(
            _MAPPING_COLUMNS, (peak_column, station_column, year_column, date_column), strict=True,
        ) if column is not None
    }
    settings.update({
        "Period unit": "years" if first["sample_start_year"] is not None else "blocks",
        "Draws per shape": calibration["reference_draws"],
        "GEV shapes": calibration["grid_shapes"],
        "Seed mode": "Fixed" if first["reference_sampling"] == "fixed_seed" else "Fresh",
        "Reference measurement": first.get("reference_measurement", {"kind": "continuous"}),
    })
    if decimal_comma:
        settings["Input CSV format"] = "semicolon-decimal-comma"
    if dropped_missing is not None:
        settings["Dropped blank peaks"] = list(dropped_missing)
    daily = first.get("daily", {})
    if daily:
        daily_keys = ("season_months", "min_coverage", "date_format", "missing_value")
        settings["Daily blocks"] = {key: daily[key] for key in daily_keys if key in daily}
    metadata = {"Units": units, "Data source": data_source, "Input file": source.name}
    rows = _rows(reports, metadata)
    excluded_rows = None
    if exclusion_log is not None:
        settings.update({**metadata, "Screening log": exclusion_log.name, "Version": version("record-leverage")})
        log_units = {peak.units for peak in exclusions if peak.units}
        if len(log_units) == 1:
            settings["Screening log units"] = next(iter(log_units))
        excluded_rows = [{
            "Row type": "Excluded peak", "Station": peak.station, "Water year": peak.year,
            "Peak date": peak.date or None, "Peak": peak.value,
            "Units": peak.units, "Data source": data_source,
            "Qualifier": peak.qualifiers or None, "Source CSV line": peak.source_line, "Reason": peak.reason,
        } for peak in exclusions]
        codes = {code for row in (*rows, *excluded_rows) for code in _qualifier_codes(row["Qualifier"])}
        if meanings := {code: meaning for code, meaning in _QUALIFIER_MEANINGS.items() if code in codes}:
            settings["Qualifier meanings"] = meanings
    markdown = path.suffix.lower() == ".md"
    with TemporaryDirectory(dir=path.parent) as folder:
        temporary = Path(folder) / path.name
        with temporary.open("w", newline="", encoding="utf-8" if markdown else "utf-8-sig") as stream:
            if markdown:
                _write_markdown(stream, rows, settings, excluded_rows, daily_blocks=daily.get("blocks", ()))
            elif excluded_rows is not None:
                comparisons = [{
                    **row,
                    "Row type": "Comparison", "Peak": row["Record"], "Water year": row["Record year"],
                    "Peak date": row["Record date"],
                } for row in rows]
                _write_csv(stream, comparisons + excluded_rows, settings, screened=True)
            else:
                _write_csv(stream, rows, settings)
        temporary.replace(path)
    return len(rows), _conclusion(rows, settings["Period unit"])
