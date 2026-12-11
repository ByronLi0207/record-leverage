"""Exercise the report-ready export through the existing command."""

import csv
from itertools import combinations
import json
from math import log
from pathlib import Path
from statistics import mean

import pytest
from scipy.stats import gumbel_r

from record_leverage.cli import main


@pytest.fixture
def handoff_args(tmp_path: Path) -> list[str]:
    source = tmp_path / "peaks.csv"
    source.write_text(
        "\n Station ID , WATER YEAR ,Peak Date, Peak Flow (cfs) \n"
        '0009,2018,5/4/2018,"1,100"\n'
        "0009,2019,2019/5/1,100\n\n"
        '0009,2020,2020-04-22,"1,300"\n'
        '0009,2023,4/24/2023,"1,200"\n'
        '0009,2024,8/11/2023,"1,600"\n',
        encoding="utf-8-sig",
    )
    return [str(source), "--column", "peak flow (cfs)", "--station-column", "station id",
            "--year-column", "water year", "--date-column", "peak date",
            "--period", "50", "--period", "100", "--draws", "19", "--seed", "17",
            "--shape=-0.2", "--shape", "0.1", "--units", "cfs",
            "--source", "Synthetic café export | June"]


def test_handoff_csv_preserves_context_and_matches_independent_fit(tmp_path, capsys, handoff_args):
    target = tmp_path / "review.csv"
    assert main([*handoff_args, "--handoff", str(target)]) == 0
    stdout = capsys.readouterr().out.splitlines()
    conclusion, location = stdout
    assert conclusion.startswith("Largest percent change by magnitude is ")
    assert "0009" in conclusion
    assert Path(location.removeprefix("Wrote 4 handoff rows to ").removesuffix(".")) == target
    assert target.read_bytes().startswith(b"\xef\xbb\xbf")
    with target.open(newline="", encoding="utf-8-sig") as stream:
        rows = list(csv.DictReader(stream))

    assert [(row["Station"], float(row["Return period"]), row["Model"]) for row in rows] == [
        ("0009", period, model)
        for period in (50, 100)
        for model in ("Gumbel (L-moments)", "GEV (L-moments)")
    ]
    metadata = {
        "Data source": "Synthetic café export | June", "Input file": "peaks.csv",
        "Units": "cfs", "First year": "2018", "Last year": "2024",
        "Peaks used": "5", "Missing years": "2021-2022", "Record": "1600.0",
        "Record year": "2024", "Record date": "2023-08-11", "Record CSV line": "8",
        "Seed": "17",
    }
    assert {key: rows[0][key] for key in metadata} == metadata
    assert json.loads(rows[0]["Replay settings"]) == {
        "Peak column": "peak flow (cfs)", "Station column": "station id",
        "Year column": "water year", "Date column": "peak date", "Period unit": "years",
        "Draws per shape": 19, "GEV shapes": [-0.2, 0.1], "Seed mode": "Fixed",
        "Reference measurement": {"kind": "continuous"},
    }
    assert all(row["Seed"] == row["Replay settings"] == "" for row in rows[1:])
    assert all(any(row[column] for row in rows) for column in rows[0])
    assert (rows[0]["Fit status"], rows[1]["Fit status"]) == ("OK", "Descriptive only")
    assert "excludes at least one observation" in rows[1]["Fit note"]
    assert 0 < float(rows[0]["Reference rank"]) <= 1

    def return_level(values, period):
        # The second sample L-moment is half the mean absolute pairwise difference.
        l2 = mean(abs(one - other) for one, other in combinations(values, 2)) / 2
        scale = l2 / log(2)
        return gumbel_r.isf(1 / period, loc=mean(values) - 0.5772156649015329 * scale, scale=scale)

    for period, row in zip((50, 100), rows[::2], strict=True):
        values = [1100, 100, 1300, 1200, 1600]
        full, withheld = return_level(values, period), return_level(values[:-1], period)
        assert float(row["With record"]) == pytest.approx(full)
        assert float(row["Without record"]) == pytest.approx(withheld)
        assert float(row["Change"]) == pytest.approx(full - withheld)
        assert float(row["Change (%)"]) == pytest.approx(100 * (full - withheld) / withheld)


def test_handoff_markdown_is_ready_to_paste(tmp_path, capsys, handoff_args):
    target = tmp_path / "review.md"
    assert main([*handoff_args, "--handoff", str(target)]) == 0
    conclusion, location = capsys.readouterr().out.splitlines()
    assert "descriptive only" in conclusion
    assert Path(location.removeprefix("Wrote 4 handoff rows to ").removesuffix(".")) == target
    report = target.read_text(encoding="utf-8")
    assert "Synthetic café export \\| June" in report
    assert ("| Station | Return period (years) | Model | With record | Without record | Change (%) | "
            "Fit status | Reference rank |") in report
    assert "| 0009 | 100 | GEV |" in report
    assert "Levels and peaks are in cfs. Both models use L-moments." in report
    assert "OK means both fits passed the support check." in report
    assert "stationary, independent blocks" in report
    assert "Descriptive only" in report and "excludes at least one observation" in report
    assert "2021-2022" in report and "2023-08-11" in report
    assert "19 draws per shape" in report and "-0.2 0.1" in report and "Fixed seed 17." in report


@pytest.mark.parametrize("suffix", ["md", "csv"])
def test_annual_handoff_keeps_blank_peak_row_locations(tmp_path, handoff_args, suffix):
    source = Path(handoff_args[0])
    original = source.read_text(encoding="utf-8-sig")
    source.write_text(original + "0009,2025,,\n", encoding="utf-8")
    target = tmp_path / f"review.{suffix}"

    assert main([*handoff_args, "--drop-missing", "--handoff", str(target)]) == 0
    if suffix == "md":
        report = target.read_text(encoding="utf-8")
        assert "Skipped 1 blank peak with `--drop-missing`." in report
        assert "- CSV line 9, station 0009, year 2025." in report
    else:
        with target.open(newline="", encoding="utf-8-sig") as stream:
            row = next(csv.DictReader(stream))
        assert row["Peaks used"] == "5" and row["Last year"] == "2024"
        assert json.loads(row["Replay settings"])["Dropped blank peaks"] == [
            {"csv_line": 9, "station": "0009", "year": 2025},
        ]


def test_annual_handoff_keeps_blank_peak_locations_from_decimal_comma_export(tmp_path):
    source = tmp_path / "bank-peaks.csv"
    station = "Bank É-01 [East](bay) | **A**"
    source.write_bytes((
        "Peak demand – MW;Bank ID;Year;maximum_c;Max 24h Rain (mm)\r\n"
        f'1,2;"{station}";2020;99;999\r\n'
        f'1,3;"{station}";2021;99;999\r\n'
        f'1,1;"{station}";2022;99;999\r\n'
        f'1,5;"{station}";2023;99;999\r\n'
        f';"{station}";2019;99;999\r\n'
        ";;2024;99;999\r\n"
        f';"{station}";;99;999\r\n'
    ).encode("utf-8-sig"))
    args = [str(source), "--decimal-comma", "--column", "Peak demand – MW", "--station-column", "Bank ID",
            "--year-column", "Year", "--drop-missing", "--period", "10", "--draws", "9", "--seed", "17",
            "--units", "MW", "--source", "Synthetic bank peaks"]
    markdown, spreadsheet = tmp_path / "weekly.md", tmp_path / "weekly.csv"

    assert main([*args, "--handoff", str(markdown)]) == 0
    report = markdown.read_text(encoding="utf-8")
    escaped_station = r"Bank É-01 \[East\](bay) \| \*\*A\*\*"
    assert f"- CSV line 6, station {escaped_station}, year 2019." in report
    assert "- CSV line 7, year 2024." in report
    assert f"- CSV line 8, station {escaped_station}." in report

    assert main([*args, "--handoff", str(spreadsheet)]) == 0
    with spreadsheet.open(newline="", encoding="utf-8-sig") as stream:
        row = next(csv.DictReader(stream))
    assert row["Record"] == "1.5" and row["Peaks used"] == "4"
    assert json.loads(row["Replay settings"])["Dropped blank peaks"] == [
        {"csv_line": 6, "station": station, "year": 2019},
        {"csv_line": 7, "year": 2024},
        {"csv_line": 8, "station": station},
    ]


def test_annual_handoff_distinguishes_zero_dropped_blank_peaks_from_no_flag(tmp_path, handoff_args):
    source = Path(handoff_args[0])
    original = source.read_text(encoding="utf-8-sig")
    lines = original.splitlines()
    populated_rows = [lines[1] + ",complete_summer", *(line + ",TRUE" for line in lines[2:] if line)]
    source.write_text("\n".join([*populated_rows, "0009,2025,,,FALSE", ""]), encoding="utf-8")
    markdown, spreadsheet = tmp_path / "weekly.md", tmp_path / "weekly.csv"

    assert main([*handoff_args, "--drop-missing", "--handoff", str(markdown)]) == 0
    assert "Skipped 0 blank peaks with `--drop-missing`." in markdown.read_text(encoding="utf-8")

    assert main([*handoff_args, "--drop-missing", "--handoff", str(spreadsheet)]) == 0
    with spreadsheet.open(newline="", encoding="utf-8-sig") as stream:
        row = next(csv.DictReader(stream))
    assert json.loads(row["Replay settings"])["Dropped blank peaks"] == []
    assert row["Peaks used"] == "5"

    assert main([*handoff_args, "--handoff", str(spreadsheet)]) == 0
    with spreadsheet.open(newline="", encoding="utf-8-sig") as stream:
        row = next(csv.DictReader(stream))
    assert "Dropped blank peaks" not in json.loads(row["Replay settings"])


def test_annual_handoff_only_blank_peak_keeps_existing_report(tmp_path, capsys):
    source = tmp_path / "one-bank-year.csv"
    source.write_text("maximum_c,year\n,2025\n", encoding="utf-8-sig")
    target = tmp_path / "weekly.md"
    target.write_bytes(b"Previous report\r\n")

    assert main([str(source), "--year-column", "year", "--drop-missing", "--units", "MW",
                 "--source", "Synthetic bank peak", "--handoff", str(target)]) == 2
    assert "CSV line 2, column 'maximum_c': no retained peaks" in capsys.readouterr().err
    assert target.read_bytes() == b"Previous report\r\n"


def test_handoff_date_error_names_original_line_and_keeps_previous_file(tmp_path, capsys, handoff_args):
    source = Path(handoff_args[0])
    source.write_text(source.read_text(encoding="utf-8-sig").replace("5/4/2018", "2/29/2018"),
                      encoding="utf-8")
    target = tmp_path / "review.csv"
    target.write_text("previous report\n", encoding="utf-8")
    assert main([*handoff_args, "--handoff", str(target)]) == 2
    assert f"{source}: CSV line 3, column 'peak date'" in capsys.readouterr().err
    assert target.read_text(encoding="utf-8") == "previous report\n"


@pytest.mark.parametrize(("flag", "replacement", "error"), [
    ("--units", "", "--handoff requires --units"),
    ("--source", " ", "--handoff requires --source"),
    ("--handoff", "review.txt", "choose a .csv or .md output file"),
])
def test_handoff_validates_required_arguments(tmp_path, capsys, handoff_args, flag, replacement, error):
    args = [*handoff_args, "--handoff", str(tmp_path / "review.md")]
    args[args.index(flag) + 1] = replacement
    assert main(args) == 2
    assert error in capsys.readouterr().err


def test_handoff_cannot_overwrite_input(tmp_path, capsys, handoff_args):
    source = Path(handoff_args[0])
    original = source.read_bytes()
    assert main([*handoff_args, "--handoff", str(source)]) == 2
    assert "separate from the input CSV" in capsys.readouterr().err
    assert source.read_bytes() == original


def test_handoff_can_replay_a_report_with_a_fresh_seed(tmp_path, capsys, handoff_args):
    args = handoff_args.copy()
    index = args.index("--seed")
    del args[index:index + 2]
    first, replay = tmp_path / "first.csv", tmp_path / "replay.csv"
    assert main([*args, "--handoff", str(first)]) == 0
    with first.open(newline="", encoding="utf-8-sig") as stream:
        rows = list(csv.DictReader(stream))
    seed = rows[0]["Seed"]
    assert seed.isdecimal()
    settings = json.loads(rows[0]["Replay settings"])
    assert settings["Seed mode"] == "Fresh"
    assert all(row["Seed"] == "" for row in rows[1:])

    assert main([*args, "--seed", seed, "--handoff", str(replay)]) == 0
    assert capsys.readouterr().err == ""
    with replay.open(newline="", encoding="utf-8-sig") as stream:
        replay_rows = list(csv.DictReader(stream))
    assert json.loads(replay_rows[0].pop("Replay settings")) == dict(settings, **{"Seed mode": "Fixed"})
    rows[0].pop("Replay settings")
    assert replay_rows == rows


def test_monthly_example_matches_independent_gev_fit(tmp_path, capsys):
    source = Path(__file__).parents[1] / "examples" / "monthly-peaks.csv"
    target = tmp_path / "monthly.csv"
    assert main([str(source), "--column", "Peak Flow (cfs)", "--station-column", "station_no",
                 "--year-column", "Water Year", "--date-column", "Peak Date",
                 "--period", "50", "--period", "100", "--draws", "9999", "--seed", "17",
                 "--handoff", str(target), "--units", "cfs", "--source", "Synthetic monthly peak example"]) == 0
    conclusion, location = capsys.readouterr().out.splitlines()
    percent, station = conclusion.removeprefix("Largest percent change by magnitude is ").split("%", 1)
    assert float(percent) == pytest.approx(43.02827785, abs=0.0001)
    assert station == " at 00015002 (GEV, 100 years)."
    assert Path(location.removeprefix("Wrote 12 handoff rows to ").removesuffix(".")) == target
    with target.open(newline="", encoding="utf-8-sig") as stream:
        rows = list(csv.DictReader(stream))
    assert len(rows) == 12
    assert "Fit note" not in rows[0]
    assert sum(bool(row["Seed"]) for row in rows) == 1
    assert {row["Missing years"] for row in rows if row["Station"] == "00015003"} == {"2015"}
    assert {row["Station"]: int(row["Peaks used"]) for row in rows} == {
        "00015001": 51, "00015002": 51, "00015003": 50,
    }
    gev = [row for row in rows if row["Station"] == "00015002" and row["Model"] == "GEV (L-moments)"]
    # Independent R fit from pairwise and triple order statistics, followed by a GEV shape root.
    expected = [(49207.91611572, 37211.12105366, 32.23981090), (65965.65697421, 46120.70981085, 43.02827785)]
    for row, (with_record, without_record, percent) in zip(gev, expected, strict=True):
        assert row["Record CSV line"] == "75"
        assert float(row["With record"]) == pytest.approx(with_record, abs=0.0001)
        assert float(row["Without record"]) == pytest.approx(without_record, abs=0.0001)
        assert float(row["Change (%)"]) == pytest.approx(percent)


def test_daily_handoff_keeps_block_and_rounding_settings(tmp_path):
    source = Path(__file__).parents[1] / "examples" / "daily-river-flow.csv"
    args = [str(source), "--daily", "--column", "Flow_CFS", "--date-column", "Date",
            "--season-months", "2-2", "--min-coverage", "0.95", "--period", "50", "--draws", "9",
            "--seed", "17", "--rounding-quantum", "1", "--reference-location", "600",
            "--reference-scale", "100", "--units", "cfs", "--source", "Synthetic daily flow example"]
    target = tmp_path / "daily.csv"
    assert main([*args, "--handoff", str(target)]) == 0
    with target.open(newline="", encoding="utf-8-sig") as stream:
        settings = json.loads(next(csv.DictReader(stream))["Replay settings"])
    assert settings["Daily blocks"] == {"season_months": [2, 2], "min_coverage": 0.95}
    assert settings["Reference measurement"] == {
        "kind": "nearest", "quantum": 1.0, "location": 600.0, "scale": 100.0, "origin": 0.0,
    }
    target = tmp_path / "daily.md"
    assert main([*args, "--handoff", str(target)]) == 0
    report = target.read_text(encoding="utf-8")
    assert "Daily blocks use months 2-2, minimum coverage 0.95." in report
    assert "Nearest bins (quantum 1.0, location 600.0, scale 100.0, origin 0.0)." in report


def test_daily_markdown_handoff_explains_excluded_edge_years(tmp_path):
    source = tmp_path / "tide-flood-daily.csv"
    complete = [f"{year}-01-{day:02d},{1 + offset / 10 + day / 100}\n"
                for offset, year in enumerate(range(2018, 2022)) for day in range(1, 4)]
    source.write_text("date,value\n2017-01-30,2.1\n2017-01-31,\n" + "".join(complete)
                      + "2022-01-01,2.2\n2022-01-02,2.3\n", encoding="utf-8")
    target = tmp_path / "weekly.md"

    assert main([str(source), "--daily", "--season-months", "1-1", "--min-coverage", "0.09",
                 "--period", "50", "--shape", "0", "--draws", "9", "--seed", "17",
                 "--units", "m MLLW", "--source", "Synthetic daily tide example", "--handoff", str(target)]) == 0
    report = target.read_text(encoding="utf-8")
    assert "Daily coverage: 4 of 6 blocks retained." in report
    assert "- Excluded block 2017: 1/31 days present." in report
    assert "- Excluded block 2022: 2/31 days present." in report
