"""Split a USGS discharge peaks export by analyst-selected qualifiers."""

import argparse
import csv
from itertools import combinations
from pathlib import Path
from tempfile import TemporaryDirectory


SOURCE_FIELDS = ("monitoring_location_id", "water_year", "time", "value", "unit_of_measure", "qualifier")
ANALYSIS_FIELDS = ("station_id", "water_year", "peak_date", "peak_flow", "flow_unit", "qualifiers")


def screened_rows(reader, exclude, through_water_year, *, from_water_year=None):
    header = next((row for row in reader if any(cell.strip() for cell in row)), [])
    names = [name.strip().casefold() for name in header]
    for name in (*SOURCE_FIELDS, "parameter_code"):
        if names.count(name) != 1:
            raise ValueError(f"line {reader.line_num or 1}, column {name!r}: keep one copy of this USGS header")
    fields = [names.index(name) for name in SOURCE_FIELDS]
    parameter = names.index("parameter_code")
    first_year = from_water_year if from_water_year is not None else 1
    last_year = through_water_year if through_water_year is not None else 9999
    kept, excluded = [], []
    line = reader.line_num + 1
    for row in reader:
        record_line, line = line, reader.line_num + 1
        if not any(cell.strip() for cell in row):
            continue
        if len(row) != len(header):
            column = names[len(row)] if len(row) < len(header) else str(len(header) + 1)
            raise ValueError(f"line {record_line}, column {column!r}: match the header width and quote values with commas")
        if row[parameter].strip() != "00060":
            raise ValueError(f"line {record_line}, column 'parameter_code': download discharge with parameter_code=00060")
        values = tuple(row[index] for index in fields)
        year = values[1].strip()
        if not (year.isascii() and year.isdecimal() and 1 <= len(year) <= 4 and int(year) > 0):
            raise ValueError(f"line {record_line}, column 'water_year': enter a year such as 2019")
        if not first_year <= int(year) <= last_year:
            continue
        codes = {code.strip().upper() for code in values[-1].split(",")}
        matched = sorted(codes & exclude)
        source_row = (*values, record_line)
        if matched:
            excluded.append((*source_row, "Excluded qualifier: " + ", ".join(matched)))
        else:
            kept.append(source_row)
    kept.sort(key=lambda row: (row[0].strip(), int(row[1])))
    return kept, excluded


def write_csv(path, fields, rows):
    with path.open("w", encoding="utf-8-sig", newline="") as output:
        writer = csv.writer(output)
        writer.writerow(fields)
        writer.writerows(rows)


def write_outputs(analysis, exclusions, kept, excluded, *, include_source_lines):
    analysis_fields = ANALYSIS_FIELDS
    if include_source_lines:
        analysis_fields = (*ANALYSIS_FIELDS, "source_line")
    else:
        kept = (row[:-1] for row in kept)
    with TemporaryDirectory(dir=analysis.parent) as analysis_dir:
        with TemporaryDirectory(dir=exclusions.parent) as exclusions_dir:
            staged_analysis = Path(analysis_dir) / analysis.name
            staged_exclusions = Path(exclusions_dir) / exclusions.name
            write_csv(staged_analysis, analysis_fields, kept)
            write_csv(staged_exclusions, (*ANALYSIS_FIELDS, "source_line", "exclusion_reason"), excluded)
            staged_analysis.replace(analysis)
            staged_exclusions.replace(exclusions)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input", type=Path, help="Raw USGS /peaks discharge CSV")
    qualifiers = parser.add_mutually_exclusive_group(required=True)
    qualifiers.add_argument("--exclude-qualifier", action="append",
                            help="Drop rows with this USGS qualifier. Repeat to add codes.")
    qualifiers.add_argument("--keep-all-qualifiers", action="store_true",
                            help="Keep rows regardless of qualifier, with a header-only exclusions CSV.")
    parser.add_argument("--from-water-year", type=int, metavar="YEAR",
                        help="Keep only water years from YEAR onward before screening qualifiers.")
    parser.add_argument("--through-water-year", type=int, metavar="YEAR",
                        help="Keep only water years up to and including YEAR before screening qualifiers.")
    parser.add_argument("--include-source-lines", action="store_true",
                        help="Include the original CSV line in the analysis CSV as well as the exclusions.")
    parser.add_argument("--analysis-csv", type=Path, required=True)
    parser.add_argument("--exclusions-csv", type=Path, required=True)
    args = parser.parse_args()
    for option, year in (("--from-water-year", args.from_water_year),
                         ("--through-water-year", args.through_water_year)):
        if year is not None and not 1 <= year <= 9999:
            parser.error(f"{option} must be a year from 1 to 9999, such as 2025.")
    if (args.from_water_year is not None and args.through_water_year is not None
            and args.from_water_year > args.through_water_year):
        parser.error("--from-water-year must be no later than --through-water-year.")
    exclude = {code.strip().upper() for code in (args.exclude_qualifier or ())}
    if any(not code or "," in code for code in exclude):
        parser.error("Enter one code per --exclude-qualifier, such as MAXDAILYMEAN.")
    outputs = (args.analysis_csv, args.exclusions_csv)
    try:
        for path in outputs:
            if path.is_symlink() or (path.exists() and not path.is_file()):
                parser.error(f"{path}: choose a regular CSV file path, without a symbolic link.")
        paths = (args.input, *outputs)
        same_file = any(a.exists() and b.exists() and a.samefile(b) for a, b in combinations(paths, 2))
        if same_file or len({path.resolve() for path in paths}) != len(paths):
            parser.error("Choose different paths for the input and each output.")
        with args.input.open(encoding="utf-8-sig", newline="") as source:
            reader = csv.reader(source, strict=True)
            try:
                kept, excluded = screened_rows(
                    reader, exclude, args.through_water_year, from_water_year=args.from_water_year,
                )
            except csv.Error as error:
                raise ValueError(f"line {reader.line_num}: {error}. Check CSV quotes and commas.") from error
        write_outputs(*outputs, kept, excluded, include_source_lines=args.include_source_lines)
    except UnicodeDecodeError:
        parser.error(f"{args.input}: invalid UTF-8. Save the CSV as UTF-8 and retry.")
    except ValueError as error:
        parser.error(f"{args.input}: {error}")
    except OSError as error:
        parser.error(str(error))
    print(f"Kept {len(kept)} peaks and excluded {len(excluded)}.")
    print(f"Wrote analysis to {args.analysis_csv} and exclusions to {args.exclusions_csv}.")


if __name__ == "__main__":
    main()
