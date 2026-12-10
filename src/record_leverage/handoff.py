"""Export return-level comparisons with the context needed to share them."""

from collections.abc import Sequence
import csv
from html import escape
import json
from math import isfinite
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import TextIO

from .summary_csv import _REFERENCE_KEYS, format_missing_years


_COLUMNS = (
    "Station", "Return period", "Model", "With record", "Without record",
    "Change", "Change (%)", "Units", "Fit status", "Fit note", "Reference rank",
    "Data source", "Input file", "First year", "Last year", "Peaks used", "Missing years",
    "Record", "Record year", "Record date", "Record CSV line", "Seed",
)
_MAPPING_COLUMNS = ("Peak column", "Station column", "Year column", "Date column")
_STATUS = {"ok": "OK", "descriptive": "Descriptive only", "unavailable": "Unavailable"}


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


def _write_markdown(stream: TextIO, rows: list[dict], settings: dict) -> None:
    first = rows[0]
    units = _md_cell(first["Units"])
    print("# Record sensitivity handoff\n", file=stream)
    print(f"Source {_md_cell(first['Data source'])} · Input {_md_cell(first['Input file'])}", file=stream)
    names = ", ".join(f"{key.lower()} {_md_cell(settings[key])}" for key in _MAPPING_COLUMNS if key in settings)
    print(f"Replay with {names}.", file=stream)
    if daily := settings.get("Daily blocks"):
        start, end = daily["season_months"]
        print(f"Daily blocks use months {start}-{end}, minimum coverage {daily['min_coverage']!r}.", file=stream)
    print(f"Levels and peaks are in {units}. Both models use L-moments.", file=stream)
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
    measurement = settings["Reference measurement"]
    reference = "Continuous reference."
    if measurement["kind"] == "nearest":
        bins = ", ".join(f"{key} {measurement[key]!r}" for key in ("quantum", "location", "scale", "origin"))
        reference = f"Nearest bins ({bins})."
    shapes = " ".join(repr(shape) for shape in settings["GEV shapes"])
    fixed = settings["Seed mode"] == "Fixed"
    seed = f" Fixed seed {first['Seed']}." if fixed else ""
    print(f"\nThe reference uses {settings['Draws per shape']} draws per shape and "
          f"GEV shapes {shapes}. {reference}{seed}", file=stream)
    print("\nPeaks by station\n", file=stream)
    stations = {row["Station"]: row for row in rows}
    for row in stations.values():
        span = f", {row['First year']}–{row['Last year']}" if row["First year"] is not None else ""
        gaps = f" Missing {row['Missing years']}." if row["Missing years"] else ""
        year = f", year {row['Record year']}" if row["Record year"] is not None else ""
        stamp = f", {row['Record date']}" if row["Record date"] else ""
        seed = "" if fixed else f" Fresh reference seed {row['Seed']}."
        print(f"- {_md_cell(row['Station'])} has {row['Peaks used']} peaks{span}. "
              f"Record {_md_cell(row['Record'])}{year}{stamp}, CSV line {row['Record CSV line']}.{gaps}{seed}",
              file=stream)
    notes = dict.fromkeys((row["Station"], row["Model"], row["Fit note"]) for row in rows if row["Fit note"])
    if notes:
        print("\nFit notes\n", file=stream)
        for station, model, note in notes:
            print(f"- {_md_cell(station)}, {model.removesuffix(' (L-moments)')}. {_md_cell(note)}", file=stream)


def _write_csv(stream: TextIO, rows: list[dict], settings: dict) -> None:
    columns = [key for key in _COLUMNS if any(row[key] not in (None, "") for row in rows)]
    writer = csv.DictWriter(stream, [*columns, "Replay settings"])
    writer.writeheader()
    seen = set()
    fixed = settings["Seed mode"] == "Fixed"
    for row in rows:
        values = {key: row[key] for key in columns}
        if not seen:
            values["Replay settings"] = json.dumps(settings, ensure_ascii=False)
        elif fixed or row["Station"] in seen:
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
) -> tuple[int, str]:
    """Write a handoff and return the row count and a short conclusion."""
    if path.is_symlink():
        raise ValueError(f"{path}: --handoff points to a symlink. Choose a regular output file.")
    path = path.parent.resolve() / path.name
    if path.exists() and (not path.is_file() or path.samefile(source)):
        raise ValueError(f"{path}: choose a regular --handoff file separate from the input CSV.")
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
    if daily := first.get("daily"):
        settings["Daily blocks"] = {key: daily[key] for key in ("season_months", "min_coverage")}
    metadata = {"Units": units, "Data source": data_source, "Input file": source.name}
    rows = _rows(reports, metadata)
    markdown = path.suffix.lower() == ".md"
    with TemporaryDirectory(dir=path.parent) as folder:
        temporary = Path(folder) / path.name
        with temporary.open("w", newline="", encoding="utf-8" if markdown else "utf-8-sig") as stream:
            if markdown:
                _write_markdown(stream, rows, settings)
            else:
                _write_csv(stream, rows, settings)
        temporary.replace(path)
    return len(rows), _conclusion(rows, settings["Period unit"])
