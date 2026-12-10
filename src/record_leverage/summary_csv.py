"""Write one handoff row per station, return period and model."""

from __future__ import annotations

from collections.abc import Sequence
import csv
from pathlib import Path
from tempfile import NamedTemporaryFile


_COLUMNS = (
    "station", "source_file", "peak_column", "sample_start_year", "sample_end_year",
    "block_count", "missing_years", "record_value", "record_year", "record_date",
    "record_csv_line", "return_period", "model", "return_level_with_record",
    "return_level_without_record", "difference", "support_with_record",
    "support_without_record", "fit_status", "reference_proportion",
)

_REFERENCE_KEYS = {"gumbel-lmom": "gumbel_p", "gev-lmom": "gev_grid_max_p"}
_SUPPORT_TEXT = {True: "true", False: "false", None: "unavailable"}


def format_missing_years(years: Sequence[int], separator: str) -> str:
    """Render consecutive gaps as ranges."""
    ranges = []
    index = 0
    while index < len(years):
        first = last = years[index]
        index += 1
        while index < len(years) and years[index] == last + 1:
            last = years[index]
            index += 1
        ranges.append(str(first) if first == last else f"{first}-{last}")
    return separator.join(ranges)


def write_summary_csv(path: Path, source: Path, column: str, reports: Sequence[dict]) -> int:
    """Write the table atomically once every station has been analyzed."""
    if path.is_symlink():
        raise ValueError(f"{path}: --summary-csv points to a symlink. Choose a regular output file.")
    path = path.parent.resolve() / path.name
    if path.exists() and (not path.is_file() or path.samefile(source)):
        raise ValueError(f"{path}: choose a regular --summary-csv file separate from the input CSV.")
    temporary = None
    count = 0
    try:
        with NamedTemporaryFile(mode="w", dir=path.parent, newline="", encoding="utf-8", delete=False) as stream:
            temporary = Path(stream.name)
            writer = csv.writer(stream)
            writer.writerow(_COLUMNS)
            for report in reports:
                metadata = (
                    report["station"], source.name, column.strip(), report["sample_start_year"],
                    report["sample_end_year"], report["n"], format_missing_years(report["missing_years"], ";"),
                    report["record_value"], report.get("record_year"), report.get("record_date"),
                    report["record_csv_line"],
                )
                for period in report["periods"]:
                    for model in period["models"]:
                        writer.writerow((
                            *metadata, period["period"], model["id"], model["before"], model["after"],
                            model["delta"], _SUPPORT_TEXT[model["support_ok"]],
                            _SUPPORT_TEXT[model["withheld_support_ok"]], model["status"],
                            period["calibration"][_REFERENCE_KEYS[model["id"]]],
                        ))
                        count += 1
        temporary.replace(path)
    finally:
        if temporary is not None:
            temporary.unlink(missing_ok=True)
    return count
