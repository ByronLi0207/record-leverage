import csv
from pathlib import Path
import subprocess
import sys

import pytest


EXAMPLES = Path(__file__).resolve().parents[1] / "examples"


def screen(source, analysis, exclusions, *qualifiers):
    options = [item for code in qualifiers for item in ("--exclude-qualifier", code)]
    return subprocess.run(
        [sys.executable, str(EXAMPLES / "screen-usgs-peaks.py"), str(source),
         "--analysis-csv", str(analysis), "--exclusions-csv", str(exclusions), *options],
        capture_output=True, text=True,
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
