"""Compare return levels with and without the largest value in a CSV."""

from __future__ import annotations

import argparse
from collections.abc import Sequence
import json
import math
from pathlib import Path
import re
import sys

from .audit import DRAW_COUNT, PERIODS, SHAPES, RoundedReference, analyze
from .daily import read_daily_blocks
from .data import AnnualPeakInput, read_annual_peak_csv, read_peak_exclusions
from .handoff import write_handoff
from .review_list import write_review_list
from .summary_csv import format_missing_years, write_summary_csv


_PEAK_UNIT_LABELS = {
    "mm", "cm", "m", "in", "inch", "inches", "ft",
    "cfs", "cms", "l/s", "m3/s", "m^3/s", "m³/s", "ft3/s", "ft^3/s", "ft³/s",
    "°c", "°f", "k",
}


def _support_warnings(model: dict) -> list[str]:
    warnings = []
    for flag, key, sample in (
        ("support_ok", "before", "with the record"),
        ("withheld_support_ok", "after", "without the record"),
    ):
        if model[flag] is not False:
            continue
        parameters = model[f"parameters_{key}"]
        shape = parameters["shape"]
        if shape > 0:
            side = "lower"
            limit = parameters["location"] - parameters["scale"] / shape
        else:
            side = "upper"
            limit = model[f"endpoint_{key}"]
        bound = f"{side} limit"
        if limit is not None and math.isfinite(limit):
            bound += f" {limit:.6g}"
        warnings.append(f"Fit {sample}: {bound} excludes at least one observation.")
    return warnings


def _format_rank(rank: float) -> str:
    return f"{rank:.4e}" if 0 < rank < 0.0001 else f"{rank:.4f}"


def _print_text(message: str) -> None:
    try:
        print(message)
    except UnicodeEncodeError:
        encoding = sys.stdout.encoding
        print(message.encode(encoding, errors="backslashreplace").decode(encoding))


def _peak_units(value_column: str) -> str:
    match = re.search(r"\(([^()]+)\)\s*$", value_column)
    if match and (label := match[1].strip()).casefold() in _PEAK_UNIT_LABELS:
        return label
    return "input units"


def _gumbel_change_line(period: dict, block_unit: str, units: str) -> str | None:
    calibration = period["calibration"]
    rank = calibration["gumbel_p"]
    if rank is None:
        return None
    gumbel = period["models"][0]
    delta, baseline = gumbel["delta"], gumbel["after"]
    level = f"the {period['period']:g}-{block_unit} level"
    if delta == 0:
        change = f"Record leaves {level} unchanged"
    else:
        verb = "raises" if delta > 0 else "lowers"
        change = f"Record {verb} {level} by {abs(delta):.3g} {units}"
    percent = 100 * abs(delta / baseline) if baseline > 0 else math.nan
    model = f"{percent:.3g}%, Gumbel" if math.isfinite(percent) else "Gumbel"

    draws = calibration["reference_draws"]
    invalid = calibration["gumbel_invalid_reference_fits"]
    valid = draws - invalid
    if not valid:
        return f"{change} ({model}). No simulated Gumbel series had valid fits."
    # The rank adds the observed series and counts invalid fits in the upper tail.
    upper = round(rank * (draws + 1)) - 1 - invalid
    qualifier = " with valid fits" if invalid else ""
    return (f"{change} ({model}). {100 * upper / valid:.3g}% of simulated Gumbel series{qualifier} "
            "had at least this much scale-adjusted change.")


def _record_summary(report: dict, csv: Path) -> str:
    source = f"{csv}:{report['record_csv_line']}"
    if (stamp := report.get("record_date")) is not None:
        source += f", {stamp}"
    if (year := report.get("record_block_year", report.get("record_year"))) is not None:
        source += f", block {year}"
    return f"Record {report['record_value']:g} at {source} ({report['n']} block maxima)."


def _missing_years_line(report: dict) -> str | None:
    if missing := report.get("missing_years"):
        years = format_missing_years(missing, ", ")
        label = "year" if len(missing) == 1 else "years"
        return f"{report['station']} is missing {label} {years}."
    return None


def _annual_input_summary(annual_input: AnnualPeakInput, drop_missing: bool) -> str:
    columns = ", ".join(f"{role} {name!r}" for role, name in annual_input.columns.items())
    lines = [f"Input columns: {columns}."]
    if drop_missing:
        locations = []
        for row in annual_input.dropped_missing:
            labels = []
            if "station" in row:
                labels.append(f"station {row['station']!r}")
            if "year" in row:
                labels.append(f"year {row['year']}")
            csv_line = f"CSV line {row['csv_line']}"
            locations.append(f"{', '.join(labels)} ({csv_line})" if labels else csv_line)
        count = len(locations)
        if count:
            label = "peak" if count == 1 else "peaks"
            lines.append(f"Skipped {count} blank {label}: {'; '.join(locations)}.")
        else:
            lines.append("Skipped 0 blank peaks.")
    return "\n".join(lines)


def _summary(report: dict, csv: Path, units: str) -> str:
    lines = []
    daily = report.get("daily")
    annual = report.get("sample_start_year") is not None
    block_unit = "year" if daily or annual else "block"
    station = report.get("station")
    prefix = f"{station}, " if station is not None else ""
    has_invalid_fits = False
    for period in report["periods"]:
        lines.append(f"{prefix}{period['period']:g}-{block_unit} return levels with and without the record")
        for model in period["models"]:
            if model["status"] == "unavailable":
                lines.append(f"  {model['label']}: not fitted ({model['reason']})")
                continue
            before, after, delta = model["before"], model["after"], model["delta"]
            magnitude = max(abs(before), abs(after), abs(delta))
            number_format = ".2e" if 0 < magnitude < 0.005 or magnitude >= 1e12 else ".2f"
            delta_format = ".3g" if number_format == ".2f" and 0 < abs(delta) < 0.005 else number_format
            descriptive = model["status"] == "descriptive"
            note = " (descriptive only)" if descriptive else ""
            lines.append(f"  {model['label']}: {before:{number_format}} and {after:{number_format}}, "
                         f"change {delta:+{delta_format}}{note}")
            if descriptive:
                lines.extend(f"    {warning}" for warning in model["reason"].splitlines())

        calibration = period["calibration"]
        draws = calibration["reference_draws"]
        invalid_fits = []
        gumbel_rank = calibration["gumbel_p"]
        gumbel = "unavailable" if gumbel_rank is None else _format_rank(gumbel_rank)
        if gumbel_rank is not None and (count := calibration["gumbel_invalid_reference_fits"]):
            invalid_fits.append(f"Gumbel {count}/{draws}")
        largest_rank = calibration["gev_grid_max_p"]
        gev = "unavailable"
        if largest_rank is not None:
            shapes = calibration["grid_shapes"]
            grid = (f"shape {shapes[0]:g}" if len(shapes) == 1
                    else f"tested shapes {min(shapes):g} to {max(shapes):g}")
            note = ", descriptive only" if period["models"][1]["status"] == "descriptive" else ""
            gev = f"{_format_rank(largest_rank)} ({grid}{note})"
            invalid_fits.extend(
                f"GEV shape {shape:g} {count}/{draws}"
                for shape, count in zip(shapes, calibration["gev_invalid_reference_fits"], strict=True) if count
            )
        lines.append(f"  Reference ranks: Gumbel {gumbel}, largest GEV rank {gev}.")
        if invalid_fits:
            has_invalid_fits = True
            lines.append(f"  Invalid reference fits: {', '.join(invalid_fits)}.")
        if change := _gumbel_change_line(period, block_unit, units):
            lines.append(f"  {change}")

    lines.append(_record_summary(report, csv))
    if missing_years := _missing_years_line(report):
        lines.append(missing_years)
    if daily:
        start, end = daily["season_months"]
        blocks = daily["blocks"]
        lines.append(f"Daily coverage: {report['n']} of {len(blocks)} blocks retained "
                     f"(months {start}-{end}, minimum {daily['min_coverage']:g}).")
        for block in blocks:
            if not block["included"]:
                lines.append(f"  Excluded block {block['year']}: "
                             f"{block['observed_days']}/{block['expected_days']} days present.")
    valid = "valid " if has_invalid_fits else ""
    lines.append(f"Ranks count {valid}changes at least as large after dividing each series' signed change "
                 "(with minus without) by its full-fit scale.")
    if has_invalid_fits:
        lines.append("Invalid reference fits also count conservatively in the upper tail.")
    lines.append("The reference assumes independent blocks, a stationary model and a GEV shape on the prespecified grid.")
    lines.append("See docs/results.md for how to read the ranks.")
    if station is not None:
        lines.append("Use --details to print the full report as JSON.")
    return "\n".join(lines)


def _season_months(value: str) -> tuple[int, int]:
    match = re.fullmatch(r"(0?[1-9]|1[0-2])-(0?[1-9]|1[0-2])", value)
    if not match:
        raise argparse.ArgumentTypeError("use START-END with months from 1 to 12, for example 12-2")
    return int(match[1]), int(match[2])


def _handoff_summary(report: dict, csv: Path) -> str:
    station = report["station"]
    block_unit = "year" if report["sample_start_year"] is not None else "block"
    lines = []
    for period in report["periods"]:
        changes = []
        scientific = any(
            0 < abs(model["delta"]) < 0.005 or abs(model["delta"]) >= 1e12
            for model in period["models"] if model["delta"] is not None
        )
        change_format = ".2e" if scientific else ".2f"
        for model in period["models"]:
            name = model["label"].split(" · ")[0]
            if model["status"] == "unavailable":
                changes.append(f"{name} unavailable")
            else:
                note = " (descriptive only)" if model["status"] == "descriptive" else ""
                changes.append(f"{name} {model['delta']:+{change_format}}{note}")
        lines.append(f"{station}, {period['period']:g}-{block_unit} return level change "
                     f"with the record included. {', '.join(changes)}.")
    lines.append(_record_summary(report, csv))
    if missing_years := _missing_years_line(report):
        lines.append(missing_years)
    return "\n".join(lines)


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, epilog="See docs/results.md for rounded references.")
    parser.add_argument("csv", type=Path, help="CSV with ordered block maxima, or daily readings with --daily")
    parser.add_argument("--column", help="numeric column name (default: maximum_c, or value with --daily)")
    parser.add_argument("--decimal-comma", action="store_true",
                        help="read a semicolon-delimited CSV with decimal commas")
    parser.add_argument("--drop-missing", action="store_true", help="skip and list blank block maxima in the CSV")
    parser.add_argument("--period", type=float, action="append", help="return period (repeatable)")
    file_output = parser.add_mutually_exclusive_group()
    file_output.add_argument("--summary-csv", type=Path, metavar="FILE",
                             help="write one row per station, return period and model")
    file_output.add_argument("--handoff", type=Path, metavar="FILE",
                             help="write a report-ready .csv or .md with --units and --source")
    file_output.add_argument("--review-list", type=Path, metavar="FILE",
                             help="write a .csv or .md list of screened stations over a change threshold")
    file_output.add_argument("--review-coverage", type=Path, metavar="FILE",
                             help="write a .csv or .md receipt for every screened station")
    parser.add_argument("--exclusions-csv", type=Path, metavar="FILE",
                        help="screening log for --handoff, --review-list or --review-coverage")
    parser.add_argument("--units", help="units of the peak values for text summaries or --handoff (for example, cfs)")
    parser.add_argument("--source", help="data source to cite in a handoff or review report")
    parser.add_argument("--station-column", help="group annual peaks by the station in this column")
    parser.add_argument("--year-column", help="read annual block years from this column and check for gaps")
    parser.add_argument("--date-column", help="date column with --daily (default: date) or with "
                        "--year-column, --station-column, --summary-csv or --handoff for annual peaks")
    output = parser.add_mutually_exclusive_group()
    output.add_argument("--json", "--details", dest="output", action="store_const", const="json",
                        help="print the full report as JSON")
    output.add_argument("--text", dest="output", action="store_const", const="text",
                        help="print the short summary (default)")
    review = parser.add_argument_group("screened annual discharge review")
    review.add_argument("--model", type=str.lower, choices=("gev", "gumbel"), help="model to fit for a review report")
    review.add_argument("--min-change-pct", type=float, metavar="PERCENT",
                        help="minimum absolute percent change to flag for review")
    review.add_argument("--snapshot", help="file name or identifier of the original discharge export")
    review.add_argument("--station-roster", type=Path, metavar="CSV",
                        help="expected stations and water years for --review-coverage")
    daily = parser.add_argument_group("daily readings")
    daily.add_argument("--daily", action="store_true", help="form block maxima from dated daily readings")
    daily.add_argument("--date-format", choices=("iso", "mdy", "ymd-hm"),
                       help="daily date format: YYYY-MM-DD (iso, default), M/D/YYYY (mdy, month first), "
                            "or YYYYMMDD HHMM (ymd-hm)")
    daily.add_argument("--missing-value", metavar="TOKEN",
                       help="count exact matches to this daily value (for example, -9999) as missing")
    daily.add_argument("--season-months", type=_season_months, metavar="START-END",
                       help="inclusive months, including across New Year (default: 1-12)")
    daily.add_argument("--min-coverage", type=float, metavar="FRACTION",
                       help="minimum fraction of block days present (default: 1)")
    reference = parser.add_argument_group("simulated references")
    reference.add_argument("--shape", type=float, action="append",
                           help="GEV shape to test (repeatable, use --shape=-0.3 for negatives)")
    reference.add_argument("--draws", type=int, help="reference draws per shape")
    reference.add_argument("--seed", type=int, help="replay a fixed reference seed (default: fresh random seed)")
    parser.add_argument("--rounding-quantum", type=float, help=argparse.SUPPRESS)
    parser.add_argument("--reference-location", type=float, help=argparse.SUPPRESS)
    parser.add_argument("--reference-scale", type=float, help=argparse.SUPPRESS)
    parser.add_argument("--rounding-origin", type=float, help=argparse.SUPPRESS)
    args = parser.parse_args(argv)
    try:
        if args.date_format is not None and not args.daily:
            raise ValueError("--date-format requires --daily.")
        missing_value = args.missing_value
        if missing_value is not None:
            if not args.daily:
                raise ValueError("--missing-value requires --daily.")
            missing_value = missing_value.strip()
            if not missing_value:
                raise ValueError("--missing-value requires a nonblank marker. Blank readings already count as missing.")
        report_file = args.handoff
        units = (args.units or "").strip()
        data_source = (args.source or "").strip()
        coverage = args.review_coverage is not None
        review_file = args.review_coverage if coverage else args.review_list
        if args.station_roster is not None and not coverage:
            raise ValueError("--station-roster requires --review-coverage FILE.")
        if review_file is not None:
            option = "--review-coverage" if coverage else "--review-list"
            if review_file.suffix.lower() not in {".csv", ".md"}:
                raise ValueError(f"{review_file}: choose a .csv or .md output file for {option}.")
            snapshot = (args.snapshot or "").strip()
            if args.exclusions_csv is None or not data_source or not snapshot:
                raise ValueError(f"{option} requires --exclusions-csv, --source and --snapshot.")
            if args.model is None:
                raise ValueError(f"{option} requires --model gev or --model gumbel.")
            if not args.period or len(args.period) != 1 or not math.isfinite(args.period[0]) or args.period[0] <= 1:
                raise ValueError(f"{option} requires one finite --period greater than 1, such as --period 100.")
            threshold = args.min_change_pct
            if threshold is None or not math.isfinite(threshold) or threshold < 0:
                raise ValueError(f"{option} requires a finite nonnegative --min-change-pct, such as 15.")
            unsupported = {
                "--daily": args.daily or args.season_months is not None or args.min_coverage is not None,
                "--drop-missing": args.drop_missing,
                "--decimal-comma": args.decimal_comma,
                "--json": args.output == "json",
                "--units": args.units is not None,
                "column options": any(value is not None for value in (
                    args.column, args.station_column, args.year_column, args.date_column,
                )),
                "reference options": any(value is not None for value in (
                    args.draws, args.seed, args.shape, args.rounding_quantum,
                    args.reference_location, args.reference_scale, args.rounding_origin,
                )),
            }
            if used := [name for name, enabled in unsupported.items() if enabled]:
                raise ValueError(f"{option} reads screened discharge CSVs and uses L-moment fits. "
                                 f"Remove {', '.join(used)}.")
            count, conclusion, unavailable = write_review_list(
                review_file, args.csv, args.exclusions_csv, source=data_source, snapshot=snapshot,
                model=args.model, period=args.period[0], threshold=threshold, coverage=coverage,
                station_roster=args.station_roster,
            )
            lines = [conclusion]
            if unavailable:
                lines.append("Stations without a percent change: " + " ".join(unavailable))
            kind = "coverage" if coverage else "review"
            lines.append(f"Wrote {count} {kind} {'row' if count == 1 else 'rows'} to {review_file}.")
            _print_text("\n".join(lines))
            return 0
        if args.model is not None or args.min_change_pct is not None or args.snapshot is not None:
            raise ValueError("--model, --min-change-pct and --snapshot require --review-list or --review-coverage.")
        if report_file is not None:
            if report_file.suffix.lower() not in {".csv", ".md"}:
                raise ValueError(f"{report_file}: choose a .csv or .md output file for --handoff.")
            if not units:
                raise ValueError("--handoff requires --units, for example --units cfs.")
            if not data_source:
                raise ValueError("--handoff requires --source with the name or URL of the data source.")
        elif args.source is not None:
            raise ValueError("--source requires --handoff FILE.")
        elif args.units is not None and (
            not units or args.output == "json" or args.summary_csv is not None
        ):
            raise ValueError("--units requires nonblank units and a single-series text summary or --handoff FILE.")
        mapped = args.station_column is not None or args.year_column is not None
        handoff = args.summary_csv is not None or report_file is not None or mapped
        exclusion_log = args.exclusions_csv
        if exclusion_log is not None and (report_file is None or args.daily
                                          or args.station_column is None or args.year_column is None):
            raise ValueError("--exclusions-csv requires an annual --handoff with --station-column and --year-column.")
        if args.daily and mapped:
            raise ValueError("--station-column and --year-column require annual peaks. "
                             "Remove --daily or remove the two annual column options.")
        if args.daily and args.drop_missing:
            raise ValueError("--drop-missing requires a CSV of block maxima. "
                             "With --daily, blank values already count toward missing days.")
        measurement = None
        quantum, location, scale = args.rounding_quantum, args.reference_location, args.reference_scale
        if any(value is not None for value in (quantum, location, scale, args.rounding_origin)):
            if quantum is None or location is None or scale is None:
                raise ValueError("rounded references require --rounding-quantum, --reference-location and --reference-scale")
            origin = args.rounding_origin if args.rounding_origin is not None else 0.0
            measurement = RoundedReference(quantum, location, scale, origin)
        blocks = annual_input = None
        if args.daily:
            date_column = args.date_column if args.date_column is not None else "date"
            value_column = args.column if args.column is not None else "value"
            season_months = args.season_months or (1, 12)
            min_coverage = args.min_coverage if args.min_coverage is not None else 1.0
            blocks = read_daily_blocks(args.csv, date_column, value_column, season_months, min_coverage,
                                       date_format=args.date_format or "iso", missing_value=missing_value,
                                       decimal_comma=args.decimal_comma)
            retained = [(block.year, block.peak) for block in blocks if block.peak is not None]
            if len(retained) < 4:
                raise ValueError(f"daily CSV retained {len(retained)} of {len(blocks)} blocks at "
                                 f"--min-coverage {min_coverage:g}; the audit requires at least four")
            groups = {args.csv.name: [peak for _, peak in retained]}
        else:
            if args.season_months is not None or args.min_coverage is not None:
                raise ValueError("--season-months and --min-coverage require --daily")
            if args.date_column is not None and not handoff:
                raise ValueError(f"{args.csv}: use --date-column {args.date_column!r} with --daily for daily readings. "
                                 "For annual peaks, add --year-column, --station-column or --summary-csv.")
            annual_input = read_annual_peak_csv(
                args.csv, args.column, station_column=args.station_column, year_column=args.year_column,
                date_column=args.date_column, allow_slash_dates=report_file is not None,
                include_qualifiers=exclusion_log is not None, drop_missing=args.drop_missing,
                decimal_comma=args.decimal_comma,
            )
            groups = annual_input.groups
            value_column = args.column if args.column is not None else annual_input.columns["peak"]
            if units and report_file is None and len(groups) > 1:
                raise ValueError("Multiple stations were found. Use --units with a single station or --handoff FILE.")

        exclusions = read_peak_exclusions(exclusion_log) if exclusion_log is not None else []
        reports = []
        for station, rows in groups.items():
            if blocks is None and len(rows) < 4:
                count = len(rows)
                label = "peak" if count == 1 else "peaks"
                context = f"Station {station!r} has" if args.station_column is not None else "The CSV has"
                raise ValueError(f"{args.csv}: CSV line {rows[0].line}, column {annual_input.columns['peak']!r}: "
                                 f"{context} {count} retained {label}. Provide at least four annual peaks in time order.")
            try:
                report = analyze([row.value for row in rows], args.period or PERIODS, args.shape or SHAPES,
                                 draws=DRAW_COUNT if args.draws is None else args.draws,
                                 seed=args.seed, measurement=measurement)
            except ValueError as error:
                if handoff and blocks is None:
                    raise ValueError(f"{args.csv}, station {station!r}: {error}") from error
                raise
            for period in report["periods"]:
                for model in period["models"]:
                    if warnings := _support_warnings(model):
                        model["status"] = "descriptive"
                        model["reason"] = "\n".join(warnings)

            record_index = report["record_index"]
            report["record_csv_line"] = rows[record_index].line
            years = set()
            if blocks is not None:
                year, peak = retained[record_index]
                report["record_date"] = peak.day.isoformat()
                report["record_block_year"] = year
                report["daily"] = {
                    "season_months": list(season_months),
                    "min_coverage": min_coverage,
                    "blocks": [
                        {
                            "year": block.year,
                            "observed_days": block.observed_days,
                            "expected_days": block.expected_days,
                            "included": block.peak is not None,
                            "maximum": block.peak.value if block.peak else None,
                            "maximum_date": block.peak.day.isoformat() if block.peak else None,
                            "maximum_csv_line": block.peak.line if block.peak else None,
                        }
                        for block in blocks
                    ],
                }
                if args.date_format not in (None, "iso"):
                    report["daily"]["date_format"] = args.date_format
                if missing_value is not None:
                    report["daily"]["missing_value"] = missing_value
                if handoff:
                    report["record_year"] = year
                    years = {year for year, _ in retained}
            elif handoff:
                annual_record = rows[record_index]
                report["record_year"] = annual_record.year
                report["record_date"] = annual_record.date
                if exclusion_log is not None:
                    report["record_qualifiers"] = annual_record.qualifiers
                years = {row.year for row in rows if row.year is not None}
            if handoff:
                report["station"] = station
                report["sample_start_year"] = first = min(years, default=None)
                report["sample_end_year"] = last = max(years, default=None)
                report["missing_years"] = (
                    [year for year in range(first, last) if year not in years] if years else []
                )
            reports.append(report)

        if args.summary_csv is not None:
            written = write_summary_csv(args.summary_csv, args.csv, value_column, reports)
        if report_file is not None:
            dropped_missing = annual_input.dropped_missing if annual_input is not None and args.drop_missing else None
            written, conclusion = write_handoff(
                report_file, args.csv, reports, units=units, data_source=data_source, peak_column=value_column,
                station_column=args.station_column, year_column=args.year_column,
                date_column=date_column if args.daily else args.date_column,
                exclusion_log=exclusion_log, exclusions=exclusions, decimal_comma=args.decimal_comma,
                dropped_missing=dropped_missing,
            )
        if args.output == "json":
            result = {"stations": reports} if args.station_column is not None else reports[0]
            if annual_input is not None:
                result["input_columns"] = annual_input.columns
            if args.decimal_comma:
                result["input_format"] = "semicolon-decimal-comma"
            if annual_input is not None and args.drop_missing:
                result["dropped_missing"] = annual_input.dropped_missing
            print(json.dumps(result, indent=2, allow_nan=False))
        elif report_file is not None:
            _print_text(conclusion)
            extra = ""
            if exclusion_log is not None:
                label = "exclusion" if len(exclusions) == 1 else "exclusions"
                extra = f" and {len(exclusions)} {label}"
            _print_text(f"Wrote {written} handoff rows{extra} to {report_file}.")
        elif args.summary_csv is not None or len(reports) > 1:
            for report in reports:
                _print_text(_handoff_summary(report, args.csv))
            if args.summary_csv is not None:
                _print_text(f"Wrote {written} summary rows to {args.summary_csv}.")
        else:
            _print_text(_summary(reports[0], args.csv, units or _peak_units(value_column)))
        if args.output != "json" and annual_input is not None and (
            args.drop_missing or (report_file is None and args.summary_csv is None)
        ):
            _print_text(_annual_input_summary(annual_input, args.drop_missing))
    except (OSError, ValueError, RuntimeError) as error:
        print(f"record-leverage: {error}", file=sys.stderr)
        return 2
    return 0
