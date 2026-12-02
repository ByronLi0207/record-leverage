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
    with pytest.raises(ValueError, match="nonfinite.*3"):
        read_sample(output, "peak")


def test_short_csv_row_cannot_bypass_declared_completeness(tmp_path: Path) -> None:
    output = tmp_path / "maxima.csv"
    output.write_text("peak,complete_summer\n24,FALSE\n28,TRUE\n100\n", encoding="utf-8")
    with pytest.raises(ValueError, match="missing completeness flag on CSV line 4"):
        read_sample(output, "peak")

    output.write_text("peak\n24\n28\n100\n", encoding="utf-8")
    assert read_sample(output, "peak") == [24.0, 28.0, 100.0]


@pytest.mark.parametrize("duplicated", ["complete_summer", "peak"])
def test_duplicate_headers_cannot_replace_the_record(tmp_path: Path, duplicated: str) -> None:
    output = tmp_path / "maxima.csv"
    maximum = "45,TRUE,FALSE" if duplicated == "complete_summer" else "45,TRUE,30"
    filler = "TRUE" if duplicated == "complete_summer" else "32"
    output.write_text(f"peak,complete_summer,{duplicated}\n32,TRUE,{filler}\n{maximum}\n")
    with pytest.raises(ValueError, match=f"duplicate CSV column.*{duplicated}"):
        read_sample(output, "peak")
