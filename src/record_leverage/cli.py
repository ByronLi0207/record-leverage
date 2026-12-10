"""Command-line entry point for the Record Leverage audit."""

from __future__ import annotations

import argparse
from collections.abc import Sequence
import json
from pathlib import Path
import sys

from .audit import DRAW_COUNT, PERIODS, SHAPES, RoundedReference, analyze
from .data import read_sample_rows


def _summary(report: dict) -> str:
    """Describe the report in a few lines of text."""
    lines = [f"{report['n']} block maxima. The record is {report['record_value']:g} "
             f"(line {report['record_csv_line']} of the file)."]
    for period in report["periods"]:
        lines.append(f"{period['period']:g}-year return level, with the record and without it:")
        for model in period["models"]:
            if model["status"] != "ok":
                lines.append(f"  {model['label']}: not fitted ({model['reason']})")
                continue
            note = "" if model["support_ok"] else "  [fitted upper limit is below the record]"
            lines.append(f"  {model['label']}: {model['before']:.2f} and {model['after']:.2f}, "
                         f"change {model['delta']:+.2f}{note}")
        calibration = period.get("calibration")
        if calibration:
            ranks = calibration["gev_grid_p"]
            lines.append("  Share of simulated series of this length with a change at least as large:")
            gumbel = "not computed" if calibration["gumbel_p"] is None else f"{calibration['gumbel_p']:.4f}"
            lines.append(f"    Gumbel reference {gumbel}; GEV references "
                         f"{min(ranks):.4f} to {max(ranks):.4f} over shapes "
                         f"{min(calibration['grid_shapes']):g} to {max(calibration['grid_shapes']):g}")
    return "\n".join(lines)


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("csv", type=Path, help="one block maximum per row in chronological order")
    parser.add_argument("--column", default="maximum_c", help="maximum column name")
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
        rows = read_sample_rows(args.csv, args.column)
        report = analyze([row.value for row in rows], args.period or PERIODS, args.shape or SHAPES,
                         draws=args.draws, seed=args.seed, include_mismatched=args.show_mismatched,
                         measurement=measurement)
        report["record_csv_line"] = rows[report["record_index"]].line
        print(_summary(report) if args.text else json.dumps(report, indent=2, allow_nan=False))
    except (OSError, ValueError, RuntimeError) as error:
        print(f"record-leverage: {error}", file=sys.stderr)
        return 2
    return 0
