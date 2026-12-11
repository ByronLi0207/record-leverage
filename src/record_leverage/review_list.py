"""Write review and coverage tables from screened annual discharge peaks."""

from collections import defaultdict
import csv
from importlib.metadata import version
import json
from math import isfinite
from pathlib import Path
from tempfile import TemporaryDirectory

import numpy as np

from .audit import _moment_comparisons
from .data import read_annual_groups, read_peak_exclusions, read_station_roster
from .handoff import _md_cell
from .summary_csv import format_missing_years


_COLUMNS = ("Station ID", "Water year", "Peak date", "Record flow", "Original CSV line",
            "Record qualifiers", "Return level with record", "Return level without record", "Change (%)", "Fit status")
_COVERAGE_COLUMNS = ("Station ID", "Peaks kept", "Missing water years", "Peaks excluded", "Change (%)", "Review status")
_ROSTER_COLUMNS = ("Station ID", "Station name", "Expected water years", "Peaks kept", "Missing water years",
                   "Excluded water years", "Coverage status", "Change (%)", "Review status")
_COVERAGE_SETTINGS = ("Original snapshot", "Units", "Model", "Return period (years)", "Review threshold (%)")


def write_review_list(
    path: Path, peaks: Path, exclusions: Path, *, source: str, snapshot: str,
    model: str, period: float, threshold: float, coverage: bool = False, station_roster: Path | None = None,
) -> tuple[int, str, list[str]]:
    """Write the priority list or a receipt covering every station in the inputs."""
    markdown = path.suffix.lower() == ".md"
    sidecar = path.with_name(f"{path.name}.provenance.json") if coverage and not markdown else None
    inputs = (peaks, exclusions, station_roster) if station_roster is not None else (peaks, exclusions)
    outputs = (path, sidecar) if sidecar is not None else (path,)
    for output in outputs:
        if output.is_symlink() or (output.exists() and (
            not output.is_file() or any(input_path.exists() and output.samefile(input_path) for input_path in inputs)
        )):
            if output == sidecar:
                raise ValueError(
                    f"{output}: cannot write the provenance file for coverage CSV {path}. "
                    "Choose a different --review-coverage CSV path so both output files are regular files "
                    "separate from the input CSVs."
                )
            option = "--review-coverage" if coverage else "--review-list"
            raise ValueError(f"{output}: choose a regular {option} file separate from the input CSVs.")

    roster = read_station_roster(station_roster) if station_roster is not None else None
    groups = read_annual_groups(peaks, "peak_flow", station_column="station_id", year_column="water_year",
                                date_column="peak_date", allow_slash_dates=True, include_qualifiers=True,
                                screened_review=True, allow_empty=coverage)
    screened_out = read_peak_exclusions(exclusions)
    excluded_lines = {peak.source_line for peak in screened_out}
    units = next((annual_peaks[0].units for annual_peaks in groups.values()), None)
    if units is None:
        logged_units = {peak.units for peak in screened_out if peak.units}
        units = next(iter(logged_units)) if len(logged_units) == 1 else "Unavailable"
    for annual_peaks in groups.values():
        for peak in annual_peaks:
            if peak.units.casefold() != units.casefold():
                raise ValueError(f"{peaks}: CSV line {peak.line}, column 'flow_unit': found {peak.units!r}, "
                                 f"expected {units!r}. Use one flow unit for all screened peaks.")
            if peak.source_line in excluded_lines:
                raise ValueError(f"{peaks}: CSV line {peak.line}, column 'source_line': original line "
                                 f"{peak.source_line} also appears in {exclusions}. Use the two CSVs from the "
                                 "same screening run and keep each original line in only one file.")
    stations = groups
    excluded_by_station = defaultdict(list)
    if coverage:
        for peak in screened_out:
            excluded_by_station[peak.station].append(peak.year)
        station_ids = roster if roster else sorted(groups.keys() | excluded_by_station.keys())
        stations = {station: groups.get(station, []) for station in station_ids}
        if not stations:
            raise ValueError(f"{peaks} and {exclusions}: no stations found. Use the screened peaks and "
                             "exclusion log from a screening run with at least one station.")
    rows, unavailable = [], []
    coverage_rows = []
    complete_stations = missing_years = excluded_years = 0
    outside_rows = sum(map(len, groups.values())) + len(screened_out) if roster else 0
    label = "GEV" if model == "gev" else "Gumbel"
    for station, annual_peaks in stations.items():
        if coverage:
            excluded = excluded_by_station[station]
            receipt = {"Station ID": station, "Change (%)": None, "Review status": "Unavailable"}
            if roster:
                expected = roster[station]
                window = range(expected.start_year, expected.end_year + 1)
                annual_peaks = [peak for peak in annual_peaks if peak.year in window]
                excluded = [year for year in excluded if year in window]
                outside_rows -= len(annual_peaks) + len(excluded)
                kept_years = {peak.year for peak in annual_peaks}
                logged_years = set(excluded)
                gaps = sorted(set(window) - kept_years - logged_years)
                excluded_only = sorted(logged_years - kept_years)
                if not gaps and not excluded_only:
                    status = "Complete"
                    complete_stations += 1
                elif annual_peaks:
                    status = "Incomplete"
                elif excluded:
                    status = "Only excluded records"
                else:
                    status = "No records"
                missing_years += len(gaps)
                excluded_years += len(excluded_only)
                receipt.update({
                    "Station name": expected.name, "Expected water years": f"{window.start}-{window.stop - 1}",
                    "Missing water years": format_missing_years(gaps, ", ") or "None",
                    "Excluded water years": format_missing_years(excluded_only, ", ") or "None",
                    "Coverage status": status,
                })
            else:
                years = {peak.year for peak in annual_peaks}
                missing = "Unavailable"
                if years:
                    gaps = [year for year in range(min(years), max(years) + 1) if year not in years]
                    missing = format_missing_years(gaps, ", ") or "None"
                receipt.update({"Missing water years": missing, "Peaks excluded": len(excluded)})
            receipt["Peaks kept"] = len(annual_peaks)
            coverage_rows.append(receipt)
        if not annual_peaks:
            if not roster:
                unavailable.append(f"{station}: no peaks kept.")
            continue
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
        meets_threshold = abs(percent) >= threshold
        support_ok = fit["support_ok"] and fit["withheld_support_ok"]
        if coverage:
            status = "Review" if meets_threshold else "Below threshold"
            if not support_ok:
                status += " (descriptive only)"
            receipt.update({"Change (%)": percent, "Review status": status})
        if meets_threshold:
            rows.append({
                "Station ID": station, "Water year": record.year, "Peak date": record.date,
                "Record flow": record.value, "Original CSV line": record.source_line,
                "Record qualifiers": record.qualifiers, "Return level with record": fit["before"],
                "Return level without record": after, "Change (%)": percent,
                "Fit status": "Support check passed" if support_ok else "Descriptive only",
            })

    rows.sort(key=lambda row: (-abs(row["Change (%)"]), row["Station ID"]))
    verb = "meets" if len(rows) == 1 else "meet"
    scope = "expected" if roster else "screened"
    summary = (f"{len(rows)} of {len(stations)} {scope} stations {verb} the {threshold:g}% review threshold "
               f"({label}, {period:g} years).")
    if rows:
        largest = rows[0]
        note = " (descriptive only)" if largest["Fit status"] == "Descriptive only" else ""
        summary += f" Largest change is {largest['Change (%)']:+.6g}% at {largest['Station ID']}{note}."
    if roster:
        summary = (f"Complete coverage at {complete_stations} of {len(stations)} expected stations. "
                   f"Station-years missing: {missing_years}. Station-years with only excluded records: "
                   f"{excluded_years}.\n{summary}")
        if outside_rows:
            summary += f"\nInput rows outside the station roster or expected water years: {outside_rows}."
    metadata = {"Units": units, "Data source": source, "Original snapshot": snapshot, "Model": label,
                "Return period (years)": period, "Review threshold (%)": threshold}
    if coverage:
        rows = coverage_rows
        columns = _ROSTER_COLUMNS if roster else _COVERAGE_COLUMNS
        fields = [name for name in columns if name != "Change (%)" or markdown
                  or any(row[name] is not None for row in rows)]
    else:
        optional = {"Original CSV line"} if markdown else {"Original CSV line", "Record qualifiers"}
        fields = [name for name in _COLUMNS if name not in optional or any(row[name] for row in rows)]
    with TemporaryDirectory(dir=path.parent) as folder:
        temporary = Path(folder) / path.name
        with temporary.open("w", newline="", encoding="utf-8" if markdown else "utf-8-sig") as stream:
            if markdown:
                title = "Annual peak review coverage" if coverage else "Annual peak review list"
                print(f"# {title}\n", summary, sep="\n", file=stream)
                print(f"\nSource {_md_cell(source)} · Original snapshot {_md_cell(snapshot)}", file=stream)
                print(f"Screened CSV {_md_cell(peaks.name)} · Screening log {_md_cell(exclusions.name)} "
                      f"({len(screened_out)} excluded peaks)", file=stream)
                if station_roster is not None:
                    print(f"Station roster {_md_cell(station_roster.name)}", file=stream)
                flow_note = f"Flows in {_md_cell(units)}."
                if not groups:
                    flow_note = f"No flows were kept. Exclusion log units: {_md_cell(units)}."
                print(f"{flow_note} Fits use L-moments. Record Leverage {version('record-leverage')}.", file=stream)
                if rows:
                    print("\n| " + " | ".join(fields) + " |", file=stream)
                    print("| " + " | ".join("---" for _ in fields) + " |", file=stream)
                    for row in rows:
                        print("| " + " | ".join(_md_cell(row[key]) for key in fields) + " |", file=stream)
                    print("\nChange (%) uses the level without the record as its baseline. "
                          "Descriptive only means at least one fit excludes an observed value.", file=stream)
                    if roster:
                        print("Missing water years have no record in either input. Excluded water years have "
                              "logged records only. Counts and fits use the expected years for each station.",
                              file=stream)
                    elif coverage:
                        print("Missing years span the first and last retained water years at each station. "
                              "Excluded counts cover every row in the screening log.", file=stream)
                if unavailable:
                    print("\nStations without a percent change\n", file=stream)
                    for reason in unavailable:
                        print(f"- {_md_cell(reason)}", file=stream)
            elif coverage:
                settings = {name: metadata[name] for name in _COVERAGE_SETTINGS}
                writer = csv.DictWriter(stream, [*fields, *_COVERAGE_SETTINGS], extrasaction="ignore")
                writer.writeheader()
                writer.writerows({**row, **settings} for row in rows)
            else:
                writer = csv.DictWriter(stream, [*fields, *metadata], extrasaction="ignore")
                writer.writeheader()
                writer.writerows({**row, **metadata} for row in rows)
        if sidecar is not None:
            provenance = {
                "Data source": source,
                "Original snapshot": snapshot,
                "Screened CSV": peaks.name,
                "Screening log": exclusions.name,
                "Record Leverage version": version("record-leverage"),
            }
            if station_roster is not None:
                provenance["Station roster"] = station_roster.name
            temporary_sidecar = Path(folder) / sidecar.name
            temporary_sidecar.write_text(json.dumps(provenance, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
            temporary.replace(path)
            temporary_sidecar.replace(sidecar)
        else:
            temporary.replace(path)
    return len(rows), summary, unavailable
