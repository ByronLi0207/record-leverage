"""Exercise annual-peak handoffs through the command line."""

import csv
from itertools import combinations
import json
import math
from pathlib import Path
import re
from statistics import mean

import pytest

from record_leverage.cli import main


SIMULATION = ["--shape", "0", "--draws", "19", "--seed", "17"]


def read_summary(path: Path) -> list[dict[str, str]]:
    with path.open(newline="", encoding="utf-8") as stream:
        return list(csv.DictReader(stream))


def _gumbel_return_level(values: list[float], period: int) -> float:
    # Half the average pairwise distance is the second sample L-moment.
    n = len(values)
    l2 = sum(abs(first - second) for first, second in combinations(values, 2)) / (n * (n - 1))
    scale = l2 / math.log(2)
    location = mean(values) - 0.5772156649015329 * scale
    return location - scale * math.log(-math.log1p(-1 / period))


def test_summary_gumbel_agrees_with_pairwise_reference(tmp_path: Path) -> None:
    source = Path(__file__).resolve().parents[1] / "examples" / "annual-river-peaks.csv"
    target = tmp_path / "summary.csv"
    period = 50
    assert main([
        str(source), "--column", "peak_m3s", "--station-column", "station",
        "--year-column", "water_year", "--period", str(period), "--draws", "99",
        "--seed", "17", "--summary-csv", str(target),
    ]) == 0

    observations = read_summary(source)
    reports = {row["station"]: row for row in read_summary(target) if row["model"] == "gumbel-lmom"}
    assert reports.keys() == {"NORTH-FORK", "WEST-FORK"}
    for station, report in reports.items():
        values = [
            float(row["peak_m3s"].replace(",", ""))
            for row in observations
            if row["station"] == station
        ]
        with_record = _gumbel_return_level(values, period)
        values.remove(max(values))
        without_record = _gumbel_return_level(values, period)
        assert float(report["return_level_with_record"]) == pytest.approx(with_record, rel=1e-12)
        assert float(report["return_level_without_record"]) == pytest.approx(without_record, rel=1e-12)
        assert float(report["difference"]) == pytest.approx(with_record - without_record, rel=1e-12)


def test_annual_compact_output_uses_consistent_change_precision(tmp_path: Path, capsys) -> None:
    source = Path(__file__).resolve().parents[1] / "examples" / "annual-river-peaks.csv"
    target = tmp_path / "summary.csv"
    assert main([
        str(source), "--column", "peak_m3s", "--station-column", "station", "--year-column", "water_year",
        "--period", "50", "--draws", "99", "--seed", "17", "--summary-csv", str(target),
    ]) == 0

    changes = []
    for line in capsys.readouterr().out.splitlines():
        if "with the record included." in line:
            match = re.search(r"Gumbel ([+-]\d+\.\d{2}), GEV ([+-]\d+\.\d{2})\.$", line)
            assert match, line
            changes.extend(map(float, match.groups()))
    assert changes == pytest.approx([float(row["difference"]) for row in read_summary(target)], abs=0.005)


def test_grouped_summary_csv_retains_source_metadata(tmp_path: Path, capsys) -> None:
    source = tmp_path / "annual peaks.csv"
    source.write_bytes(
        (
            "\r\n STATION  , Water_Year , PEAK_M3S ,Peak_Date,Note,complete_summer\r\n\r\n"
            " 001 ,2019,100,2019-05-01,checked,TRUE\r\n"
            "002,2021,830,2021-04-25,checked,TRUE\r\n"
            '001,2024,"1,600",2023-08-11,"checked\r\nby field crew",TRUE\r\n'
            "002,2019,590,2019-05-12,checked,TRUE\r\n"
            '001,2018,"1,100",2018-05-04,checked,TRUE\r\n'
            "002,2020,710,2020-03-31,checked,TRUE\r\n"
            '001,2023,"1,200",2023-04-24,checked,TRUE\r\n'
            "002,2022,990,2022-05-05,checked,TRUE\r\n"
            '001,2020,"1,300",2020-04-22,checked,TRUE\r\n'
            "001,2022,,,incomplete,FALSE\r\n"
        ).encode("utf-8-sig"),
    )
    target = tmp_path / "handoff.csv"
    args = [str(source), "--summary-csv", str(target), "--station-column", " station ",
            "--year-column", "WATER_YEAR", "--column", "peak_m3s", "--date-column", "peak_date",
            "--period", "20", "--period", "50", *SIMULATION]

    assert main(args) == 0
    output = capsys.readouterr()
    assert "001" in output.out and "002" in output.out
    assert "2021-2022" in output.out
    assert "Wrote 8 summary rows" in output.out

    rows = read_summary(target)
    assert [(row["station"], float(row["return_period"]), row["model"]) for row in rows] == [
        (station, period, model)
        for station in ("001", "002")
        for period in (20, 50)
        for model in ("gumbel-lmom", "gev-lmom")
    ]
    gumbel, gev = rows[:2]
    assert gumbel.keys() == {
        "station", "source_file", "peak_column", "sample_start_year", "sample_end_year",
        "block_count", "missing_years", "record_value", "record_year", "record_date",
        "record_csv_line", "return_period", "model", "return_level_with_record",
        "return_level_without_record", "difference", "support_with_record",
        "support_without_record", "fit_status", "reference_proportion",
    }
    assert gumbel["source_file"] == source.name
    assert gumbel["peak_column"].strip().lower() == "peak_m3s"
    assert (gumbel["sample_start_year"], gumbel["sample_end_year"], gumbel["block_count"]) == (
        "2018", "2024", "5",
    )
    assert gumbel["missing_years"] == "2021-2022"
    assert float(gumbel["record_value"]) == 1600
    assert (gumbel["record_date"], gumbel["record_year"], gumbel["record_csv_line"]) == (
        "2023-08-11", "2024", "6",
    )
    assert (gumbel["support_with_record"], gumbel["support_without_record"], gumbel["fit_status"]) == (
        "true", "true", "ok",
    )
    assert (gev["support_with_record"], gev["support_without_record"], gev["fit_status"]) == (
        "true", "false", "descriptive",
    )
    assert rows[4]["missing_years"] == ""
    assert rows[4]["block_count"] == "4"

    assert main([*args, "--details"]) == 0
    stations = json.loads(capsys.readouterr().out)["stations"]
    assert [station["station"] for station in stations] == ["001", "002"]
    assert stations[0]["missing_years"] == [2021, 2022]
    assert stations[0]["record_csv_line"] == 6
    for csv_row, model, rank_key in zip(
        rows[:2], stations[0]["periods"][0]["models"], ("gumbel_p", "gev_grid_max_p"), strict=True,
    ):
        assert float(csv_row["return_level_with_record"]) == model["before"]
        assert float(csv_row["return_level_without_record"]) == model["after"]
        assert float(csv_row["difference"]) == model["delta"]
        assert float(csv_row["reference_proportion"]) == stations[0]["periods"][0]["calibration"][rank_key]


@pytest.mark.parametrize("station_args, label", [([], "annual.csv"), (["--station-column", "station"], "A")])
def test_single_annual_text_keeps_levels_ranks_and_record_metadata(
    tmp_path: Path, capsys, station_args: list[str], label: str,
) -> None:
    source = tmp_path / "annual.csv"
    source.write_text(
        "station,water_year,peak_date,peak_cfs\n"
        "A,1939,1939-04-09,40000\n"
        "A,1941,1941-03-18,95000\n"
        "A,1942,1942-02-17,70000\n"
        'A,1943,1942-10-16,"418,000"\n',
        encoding="utf-8",
    )

    args = [str(source), "--column", "peak_cfs", "--period", "50", *SIMULATION]
    assert main(args) == 0
    plain = capsys.readouterr().out.splitlines()
    assert main([*args, *station_args, "--year-column", "water_year", "--date-column", "peak_date"]) == 0
    annual = capsys.readouterr().out.splitlines()
    assert annual[0] == f"{label}, 50-year return levels with and without the record"
    for prefix in ("  Gumbel", "  GEV", "  Reference ranks:"):
        assert next(line for line in plain if line.startswith(prefix)) in annual
    assert f"Record 418000 at {source}:5, 1942-10-16, block 1943 (4 block maxima)." in annual
    assert f"{label} is missing year 1940." in annual
    assert any("--details" in line and "JSON" in line for line in annual)


@pytest.mark.parametrize(("second_row", "column", "diagnostic"), [
    ("A,2020,200,2020-05-17", "year", "first on line 2"),
    ("A,2021,,2021-05-17", "peak", "finite number"),
    ('A,2021,"12,34",2021-05-17', "peak", "groups of three"),
    ("A,2021,nan,2021-05-17", "peak", "finite number"),
    ("A,2021", "peak", "finite number"),
    (",2021,200,2021-05-17", "station", "Enter a station name or identifier"),
    ("A,,200,2021-05-17", "year", "enter a whole year"),
    ("A,2021.5,200,2021-05-17", "year", "enter a whole year"),
    ("A,2021,200,2021-02-29", "date", "enter a valid date in YYYY-MM-DD format"),
])
def test_bad_input_identifies_source_and_keeps_existing_handoff(
    tmp_path: Path, capsys, second_row: str, column: str, diagnostic: str,
) -> None:
    source = tmp_path / "input.csv"
    source.write_text(f"station,year,peak,date\nA,2020,100,2020-05-05\n\n{second_row}\n", encoding="utf-8")
    target = tmp_path / "handoff.csv"
    target.write_text("previous result\n", encoding="utf-8")

    assert main([str(source), "--station-column", "station", "--year-column", "year",
                 "--column", "peak", "--date-column", "date", "--summary-csv", str(target), *SIMULATION]) == 2
    error = capsys.readouterr().err
    assert f"{source}: CSV line 4, column {column!r}" in error
    assert diagnostic in error
    if "first on line 2" in diagnostic:
        assert "duplicate year 2020" in error and "one annual peak" in error
    assert target.read_text(encoding="utf-8") == "previous result\n"


@pytest.mark.parametrize("peak_date", ["2019-06-01", "2026-01-01"])
def test_summary_rejects_peak_date_outside_block_years(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], peak_date: str,
) -> None:
    source = tmp_path / "bad-date.csv"
    source.write_text(
        "water_year,peak_date,discharge\n"
        "2022,2022-06-12,619\n2023,2023-06-12,440\n2024,2024-06-12,761\n"
        f"2025,{peak_date},1520\n",
        encoding="utf-8",
    )
    target = tmp_path / "handoff.csv"
    target.write_text("previous result\n", encoding="utf-8")

    assert main([str(source), "--year-column", "water_year", "--date-column", "peak_date",
                 "--column", "discharge", "--summary-csv", str(target), *SIMULATION]) == 2
    error = capsys.readouterr().err
    assert f"{source}: CSV line 5, column 'peak_date'" in error
    assert peak_date in error and "'water_year'" in error and "2025" in error
    assert "Check the peak date and the block-ending year" in error
    assert target.read_text(encoding="utf-8") == "previous result\n"


def test_summary_without_metadata_uses_file_name(tmp_path: Path) -> None:
    source = tmp_path / "maxima.csv"
    source.write_text("maximum_c\n1\n11\n12\n13\n16\n", encoding="utf-8")
    target = tmp_path / "handoff.csv"
    target.write_text("previous result\n", encoding="utf-8")

    assert main([str(source), "--summary-csv", str(target), "--period", "50", *SIMULATION]) == 0
    rows = read_summary(target)
    assert len(rows) == 2
    assert all(row["station"] == source.name and row["source_file"] == source.name for row in rows)
    assert all(row["record_csv_line"] == "6" and row["record_date"] == "" for row in rows)
    assert all(row["sample_start_year"] == row["sample_end_year"] == "" for row in rows)


@pytest.mark.parametrize("existing_target", [True, False], ids=["existing", "dangling"])
def test_summary_refuses_output_symlink(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], existing_target: bool,
) -> None:
    source = tmp_path / "pos.csv"
    source.write_text("maximum_c\n1\n2\n3\n4\n5\n6\n", encoding="utf-8")
    approved = tmp_path / "approved.csv"
    if existing_target:
        approved.write_text("separate approved file\n", encoding="utf-8")
    link = tmp_path / "link.csv"
    link.symlink_to(approved.name)

    result = main([str(source), "--period", "50", "--draws", "19", "--seed", "17",
                   "--summary-csv", str(link)])

    assert result == 2
    assert f"{link}: --summary-csv points to a symlink. Choose a regular output file." in capsys.readouterr().err
    assert link.is_symlink() and link.readlink() == Path(approved.name)
    if existing_target:
        assert approved.read_text(encoding="utf-8") == "separate approved file\n"
    else:
        assert not approved.exists()


def test_daily_summary_uses_retained_block_years(tmp_path: Path) -> None:
    source = tmp_path / "daily.csv"
    source.write_text(
        "date,value\n2018-02-02,100\n2019-02-03,120\n2021-02-04,130\n2022-02-05,180\n",
        encoding="utf-8",
    )
    target = tmp_path / "handoff.csv"

    assert main([str(source), "--daily", "--season-months", "2-2", "--min-coverage", "0.03",
                 "--summary-csv", str(target), "--period", "50", *SIMULATION]) == 0
    gumbel = read_summary(target)[0]
    assert (gumbel["sample_start_year"], gumbel["sample_end_year"], gumbel["block_count"]) == (
        "2018", "2022", "4",
    )
    assert gumbel["missing_years"] == "2020"
    assert (gumbel["record_date"], gumbel["record_year"], gumbel["record_csv_line"]) == (
        "2022-02-05", "2022", "5",
    )
