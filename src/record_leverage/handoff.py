"""Export return-level comparisons with the context needed to share them."""

from collections.abc import Sequence
import csv
from html import escape
from math import isfinite
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import TextIO

from .summary_csv import _REFERENCE_KEYS, format_missing_years


_COLUMNS = (
    "Station", "Return period", "Period unit", "Model", "With record", "Without record",
    "Change", "Change (%)", "Units", "Fit status", "Fit note", "Reference rank",
    "Data source", "Input file", "Peak column", "Station column", "Year column", "Date column",
    "First year", "Last year", "Peaks used", "Missing years", "Record", "Record year",
    "Record date", "Record CSV line", "Draws per shape", "Seed", "Seed mode", "GEV shapes",
    "Reference measurement", "Daily blocks",
)
_STATUS = {"ok": "OK", "descriptive": "Descriptive only", "unavailable": "Unavailable"}


def _rows(reports: Sequence[dict], metadata: dict) -> list[dict]:
    rows = []
    for report in reports:
        measurement = report.get("reference_measurement")
        reference = "Continuous"
        if measurement:
            settings = ", ".join(f"{key} {measurement[key]!r}" for key in ("quantum", "location", "scale", "origin"))
            reference = f"Nearest bins ({settings})"
        daily = report.get("daily")
        daily_blocks = None
        if daily:
            start, end = daily["season_months"]
            daily_blocks = f"Months {start}-{end}, minimum coverage {daily['min_coverage']!r}"
        station = {
            **metadata,
            "Station": report["station"],
            "Period unit": "years" if report["sample_start_year"] is not None else "blocks",
            "First year": report["sample_start_year"],
            "Last year": report["sample_end_year"],
            "Peaks used": report["n"],
            "Missing years": format_missing_years(report["missing_years"], ", "),
            "Record": report["record_value"],
            "Record year": report.get("record_year"),
            "Record date": report.get("record_date"),
            "Record CSV line": report["record_csv_line"],
            "Seed": report["reference_seed"],
            "Seed mode": "Fixed" if report["reference_sampling"] == "fixed_seed" else "Fresh",
            "Reference measurement": reference,
            "Daily blocks": daily_blocks,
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
                    "Draws per shape": calibration["reference_draws"],
                    "GEV shapes": " ".join(repr(shape) for shape in calibration["grid_shapes"]),
                })
    return rows


def _md_cell(value: object) -> str:
    if value is None:
        return "—"
    if isinstance(value, float):
        return f"{value:.6g}"
    return escape(" ".join(str(value).splitlines()), quote=False).replace("\\", "\\\\").replace("|", r"\|")


def _write_markdown(stream: TextIO, rows: list[dict]) -> None:
    first = rows[0]
    units = _md_cell(first["Units"])
    print("# Record sensitivity handoff\n", file=stream)
    print(f"Source {_md_cell(first['Data source'])} · Input {_md_cell(first['Input file'])}", file=stream)
    columns = ("Peak column", "Station column", "Year column", "Date column")
    names = ", ".join(f"{key.lower()} {_md_cell(first[key])}" for key in columns if first[key])
    print(f"Replay with {names}.", file=stream)
    if first["Daily blocks"]:
        print(f"Daily blocks use {first['Daily blocks'].lower()}.", file=stream)
    period = f"Return period ({first['Period unit']})"
    keys = ("Station", "Return period", "Model", "With record", "Without record",
            "Change", "Change (%)", "Fit status", "Reference rank")
    header = ("Station", period, "Model", f"With record ({units})", f"Without record ({units})",
              f"Change ({units})", "Change (%)", "Fit status", "Reference rank")
    print("\n| " + " | ".join(header) + " |", file=stream)
    print("| " + " | ".join("---" for _ in header) + " |", file=stream)
    for row in rows:
        print("| " + " | ".join(_md_cell(row[key]) for key in keys) + " |", file=stream)
    print("\nChange (%) uses the level without the record as its baseline. A dash marks an unavailable value.",
          file=stream)
    print("The GEV reference rank is the largest across the tested shapes.", file=stream)
    print(f"\nThe reference uses {first['Draws per shape']} draws per shape and "
          f"GEV shapes {first['GEV shapes']}. {first['Reference measurement']}.", file=stream)
    print("\nPeaks and seeds by station\n", file=stream)
    stations = {row["Station"]: row for row in rows}
    for row in stations.values():
        span = f", {row['First year']}–{row['Last year']}" if row["First year"] is not None else ""
        gaps = f" Missing {row['Missing years']}." if row["Missing years"] else ""
        year = f", year {row['Record year']}" if row["Record year"] is not None else ""
        stamp = f", {row['Record date']}" if row["Record date"] else ""
        print(f"- {_md_cell(row['Station'])} has {row['Peaks used']} peaks{span}. "
              f"Record {_md_cell(row['Record'])} {units}{year}{stamp}, CSV line {row['Record CSV line']}. "
              f"Reference seed {row['Seed']} ({row['Seed mode'].lower()}).{gaps}", file=stream)
    notes = dict.fromkeys((row["Station"], row["Model"], row["Fit note"]) for row in rows if row["Fit note"])
    if notes:
        print("\nFit notes\n", file=stream)
        for station, model, note in notes:
            print(f"- {_md_cell(station)}, {model}. {_md_cell(note)}", file=stream)


def write_handoff(
    path: Path, source: Path, reports: Sequence[dict], *, units: str, data_source: str,
    peak_column: str, station_column: str | None, year_column: str | None, date_column: str | None,
) -> int:
    """Write one CSV for a spreadsheet or one Markdown table for a report."""
    if path.is_symlink():
        raise ValueError(f"{path}: --handoff points to a symlink. Choose a regular output file.")
    path = path.parent.resolve() / path.name
    if path.exists() and (not path.is_file() or path.samefile(source)):
        raise ValueError(f"{path}: choose a regular --handoff file separate from the input CSV.")
    metadata = {
        "Units": units, "Data source": data_source, "Input file": source.name,
        "Peak column": peak_column.strip(),
        "Station column": station_column.strip() if station_column is not None else None,
        "Year column": year_column.strip() if year_column is not None else None,
        "Date column": date_column.strip() if date_column is not None else None,
    }
    rows = _rows(reports, metadata)
    markdown = path.suffix.lower() == ".md"
    with TemporaryDirectory(dir=path.parent) as folder:
        temporary = Path(folder) / path.name
        with temporary.open("w", newline="", encoding="utf-8" if markdown else "utf-8-sig") as stream:
            if markdown:
                _write_markdown(stream, rows)
            else:
                writer = csv.DictWriter(stream, _COLUMNS)
                writer.writeheader()
                writer.writerows(rows)
        temporary.replace(path)
    return len(rows)
