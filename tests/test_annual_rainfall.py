import json
from pathlib import Path

from record_leverage.cli import main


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
