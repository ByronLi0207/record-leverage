import csv
import gzip
from datetime import date, timedelta
from pathlib import Path

import pytest

from record_leverage.data import read_sample, summer_maxima, verify_station_member, write_maxima


def station_rows(*, missing: tuple[int, ...] = (), duplicate: bool = False) -> bytes:
    first = date(2020, 6, 1)
    rows = ["#Unit: °C, Missing: -99.9"]
    for i in range(92):
        day = first + timedelta(days=i)
        value = -99.9 if i in missing else (30.0 if i in (3, 5) else 20.0)
        flag = "E" if i == 3 else ""
        rows.append(f" {day.year}  {day.month:2d}  {day.day:2d}{value:9.1f}{flag:<5s}{'':24s}REG1234")
    if duplicate:
        rows.append(rows[1])
    return ("\n".join(rows) + "\n").encode("utf-8")


def test_maximum_is_earliest_equal_reading_and_keeps_estimation_flag() -> None:
    row, = summer_maxima(station_rows(), 2020, 2020)
    assert (row.year, row.available_days, row.estimated_days) == (2020, 92, 1)
    assert (row.maximum_c, row.maximum_date, row.maximum_flag) == (30.0, date(2020, 6, 4), "E")


def test_incomplete_summer_remains_in_audit_but_has_no_peak() -> None:
    missing, absent = summer_maxima(station_rows(missing=(1,)), 2020, 2021)
    assert (missing.available_days, absent.available_days) == (91, 0)
    assert not missing.complete_summer and not absent.complete_summer
    assert missing.maximum_c is None and absent.maximum_date is None


def test_partial_peaks_are_opt_in_and_preserve_completeness_flags() -> None:
    partial, absent = summer_maxima(
        station_rows(missing=(1, 3)), 2020, 2021, keep_partial_maxima=True
    )
    assert (partial.available_days, partial.maximum_c, partial.maximum_date) == (
        90, 30.0, date(2020, 6, 6)
    )
    assert not partial.complete_summer
    assert (absent.available_days, absent.maximum_c) == (0, None)
    assert not absent.complete_summer


def test_duplicate_and_missing_marker_fail_with_context() -> None:
    with pytest.raises(ValueError, match="duplicate.*2020-06-01"):
        summer_maxima(station_rows(duplicate=True), 2020, 2020)
    with pytest.raises(ValueError, match="missing-value marker"):
        summer_maxima(b"# header only", 2020, 2020)


def test_frozen_source_is_hash_checked() -> None:
    root = Path(__file__).resolve().parents[1]
    source = root / "data" / "kamloops-tmax.txt.gz"
    raw = verify_station_member(source, root / "data" / "provenance.json")
    assert raw == gzip.decompress(source.read_bytes())
    rows = summer_maxima(raw, 1951, 2023)
    included = [row for row in rows if row.complete_summer]
    assert len(included) == 70
    assert [row.year for row in rows if not row.complete_summer] == [2019, 2020, 2022]
    assert max(included, key=lambda row: row.maximum_c).maximum_c == 47.3


def test_annual_csv_roundtrip_and_bad_values(tmp_path: Path) -> None:
    output = tmp_path / "maxima.csv"
    write_maxima(output, summer_maxima(station_rows(), 2020, 2021))
    assert read_sample(output, "maximum_c") == [30.0]
    with output.open(encoding="utf-8") as stream:
        assert len(list(csv.DictReader(stream))) == 2
    output.write_text("peak\n2\nnan\n", encoding="utf-8")
    with pytest.raises(ValueError, match="CSV line 3, column 'peak': expected a finite number"):
        read_sample(output, "peak")


def test_short_csv_row_cannot_bypass_declared_completeness(tmp_path: Path) -> None:
    output = tmp_path / "maxima.csv"
    output.write_text("peak,complete_summer\n24,FALSE\n28,TRUE\n100\n", encoding="utf-8")
    with pytest.raises(ValueError, match="CSV line 4, column 'complete_summer': enter TRUE or FALSE"):
        read_sample(output, "peak")

    output.write_text("peak\n24\n28\n100\n", encoding="utf-8")
    assert read_sample(output, "peak") == [24.0, 28.0, 100.0]


@pytest.mark.parametrize("duplicated", ["complete_summer", "peak"])
def test_duplicate_headers_cannot_replace_the_record(tmp_path: Path, duplicated: str) -> None:
    output = tmp_path / "maxima.csv"
    maximum = "45,TRUE,FALSE" if duplicated == "complete_summer" else "45,TRUE,30"
    filler = "TRUE" if duplicated == "complete_summer" else "32"
    output.write_text(f"peak,complete_summer,{duplicated}\n32,TRUE,{filler}\n{maximum}\n")
    with pytest.raises(ValueError, match=f"duplicate header {duplicated!r}"):
        read_sample(output, "peak")


def test_unclosed_quote_fails_instead_of_swallowing_record(tmp_path: Path, capsys) -> None:
    from record_leverage.cli import main

    sample = tmp_path / "maxima.csv"
    sample.write_text('peak,note\n4,a\n5,b\n6,c\n8,"unclosed\n50,record\n')
    with pytest.raises(ValueError, match="malformed CSV record starting on line 5"):
        read_sample(sample, "peak")
    assert main([str(sample), "--column", "peak", "--draws", "19", "--seed", "2"]) == 2
    output = capsys.readouterr()
    assert output.out == ""
    assert "malformed CSV record starting on line 5" in output.err
    assert "close quoted fields" in output.err.lower()


def test_cli_requires_a_complete_rounding_model(tmp_path: Path, capsys) -> None:
    import json

    from record_leverage.cli import main

    sample = tmp_path / "maxima.csv"
    sample.write_text("maximum_c\n0.05\n0.15\n0.25\n0.45\n0.75\n1.05\n")
    args = [str(sample), "--draws", "19", "--seed", "2", "--rounding-quantum", "0.1"]
    assert main(args) == 2
    assert "require --rounding-quantum" in capsys.readouterr().err
    assert main([*args, "--reference-location", "0.4", "--reference-scale", "0.3",
                 "--rounding-origin", "0.05", "--json"]) == 0
    result = json.loads(capsys.readouterr().out)
    assert result["reference_measurement"] == {
        "kind": "nearest", "quantum": 0.1, "location": 0.4, "scale": 0.3, "origin": 0.05,
    }


@pytest.mark.parametrize(("content", "line"), [
    ("year,peak\n2018,45.1\n2019,45.9\n2020,46.4\n2021,47,3\n2022,47.1\n", 5),
    ("peak\n2\n3\n4\n6,8\n6,9\n", 5),
    ("peak,complete_summer\n4,FALSE,extra\n1,TRUE\n2,TRUE\n3,TRUE\n5,TRUE\n", 2),
])
def test_extra_fields_fail_instead_of_truncating_the_record(tmp_path: Path, capsys, content: str, line: int) -> None:
    from record_leverage.cli import main

    sample = tmp_path / "maxima.csv"
    sample.write_text(content)
    args = [str(sample), "--column", "peak", "--period", "50", "--draws", "19", "--seed", "2"]
    assert main(args) == 2
    output = capsys.readouterr()
    assert output.out == ""
    assert f"CSV line {line}, column" in output.err
    assert "unexpected field" in output.err


def test_block_csv_audits_an_export_with_spaced_headers_and_grouped_peaks(tmp_path: Path, capsys) -> None:
    import json

    from record_leverage.cli import main

    sample = tmp_path / "flows.csv"
    sample.write_bytes((
        "\r\n  Maximum_C  , Complete_Summer ,notes\r\n"
        "1000, true,checked\r\n,,\r\n"
        '"1,130.25",TRUE,checked\r\n'
        "9999,FALSE,excluded\r\n"
        "1160,true,checked\r\n"
        '"1,345.75",TRUE,"reviewed\r\nrecord"\r\n'
    ).encode("utf-8-sig"))
    assert main([str(sample), "--period", "50", "--draws", "19", "--seed", "2", "--json"]) == 0
    output = capsys.readouterr()
    assert output.err == ""
    report = json.loads(output.out)
    assert (report["n"], report["record_index"], report["record_value"], report["record_csv_line"]) == (
        4, 3, 1345.75, 8,
    )


def test_block_csv_accepts_thousands_separators(tmp_path: Path) -> None:
    sample = tmp_path / "flows.csv"
    sample.write_text(
        'maximum_c\n"1,250"\n"12,480"\n"123,456"\n"1,250.5"\n"-1,250.5"\n"+12,480"\n"1,000,005"\n',
    )
    assert read_sample(sample, "maximum_c") == [1250, 12480, 123456, 1250.5, -1250.5, 12480, 1000005]


@pytest.mark.parametrize(("content", "diagnostics"), [
    ("\nyear,other\n2020,1130\n", ("line 2", "column", "maximum_c", "does not contain", "--column")),
    ("year,maximum_c, MAXIMUM_C \n2020,1130,9000\n", ("line 1", "column 3", "duplicate", "rename")),
    ("year,maximum_c\n2020,1,130\n", ("line 2", "column 3", "quote", '"1,500"')),
    ("year,maximum_c\n2020\n", ("line 2", "column 'maximum_c'", "missing", "enter")),
    ("maximum_c,complete_summer\n1000,true\n,true\n", ("line 3", "column 'maximum_c'", "missing", "enter")),
    ("maximum_c,complete_summer\n1000,yes\n", ("line 2", "column 'complete_summer'", "true or false")),
    ('maximum_c\n"1,30"\n', ("line 2", "column 'maximum_c'", "grouping", "quote")),
    ("maximum_c\nN/A\n", ("line 2", "column 'maximum_c'", "finite number")),
])
def test_block_csv_errors_explain_what_to_correct(
    tmp_path: Path, capsys, content: str, diagnostics: tuple[str, ...],
) -> None:
    from record_leverage.cli import main

    sample = tmp_path / "invalid.csv"
    sample.write_text(content)
    assert main([str(sample)]) == 2
    output = capsys.readouterr()
    assert output.out == ""
    assert len(output.err.splitlines()) == 1
    for fragment in diagnostics:
        assert fragment in output.err.lower()


def test_missing_annual_peak_explains_how_to_leave_a_year_gap(tmp_path: Path, capsys) -> None:
    import json

    from record_leverage.cli import main

    source = tmp_path / "annual.csv"
    observed = "water_year,peak\n2019,15\n2021,22\n2022,29\n2023,44\n"
    source.write_text(observed.replace("2019,15\n", "2019,15\n2020,\n"), encoding="utf-8")
    args = [str(source), "--column", "peak", "--year-column", "water_year",
            "--period", "50", "--draws", "19", "--seed", "2", "--json"]

    assert main(args) == 2
    error = capsys.readouterr().err
    assert f"{source.as_posix()}: CSV line 3, column 'peak'" in error.replace("\\", "/")
    assert "drop this row" in error
    assert "--year-column to report gaps" in error

    source.write_text(observed, encoding="utf-8")
    assert main(args) == 0
    report = json.loads(capsys.readouterr().out)
    assert report["missing_years"] == [2020]
    assert report["n"] == 4


@pytest.mark.parametrize("number", [
    "0,125", "0,845", "-0,845", "+000,845", "0,845e0", "01,250", "0,125.5", "0,125,500",
    "1,2", "1,25", "12,34,567", "1,2500",
])
def test_block_csv_rejects_invalid_thousands_grouping(tmp_path: Path, capsys, number: str) -> None:
    from record_leverage.cli import main

    source = tmp_path / "comma.csv"
    source.write_text(f'peak_m\n"{number}"\n0.773\n0.899\n0.803\n0.972\n')
    assert main([str(source), "--column", "peak_m", "--period", "50", "--draws", "99", "--seed", "17"]) == 2
    output = capsys.readouterr()
    assert output.out == ""
    assert f"{source}: CSV line 2, column 'peak_m'" in output.err
    assert f"invalid thousands grouping in {number!r}" in output.err
    assert "decimal point" in output.err


@pytest.mark.parametrize("peak_date", ["2023-05-01", "2023-05-22"])
def test_annual_dates_increase_in_block_year_order(tmp_path: Path, capsys, peak_date: str) -> None:
    from record_leverage.cli import main

    source = tmp_path / "backward.csv"
    source.write_text(
        "station,water_year,peak_m3s,peak_date\n"
        f"NORTH-FORK,2024,1684,{peak_date}\n"
        "NORTH-FORK,2023,889,2023-05-22\n"
        "NORTH-FORK,2021,718,2021-05-19\n"
        "NORTH-FORK,2022,1288,2022-06-15\n",
    )
    target = tmp_path / "backward.out"
    args = [str(source), "--column", "peak_m3s", "--station-column", "station",
            "--year-column", "water_year", "--date-column", "peak_date", "--period", "50",
            "--draws", "99", "--seed", "17", "--summary-csv", str(target)]
    assert main(args) == 2
    output = capsys.readouterr()
    assert output.out == ""
    assert f"{source}: CSV line 2, column 'peak_date'" in output.err
    assert f"{peak_date} for block-ending year 2024" in output.err
    assert "2023-05-22 for block-ending year 2023 (line 3)" in output.err
    assert "Check the peak dates and block-ending years in column 'water_year'." in output.err
    assert not target.exists()


@pytest.mark.parametrize("number", ["9007199254740993", "9.007199254740993e15", '"9,007,199,254,740,993"'])
def test_block_csv_rejects_large_peaks_rounded_by_float(tmp_path: Path, capsys, number: str) -> None:
    from record_leverage.cli import main

    source = tmp_path / "big.csv"
    source.write_text(f"maximum_c\n9007199254740988\n9007199254740990\n9007199254740992\n{number}\n")
    assert main([str(source), "--period", "50", "--draws", "99", "--seed", "17"]) == 2
    output = capsys.readouterr()
    assert output.out == ""
    assert f"{source}: CSV line 5, column 'maximum_c'" in output.err
    assert "cannot be represented exactly as a floating-point number" in output.err
    assert "subtract a common offset exactly before exporting" in output.err
