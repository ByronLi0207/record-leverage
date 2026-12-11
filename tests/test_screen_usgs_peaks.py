import csv
import os
from pathlib import Path
import subprocess
import sys

import pytest

from record_leverage.cli import main


EXAMPLES = Path(__file__).resolve().parents[1] / "examples"


def screen(source, analysis, exclusions, *qualifiers, options=()):
    qualifier_options = [item for code in qualifiers for item in ("--exclude-qualifier", code)]
    return subprocess.run(
        [sys.executable, str(EXAMPLES / "screen-usgs-peaks.py"), str(source),
         "--analysis-csv", str(analysis), "--exclusions-csv", str(exclusions),
         *qualifier_options, *options],
        env={**os.environ, "PYTHONIOENCODING": "utf-8"}, capture_output=True, encoding="utf-8",
    )


def rows(path):
    with path.open(encoding="utf-8-sig", newline="") as source:
        return list(csv.DictReader(source))


def test_drops_only_the_selected_qualifier_and_preserves_source_fields(tmp_path):
    analysis = tmp_path / "peaks.csv"
    exclusions = tmp_path / "screening-log.csv"
    run = screen(EXAMPLES / "synthetic-usgs-peaks.csv", analysis, exclusions, "maxdailymean")
    assert run.returncode == 0, run.stderr
    assert run.stdout.splitlines()[0] == "Kept 5 peaks and excluded 1."

    kept = rows(analysis)
    assert [row["water_year"] for row in kept] == ["2014", "2016", "2017", "2018", "2019"]
    assert kept[0] == {
        "station_id": "DEMO-0001", "water_year": "2014", "peak_date": "2014-05-02",
        "peak_flow": "1,250", "flow_unit": "ft^3/s", "qualifiers": "",
    }
    assert kept[1]["qualifiers"] == "ESTIMATED"
    assert rows(exclusions) == [{
        "station_id": "DEMO-0001", "water_year": "2015", "peak_date": "2015-09-29",
        "peak_flow": "1060", "flow_unit": "ft^3/s", "qualifiers": "ESTIMATED,MAXDAILYMEAN",
        "source_line": "4", "exclusion_reason": "Excluded qualifier: MAXDAILYMEAN",
    }]


def test_repeated_qualifier_option_logs_all_matching_codes(tmp_path):
    analysis = tmp_path / "peaks.csv"
    exclusions = tmp_path / "screening-log.csv"
    run = screen(EXAMPLES / "synthetic-usgs-peaks.csv", analysis, exclusions, "MAXDAILYMEAN", "ESTIMATED")
    assert run.returncode == 0, run.stderr
    assert [row["water_year"] for row in rows(analysis)] == ["2014", "2017", "2018", "2019"]
    assert [row["exclusion_reason"] for row in rows(exclusions)] == [
        "Excluded qualifier: ESTIMATED, MAXDAILYMEAN", "Excluded qualifier: ESTIMATED",
    ]


def test_keep_all_qualifiers_writes_header_only_log_with_source_lines(tmp_path):
    source = EXAMPLES / "synthetic-usgs-peaks.csv"
    analysis = tmp_path / "peaks.csv"
    exclusions = tmp_path / "screening-log.csv"
    run = screen(source, analysis, exclusions, options=("--keep-all-qualifiers", "--include-source-lines"))
    assert run.returncode == 0, run.stderr
    assert run.stdout.splitlines()[0] == "Kept 6 peaks and excluded 0."
    assert [(row["water_year"], row["qualifiers"], row["source_line"]) for row in rows(analysis)] == [
        ("2014", "", "3"), ("2015", "ESTIMATED,MAXDAILYMEAN", "4"), ("2016", "ESTIMATED", "5"),
        ("2017", "", "7"), ("2018", "", "2"), ("2019", "", "8"),
    ]
    assert exclusions.read_text(encoding="utf-8-sig").splitlines() == [
        "station_id,water_year,peak_date,peak_flow,flow_unit,qualifiers,source_line,exclusion_reason",
    ]


def test_keep_all_qualifiers_preserves_bom_crlf_source_lines_and_water_year_cutoff(tmp_path, capsys):
    source = tmp_path / "raw.csv"
    source.write_bytes(
        ("\r\nmonitoring_location_id,parameter_code,water_year,time,value,unit_of_measure,qualifier\r\n"
         "00004-\u00e9,00060,2025,2025-02-04,\"1,250.5\",ft^3/s,\"ESTIMATED,EVENT\"\r\n"
         "00004-\u00e9,00060,2026,2026-01-04,1600,ft^3/s,\r\n").encode("utf-8-sig")
    )
    analysis = tmp_path / "peaks.csv"
    exclusions = tmp_path / "screening-log.csv"
    run = screen(source, analysis, exclusions, options=(
        "--keep-all-qualifiers", "--include-source-lines", "--through-water-year", "2025",
    ))
    assert run.returncode == 0, run.stderr
    row, = rows(analysis)
    assert (row["station_id"], row["qualifiers"], row["peak_flow"], row["source_line"]) == (
        "00004-\u00e9", "ESTIMATED,EVENT", "1,250.5", "3",
    )
    assert rows(exclusions) == []
    coverage = tmp_path / "coverage.csv"
    assert main([str(analysis), "--exclusions-csv", str(exclusions), "--source", "Reviewed discharge",
                 "--snapshot", source.name, "--model", "gumbel", "--period", "20",
                 "--min-change-pct", "10", "--review-coverage", str(coverage)]) == 0
    assert "Wrote 1 coverage row" in capsys.readouterr().out
    receipt, = rows(coverage)
    assert (receipt["Station ID"], receipt["Peaks kept"], receipt["Review status"]) == (
        "00004-\u00e9", "1", "Unavailable",
    )


@pytest.mark.parametrize(("qualifiers", "options", "diagnostic"), [
    ((), (), "one of the arguments --exclude-qualifier --keep-all-qualifiers is required"),
    (("ESTIMATED",), ("--keep-all-qualifiers",), "not allowed with argument --exclude-qualifier"),
    ((), ("--keep-all-qualifiers",), "column 'value': keep one copy"),
])
def test_keep_all_qualifiers_rejects_conflicting_policy_or_headers(
    tmp_path, qualifiers, options, diagnostic,
):
    source = tmp_path / "raw.csv"
    source.write_text("monitoring_location_id,parameter_code,water_year,time,value,unit_of_measure,qualifier,Value\n"
                      "00004,00060,2025,2025-01-03,1300,ft^3/s,,5000\n", encoding="utf-8")
    analysis = tmp_path / "peaks.csv"
    exclusions = tmp_path / "screening-log.csv"
    analysis.write_bytes(b"previous analysis\n")
    exclusions.write_bytes(b"previous exclusions\n")
    run = screen(source, analysis, exclusions, *qualifiers, options=options)
    assert run.returncode == 2
    assert diagnostic in run.stderr
    assert (analysis.read_bytes(), exclusions.read_bytes()) == (b"previous analysis\n", b"previous exclusions\n")


def test_accepts_case_and_spaces_in_headers_and_reports_wrong_parameter(tmp_path):
    source = tmp_path / "raw.csv"
    source.write_text(
        "\n Monitoring_Location_ID , PARAMETER_CODE ,unit_of_measure,Value,Time,Water_Year,Qualifier\n"
        "DEMO-0002,00065,ft,200,2019-02-05,2019,\n",
        encoding="utf-8-sig",
    )
    analysis = tmp_path / "peaks.csv"
    exclusions = tmp_path / "screening-log.csv"
    run = screen(source, analysis, exclusions, "MAXDAILYMEAN")
    assert run.returncode == 2
    assert "raw.csv: line 3, column 'parameter_code'" in run.stderr
    assert "download discharge with parameter_code=00060" in run.stderr
    assert not analysis.exists()
    assert not exclusions.exists()


def test_water_year_cutoff_and_original_lines_survive_screening(tmp_path):
    source = tmp_path / "raw.csv"
    source.write_text(
        "\n Monitoring_Location_ID , PARAMETER_CODE ,unit_of_measure,Value,Time,Water_Year,Qualifier\n"
        'DEMO-0002,00060,ft^3/s,"1,250",3/6/2025,2025,\n'
        "DEMO-0002,00060,ft^3/s,2280,2026-01-09,2026,HISTORIC\n"
        "\n"
        "DEMO-0002,00060,ft^3/s,1370,2024-02-04,2024,HISTORIC\n"
        "DEMO-0002,00060,ft^3/s,1100,2023/3/7,2023,\n",
        encoding="utf-8-sig",
    )
    analysis = tmp_path / "peaks.csv"
    exclusions = tmp_path / "screening-log.csv"
    run = screen(source, analysis, exclusions, "HISTORIC",
                 options=("--through-water-year", "2025", "--include-source-lines"))
    assert run.returncode == 0, run.stderr
    assert run.stdout.splitlines()[0] == "Kept 2 peaks and excluded 1."
    assert [(row["water_year"], row["peak_date"], row["peak_flow"], row["source_line"])
            for row in rows(analysis)] == [
        ("2023", "2023/3/7", "1100", "7"), ("2025", "3/6/2025", "1,250", "3"),
    ]
    assert [(row["water_year"], row["source_line"], row["exclusion_reason"])
            for row in rows(exclusions)] == [("2024", "6", "Excluded qualifier: HISTORIC")]


def test_water_year_window_keeps_endpoints_and_original_source_lines(tmp_path):
    source = tmp_path / "raw.csv"
    source.write_text(
        "monitoring_location_id,parameter_code,water_year,time,value,unit_of_measure,qualifier\n"
        "DEMO-0001,00060,2026,2025-10-02,2400,ft^3/s,MAXDAILYMEAN\n"
        "DEMO-0001,00060,1995,1995-04-03,2000,ft^3/s,HISTORIC\n"
        "DEMO-0001,00060,2025,2024-11-05,1800,ft^3/s,\n"
        "DEMO-0001,00060,1996,1996-03-02,1300,ft^3/s,\n"
        "DEMO-0001,00060,2024,2024-03-04,1700,ft^3/s,MAXDAILYMEAN\n",
        encoding="utf-8",
    )
    analysis = tmp_path / "peaks.csv"
    exclusions = tmp_path / "screening-log.csv"
    run = screen(source, analysis, exclusions, "MAXDAILYMEAN", "HISTORIC", options=(
        "--from-water-year", "1996", "--through-water-year", "2025", "--include-source-lines",
    ))
    assert run.returncode == 0, run.stderr
    assert run.stdout.splitlines()[0] == "Kept 2 peaks and excluded 1."
    assert [(row["water_year"], row["source_line"]) for row in rows(analysis)] == [
        ("1996", "5"), ("2025", "4"),
    ]
    assert [(row["water_year"], row["source_line"], row["exclusion_reason"])
            for row in rows(exclusions)] == [("2024", "6", "Excluded qualifier: MAXDAILYMEAN")]


@pytest.mark.parametrize(("end_options", "expected_years"), [
    (("--through-water-year", "2025"), ["2025"]),
    ((), ["2025", "2026"]),
])
def test_water_year_window_preserves_bom_crlf_and_raw_record_line(tmp_path, end_options, expected_years):
    source = tmp_path / "raw.csv"
    source.write_bytes(
        ("\r\nmonitoring_location_id,parameter_code,water_year,time,value,unit_of_measure,qualifier\r\n"
         '00004-\u00e9,00060,2024,2024-02-03,900,ft^3/s,"ESTIMATED,\r\nMAXDAILYMEAN"\r\n'
         '00004-\u00e9,00060,2025,2024-10-20,"1,250.5",ft^3/s,\r\n'
         "00004-\u00e9,00060,2026,2026-04-01,1500,ft^3/s,\r\n").encode("utf-8-sig")
    )
    analysis = tmp_path / "peaks.csv"
    exclusions = tmp_path / "screening-log.csv"
    run = screen(source, analysis, exclusions, "MAXDAILYMEAN", options=(
        "--from-water-year", "2025", "--include-source-lines", *end_options,
    ))
    assert run.returncode == 0, run.stderr
    retained = rows(analysis)
    assert [row["water_year"] for row in retained] == expected_years
    peak = retained[0]
    assert (peak["station_id"], peak["peak_date"], peak["peak_flow"], peak["source_line"]) == (
        "00004-\u00e9", "2024-10-20", "1,250.5", "5",
    )
    assert rows(exclusions) == []


@pytest.mark.parametrize("year", ["", '"2,025"'])
def test_water_year_window_rejects_blank_or_grouped_year_cell(tmp_path, year):
    source = tmp_path / "raw.csv"
    source.write_text(
        "monitoring_location_id,parameter_code,water_year,time,value,unit_of_measure,qualifier\n"
        f"DEMO-0001,00060,{year},2025-04-01,1800,ft^3/s,\n",
        encoding="utf-8",
    )
    analysis = tmp_path / "peaks.csv"
    exclusions = tmp_path / "screening-log.csv"
    analysis.write_bytes(b"previous peaks\n")
    exclusions.write_bytes(b"previous exclusions\n")
    run = screen(source, analysis, exclusions, "MAXDAILYMEAN", options=("--from-water-year", "1996"))
    assert run.returncode == 2
    assert "line 2, column 'water_year': enter a year such as 2019" in run.stderr
    assert analysis.read_bytes() == b"previous peaks\n"
    assert exclusions.read_bytes() == b"previous exclusions\n"


@pytest.mark.parametrize(("options", "message"), [
    (("--from-water-year", "0"), "--from-water-year must be a year from 1 to 9999"),
    (("--from-water-year", "10000"), "--from-water-year must be a year from 1 to 9999"),
    (("--from-water-year", "2026", "--through-water-year", "2025"),
     "--from-water-year must be no later than --through-water-year"),
])
def test_water_year_window_rejects_invalid_options_without_writing(tmp_path, options, message):
    source = EXAMPLES / "synthetic-usgs-peaks.csv"
    analysis = tmp_path / "peaks.csv"
    exclusions = tmp_path / "screening-log.csv"
    run = screen(source, analysis, exclusions, "MAXDAILYMEAN", options=options)
    assert run.returncode == 2
    assert message in run.stderr
    assert not analysis.exists()
    assert not exclusions.exists()


def test_rejects_out_of_range_cutoff(tmp_path):
    analysis = tmp_path / "peaks.csv"
    exclusions = tmp_path / "screening-log.csv"
    run = screen(EXAMPLES / "synthetic-usgs-peaks.csv", analysis, exclusions, "HISTORIC",
                 options=("--through-water-year", "10000"))
    assert run.returncode == 2
    assert "--through-water-year must be a year from 1 to 9999" in run.stderr
    assert not analysis.exists()
    assert not exclusions.exists()


def test_reports_bad_csv_encoding(tmp_path):
    source = tmp_path / "raw.csv"
    source.write_bytes(b"\xef\xbb\xbf\xff")
    analysis = tmp_path / "peaks.csv"
    exclusions = tmp_path / "screening-log.csv"
    run = screen(source, analysis, exclusions, "HISTORIC")
    assert run.returncode == 2
    assert "raw.csv: invalid UTF-8. Save the CSV as UTF-8 and retry." in run.stderr
    assert not analysis.exists()
    assert not exclusions.exists()


def test_missing_exclusions_directory_preserves_existing_analysis(tmp_path):
    analysis = tmp_path / "peaks.csv"
    analysis.write_text("old analysis\n", encoding="utf-8")
    exclusions = tmp_path / "missing" / "screening-log.csv"
    run = screen(EXAMPLES / "synthetic-usgs-peaks.csv", analysis, exclusions, "MAXDAILYMEAN")
    assert run.returncode == 2
    assert "missing" in run.stderr
    assert analysis.read_text(encoding="utf-8") == "old analysis\n"


@pytest.mark.parametrize("link", ["hardlink", "symlink"])
def test_output_alias_cannot_overwrite_input(tmp_path, link):
    source = tmp_path / "raw.csv"
    raw = (EXAMPLES / "synthetic-usgs-peaks.csv").read_bytes()
    source.write_bytes(raw)
    analysis = tmp_path / "peaks.csv"
    if link == "hardlink":
        analysis.hardlink_to(source)
    else:
        analysis.symlink_to(source)
    exclusions = tmp_path / "screening-log.csv"
    run = screen(source, analysis, exclusions, "MAXDAILYMEAN")
    assert run.returncode == 2
    assert source.read_bytes() == raw
    assert not exclusions.exists()
