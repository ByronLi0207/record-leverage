"""Exercise the report-ready export through the existing command."""

import csv
from itertools import combinations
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
    assert stdout[0].startswith("0009, 50-year return level change")
    assert " cfs" in stdout[0]
    assert stdout[-1] == f"Wrote 4 handoff rows to {target}."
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
        "Draws per shape": "19", "Seed": "17", "Seed mode": "Fixed", "GEV shapes": "-0.2 0.1",
    }
    assert {key: rows[0][key] for key in metadata} == metadata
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
    assert capsys.readouterr().out.splitlines()[-1] == f"Wrote 4 handoff rows to {target}."
    report = target.read_text(encoding="utf-8")
    assert "Synthetic café export \\| June" in report
    assert "| Station | Return period (years) | Model | With record (cfs) | Without record (cfs) |" in report
    assert "| 0009 | 100 | GEV (L-moments) |" in report
    assert "Descriptive only" in report and "excludes at least one observation" in report
    assert "2021-2022" in report and "2023-08-11" in report
    assert "19 draws per shape" in report and "-0.2 0.1" in report and "seed 17 (fixed)" in report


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
    assert all(row["Seed"] == seed and row["Seed mode"] == "Fresh" for row in rows)

    assert main([*args, "--seed", seed, "--handoff", str(replay)]) == 0
    assert capsys.readouterr().err == ""
    with replay.open(newline="", encoding="utf-8-sig") as stream:
        assert list(csv.DictReader(stream)) == [dict(row, **{"Seed mode": "Fixed"}) for row in rows]


def test_monthly_example_matches_independent_gev_fit(tmp_path, capsys):
    source = Path(__file__).parents[1] / "examples" / "monthly-peaks.csv"
    target = tmp_path / "monthly.csv"
    assert main([str(source), "--column", "Peak Flow (cfs)", "--station-column", "station_no",
                 "--year-column", "Water Year", "--date-column", "Peak Date",
                 "--period", "50", "--period", "100", "--draws", "9999", "--seed", "17",
                 "--handoff", str(target), "--units", "cfs", "--source", "Synthetic monthly peak example"]) == 0
    assert "00015003 is missing year 2015." in capsys.readouterr().out
    with target.open(newline="", encoding="utf-8-sig") as stream:
        rows = list(csv.DictReader(stream))
    assert len(rows) == 12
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
