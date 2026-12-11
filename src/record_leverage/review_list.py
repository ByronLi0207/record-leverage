"""Write a thresholded review list from screened annual discharge peaks."""

import csv
from importlib.metadata import version
from math import isfinite
from pathlib import Path
from tempfile import TemporaryDirectory

import numpy as np

from .audit import _moment_comparisons
from .data import read_annual_groups, read_peak_exclusions
from .handoff import _md_cell


_COLUMNS = ("Station ID", "Water year", "Peak date", "Record flow", "Original CSV line",
            "With record", "Without record", "Change (%)", "Fit status")


def write_review_list(
    path: Path, peaks: Path, exclusions: Path, *, source: str, snapshot: str,
    model: str, period: float, threshold: float,
) -> tuple[int, str, list[str]]:
    """Write one review row per qualifying station, ordered by absolute percent change."""
    if path.is_symlink() or (path.exists() and (
        not path.is_file() or any(path.samefile(input_path) for input_path in (peaks, exclusions))
    )):
        raise ValueError(f"{path}: choose a regular --review-list file separate from both input CSVs.")

    groups = read_annual_groups(peaks, "peak_flow", station_column="station_id", year_column="water_year",
                                date_column="peak_date", allow_slash_dates=True, include_qualifiers=True,
                                screened_review=True)
    screened_out = read_peak_exclusions(exclusions)
    excluded_lines = {peak.source_line for peak in screened_out}
    units = next(iter(groups.values()))[0].units
    rows, unavailable = [], []
    label = "GEV" if model == "gev" else "Gumbel"
    for station, annual_peaks in groups.items():
        for peak in annual_peaks:
            if peak.units.casefold() != units.casefold():
                raise ValueError(f"{peaks}: CSV line {peak.line}, column 'flow_unit': found {peak.units!r}, "
                                 f"expected {units!r}. Use one flow unit for all screened peaks.")
            if peak.source_line in excluded_lines:
                raise ValueError(f"{peaks}: CSV line {peak.line}, column 'source_line': original line "
                                 f"{peak.source_line} also appears in {exclusions}. Use the two CSVs from the "
                                 "same screening run and keep each original line in only one file.")
        if len(annual_peaks) < 4:
            unavailable.append(f"{station}: provide at least four annual peaks.")
            continue
        values = np.asarray([peak.value for peak in annual_peaks])
        omitted = int(np.argmax(values))
        record = annual_peaks[omitted]
        comparisons, _ = _moment_comparisons(values, omitted, (period,), model, label, None, 1.0)
        fit = comparisons[0]
        if fit["status"] == "unavailable":
            unavailable.append(f"{station}: {fit['reason']}.")
            continue
        after = fit["after"]
        percent = 100 * (fit["delta"] / after) if after else float("nan")
        if not isfinite(percent):
            unavailable.append(f"{station}: percent change is undefined for this level without the record.")
            continue
        if abs(percent) >= threshold:
            rows.append({
                "Station ID": station, "Water year": record.year, "Peak date": record.date,
                "Record flow": record.value, "Original CSV line": record.source_line,
                "With record": fit["before"], "Without record": after, "Change (%)": percent,
                "Fit status": "OK" if fit["support_ok"] and fit["withheld_support_ok"] else "Descriptive only",
            })

    rows.sort(key=lambda row: (-abs(row["Change (%)"]), row["Station ID"]))
    verb = "meets" if len(rows) == 1 else "meet"
    summary = (f"{len(rows)} of {len(groups)} screened stations {verb} the {threshold:g}% review threshold "
               f"({label}, {period:g} years).")
    if rows:
        largest = rows[0]
        note = " (descriptive only)" if largest["Fit status"] == "Descriptive only" else ""
        summary += f" Largest change is {largest['Change (%)']:+.6g}% at {largest['Station ID']}{note}."
    fields = [name for name in _COLUMNS if name != "Original CSV line" or any(row[name] for row in rows)]
    metadata = {"Units": units, "Data source": source, "Original snapshot": snapshot, "Model": label,
                "Return period (years)": period, "Review threshold (%)": threshold}
    markdown = path.suffix.lower() == ".md"
    with TemporaryDirectory(dir=path.parent) as folder:
        temporary = Path(folder) / path.name
        with temporary.open("w", newline="", encoding="utf-8" if markdown else "utf-8-sig") as stream:
            if markdown:
                print("# Annual peak review list\n", summary, sep="\n", file=stream)
                print(f"\nSource {_md_cell(source)} · Original snapshot {_md_cell(snapshot)}", file=stream)
                print(f"Screened CSV {_md_cell(peaks.name)} · Screening log {_md_cell(exclusions.name)} "
                      f"({len(screened_out)} excluded peaks)", file=stream)
                print(f"Flows in {_md_cell(units)}. Fits use L-moments. "
                      f"Record Leverage {version('record-leverage')}.", file=stream)
                if rows:
                    print("\n| " + " | ".join(fields) + " |", file=stream)
                    print("| " + " | ".join("---" for _ in fields) + " |", file=stream)
                    for row in rows:
                        print("| " + " | ".join(_md_cell(row[key]) for key in fields) + " |", file=stream)
                    print("\nChange (%) uses the level without the record as its baseline. "
                          "Descriptive only means at least one fit excludes an observed value.", file=stream)
                if unavailable:
                    print("\nStations without a percent change\n", file=stream)
                    for reason in unavailable:
                        print(f"- {_md_cell(reason)}", file=stream)
            else:
                writer = csv.DictWriter(stream, [*fields, *metadata], extrasaction="ignore")
                writer.writeheader()
                writer.writerows({**row, **metadata} for row in rows)
        temporary.replace(path)
    return len(rows), summary, unavailable
