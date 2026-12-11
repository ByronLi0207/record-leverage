import json
import os
from pathlib import Path
import subprocess
import sys

import pytest

from record_leverage.cli import main


_RAIN_HEADER = "Year,Max 24h Rain (mm)"
_RAIN_ROWS = "2020,20\n2021,26\n2022,32\n2023,80\n"
_SETTINGS = ["--period", "100", "--shape", "0", "--draws", "19", "--seed", "17"]


def test_drop_missing_uses_the_selected_peak_column(tmp_path, capsys):
    example = Path(__file__).resolve().parents[1] / "examples" / "annual-rainfall-peaks.csv"
    settings = ["--year-column", "Year", "--period", "100", "--draws", "19", "--seed", "17"]
    args = [str(example), *settings]
    assert main([*args, "--drop-missing"]) == 0
    output = capsys.readouterr()
    assert output.err == ""
    assert "Input columns: peak 'Max 24h Rain (mm)', year 'Year'." in output.out
    assert "Skipped 1 blank peak: year 1993 (CSV line 20)." in output.out
    assert "block 2024 (49 block maxima)" in output.out
    assert "is missing year 1993." in output.out

    assert main(args) == 2
    assert "CSV line 20, column 'Max 24h Rain (mm)': missing peak" in capsys.readouterr().err

    assert main([*args, "--drop-missing", "--details"]) == 0
    result = json.loads(capsys.readouterr().out)
    assert result["input_columns"] == {"peak": "Max 24h Rain (mm)", "year": "Year"}
    assert result["dropped_missing"] == [{"csv_line": 20, "year": 1993}]
    assert result["record_csv_line"] == 51

    source = tmp_path / "competing-peaks.csv"
    source.write_text(
        "Year,MAXIMUM_C,Maximum 24 h Rainfall (mm),Max 24h Rain (mm),complete_summer\n"
        "2018,20,300,500,Pass\n2019,21,310,510,TRUE\n2020,22,320,520,PASS\n"
        "2021,100,900,950,Fail\n2022,24,340,540,TRUE\n2023,,350,550,TRUE\n",
        encoding="utf-8-sig",
    )
    args = [str(source), *settings, "--drop-missing", "--details"]
    assert main(args) == 0
    result = json.loads(capsys.readouterr().out)
    assert result["input_columns"]["peak"] == "MAXIMUM_C"
    assert result["input_columns"]["completeness"] == "complete_summer"
    assert result["record_value"] == 24
    assert result["dropped_missing"] == [{"csv_line": 7, "year": 2023}]

    source.write_text(source.read_text(encoding="utf-8-sig").replace("MAXIMUM_C", "Other"), encoding="utf-8")
    assert main(args) == 2
    assert "multiple rainfall peak columns" in capsys.readouterr().err
    assert main([*args, "--column", "Maximum 24 h Rainfall (mm)"]) == 0
    result = json.loads(capsys.readouterr().out)
    assert result["record_value"] == 350

    source.write_text(source.read_text(encoding="utf-8").replace("2023,,350", "2023,,invalid"), encoding="utf-8")
    assert main([*args, "--column", "Maximum 24 h Rainfall (mm)"]) == 2
    assert "expected a finite number" in capsys.readouterr().err


def test_drop_missing_validates_completeness_before_skipping_a_peak(tmp_path, capsys):
    source = tmp_path / "pending-rainfall.csv"
    source.write_text(
        _RAIN_HEADER + ",Complete_Summer\n"
        + "2020,20,PASS\n2021,26,TRUE\n2022,32,TRUE\n2023,80,PASS\n2024,,PENDING\n",
        encoding="utf-8",
    )
    assert main([str(source), "--drop-missing", *_SETTINGS]) == 2
    output = capsys.readouterr()
    assert output.out == ""
    assert "CSV line 6, column 'Complete_Summer': enter TRUE or FALSE (or PASS or FAIL)" in output.err


def test_drop_missing_does_not_count_rows_already_excluded_by_completeness(tmp_path, capsys):
    source = tmp_path / "screened-rainfall.csv"
    source.write_text(
        _RAIN_HEADER + ",complete_summer\n"
        + "2020,20,PASS\n2021,26,TRUE\n2022,32,TRUE\n2023,80,PASS\n2024,,FAIL\n2025,,PASS\n",
        encoding="utf-8",
    )
    assert main([str(source), "--year-column", "Year", "--drop-missing", "--json", *_SETTINGS]) == 0
    report = json.loads(capsys.readouterr().out)
    assert report["dropped_missing"] == [{"csv_line": 7, "year": 2025}]


def test_drop_missing_rejects_a_station_with_no_retained_peaks(tmp_path, capsys):
    source = tmp_path / "station-rainfall.csv"
    source.write_text(
        "Station," + _RAIN_HEADER + "\n"
        + "LOWER,2020,20\nLOWER,2021,26\nLOWER,2022,32\nLOWER,2023,80\nUPPER,2022,\nUPPER,2023,\n",
        encoding="utf-8",
    )
    target = tmp_path / "summary.csv"
    assert main([
        str(source), "--drop-missing", "--station-column", "Station", "--summary-csv", str(target), *_SETTINGS,
    ]) == 2
    output = capsys.readouterr()
    assert output.out == ""
    assert "CSV line 6, column 'Max 24h Rain (mm)': station 'UPPER' has no retained peaks" in output.err
    assert "at least four" in output.err.lower()
    assert not target.exists()


def test_drop_missing_reports_an_invalid_year_in_a_blank_peak_row(tmp_path, capsys):
    source = tmp_path / "mistyped-year.csv"
    source.write_text(_RAIN_HEADER + "\n" + _RAIN_ROWS + "20X5,\n", encoding="utf-8")
    assert main([str(source), "--year-column", "Year", "--drop-missing", *_SETTINGS]) == 2
    assert "CSV line 6, column 'Year': enter a whole year from 1 to 9999" in capsys.readouterr().err


@pytest.mark.parametrize("option", ["--year-column", "--station-column", "--date-column"])
def test_rainfall_csv_rejects_reusing_the_peak_as_metadata(tmp_path, capsys, option):
    source = tmp_path / "role-collision.csv"
    source.write_text(_RAIN_HEADER + "\n" + _RAIN_ROWS, encoding="utf-8")
    args = [str(source), option, " MAX 24H RAIN (MM) ", *_SETTINGS]
    if option == "--date-column":
        args.extend(["--year-column", "Year"])
    assert main(args) == 2
    error = capsys.readouterr().err
    assert "CSV line 1, column 2 ('Max 24h Rain (mm)')" in error
    assert f"Use {option} to select a different column" in error


def test_rainfall_csv_accepts_spaces_before_quoted_headers_and_peaks(tmp_path, capsys):
    source = tmp_path / "padded-fields.csv"
    source.write_text(
        'Year, "Max 24h Rain (mm)"\n2020,20\n2021,26\n2022,32\n2023, "1,080.25"\n', encoding="utf-8",
    )
    assert main([str(source), "--json", *_SETTINGS]) == 0
    report = json.loads(capsys.readouterr().out)
    assert report["input_columns"] == {"peak": "Max 24h Rain (mm)"}
    assert (report["record_value"], report["record_csv_line"]) == (1080.25, 5)


@pytest.mark.parametrize(("last_row", "line", "diagnostic"), [
    ("2024,80\n", 3, "1 retained peak"),
    ("2024,\n", 2, "no retained peaks"),
])
def test_short_rainfall_series_points_to_the_selected_peak_column(tmp_path, capsys, last_row, line, diagnostic):
    source = tmp_path / "short-rainfall.csv"
    source.write_text(_RAIN_HEADER + "\n2023,\n" + last_row, encoding="utf-8")
    assert main([str(source), "--drop-missing", *_SETTINGS]) == 2
    error = capsys.readouterr().err
    assert f"short-rainfall.csv: CSV line {line}, column 'Max 24h Rain (mm)'" in error
    assert diagnostic in error
    assert "at least four" in error.lower()


@pytest.mark.parametrize("trace", ["1e-325", "3e-324"])
def test_rainfall_csv_rejects_precision_loss_at_subnormal_magnitudes(tmp_path, capsys, trace):
    source = tmp_path / "rainfall-trace.csv"
    source.write_text(_RAIN_HEADER + f"\n2019,{trace}\n" + _RAIN_ROWS, encoding="utf-8")
    assert main([str(source), *_SETTINGS]) == 2
    error = capsys.readouterr().err
    assert f"CSV line 2, column 'Max 24h Rain (mm)': {trace!r}" in error
    assert "use a smaller unit" in error.lower()


def test_single_station_text_accepts_explicit_units(tmp_path, capsys):
    source = tmp_path / "one-gauge.csv"
    source.write_text(
        "Station," + _RAIN_HEADER + "\n" + "".join(f"LOWER,{row}\n" for row in _RAIN_ROWS.splitlines()),
        encoding="utf-8",
    )
    assert main([str(source), "--station-column", "Station", "--year-column", "Year",
                 "--units", "millimetres", *_SETTINGS]) == 0
    output = capsys.readouterr()
    assert "LOWER, 100-year return levels" in output.out
    assert " millimetres (" in output.out


@pytest.mark.parametrize(("encoding", "station", "summary"), [
    ("ascii", "LOWER", False),
    ("cp1252", "Cr\u00eate-\u6771", True),
])
def test_annual_text_runs_under_legacy_stdout_encoding(tmp_path, encoding, station, summary):
    source = tmp_path / "rainfall.csv"
    source.write_text(
        "Station," + _RAIN_HEADER + "\n" + "".join(f"{station},{row}\n" for row in _RAIN_ROWS.splitlines()),
        encoding="utf-8-sig",
    )
    options = ["--summary-csv", "summary.csv"] if summary else []
    result = subprocess.run(
        [sys.executable, "-c", "from record_leverage.cli import main; raise SystemExit(main())",
         source.name, "--station-column", "Station", "--year-column", "Year", "--drop-missing", *_SETTINGS, *options],
        cwd=tmp_path, env={**os.environ, "PYTHONIOENCODING": encoding}, capture_output=True, encoding=encoding,
    )
    assert result.returncode == 0, result.stderr
    assert result.stderr == ""
    assert "Record 80" in result.stdout
    if summary:
        assert "Cr\u00eate-\\u6771" in result.stdout
        assert station in (tmp_path / "summary.csv").read_text(encoding="utf-8")
    else:
        assert "Gumbel \\xb7 L-moments" in result.stdout
