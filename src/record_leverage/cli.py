"""Command-line entry point for the Record Leverage audit."""

from __future__ import annotations

import argparse
from collections.abc import Sequence
import json
from pathlib import Path
import re
import sys

from .audit import DRAW_COUNT, PERIODS, SHAPES, RoundedReference, analyze
from .daily import read_daily_blocks
from .data import read_sample_rows


def _summary(report: dict) -> str:
    """Describe the report in a few lines of text."""
    lines = []
    block_unit = "block"
    source = f"line {report['record_csv_line']} of the file"
    if daily := report.get("daily"):
        block_unit = "year"
        start, end = daily["season_months"]
        blocks = daily["blocks"]
        lines.append(f"Daily coverage: {report['n']} of {len(blocks)} blocks retained "
                     f"(months {start}-{end}, minimum {daily['min_coverage']:g}).")
        for block in blocks:
            if not block["included"]:
                lines.append(f"  Excluded block {block['year']}: "
                             f"{block['observed_days']}/{block['expected_days']} days present.")
        source += f", {report['record_date']}, block {report['record_block_year']}"
    lines.append(f"{report['n']} block maxima. The record is {report['record_value']:g} ({source}).")
    for period in report["periods"]:
        lines.append(f"{period['period']:g}-{block_unit} return level, with the record and without it:")
        for model in period["models"]:
            if model["status"] != "ok":
                lines.append(f"  {model['label']}: not fitted ({model['reason']})")
                continue
            note = ""
            if not model["support_ok"]:
                if model["parameters_before"]["shape"] > 0:
                    note = "  [fitted lower limit is above the smallest observation]"
                else:
                    note = "  [fitted upper limit is below the record]"
            before, after, delta = model["before"], model["after"], model["delta"]
            magnitude = max(abs(before), abs(after), abs(delta))
            number_format = ".2e" if 0 < magnitude < 0.005 or magnitude >= 1e12 else ".2f"
            lines.append(f"  {model['label']}: {before:{number_format}} and {after:{number_format}}, "
                         f"change {delta:+{number_format}}{note}")
        calibration = period.get("calibration")
        if calibration:
            ranks = [rank for rank in calibration["gev_grid_p"] if rank is not None]
            shapes = calibration["grid_shapes"]
            lines.append("  Share of simulated series of this length with a change at least as large:")
            gumbel = "not computed" if calibration["gumbel_p"] is None else f"{calibration['gumbel_p']:.4f}"
            gev = (f"{min(ranks):.4f} to {max(ranks):.4f} over shapes {min(shapes):g} to {max(shapes):g}"
                   if ranks else "not computed")
            lines.append(f"    Gumbel reference {gumbel}; GEV references {gev}")
    return "\n".join(lines)


def _season_months(value: str) -> tuple[int, int]:
    match = re.fullmatch(r"(0?[1-9]|1[0-2])-(0?[1-9]|1[0-2])", value)
    if not match:
        raise argparse.ArgumentTypeError("use START-END with months from 1 to 12, for example 12-2")
    return int(match[1]), int(match[2])


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("csv", type=Path, help="CSV with ordered block maxima, or daily readings with --daily")
    parser.add_argument("--column", help="numeric column name (default: maximum_c, or value with --daily)")
    parser.add_argument("--daily", action="store_true", help="form block maxima from dated daily readings")
    parser.add_argument("--date-column", help="date column with --daily (default: date)")
    parser.add_argument("--season-months", type=_season_months, metavar="START-END",
                        help="inclusive months with --daily, including across New Year (default: 1-12)")
    parser.add_argument("--min-coverage", type=float, metavar="FRACTION",
                        help="minimum fraction of block days present with --daily (default: 1)")
    parser.add_argument("--period", type=float, action="append", help="return period (repeatable)")
    parser.add_argument("--shape", type=float, action="append",
                        help="generate at this GEV shape (repeatable, use --shape=-0.3 for negatives)")
    parser.add_argument("--draws", type=int, default=DRAW_COUNT, help="reference draws per shape")
    parser.add_argument("--seed", type=int, help="replay a fixed reference seed (default: a fresh random seed)")
    parser.add_argument("--show-mismatched", action="store_true",
                        help="show a deliberately mismatched reference rank as a demonstration only")
    parser.add_argument("--rounding-quantum", type=float, help="measurement step for a rounded reference")
    parser.add_argument("--reference-location", type=float, help="known latent location for a rounded reference")
    parser.add_argument("--reference-scale", type=float, help="known latent scale for a rounded reference")
    parser.add_argument("--rounding-origin", type=float, help="measurement grid origin (default: 0)")
    parser.add_argument("--text", action="store_true", help="print a short summary instead of JSON")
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
                         draws=args.draws, seed=args.seed, include_mismatched=args.show_mismatched,
                         measurement=measurement)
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
        print(_summary(report) if args.text else json.dumps(report, indent=2, allow_nan=False))
    except (OSError, ValueError, RuntimeError) as error:
        print(f"record-leverage: {error}", file=sys.stderr)
        return 2
    return 0
