"""Exercise annual handoffs that include a local screening log."""

import csv
from itertools import combinations
from math import log, log1p
from pathlib import Path
from statistics import mean

import pytest

from record_leverage.cli import main


LOG_HEADER = (" Station_ID , WATER_YEAR , Peak_date , Peak_FLOW , Flow_Unit , "
              "QUALIFIERS , Source_Line , Exclusion_Reason \n")
EARLY = '0009,2017,5/6/2017,"4,400",ft^3/s,MAXDAILYMEAN,11,Excluded qualifier: MAXDAILYMEAN\n'
LATE = '0010,2025,2025-07-12,"2,850",ft^3/s,ESTIMATED,42,Outside the review window\n'
OTHER = '0099,2016,,1800,ft^3/s,DAYUNKNOWN,59,Day unknown | check source\n'


@pytest.fixture
def screened_inputs(tmp_path):
    peaks, log_file = tmp_path / "peaks.csv", tmp_path / "screening.csv"
    peaks.write_text(
        "\n station ID , WATER YEAR , Peak Date , Peak Flow (cfs) , QUALIFIERS \n"
        '0009,2018,5/4/2018,"1,100",\n'
        '0009,2019,2019/5/1,"1,400",\n\n'
        '0009,2020,2020-04-22,"1,300",\n'
        '0009,2021,04/11/2021,"4,100","UNKNOWNREGULATION, ESTIMATED"\n'
        '0009,2022,2022-04-28,"1,950",\n'
        '0010,2019,2019-06-01,400,\n'
        '0010,2020,2020-06-01,500,\n'
        '0010,2021,2021-06-01,410,\n'
        '0010,2022,2022-06-01,610,\n',
        encoding="utf-8-sig",
    )
    log_file.write_text("\n" + LOG_HEADER + EARLY + "\n" + LATE + OTHER, encoding="utf-8-sig")
    args = [str(peaks), "--column", "peak flow (cfs)", "--station-column", "station ID",
            "--year-column", "water year", "--date-column", "peak date", "--period", "100",
            "--draws", "19", "--seed", "17", "--shape", "0.1", "--units", "cfs",
            "--source", "Synthetic screening export", "--exclusions-csv", str(log_file)]
    return peaks, log_file, args


def _read_csv(path):
    assert path.read_bytes().startswith(b"\xef\xbb\xbf")
    with path.open(newline="", encoding="utf-8-sig") as stream:
        return list(csv.DictReader(stream))


def test_screened_markdown_shows_the_record_qualifier_and_all_exclusions(tmp_path, capsys, screened_inputs):
    peaks, log_file, args = screened_inputs
    target = tmp_path / "review.md"
    assert main([*args, "--handoff", str(target)]) == 0
    conclusion, location = capsys.readouterr().out.splitlines()
    assert conclusion.startswith("Largest percent change by magnitude is ")
    assert location.startswith("Wrote 4 handoff rows and 3 exclusions to ")
    assert Path(location.split(" to ", 1)[1].removesuffix(".")) == target
    report = target.read_text(encoding="utf-8")
    assert report.count(log_file.name) == 1
    assert f"Source Synthetic screening export · Input {peaks.name}" in report
    assert (
        "Replay with peak column peak flow (cfs), station column station ID, "
        "year column water year, date column peak date."
    ) in report
    assert "Record Leverage version " in report
    assert "19 draws per shape and GEV shapes 0.1. Continuous reference. Fixed seed 17." in report
    assert "| 0009 | 100 | Gumbel |" in report
    assert "OK means both fits passed the support check." in report
    assert "stationary, independent blocks" in report
    assert "Regulation or diversion affected this peak to an unknown degree." in report
    record = next(line for line in report.splitlines() if line.startswith("- 0009 "))
    assert "2021-04-11, CSV line 7. Qualifier UNKNOWNREGULATION, ESTIMATED." in record
    excluded = report.split("Excluded peaks", 1)[1]
    assert "Why excluded" in excluded
    assert "Source CSV line" in excluded
    assert "Excluded peak values are in ft^3/s." in excluded
    redundant = next(line for line in excluded.splitlines() if line.startswith("| 0009 |"))
    assert "MAXDAILYMEAN" in redundant and "Excluded qualifier:" not in redundant
    for station, year, reason in (
        ("0010", "2025", "Outside the review window"),
        ("0099", "2016", r"Day unknown \| check source"),
    ):
        row = next(line for line in excluded.splitlines() if line.startswith(f"| {station} |"))
        assert year in row and reason in row


def test_screened_markdown_formats_exclusion_dates_as_iso(tmp_path, screened_inputs):
    _, log_file, args = screened_inputs
    year_first = LATE.replace("0010,2025,2025-07-12", "0011,2025,2025/7/1")
    partial = OTHER.replace("0099,2016,,", "0098,2016,2016-03,")
    log_file.write_text(LOG_HEADER + EARLY + LATE + year_first + OTHER + partial, encoding="utf-8-sig")

    target = tmp_path / "review.md"
    assert main([*args, "--handoff", str(target)]) == 0
    excluded = target.read_text(encoding="utf-8").split("Excluded peaks", 1)[1]
    assert "| 0009 | 2017 | 2017-05-06 |" in excluded
    assert "| 0010 | 2025 | 2025-07-12 |" in excluded
    assert "| 0011 | 2025 | 2025-07-01 |" in excluded
    assert "| 0099 | 2016 | — |" in excluded
    assert "| 0098 | 2016 | 2016-03 |" in excluded


@pytest.mark.parametrize(("qualifiers", "has_reason"), [
    ('"MAXDAILYMEAN, greaterthan"', False),
    ('"MAXDAILYMEAN, GREATERTHAN, ESTIMATED"', True),
])
def test_markdown_shows_the_trigger_only_if_it_differs_from_the_flags(
    tmp_path, screened_inputs, qualifiers, has_reason,
):
    _, log_file, args = screened_inputs
    log_file.write_text(
        LOG_HEADER + f'0009,2017,5/6/2017,"4,400",ft^3/s,{qualifiers},11,'
        '"Excluded qualifier: GREATERTHAN, MAXDAILYMEAN"\n',
        encoding="utf-8-sig",
    )
    target = tmp_path / "review.md"
    assert main([*args, "--handoff", str(target)]) == 0
    excluded = target.read_text(encoding="utf-8").split("Excluded peaks", 1)[1]
    assert ("Why excluded" in excluded) is has_reason
    assert ("Excluded qualifier: GREATERTHAN, MAXDAILYMEAN" in excluded) is has_reason


def test_screened_csv_preserves_rows_and_matches_an_independent_fit(tmp_path, screened_inputs):
    peaks, _, args = screened_inputs
    target = tmp_path / "review.csv"
    assert main([*args, "--handoff", str(target)]) == 0
    rows = _read_csv(target)
    comparisons = [row for row in rows if row["Row type"] == "Comparison"]
    exclusions = [row for row in rows if row["Row type"] == "Excluded peak"]
    assert len(rows) == len(comparisons) + len(exclusions) == 7
    assert len(comparisons) == 4
    assert all(any(row[column] for row in rows) for column in rows[0])
    assert not {"Replay settings", "CSV line", "Peak units"}.intersection(rows[0])
    assert all(row["Data source"] == "Synthetic screening export" for row in rows)
    assert all(row["Units"] == "cfs" and row["Input file"] == peaks.name for row in comparisons)
    assert all(row["Units"] == "ft^3/s" and row["Input file"] == "" for row in exclusions)
    assert all(row["Source CSV line"] == "" for row in comparisons)
    assert all(row["Record CSV line"] == "" for row in exclusions)
    assert rows[0]["Seed"] == "17" and all(row["Seed"] == "" for row in rows[1:])
    assert [(row["Station"], row["Water year"], row["Peak date"], float(row["Peak"]), row["Qualifier"],
             row["Source CSV line"], row["Reason"]) for row in exclusions] == [
        ("0009", "2017", "5/6/2017", 4400, "MAXDAILYMEAN", "11", "Excluded qualifier: MAXDAILYMEAN"),
        ("0010", "2025", "2025-07-12", 2850, "ESTIMATED", "42", "Outside the review window"),
        ("0099", "2016", "", 1800, "DAYUNKNOWN", "59", "Day unknown | check source"),
    ]

    row = next(row for row in comparisons if row["Station"] == "0009" and row["Model"].startswith("Gumbel"))
    assert (row["Water year"], row["Peak date"], float(row["Peak"]), row["Record CSV line"], row["Qualifier"]) == (
        "2021", "2021-04-11", 4100, "7", "UNKNOWNREGULATION, ESTIMATED",
    )

    def gumbel_q100(values):
        # Half the mean pairwise difference is the unbiased sample L-scale.
        l_scale = mean(abs(a - b) for a, b in combinations(values, 2)) / 2
        scale = l_scale / log(2)
        return mean(values) + scale * (-log(-log1p(-0.01)) - 0.5772156649015329)

    base = [1100, 1400, 1300, 1950]
    full, removed = gumbel_q100([*base, 4100]), gumbel_q100(base)
    assert float(row["With record"]) == pytest.approx(full)
    assert float(row["Without record"]) == pytest.approx(removed)
    assert float(row["Change (%)"]) == pytest.approx(100 * (full - removed) / removed)


def test_screened_csv_labels_mixed_exclusion_units(tmp_path, screened_inputs):
    _, log_file, args = screened_inputs
    log_file.write_text(LOG_HEADER + EARLY + LATE.replace("ft^3/s", "m^3/s"), encoding="utf-8-sig")
    target = tmp_path / "review.csv"
    assert main([*args, "--handoff", str(target)]) == 0
    rows = _read_csv(target)
    assert [row["Units"] for row in rows if row["Row type"] == "Excluded peak"] == ["ft^3/s", "m^3/s"]


def test_screened_csv_with_no_exclusions_omits_empty_columns(tmp_path, screened_inputs):
    peaks, log_file, args = screened_inputs
    input_text = peaks.read_text(encoding="utf-8-sig").replace('"UNKNOWNREGULATION, ESTIMATED"', "")
    peaks.write_text(input_text, encoding="utf-8-sig")
    log_file.write_text(LOG_HEADER + "\n", encoding="utf-8-sig")
    target = tmp_path / "review.csv"
    assert main([*args, "--handoff", str(target)]) == 0
    rows = _read_csv(target)
    assert len(rows) == 4
    assert all(row["Row type"] == "Comparison" for row in rows)
    assert not {"Reason", "Qualifier", "Source CSV line"}.intersection(rows[0])
    assert all(row["Units"] == "cfs" and row["Record CSV line"] for row in rows)


def test_empty_log_keeps_the_record_qualifier_in_markdown(tmp_path, screened_inputs):
    _, log_file, args = screened_inputs
    log_file.write_text(LOG_HEADER, encoding="utf-8-sig")
    target = tmp_path / "review.md"
    assert main([*args, "--handoff", str(target)]) == 0
    report = target.read_text(encoding="utf-8")
    assert "No peaks were excluded." in report
    assert "Qualifier UNKNOWNREGULATION, ESTIMATED." in report
    assert "Regulation or diversion affected this peak to an unknown degree." in report


def test_screened_handoff_reports_a_missing_qualifier_column(tmp_path, capsys, screened_inputs):
    peaks, _, args = screened_inputs
    input_text = peaks.read_text(encoding="utf-8-sig").replace("QUALIFIERS", "FLAG")
    peaks.write_text(input_text, encoding="utf-8-sig")
    target = tmp_path / "review.md"
    assert main([*args, "--handoff", str(target)]) == 2
    error = capsys.readouterr().err
    assert str(peaks) in error and "line 2" in error and "qualifiers" in error.casefold()
    assert not target.exists()


def test_screened_handoff_reports_a_missing_log_header(tmp_path, capsys, screened_inputs):
    _, log_file, args = screened_inputs
    log_file.write_text("\n" + LOG_HEADER.replace("Source_Line", "Source"), encoding="utf-8-sig")
    target = tmp_path / "review.md"
    assert main([*args, "--handoff", str(target)]) == 2
    error = capsys.readouterr().err
    assert str(log_file) in error and "line 2" in error and "'source_line'" in error
    assert not target.exists()


@pytest.mark.parametrize("missing_option", ["--station-column", "--year-column"])
def test_screened_handoff_requires_station_and_water_year_keys(tmp_path, capsys, screened_inputs, missing_option):
    _, _, args = screened_inputs
    index = args.index(missing_option)
    del args[index:index + 2]
    target = tmp_path / "review.md"
    assert main([*args, "--handoff", str(target)]) == 2
    error = capsys.readouterr().err
    assert "--exclusions-csv" in error and missing_option in error
    assert not target.exists()


def test_screening_log_requires_handoff(capsys, screened_inputs):
    peaks, log_file, _ = screened_inputs
    assert main([str(peaks), "--exclusions-csv", str(log_file)]) == 2
    assert "--exclusions-csv" in capsys.readouterr().err


@pytest.mark.parametrize(("old", "bad", "column"), [
    ("Outside the review window", "", "exclusion_reason"),
    ('"2,850"', '"28,50"', "peak_flow"),
    (",42,", ",zero,", "source_line"),
])
def test_bad_screening_log_keeps_the_previous_report(tmp_path, capsys, screened_inputs, old, bad, column):
    _, log_file, args = screened_inputs
    log_file.write_text(LOG_HEADER + EARLY + "\n" + LATE.replace(old, bad), encoding="utf-8-sig")
    target = tmp_path / "review.md"
    target.write_text("Previous report\n", encoding="utf-8")
    assert main([*args, "--handoff", str(target)]) == 2
    error = capsys.readouterr().err
    assert str(log_file) in error and "line 4" in error and column in error.casefold()
    assert target.read_text(encoding="utf-8") == "Previous report\n"


def test_screened_handoff_cannot_overwrite_the_screening_log(capsys, screened_inputs):
    _, log_file, args = screened_inputs
    original = log_file.read_bytes()
    assert main([*args, "--handoff", str(log_file)]) == 2
    assert str(log_file) in capsys.readouterr().err
    assert log_file.read_bytes() == original
