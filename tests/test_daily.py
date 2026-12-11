import csv
import json
from pathlib import Path

from lmoments3 import distr
import pytest

from record_leverage.cli import main


def test_daily_audit_reads_mdy_dates_from_mapped_source_columns(tmp_path, capsys):
    source = tmp_path / "tide-flood-daily.csv"
    source.write_text(
        "date,value,day,maxWL,maxTime,nanFlag\n"
        "2019-01-10,5,1/10/2019,1.1,8,0\n"
        "2020-01-11,6,01/11/2020,1.2,9,0\n"
        "2021-01-12,7,1/12/2021,1.3,10,0\n"
        "2022-01-13,8,01/13/2022,1.9,11,0\n",
        encoding="utf-8",
    )
    args = [str(source), "--daily", "--date-column", "day", "--column", "maxWL",
            "--season-months", "1-1", "--min-coverage", "0.03", "--period", "50",
            "--shape", "0", "--draws", "9", "--seed", "17", "--json"]

    assert main([*args, "--date-format", "mdy"]) == 0
    report = json.loads(capsys.readouterr().out)
    assert report["daily"]["date_format"] == "mdy"
    assert (report["record_value"], report["record_date"], report["record_csv_line"]) == (1.9, "2022-01-13", 5)

    assert main(args) == 2
    assert "column 'day': expected a date in YYYY-MM-DD format" in capsys.readouterr().err


def test_cdec_daily_dates_keep_nominal_day_and_handoff_replay(tmp_path, capsys):
    source = tmp_path / "snow.csv"
    source.write_bytes(
        b"STATION_ID,DURATION,SENSOR_NUMBER,SENSOR_TYPE,DATE TIME,OBS DATE,VALUE,DATA_FLAG,UNITS\r\n"
        b"ZZ9,D,3,SNOW WC,20190401 0000,20190331 2300,17.05, ,INCHES\r\n"
        b"ZZ9,D,3,SNOW WC,20200401 0000,20200331 2300,22.46, ,INCHES\r\n"
        b"ZZ9,D,3,SNOW WC,20210401 0000,20210331 2300,14.23, ,INCHES\r\n"
        b"ZZ9,D,3,SNOW WC,20220401 0000,20220331 2300,39.71, ,INCHES\r\n"
        b"ZZ9,D,3,SNOW WC,20230401 0000,20230331 2300,---, ,INCHES\r\n"
    )
    args = [str(source), "--daily", "--date-format", "ymd-hm", "--date-column", "DATE TIME", "--column", "VALUE",
            "--missing-value=---", "--season-months", "4-4", "--min-coverage", "0.03", "--period", "10",
            "--draws", "19", "--seed", "17", "--units", "in", "--source", "Snow sensor"]
    markdown = tmp_path / "weekly.md"

    assert main([*args, "--handoff", str(markdown), "--json"]) == 0
    report = json.loads(capsys.readouterr().out)
    assert report["daily"]["date_format"] == "ymd-hm"
    assert (report["record_value"], report["record_date"], report["record_csv_line"]) == (39.71, "2022-04-01", 5)
    assert [block["observed_days"] for block in report["daily"]["blocks"]] == [1, 1, 1, 1, 0]
    handoff = markdown.read_text(encoding="utf-8")
    assert "Use `--date-format ymd-hm` to replay input dates in YYYYMMDD HHMM format." in handoff
    assert "Excluded block 2023: 0/30 days present." in handoff

    target = tmp_path / "weekly.csv"
    assert main([*args, "--handoff", str(target)]) == 0
    with target.open(newline="", encoding="utf-8-sig") as stream:
        settings = json.loads(next(csv.DictReader(stream))["Replay settings"])
    assert (settings["Date column"], settings["Peak column"]) == ("DATE TIME", "VALUE")
    assert settings["Daily blocks"]["date_format"] == "ymd-hm"
    assert settings["Daily blocks"]["missing_value"] == "---"


def test_daily_decimal_comma_export_can_be_replayed_from_the_handoff(tmp_path, capsys):
    source = tmp_path / "waves.csv"
    source.write_text(
        "Date;VHM0 (m);QC\n2019-02-01;3,14;Checked\n2020-02-01;3,61;Checked\n"
        "2021-02-01;4,55;Checked\n2022-02-01;8,33;Checked\n",
        encoding="utf-8",
    )
    args = [str(source), "--daily", "--decimal-comma", "--date-column", "Date", "--column", "VHM0 (m)",
            "--season-months", "2-2", "--min-coverage", "0.03", "--period", "20", "--draws", "19",
            "--seed", "17", "--units", "m", "--source", "Wave log"]
    markdown = tmp_path / "weekly.md"
    assert main([*args, "--handoff", str(markdown), "--json"]) == 0
    report = json.loads(capsys.readouterr().out)
    assert report["input_format"] == "semicolon-decimal-comma"
    assert (report["record_value"], report["record_date"], report["record_csv_line"]) == (8.33, "2022-02-01", 5)
    assert "Use `--decimal-comma` to replay the semicolon-delimited input." in markdown.read_text(encoding="utf-8")


def test_daily_decimal_comma_preserves_column_mapping_and_source_lines(tmp_path, capsys):
    source = tmp_path / "waves.csv"
    source.write_bytes(
        ('\r\nDate;Local Date;value;Wave height – m;Note\r\n'
         '2019-02-01;2019-01-01;1,234;18,500;"Buoy 02 – checked; details\r\nat berth"\r\n'
         '2020-02-01;2020-01-01;;20,500;Empty\r\n'
         '2020-02-02;2020-01-02;ND;24,000;Gap\r\n'
         '2020-02-03;2020-01-03;2,345;30,125;Checked\r\n'
         '2021-02-01;2021-01-01;3,456;21,250;Checked\r\n'
         '2022-02-01;2022-01-01;6,789;45,125;Checked\r\n').encode("utf-8-sig")
    )
    args = [str(source), "--daily", "--decimal-comma", "--season-months", "2-2", "--min-coverage", "0.03",
            "--missing-value", "ND", "--period", "20", "--draws", "19", "--seed", "17", "--json"]
    target = tmp_path / "weekly.csv"

    assert main([*args, "--handoff", str(target), "--units", "m", "--source", "Wave log"]) == 0
    report = json.loads(capsys.readouterr().out)
    assert [(block["observed_days"], block["maximum"], block["maximum_csv_line"])
            for block in report["daily"]["blocks"]] == [
        (1, 1.234, 3), (1, 2.345, 7), (1, 3.456, 8), (1, 6.789, 9),
    ]
    with target.open(newline="", encoding="utf-8-sig") as stream:
        settings = json.loads(next(csv.DictReader(stream))["Replay settings"])
    assert settings["Input CSV format"] == "semicolon-decimal-comma"
    assert (settings["Date column"], settings["Peak column"]) == ("date", "value")
    assert settings["Daily blocks"]["missing_value"] == "ND"

    assert main([*args, "--column", "Wave height – m"]) == 0
    mapped = json.loads(capsys.readouterr().out)
    assert (mapped["record_value"], mapped["record_date"], mapped["record_csv_line"]) == (45.125, "2022-02-01", 9)


@pytest.mark.parametrize(("content", "diagnostic"), [
    ("date;value\n2024-02-01;1.234,5\n", "expected a number with a decimal comma"),
    ("date;value\n2024-02-01;9007199254740993,0\n", "'9007199254740993,0' cannot be represented exactly"),
    ("date;value\n2024-02-01;0,1e-324\n", "'0,1e-324' is too small"),
    ("date;value\n2024-02-01;2,5;extra\n", "line 2, column 3: unexpected field"),
    ("Date;date;value\n2024-02-01;2024-02-02;2,5\n", "duplicate header 'date'"),
    ("date;local value\n2024-02-01;2,5\n", "column 'value': required header is missing"),
    ("date;value\n2024-02-01;2,5\n", "retained 1 of 1 blocks"),
])
def test_daily_decimal_comma_guards_input_errors(tmp_path, capsys, content, diagnostic):
    source = tmp_path / "invalid.csv"
    source.write_text(content, encoding="utf-8")
    assert main([str(source), "--daily", "--decimal-comma", "--season-months", "2-2", "--min-coverage", "0.03"]) == 2
    assert diagnostic in capsys.readouterr().err


def test_daily_missing_value_changes_coverage_and_is_replayable(tmp_path, capsys):
    source = tmp_path / "airport.csv"
    source.write_text(
        "date,tmax_c\n2020-07-01,32\n2020-07-02,33\n2021-07-01,34\n2021-07-02,35\n"
        "2022-07-01,36\n2022-07-02,37\n2023-07-01,38\n2023-07-02,39\n"
        "2024-07-01,45\n2024-07-02,-9999\n",
        encoding="utf-8",
    )
    args = [str(source), "--daily", "--column", "tmax_c", "--season-months", "7-7",
            "--min-coverage", "0.06", "--period", "20", "--draws", "19", "--seed", "17"]
    assert main([*args, "--json"]) == 0
    assert json.loads(capsys.readouterr().out)["record_value"] == 45
    assert main([*args, "--missing-value=-9999", "--json"]) == 0
    report = json.loads(capsys.readouterr().out)
    assert report["record_value"] == 39
    assert report["daily"]["missing_value"] == "-9999"
    assert report["daily"]["blocks"][-1]["observed_days"] == 1
    assert report["daily"]["blocks"][-1]["included"] is False
    markdown = tmp_path / "weekly.md"
    assert main([*args, "--missing-value=-9999", "--units", "C", "--source", "Airport logger",
                 "--handoff", str(markdown)]) == 0
    text = markdown.read_text(encoding="utf-8")
    assert 'Daily missing value "-9999" (option `--missing-value`).' in text
    assert "Excluded block 2024: 1/31 days present." in text


def test_daily_missing_value_matches_only_trimmed_text_in_the_selected_column(tmp_path, capsys):
    source = tmp_path / "logger.csv"
    source.write_bytes(
        ("date,value,Tmax \u00b0C\r\n2020-07-01,100, -9999 \r\n2020-07-02,101,-9999.0\r\n"
         "2020-07-03,102,\r\n2021-07-01,103,22\r\n2022-07-01,104,25\r\n"
         "2023-07-01,105,26\r\n2024-07-01,106,30\r\n").encode("utf-8-sig")
    )
    target = tmp_path / "weekly.csv"
    assert main([str(source), "--daily", "--column", "Tmax \u00b0C", "--missing-value", " -9999 ",
                 "--season-months", "7-7", "--min-coverage", "0.03", "--period", "20", "--draws", "19",
                 "--seed", "17", "--handoff", str(target), "--units", "C", "--source", "Logger", "--json"]) == 0
    report = json.loads(capsys.readouterr().out)
    assert (report["record_value"], report["record_csv_line"]) == (30, 8)
    first = report["daily"]["blocks"][0]
    assert (first["observed_days"], first["maximum"], first["maximum_csv_line"]) == (1, -9999.0, 3)
    with target.open(newline="", encoding="utf-8-sig") as stream:
        settings = json.loads(next(csv.DictReader(stream))["Replay settings"])
    assert settings["Daily blocks"]["missing_value"] == "-9999"


@pytest.mark.parametrize(("rows", "diagnostic"), [
    ("2024-07-01,-9999\n", "retained 0 of 1 blocks"),
    ("2024-07-01,-9999\n2024-07-01,27\n", "duplicate date 2024-07-01"),
    ("2024-07-01,-9999\n2024-07-02,\"12,5\"\n", "invalid thousands grouping"),
])
def test_daily_missing_value_does_not_bypass_input_checks(tmp_path, capsys, rows, diagnostic):
    source = tmp_path / "logger.csv"
    source.write_text("date,value\n" + rows, encoding="utf-8")
    assert main([str(source), "--daily", "--missing-value=-9999", "--season-months", "7-7"]) == 2
    assert diagnostic in capsys.readouterr().err


@pytest.mark.parametrize(("options", "diagnostic"), [
    (["--missing-value=-9999"], "requires --daily"),
    (["--daily", "--missing-value", "  "], "requires a nonblank marker"),
])
def test_daily_missing_value_requires_a_daily_series_and_nonblank_marker(tmp_path, capsys, options, diagnostic):
    assert main([str(tmp_path / "unused.csv"), *options]) == 2
    assert diagnostic in capsys.readouterr().err


def test_daily_audit_uses_complete_blocks_and_matches_independent_fits(
    tmp_path: Path, capsys: pytest.CaptureFixture[str],
) -> None:
    peaks = {2018: 1105.5, 2019: 1160.0, 2022: 1250.0, 2023: 1320.0, 2024: 1470.5}
    rows = []
    for year, peak in peaks.items():
        for day in range(1, 30 if year == 2024 else 29):
            value = peak if day == 1 or (year, day) == (2024, 3) else 850 + day
            note = '"record\r\nchecked"' if (year, day) == (2024, 1) else "observed"
            rows.append(f'{year}-02-{day:02d},"{value:,.2f}",{note}')
    rows.extend(f"2020-02-{day:02d},8000,incomplete" for day in range(1, 29))
    rows.extend(["2020-02-29,,missing", "2024-03-01,9000,outside season"])
    content = "\r\n  DATE  , Flow ,note\r\n\r\n" + "\r\n".join(reversed(rows)) + "\r\n"
    date_line = 1 + content[:content.index("2024-02-01")].count("\r\n")
    source = tmp_path / "flows.csv"
    source.write_bytes(content.encode("utf-8-sig"))

    assert main([str(source), "--daily", "--column", "flow", "--season-months", "2-2",
                 "--period", "50", "--shape", "0", "--draws", "19", "--seed", "2", "--json"]) == 0
    output = capsys.readouterr()
    assert output.err == ""
    report = json.loads(output.out)
    assert (report["n"], report["record_index"], report["record_value"]) == (5, 4, 1470.5)
    assert (report["record_date"], report["record_block_year"], report["record_csv_line"]) == (
        "2024-02-01", 2024, date_line,
    )
    daily = report["daily"]
    assert daily["season_months"] == [2, 2]
    assert daily["min_coverage"] == 1
    blocks = daily["blocks"]
    assert [(
        block["year"], block["observed_days"], block["expected_days"],
        block["included"], block["maximum"],
    ) for block in blocks] == [
        (2018, 28, 28, True, 1105.5),
        (2019, 28, 28, True, 1160.0),
        (2020, 28, 29, False, None),
        (2021, 0, 28, False, None),
        (2022, 28, 28, True, 1250.0),
        (2023, 28, 28, True, 1320.0),
        (2024, 29, 29, True, 1470.5),
    ]
    assert [block["maximum_date"] for block in blocks] == [
        "2018-02-01", "2019-02-01", None, None, "2022-02-01", "2023-02-01", "2024-02-01",
    ]
    assert blocks[-1]["maximum_csv_line"] == date_line

    # Fit the explicitly enumerated block maxima with the independent library.
    expected = list(peaks.values())
    for model, distribution in zip(report["periods"][0]["models"], (distr.gum, distr.gev)):
        before, after = (
            distribution.ppf(0.98, **distribution.lmom_fit(sample))
            for sample in (expected, expected[:-1])
        )
        assert model["before"] == pytest.approx(before, rel=1e-6, abs=1e-5)
        assert model["after"] == pytest.approx(after, rel=1e-6, abs=1e-5)
        assert model["delta"] == pytest.approx(before - after, rel=1e-6, abs=1e-5)


@pytest.mark.parametrize(("season", "expected"), [
    ([], [(2018, 1, 365, 100), (2019, 2, 365, 120), (2020, 2, 366, 140),
          (2021, 2, 365, 180), (2022, 1, 365, 210)]),
    (["--season-months", "12-2"], [(2019, 2, 90, 110), (2020, 2, 91, 140),
                                   (2021, 2, 90, 150), (2022, 2, 90, 210)]),
])
def test_default_calendar_and_cross_year_season(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], season: list[str],
    expected: list[tuple[int, int, int, int]],
) -> None:
    source = tmp_path / "flows.csv"
    source.write_text(
        "Flow,Day\n100,2018-12-01\n110,2019-01-01\n120,2019-12-01\n"
        "140,2020-02-29\n130,2020-12-01\n150,2021-02-01\n180,2021-12-01\n210,2022-02-01\n",
        encoding="utf-8",
    )
    assert main([str(source), "--daily", "--date-column", "day", "--column", "flow", *season,
                 "--min-coverage", "0.002", "--period", "50", "--shape", "0", "--draws", "9",
                 "--seed", "2", "--json"]) == 0
    output = capsys.readouterr()
    assert output.err == ""
    daily = json.loads(output.out)["daily"]
    assert daily["min_coverage"] == 0.002
    assert [(block["year"], block["observed_days"], block["expected_days"], block["maximum"])
            for block in daily["blocks"]] == expected


def test_daily_season_ignores_out_of_season_readings(
    tmp_path: Path, capsys: pytest.CaptureFixture[str],
) -> None:
    source = tmp_path / "flows.csv"
    source.write_text(
        "date,value,status\n2019-05-07,720,approved\n2020-05-07,855,approved\n"
        "2021-05-07,980,approved\n2022-05-07,1500,approved\n2022-12-03,Ice,provisional\n",
        encoding="utf-8",
    )
    assert main([str(source), "--daily", "--season-months", "5-5", "--min-coverage", "0.03",
                 "--period", "50", "--shape", "0", "--draws", "19", "--seed", "1", "--json"]) == 0
    output = capsys.readouterr()
    assert output.err == ""
    report = json.loads(output.out)
    assert [block["maximum"] for block in report["daily"]["blocks"]] == [720, 855, 980, 1500]
    assert (report["record_date"], report["record_csv_line"]) == ("2022-05-07", 5)


@pytest.mark.parametrize(("content", "diagnostics"), [
    ("\ndate,flow\n2020-02-01,3\n", ("line 2", "column", "value", "--column")),
    ("date,value\n\n2020-02-01\n", ("line 3", "column", "value", "leave the value blank")),
    ("date,value\n2020-02-30,3\n", ("line 2", "column", "date")),
    ("date,value\n2020-02-01,nan\n", ("line 2", "column", "value")),
    ('date,value\n2020-02-01,"1,50"\n', ("line 2", "column", "value")),
    ("date,value\n2020-02-01,1,500\n", ("line 2", "column")),
    ("date,value\n2020-02-01,2\n2020-02-01,3\n", ("line 3", "column", "date", "duplicate")),
])
def test_daily_csv_errors_identify_line_and_column(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], content: str, diagnostics: tuple[str, ...],
) -> None:
    source = tmp_path / "invalid.csv"
    source.write_text(content, encoding="utf-8")
    assert main([str(source), "--daily"]) == 2
    output = capsys.readouterr()
    assert output.out == ""
    assert len(output.err.splitlines()) == 1
    for fragment in diagnostics:
        assert fragment in output.err.lower()


def test_daily_audit_explains_insufficient_retained_blocks(
    tmp_path: Path, capsys: pytest.CaptureFixture[str],
) -> None:
    source = tmp_path / "short.csv"
    source.write_text("date,value\n2020-02-01,2\n2023-02-01,5\n", encoding="utf-8")
    assert main([str(source), "--daily", "--season-months", "2-2", "--min-coverage", "0.01"]) == 2
    output = capsys.readouterr()
    assert output.out == ""
    assert "2 of 4" in output.err


def test_daily_text_shows_coverage_when_gev_fit_is_unavailable(
    tmp_path: Path, capsys: pytest.CaptureFixture[str],
) -> None:
    source = tmp_path / "ties.csv"
    source.write_text(
        "date,value\n2019-02-01,0\n2020-02-01,0\n2022-02-01,1\n2023-02-01,2\n",
        encoding="utf-8",
    )
    assert main([str(source), "--daily", "--season-months", "2-2", "--min-coverage", "0.03",
                 "--period", "50", "--shape", "0", "--draws", "19", "--seed", "1", "--text"]) == 0
    output = capsys.readouterr()
    assert output.err == ""
    assert "Daily coverage: 4 of 5 blocks retained (months 2-2, minimum 0.03)." in output.out
    assert "Excluded block 2021: 0/28 days present." in output.out
    assert f"Record 2 at {source}:5, 2023-02-01, block 2023 (4 block maxima)." in output.out
    assert "largest GEV rank unavailable" in output.out
