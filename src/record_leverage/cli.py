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
from .data import read_sample_rows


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


def _summary(report: dict, csv: Path) -> str:
    lines = []
    daily = report.get("daily")
    block_unit = "year" if daily else "block"
    for period in report["periods"]:
        lines.append(f"{period['period']:g}-{block_unit} return levels with and without the record")
        for model in period["models"]:
            if model["status"] == "unavailable":
                lines.append(f"  {model['label']}: not fitted ({model['reason']})")
                continue
            before, after, delta = model["before"], model["after"], model["delta"]
            magnitude = max(abs(before), abs(after), abs(delta))
            number_format = ".2e" if 0 < magnitude < 0.005 or magnitude >= 1e12 else ".2f"
            descriptive = model["status"] == "descriptive"
            note = " (descriptive only)" if descriptive else ""
            lines.append(f"  {model['label']}: {before:{number_format}} and {after:{number_format}}, "
                         f"change {delta:+{number_format}}{note}")
            if descriptive:
                lines.extend(f"    {warning}" for warning in model["reason"].splitlines())

        calibration = period["calibration"]
        gumbel_rank = calibration["gumbel_p"]
        gumbel = "unavailable" if gumbel_rank is None else f"{gumbel_rank:.4f}"
        largest_rank = calibration["gev_grid_max_p"]
        gev = "unavailable"
        if largest_rank is not None:
            shapes = calibration["grid_shapes"]
            grid = (f"shape {shapes[0]:g}" if len(shapes) == 1
                    else f"tested shapes {min(shapes):g} to {max(shapes):g}")
            note = ", descriptive only" if period["models"][1]["status"] == "descriptive" else ""
            gev = f"{largest_rank:.4f} ({grid}{note})"
        lines.append(f"  Reference ranks: Gumbel {gumbel}, largest GEV rank {gev}.")

    source = f"{csv}:{report['record_csv_line']}"
    if daily:
        source += f", {report['record_date']}, block {report['record_block_year']}"
    lines.append(f"Record {report['record_value']:g} at {source} ({report['n']} block maxima).")
    if daily:
        start, end = daily["season_months"]
        blocks = daily["blocks"]
        lines.append(f"Daily coverage: {report['n']} of {len(blocks)} blocks retained "
                     f"(months {start}-{end}, minimum {daily['min_coverage']:g}).")
        for block in blocks:
            if not block["included"]:
                lines.append(f"  Excluded block {block['year']}: "
                             f"{block['observed_days']}/{block['expected_days']} days present.")
    lines.append("Ranks count changes at least as large after dividing each series' signed change "
                 "(with minus without) by its full-fit scale.")
    lines.append("The reference assumes independent blocks, a stationary model and a GEV shape on the prespecified grid.")
    lines.append("See docs/results.md for how to read the ranks.")
    return "\n".join(lines)


def _season_months(value: str) -> tuple[int, int]:
    match = re.fullmatch(r"(0?[1-9]|1[0-2])-(0?[1-9]|1[0-2])", value)
    if not match:
        raise argparse.ArgumentTypeError("use START-END with months from 1 to 12, for example 12-2")
    return int(match[1]), int(match[2])


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, epilog="See docs/results.md for rounded references.")
    parser.add_argument("csv", type=Path, help="CSV with ordered block maxima, or daily readings with --daily")
    parser.add_argument("--column", help="numeric column name (default: maximum_c, or value with --daily)")
    parser.add_argument("--period", type=float, action="append", help="return period (repeatable)")
    output = parser.add_mutually_exclusive_group()
    output.add_argument("--json", dest="output", action="store_const", const="json",
                        help="print the full report as JSON")
    output.add_argument("--text", dest="output", action="store_const", const="text",
                        help="print the short summary (default)")
    daily = parser.add_argument_group("daily readings")
    daily.add_argument("--daily", action="store_true", help="form block maxima from dated daily readings")
    daily.add_argument("--date-column", help="date column (default: date)")
    daily.add_argument("--season-months", type=_season_months, metavar="START-END",
                       help="inclusive months, including across New Year (default: 1-12)")
    daily.add_argument("--min-coverage", type=float, metavar="FRACTION",
                       help="minimum fraction of block days present (default: 1)")
    reference = parser.add_argument_group("simulated references")
    reference.add_argument("--shape", type=float, action="append",
                           help="GEV shape to test (repeatable, use --shape=-0.3 for negatives)")
    reference.add_argument("--draws", type=int, default=DRAW_COUNT, help="reference draws per shape")
    reference.add_argument("--seed", type=int, help="replay a fixed reference seed (default: fresh random seed)")
    parser.add_argument("--rounding-quantum", type=float, help=argparse.SUPPRESS)
    parser.add_argument("--reference-location", type=float, help=argparse.SUPPRESS)
    parser.add_argument("--reference-scale", type=float, help=argparse.SUPPRESS)
    parser.add_argument("--rounding-origin", type=float, help=argparse.SUPPRESS)
    args = parser.parse_args(argv)
    try:
        measurement = None
        quantum, location, scale = args.rounding_quantum, args.reference_location, args.reference_scale
        if any(value is not None for value in (quantum, location, scale, args.rounding_origin)):
            if quantum is None or location is None or scale is None:
                raise ValueError("rounded references require --rounding-quantum, --reference-location and --reference-scale")
            origin = args.rounding_origin if args.rounding_origin is not None else 0.0
            measurement = RoundedReference(quantum, location, scale, origin)
        blocks = None
        if args.daily:
            date_column = args.date_column if args.date_column is not None else "date"
            value_column = args.column if args.column is not None else "value"
            season_months = args.season_months or (1, 12)
            min_coverage = args.min_coverage if args.min_coverage is not None else 1.0
            blocks = read_daily_blocks(args.csv, date_column, value_column, season_months, min_coverage)
            retained = [(block.year, block.peak) for block in blocks if block.peak is not None]
            if len(retained) < 4:
                raise ValueError(f"daily CSV retained {len(retained)} of {len(blocks)} blocks at "
                                 f"--min-coverage {min_coverage:g}; the audit requires at least four")
            rows = [peak for _, peak in retained]
        else:
            if any(option is not None for option in (args.date_column, args.season_months, args.min_coverage)):
                raise ValueError("--date-column, --season-months and --min-coverage require --daily")
            rows = read_sample_rows(args.csv, args.column if args.column is not None else "maximum_c")
        report = analyze([row.value for row in rows], args.period or PERIODS, args.shape or SHAPES,
                         draws=args.draws, seed=args.seed, measurement=measurement)
        for period in report["periods"]:
            for model in period["models"]:
                if warnings := _support_warnings(model):
                    model["status"] = "descriptive"
                    model["reason"] = "\n".join(warnings)
        report["record_csv_line"] = rows[report["record_index"]].line
        if blocks is not None:
            year, peak = retained[report["record_index"]]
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
        print(json.dumps(report, indent=2, allow_nan=False) if args.output == "json" else _summary(report, args.csv))
    except (OSError, ValueError, RuntimeError) as error:
        print(f"record-leverage: {error}", file=sys.stderr)
        return 2
    return 0
