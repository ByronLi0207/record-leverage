"""Check the screened peak review list through the command line."""

import csv
from collections import defaultdict
from datetime import date, datetime
from importlib.metadata import version
from itertools import combinations
import json
from math import log, log1p
import os
from pathlib import Path
from statistics import mean
import subprocess
import sys

from lmoments3 import distr
import pytest

from record_leverage.cli import main


EXAMPLES = Path(__file__).resolve().parents[1] / "examples"
SOURCE = "Synthetic USGS-style discharge peaks"
SNAPSHOT = "synthetic-usgs-monthly-export.csv"
COLUMNS = (
    "Station ID", "Water year", "Peak date", "Record flow", "Return level with record",
    "Return level without record", "Change (%)", "Fit status", "Units", "Data source", "Original snapshot", "Model",
    "Return period (years)", "Review threshold (%)",
)
LOG_HEADER = (
    " Station_ID , WATER_YEAR , Peak_date , Peak_FLOW , Flow_Unit , QUALIFIERS , Source_Line , Exclusion_Reason \n"
)
PEAK_HEADER = " Station_ID , WATER_YEAR , Peak_date , Peak_FLOW , Flow_Unit , QUALIFIERS \n"
ROSTER_HEADER = " Station_ID , Station_NAME , EXPECTED_START_WY , expected_end_wy \n"
COVERAGE_SETTINGS = ("Original snapshot", "Units", "Model", "Return period (years)", "Review threshold (%)")


def _args(peaks, log, output, *, model="gev", threshold="15", option="--review-list"):
    return [
        str(peaks), "--exclusions-csv", str(log), "--source", SOURCE, "--snapshot", SNAPSHOT,
        "--model", model, "--period", "100", "--min-change-pct", threshold, option, str(output),
    ]


def _csv(path):
    with path.open(encoding="utf-8-sig", newline="") as stream:
        reader = csv.DictReader(stream)
        return tuple(reader.fieldnames), list(reader)


def _review_csv(path):
    assert path.read_bytes().startswith(b"\xef\xbb\xbf")
    return _csv(path)


def _date(stamp):
    if "/" in stamp:
        pattern = "%Y/%m/%d" if len(stamp.split("/", 1)[0]) == 4 else "%m/%d/%Y"
        return datetime.strptime(stamp, pattern).date().isoformat()
    return date.fromisoformat(stamp).isoformat()


def _review_levels(distribution, values):
    ordered = sorted(values)
    with_record = distribution.ppf(0.99, **distribution.lmom_fit(ordered))
    without_record = distribution.ppf(0.99, **distribution.lmom_fit(ordered[:-1]))
    return with_record, without_record, 100 * (with_record - without_record) / without_record


def _assert_location(stdout, path):
    location = stdout.splitlines()[-1]
    assert location.startswith("Wrote")
    assert location.replace("\\", "/").endswith(f" to {path.as_posix()}.")


def test_monthly_review_matches_independent_gev_fits_and_raw_records(tmp_path, capsys):
    raw = EXAMPLES / SNAPSHOT
    peaks = EXAMPLES / "synthetic-usgs-monthly-peaks.csv"
    log = EXAMPLES / "synthetic-usgs-monthly-exclusions.csv"
    output = tmp_path / "review.csv"
    _, screened = _csv(peaks)
    groups = defaultdict(list)
    for row in screened:
        groups[row["station_id"]].append(row)
    expected = []
    for station, readings in groups.items():
        values = [float(row["peak_flow"].replace(",", "")) for row in readings]
        full, withheld, change = _review_levels(distr.gev, values)
        if abs(change) >= 15:
            expected.append((station, readings[values.index(max(values))], full, withheld, change))
    expected.sort(key=lambda row: (-abs(row[-1]), row[0]))
    assert 1 < len(expected) < len(groups)

    assert main(_args(peaks, log, output, model="GEV")) == 0
    stdout = capsys.readouterr().out
    assert "15%" in stdout.splitlines()[0]
    _assert_location(stdout, output)
    fields, rows = _review_csv(output)
    assert fields == (*COLUMNS[:4], "Original CSV line", "Record qualifiers", *COLUMNS[4:])
    assert [row["Station ID"] for row in rows] == [item[0] for item in expected]
    assert all(any(row[column] for row in rows) for column in fields)

    raw_lines = raw.read_text(encoding="utf-8-sig").splitlines()
    raw_fields, _ = _csv(raw)
    raw_fields = [name.strip().casefold() for name in raw_fields]
    for row, (station, record, full, withheld, change) in zip(rows, expected, strict=True):
        assert row["Water year"] == record["water_year"].strip()
        assert row["Peak date"] == _date(record["peak_date"].strip())
        assert row["Data source"] == SOURCE and row["Original snapshot"] == raw.name
        assert row["Units"] == record["flow_unit"].strip()
        assert row["Model"] == "GEV"
        assert float(row["Return period (years)"]) == 100
        assert float(row["Review threshold (%)"]) == 15
        assert float(row["Return level with record"]) == pytest.approx(full, rel=5e-6)
        assert float(row["Return level without record"]) == pytest.approx(withheld, rel=5e-6)
        assert float(row["Change (%)"]) == pytest.approx(change, rel=5e-6)
        assert row["Fit status"] == "Support check passed"
        original_line = raw_lines[int(row["Original CSV line"]) - 1]
        original = dict(zip(raw_fields, next(csv.reader([original_line])), strict=True))
        assert original["monitoring_location_id"].strip() == station
        assert original["water_year"].strip() == row["Water year"]
        assert _date(original["time"].strip()) == row["Peak date"]
        assert float(original["value"].replace(",", "")) == float(row["Record flow"])
        assert row["Record qualifiers"] == original["qualifier"].strip() == record["qualifiers"].strip()


@pytest.fixture
def old_screened_pair(tmp_path):
    peaks = tmp_path / "peaks.csv"
    log = tmp_path / "exclusions.csv"
    peaks.write_text(
        "\n" + PEAK_HEADER
        + '0007,2020,4/9/2020,"1,250",ft^3/s,\n'
        + "0007,2021,2021/4/8,1430,ft^3/s,\n\n"
        + "0007,2022,2022-04-07,1710,ft^3/s,\n"
        + '0007,2023,04/06/2023,"3,200.5",ft^3/s,ESTIMATED\n',
        encoding="utf-8-sig",
    )
    log.write_text("\n" + LOG_HEADER, encoding="utf-8-sig")
    return peaks, log


@pytest.mark.parametrize("name", ["review.csv", "r\u00e9view.csv"])
def test_legacy_csv_reads_under_c_locale_without_source_line_header(tmp_path, old_screened_pair, name):
    output = tmp_path / name
    peaks, log = old_screened_pair
    result = subprocess.run(
        [sys.executable, "-c", "from record_leverage.cli import main; raise SystemExit(main())",
         *_args(peaks.name, log.name, output.name, model="gumbel")],
        cwd=tmp_path,
        env={**os.environ, "LC_ALL": "C", "PYTHONUTF8": "0", "PYTHONCOERCECLOCALE": "0"},
        capture_output=True, encoding="utf-8",
    )
    assert result.returncode == 0, result.stderr
    if name.isascii():
        _assert_location(result.stdout, Path(output.name))
    else:
        assert result.stdout.splitlines()[-1].startswith("Wrote 1 review row to ")
    fields, rows = _review_csv(output)
    assert fields == (*COLUMNS[:4], "Record qualifiers", *COLUMNS[4:])
    row, = rows
    assert (row["Station ID"], row["Water year"], row["Peak date"], float(row["Record flow"])) == (
        "0007", "2023", "2023-04-06", 3200.5,
    )
    assert row["Record qualifiers"] == "ESTIMATED"
    full, withheld, change = _review_levels(distr.gum, [1250, 1430, 1710, 3200.5])
    assert float(row["Return level with record"]) == pytest.approx(full, rel=5e-6)
    assert float(row["Return level without record"]) == pytest.approx(withheld, rel=5e-6)
    assert float(row["Change (%)"]) == pytest.approx(change, rel=5e-6)


@pytest.mark.parametrize("qualifiers", ["ESTIMATED,PROVISIONAL", ""])
def test_review_markdown_shows_record_qualifiers_and_keeps_run_metadata_above_table(
    tmp_path, old_screened_pair, qualifiers,
):
    peaks, log = old_screened_pair
    contents = peaks.read_text(encoding="utf-8-sig")
    peaks.write_text(contents.replace("ESTIMATED", f'"{qualifiers}"'), encoding="utf-8-sig")
    output = tmp_path / "review.md"
    assert main(_args(peaks, log, output, model="gumbel")) == 0
    report = output.read_text(encoding="utf-8")
    for metadata in (SOURCE, SNAPSHOT, "ft^3/s", "Gumbel", "100", "15%"):
        assert metadata in report.split("| Station ID |", 1)[0]
    table = [line for line in report.splitlines() if line.startswith("| ")]
    assert len(table) == 3
    fields = (*COLUMNS[:4], "Record qualifiers", *COLUMNS[4:8])
    assert table[0] == "| " + " | ".join(fields) + " |"
    assert table[2].startswith(f"| 0007 | 2023 | 2023-04-06 | 3200.5 | {qualifiers} |")
    assert not output.with_suffix(".csv").exists()

    csv_output = tmp_path / "review.csv"
    assert main(_args(peaks, log, csv_output, model="gumbel")) == 0
    csv_fields, (row,) = _review_csv(csv_output)
    if qualifiers:
        assert csv_fields == (*COLUMNS[:4], "Record qualifiers", *COLUMNS[4:])
        assert row["Record qualifiers"] == qualifiers
    else:
        assert csv_fields == COLUMNS


def test_review_keeps_signed_changes_orders_by_magnitude_and_reports_unavailable(tmp_path, capsys):
    peaks = tmp_path / "mixed-peaks.csv"
    log = tmp_path / "exclusions.csv"
    output = tmp_path / "review.csv"
    negative_change = [790, 810, 1080, 1170, 2800, 3340, 3450, 3460]
    outside_support = [10, 20, 100, 101, 102, 103, 104, 120]
    data = {"0010": negative_change, "0009": negative_change, "0008": outside_support, "0007": [30] * 8}
    with peaks.open("w", encoding="utf-8", newline="") as stream:
        writer = csv.writer(stream)
        writer.writerow(["station_id", "water_year", "peak_date", "peak_flow", "flow_unit", "qualifiers"])
        for station, flows in data.items():
            writer.writerows((station, year, f"{year}-04-09", flow, "cfs", "")
                             for year, flow in enumerate(flows, start=2010))
    log.write_text(LOG_HEADER, encoding="utf-8")

    assert main(_args(peaks, log, output, threshold="5")) == 0
    _, rows = _review_csv(output)
    assert [row["Station ID"] for row in rows] == ["0009", "0010", "0008"]
    assert float(rows[0]["Change (%)"]) == pytest.approx(_review_levels(distr.gev, negative_change)[-1], rel=5e-6)
    assert float(rows[-1]["Change (%)"]) == pytest.approx(_review_levels(distr.gev, outside_support)[-1], rel=5e-6)
    assert rows[-1]["Fit status"] == "Descriptive only"
    assert "0007" in capsys.readouterr().out

    coverage = tmp_path / "coverage.csv"
    assert main(_args(peaks, log, coverage, threshold="5", option="--review-coverage")) == 0
    _, rows = _review_csv(coverage)
    assert {row["Station ID"]: row["Review status"] for row in rows} == {
        "0007": "Unavailable", "0008": "Review (descriptive only)", "0009": "Review", "0010": "Review",
    }
    assert float(rows[-1]["Change (%)"]) < 0


def test_review_above_all_changes_writes_only_the_csv_header(tmp_path, capsys, old_screened_pair):
    output = tmp_path / "empty.csv"
    assert main(_args(*old_screened_pair, output, model="gumbel", threshold="1000")) == 0
    assert _review_csv(output) == (COLUMNS, [])
    assert "1000%" in capsys.readouterr().out.splitlines()[0]


@pytest.mark.parametrize(("option", "value"), [
    ("--snapshot", ""),
    ("--period", "1"),
    ("--period", "inf"),
    ("--min-change-pct", "-1"),
    ("--min-change-pct", "nan"),
])
def test_review_rejects_missing_provenance_and_invalid_parameters(tmp_path, capsys, old_screened_pair, option, value):
    output = tmp_path / "review.csv"
    args = _args(*old_screened_pair, output, model="gumbel")
    args[args.index(option) + 1] = value
    assert main(args) == 2
    assert option in capsys.readouterr().err
    assert not output.exists()


@pytest.mark.parametrize(("old", "replacement", "column"), [
    ("3,200.5", "32,00.5", "peak_flow"),
    ("04/06/2023", "04/32/2023", "peak_date"),
    ("ft^3/s,ESTIMATED", "m^3/s,ESTIMATED", "flow_unit"),
])
def test_bad_review_peak_names_file_line_and_column(tmp_path, capsys, old_screened_pair, old, replacement, column):
    peaks, log = old_screened_pair
    peaks.write_text(peaks.read_text(encoding="utf-8-sig").replace(old, replacement), encoding="utf-8-sig")
    output = tmp_path / "review.csv"
    output.write_text("Previous report\n", encoding="utf-8")
    assert main(_args(peaks, log, output, model="gumbel")) == 2
    message = capsys.readouterr().err
    assert str(peaks) in message and "line 7" in message and column in message.casefold()
    assert output.read_text(encoding="utf-8") == "Previous report\n"


def test_review_checks_the_exclusion_log_and_does_not_overwrite_it(tmp_path, capsys, old_screened_pair):
    peaks, log = old_screened_pair
    log.write_text(LOG_HEADER + "0007,2019,04/10/2019,1400,ft^3/s,HISTORIC,x,Historic peak\n",
                   encoding="utf-8-sig")
    assert main(_args(peaks, log, tmp_path / "review.csv", model="gumbel")) == 2
    message = capsys.readouterr().err
    assert str(log) in message and "line 2" in message and "source_line" in message
    original = LOG_HEADER.encode("utf-8-sig")
    log.write_bytes(original)
    assert main(_args(peaks, log, log, model="gumbel")) == 2
    assert str(log) in capsys.readouterr().err
    assert log.read_bytes() == original


@pytest.mark.parametrize(("source_line", "error"), [("9", "same screening run"), ("bad", "positive integer")])
def test_review_rejects_invalid_original_peak_lines(tmp_path, capsys, old_screened_pair, source_line, error):
    peaks, log = old_screened_pair
    text = peaks.read_text(encoding="utf-8-sig").replace(PEAK_HEADER, PEAK_HEADER.rstrip() + ",SOURCE_LINE\n")
    text = text.replace("ESTIMATED\n", f"ESTIMATED,{source_line}\n")
    peaks.write_text(text, encoding="utf-8-sig")
    log.write_text(LOG_HEADER + "0007,2019,04/10/2019,1400,ft^3/s,HISTORIC,9,Historic peak\n",
                   encoding="utf-8-sig")

    output = tmp_path / "review.csv"
    assert main(_args(peaks, log, output, model="gumbel")) == 2
    message = capsys.readouterr().err
    assert str(peaks) in message and "line 7" in message and "source_line" in message and error in message
    assert not output.exists()


def test_coverage_archives_every_station_when_no_station_meets_threshold(tmp_path, capsys):
    peaks = EXAMPLES / "synthetic-usgs-monthly-peaks.csv"
    exclusions = EXAMPLES / "synthetic-usgs-monthly-exclusions.csv"
    output = tmp_path / "coverage.md"

    assert main(_args(peaks, exclusions, output, threshold="30", option="--review-coverage")) == 0
    stdout = capsys.readouterr().out
    assert stdout.splitlines()[0] == "0 of 3 screened stations meet the 30% review threshold (GEV, 100 years)."
    _assert_location(stdout, output)
    report = output.read_text(encoding="utf-8")
    context, table = report.split("| Station ID |", 1)
    for item in (peaks.name, exclusions.name, SNAPSHOT, SOURCE, "ft^3/s", "100 years", "L-moments", "Record Leverage"):
        assert item in context and item not in table
    rows = [line.split(" | ") for line in table.splitlines() if line.startswith("| USGS-DEMO-")]
    assert [row[:4] for row in rows] == [
        ["| USGS-DEMO-001", "34", "None", "1"],
        ["| USGS-DEMO-002", "33", "2007", "1"],
        ["| USGS-DEMO-003", "34", "None", "0"],
    ]
    assert all(row[-1] == "Below threshold |" for row in rows)
    assert not output.with_suffix(".csv").exists()


def test_coverage_csv_includes_exclusion_only_station_and_matches_independent_gumbel_estimate(
    tmp_path, old_screened_pair,
):
    peaks, exclusions = old_screened_pair
    exclusions.write_text(
        LOG_HEADER + '0007,2017,04/09/2017,"1,200",ft^3/s,HISTORIC,12,Historic peak\n'
        + "0003,2023,04/06/2023,888,ft^3/s,MAXDAILYMEAN,13,Daily maximum\n",
        encoding="utf-8-sig",
    )
    output = tmp_path / "coverage.csv"
    result = subprocess.run(
        [sys.executable, "-c", "from record_leverage.cli import main; raise SystemExit(main())",
         *_args(peaks.name, exclusions.name, output.name, model="gumbel", option="--review-coverage")],
        cwd=tmp_path,
        env={**os.environ, "LC_ALL": "C", "PYTHONUTF8": "0", "PYTHONCOERCECLOCALE": "0"},
        capture_output=True, encoding="utf-8",
    )
    assert result.returncode == 0, result.stderr
    assert "1 of 2 screened stations meets the 15% review threshold" in result.stdout.splitlines()[0]
    _assert_location(result.stdout, Path(output.name))
    fields, (excluded, reviewed) = _review_csv(output)
    assert fields == ("Station ID", "Peaks kept", "Missing water years", "Peaks excluded", "Change (%)",
                      "Review status", *COVERAGE_SETTINGS)
    assert [excluded[key] for key in fields[:6]] == ["0003", "0", "Unavailable", "1", "", "Unavailable"]
    assert [reviewed[key] for key in fields[:4]] == ["0007", "4", "None", "1"]
    assert reviewed["Review status"] == "Review"
    for row in (excluded, reviewed):
        assert [row[key] for key in COVERAGE_SETTINGS] == [SNAPSHOT, "ft^3/s", "Gumbel", "100.0", "15.0"]

    # The second sample L-moment is half the mean distance over all unordered pairs.
    def gumbel_level(values):
        scale = mean(abs(left - right) for left, right in combinations(values, 2)) / (2 * log(2))
        return mean(values) + scale * (-log(-log1p(-1 / 100)) - 0.5772156649015329)

    values = [1250, 1430, 1710, 3200.5]
    full, without = gumbel_level(values), gumbel_level(values[:-1])
    assert float(reviewed["Change (%)"]) == pytest.approx(100 * (full - without) / without, rel=1e-9)


@pytest.mark.parametrize("with_roster", [False, True], ids=["screened", "roster"])
def test_coverage_csv_writes_provenance_sidecar(tmp_path, old_screened_pair, with_roster):
    peaks, log = old_screened_pair
    output = tmp_path / "coverage.csv"
    args = _args(peaks, log, output, option="--review-coverage")
    source = "Synthetic Crête Creek export"
    args[args.index("--source") + 1] = source
    expected = {
        "Data source": source,
        "Original snapshot": SNAPSHOT,
        "Screened CSV": peaks.name,
        "Screening log": log.name,
        "Record Leverage version": version("record-leverage"),
    }
    if with_roster:
        roster = tmp_path / "stations.csv"
        roster.write_text(ROSTER_HEADER + "0007,Upper Creek,2020,2023\n", encoding="utf-8-sig")
        args.extend(["--station-roster", str(roster)])
        expected["Station roster"] = roster.name

    assert main(args) == 0
    sidecar = output.with_name("coverage.csv.provenance.json")
    assert json.loads(sidecar.read_text(encoding="utf-8")) == expected


def test_coverage_provenance_directory_conflict_identifies_csv_option(tmp_path, capsys, old_screened_pair):
    output = tmp_path / "coverage.csv"
    sidecar = tmp_path / "coverage.csv.provenance.json"
    sidecar.mkdir()

    assert main(_args(*old_screened_pair, output, option="--review-coverage")) == 2
    error = capsys.readouterr().err.replace("\\", "/")
    assert f"{sidecar.as_posix()}:" in error
    assert f"provenance file for coverage CSV {output.as_posix()}." in error
    assert "Choose a different --review-coverage CSV path" in error
    assert sidecar.is_dir()
    assert not output.exists()


def test_coverage_provenance_sidecar_cannot_overwrite_an_input(tmp_path, capsys, old_screened_pair):
    peaks, log = old_screened_pair
    output = tmp_path / "coverage.csv"
    output.write_text("Previous report\n", encoding="utf-8")
    sidecar = log.rename(tmp_path / "coverage.csv.provenance.json")
    previous_log = sidecar.read_bytes()

    assert main(_args(peaks, sidecar, output, option="--review-coverage")) == 2
    error = capsys.readouterr().err
    assert sidecar.name in error and "separate from the input CSVs" in error
    assert sidecar.read_bytes() == previous_log
    assert output.read_text(encoding="utf-8") == "Previous report\n"


def test_coverage_can_archive_a_run_with_no_retained_peaks(tmp_path, capsys):
    peaks = tmp_path / "peaks.csv"
    peaks.write_text(PEAK_HEADER, encoding="utf-8-sig")
    exclusions = tmp_path / "exclusions.csv"
    exclusions.write_text(LOG_HEADER + "0007,2019,04/10/2019,1400,ft^3/s,HISTORIC,9,Historic peak\n",
                          encoding="utf-8-sig")
    output = tmp_path / "coverage.csv"
    args = _args(peaks, exclusions, output, option="--review-coverage")

    assert main(args) == 0
    stdout = capsys.readouterr().out
    assert "0 of 1 screened stations" in stdout
    assert "0007: no peaks kept" in stdout
    fields, (row,) = _review_csv(output)
    assert "Change (%)" not in fields
    assert [row[key] for key in fields[:5]] == ["0007", "0", "Unavailable", "1", "Unavailable"]
    assert row["Units"] == "ft^3/s"

    previous = output.read_bytes()
    exclusions.write_text(LOG_HEADER, encoding="utf-8-sig")
    assert main(args) == 2
    message = capsys.readouterr().err
    assert str(peaks) in message and str(exclusions) in message and "no stations found" in message
    assert output.read_bytes() == previous


def test_monthly_signoff_reconciles_raw_export_and_matches_independent_gev_fits(tmp_path, capsys):
    raw = EXAMPLES / "synthetic-usgs-signoff-export.csv"
    roster = EXAMPLES / "synthetic-usgs-signoff-stations.csv"
    peaks, log, output = (tmp_path / name for name in ("peaks.csv", "exclusions.csv", "coverage.csv"))
    screened = subprocess.run(
        [sys.executable, str(EXAMPLES / "screen-usgs-peaks.py"), str(raw), "--through-water-year", "2025",
         "--exclude-qualifier", "HISTORIC", "--exclude-qualifier", "MAXDAILYMEAN", "--include-source-lines",
         "--analysis-csv", str(peaks), "--exclusions-csv", str(log)],
        capture_output=True, encoding="utf-8", check=True,
    )
    assert screened.stdout.splitlines()[0] == "Kept 285 peaks and excluded 11."
    args = _args(peaks, log, output, option="--review-coverage")
    args[args.index("--snapshot") + 1] = raw.name
    assert main([*args, "--station-roster", str(roster)]) == 0

    _, expected = _csv(roster)
    _, raw_rows = _csv(raw)
    flows = defaultdict(dict)
    arrivals = defaultdict(set)
    for row in raw_rows:
        station = row["monitoring_location_id"]
        year = int(row["water_year"])
        arrivals[station].add(year)
        if not ({"HISTORIC", "MAXDAILYMEAN"} & set(row["qualifier"].split(","))):
            flows[station][year] = float(row["value"].replace(",", ""))
    missing_total = excluded_total = 0
    for station in expected:
        key = station["station_id"]
        for year in range(int(station["expected_start_wy"]), int(station["expected_end_wy"]) + 1):
            missing_total += year not in arrivals[key]
            excluded_total += year in arrivals[key] and year not in flows[key]

    stdout = capsys.readouterr().out
    assert (missing_total, excluded_total) == (105, 10)
    assert stdout.startswith("Complete coverage at 1 of 8 expected stations. "
                             f"Station-years missing: {missing_total}. "
                             f"Station-years with only excluded records: {excluded_total}.\n")
    assert "4 of 8 expected stations meet the 15%" in stdout
    _assert_location(stdout, output)
    fields, rows = _review_csv(output)
    assert fields == (
        "Station ID", "Station name", "Expected water years", "Peaks kept", "Missing water years",
        "Excluded water years", "Coverage status", "Change (%)", "Review status", *COVERAGE_SETTINGS,
    )
    assert [row["Station ID"] for row in rows] == [station["station_id"] for station in expected]
    assert [row["Station name"] for row in rows] == [station["station_name"] for station in expected]
    assert [row["Missing water years"] for row in rows] == [
        "None", "1976-1977", "2024-2025", "1994-1995, 2007", "1976, 2014, 2025", "None",
        "1976-1987, 1990, 1992-2017, 2020-2025", "1976-2025",
    ]
    assert [row["Excluded water years"] for row in rows] == [
        "None", "None", "None", "None", "1977, 2000, 2024", "1976, 2025", "1988-1989, 1991, 2018-2019", "None",
    ]
    assert [row["Coverage status"] for row in rows] == [
        "Complete", *(["Incomplete"] * 5), "Only excluded records", "No records",
    ]
    for row in rows:
        values = list(flows[row["Station ID"]].values())
        assert int(row["Peaks kept"]) == len(values)
        assert row["Expected water years"] == "1976-2025"
        assert [row[key] for key in COVERAGE_SETTINGS] == [raw.name, "ft^3/s", "GEV", "100.0", "15.0"]
        if not values:
            assert not row["Change (%)"] and row["Review status"] == "Unavailable"
            continue
        expected_change = _review_levels(distr.gev, values)[-1]
        assert float(row["Change (%)"]) == pytest.approx(expected_change, rel=2e-5)
        assert row["Review status"] == ("Review" if abs(expected_change) >= 15 else "Below threshold")
    assert not output.with_suffix(".md").exists()


def test_roster_markdown_uses_each_window_for_counts_and_fits(tmp_path, capsys, old_screened_pair):
    peaks, log = old_screened_pair
    with peaks.open("a", encoding="utf-8") as stream:
        stream.write('0007,2024,2024-04-01,"90,000",ft^3/s,\n'
                     "0088,2020,2020-03-01,800,ft^3/s,\n")
    log.write_text(LOG_HEADER + "0005,2020,2020-04-01,1100,ft^3/s,HISTORIC,9,Historic peak\n"
                   "0005,2020,2020-04-02,1200,ft^3/s,HISTORIC,10,Historic peak\n"
                   "0007,2019,2019-04-01,1400,ft^3/s,HISTORIC,11,Historic peak\n", encoding="utf-8-sig")
    roster = tmp_path / "stations.csv"
    roster.write_text('\n' + ROSTER_HEADER + ' 0007 ,"Upper Creek, Mill Road",2020,2023\n\n'
                      "0005,Lower Creek,2019,2021\n", encoding="utf-8-sig")
    output = tmp_path / "coverage.md"
    args = _args(peaks, log, output, model="gumbel", option="--review-coverage")
    assert main([*args, "--station-roster", str(roster)]) == 0
    stdout = capsys.readouterr().out
    assert "Input rows outside the station roster or expected water years: 3." in stdout
    _assert_location(stdout, output)
    context, table = output.read_text(encoding="utf-8").split("| Station ID |", 1)
    for setting in (roster.name, SNAPSHOT, "ft^3/s", "Gumbel", "100 years", "15%", "Record Leverage"):
        assert setting in context and setting not in table
    first, second = [line.strip("| ").split(" | ") for line in table.splitlines() if line.startswith("| 000")]
    assert first[:7] == ["0007", "Upper Creek, Mill Road", "2020-2023", "4", "None", "None", "Complete"]
    assert float(first[7]) == pytest.approx(_review_levels(distr.gum, [1250, 1430, 1710, 3200.5])[-1], rel=5e-6)
    assert first[8] == "Review"
    assert second == ["0005", "Lower Creek", "2019-2021", "0", "2019, 2021", "2020",
                      "Only excluded records", "—", "Unavailable"]
    assert not output.with_suffix(".csv").exists()


def test_roster_with_no_arrivals_reads_bom_under_c_locale(tmp_path):
    peaks = tmp_path / "peaks.csv"
    log = tmp_path / "exclusions.csv"
    roster = tmp_path / "stations.csv"
    output = tmp_path / "coverage.csv"
    peaks.write_text(PEAK_HEADER, encoding="utf-8-sig")
    log.write_text(LOG_HEADER, encoding="utf-8-sig")
    roster.write_text(ROSTER_HEADER + "0007,Cr\u00e8te Creek,2020,2022\n", encoding="utf-8-sig")
    result = subprocess.run(
        [sys.executable, "-c", "from record_leverage.cli import main; raise SystemExit(main())",
         *_args(peaks.name, log.name, output.name, option="--review-coverage"), "--station-roster", roster.name],
        cwd=tmp_path, capture_output=True, encoding="utf-8", check=True,
        env={**os.environ, "LC_ALL": "C", "PYTHONUTF8": "0", "PYTHONCOERCECLOCALE": "0"},
    )
    assert result.stdout.startswith("Complete coverage at 0 of 1 expected stations.")
    _assert_location(result.stdout, Path(output.name))
    fields, (row,) = _review_csv(output)
    assert "Change (%)" not in fields
    assert all(row.values())
    assert (row["Station ID"], row["Station name"], row["Missing water years"], row["Coverage status"]) == (
        "0007", "Cr\u00e8te Creek", "2020-2022", "No records",
    )


@pytest.mark.parametrize(("data", "line", "column", "fix"), [
    ("", 1, "station_id", "Add a row"),
    ("0007,,2020,2025\n", 2, "station_name", "Enter the station ID and name"),
    ("0007,Upper Creek,2020,20x5\n", 2, "expected_end_wy", "enter a whole water year"),
    ("0007,Upper Creek,2025,2020\n", 2, "expected_end_wy", "Enter the first water year"),
    ("0007,Upper Creek,2020,2025\n\n0007,Lower Creek,2020,2025\n", 4, "station_id", "Keep one roster row"),
])
def test_invalid_roster_reports_file_line_column_and_fix(
    tmp_path, capsys, old_screened_pair, data, line, column, fix,
):
    roster = tmp_path / "stations.csv"
    output = tmp_path / "coverage.csv"
    roster.write_text(ROSTER_HEADER + data, encoding="utf-8-sig")
    output.write_text("Previous report\n", encoding="utf-8")
    args = _args(*old_screened_pair, output, option="--review-coverage")
    assert main([*args, "--station-roster", str(roster)]) == 2
    error = capsys.readouterr().err
    assert str(roster) in error and f"CSV line {line}, column '{column}'" in error and fix in error
    assert output.read_text(encoding="utf-8") == "Previous report\n"


def test_roster_requires_coverage_and_cannot_be_overwritten(tmp_path, capsys, old_screened_pair):
    roster = tmp_path / "stations.csv"
    data = ROSTER_HEADER + "0007,Upper Creek,2020,2025\n"
    roster.write_text(data, encoding="utf-8")
    args = _args(*old_screened_pair, tmp_path / "review.md")
    assert main([*args, "--station-roster", str(roster)]) == 2
    assert "--station-roster requires --review-coverage" in capsys.readouterr().err
    args = _args(*old_screened_pair, roster, option="--review-coverage")
    assert main([*args, "--station-roster", str(roster)]) == 2
    assert "separate from the input CSVs" in capsys.readouterr().err
    assert roster.read_text(encoding="utf-8") == data
