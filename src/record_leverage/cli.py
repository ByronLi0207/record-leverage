"""Command-line entry point for the Record Leverage audit."""

from __future__ import annotations

import argparse
from collections.abc import Sequence
import json
from pathlib import Path
import sys

from .audit import DRAW_COUNT, PERIODS, SHAPES, analyze
from .data import read_sample_rows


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
    args = parser.parse_args(argv)
    try:
        rows = read_sample_rows(args.csv, args.column)
        report = analyze([row.value for row in rows], args.period or PERIODS, args.shape or SHAPES,
                         draws=args.draws, seed=args.seed, include_mismatched=args.show_mismatched)
        report["record_csv_line"] = rows[report["record_index"]].line
        print(json.dumps(report, indent=2, allow_nan=False))
    except (OSError, ValueError, RuntimeError) as error:
        print(f"record-leverage: {error}", file=sys.stderr)
        return 2
    return 0
