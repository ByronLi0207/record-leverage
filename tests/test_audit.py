import json
from pathlib import Path
import secrets

import numpy as np
import pytest

from record_leverage.audit import analyze
from record_leverage.cli import main


VALUES = [33.8, 35.4, 36.1, 34.2, 35.7, 36.8, 35.0, 34.8, 37.4, 41.3]


def test_seeded_audit_reports_grid_and_common_period_adjustment() -> None:
    report = analyze(VALUES, periods=[20, 50], grid=[-0.2, 0, 0.2], draws=99, seed=1)
    assert report == analyze(VALUES, periods=[20, 50], grid=[-0.2, 0, 0.2], draws=99, seed=1)
    assert report["record_index"] == 9
    rows = report["periods"]
    for row in rows:
        cal = row["calibration"]
        assert cal["grid_shapes"] == [-0.2, 0, 0.2]
        assert cal["gev_grid_max_p"] == max(cal["gev_grid_p"])
        assert cal["resolution"] == 0.01
    assert rows[0]["calibration"]["gev_bonferroni_p"] == min(
        1, 2 * min(row["calibration"]["gev_grid_max_p"] for row in rows)
    )


def test_calibration_matches_references_scored_in_draw_order() -> None:
    options = {"periods": [2, 20, 50], "grid": [-3, -0.3, 0, 0.2], "draws": 199, "seed": 17}
    ordinary = analyze(VALUES, **options)
    with_demo = analyze(VALUES, **options, include_mismatched=True)
    assert [row["calibration"] for row in ordinary["periods"]] == [
        row["calibration"] for row in with_demo["periods"]
    ]


def test_fit_comparison_is_affine_equivariant_and_breaks_record_ties_first() -> None:
    report = analyze([*VALUES, VALUES[-1]], [50], [0.0], draws=99, seed=3)
    shifted = analyze([11 + 1.8 * x for x in [*VALUES, VALUES[-1]]], [50], [0.0], draws=99, seed=3)
    assert report["record_index"] == 9
    row, transformed = report["periods"][0], shifted["periods"][0]
    for low, high in zip(row["models"], transformed["models"]):
        assert high["before"] == pytest.approx(11 + 1.8 * low["before"])
        assert high["delta"] == pytest.approx(1.8 * low["delta"])
        assert high["support_ok"] == low["support_ok"]
    assert row["calibration"]["gev_grid_p"] == transformed["calibration"]["gev_grid_p"]


@pytest.mark.parametrize("periods,grid,draws", [([1], [0], 9), ([20, 20], [0], 9),
                                                 ([20], [np.nan], 9), ([20], [0], 0)])
def test_invalid_audit_settings(periods: list[int], grid: list[float], draws: int) -> None:
    with pytest.raises(ValueError):
        analyze(VALUES, periods, grid, draws=draws)


def test_cli_writes_portable_json(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    sample = tmp_path / "sample.csv"
    sample.write_text("x\n" + "\n".join(map(str, VALUES)) + "\n")
    assert main([str(sample), "--column", "x", "--period", "50", "--draws", "19", "--json"]) == 0
    report = json.loads(capsys.readouterr().out)
    assert report["n"] == 10
    assert report["reference_sampling"] == "fresh_random"
    assert 0 <= report["reference_seed"] < 2**53
    assert report["periods"][0]["calibration"]["reference_draws"] == 19
    assert main([str(sample), "--column", "absent"]) == 2
    assert "does not contain" in capsys.readouterr().err


def test_cli_text_shows_small_nonzero_change(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    sample = tmp_path / "annual-small.csv"
    sample.write_text("peak_m\n1.010\n1.021\n1.015\n1.019\n1.022\n1.020\n1.023\n", encoding="utf-8")

    assert main([str(sample), "--column", "peak_m", "--period", "50", "--draws", "99", "--seed", "17"]) == 0
    gumbel = next(line for line in capsys.readouterr().out.splitlines() if "Gumbel · L-moments:" in line)
    assert "1.03 and 1.03" in gumbel
    assert float(gumbel.split("change ")[1]) == pytest.approx(0.00066957, rel=0.001)


@pytest.mark.parametrize(("shape_args", "draws", "gev_rank"), [
    ([], 20000, 0.0407),
    (["--shape", "0"], 20000, 1 / 20001),
    (["--shape", "0"], 15000, 1 / 15001),
])
def test_cli_text_keeps_small_reference_ranks_positive(
    shape_args: list[str], draws: int, gev_rank: float, tmp_path: Path, capsys: pytest.CaptureFixture[str],
) -> None:
    sample = tmp_path / "rank.csv"
    sample.write_text("maximum_c\n" + "\n".join(map(str, range(100, 120))) + "\n250\n", encoding="utf-8")

    assert main([str(sample), "--period", "50", "--draws", str(draws), "--seed", "17", *shape_args]) == 0
    prefix = "  Reference ranks: Gumbel "
    output = capsys.readouterr().out
    ranks = next(line.removeprefix(prefix) for line in output.splitlines() if line.startswith(prefix))
    gumbel, gev = ranks.split(", largest GEV rank ")
    assert float(gumbel) == pytest.approx(1 / (draws + 1), rel=0.001, abs=0)
    assert float(gev.split()[0]) == pytest.approx(gev_rank, rel=0.001, abs=0)


def test_cli_text_explains_invalid_reference_fits(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    sample = tmp_path / "coarse.csv"
    sample.write_text("maximum_c\n0\n0\n1\n2\n4\n", encoding="utf-8")

    assert main([str(sample), "--period", "50", "--shape", "0", "--draws", "99", "--seed", "17",
                 "--rounding-quantum", "1", "--reference-location", "0", "--reference-scale", "0.1"]) == 0
    output = capsys.readouterr().out
    assert "Reference ranks: Gumbel 1.0000, largest GEV rank 1.0000 (shape 0)." in output
    assert "Invalid reference fits: Gumbel 99/99, GEV shape 0 99/99." in output
    assert "Ranks count valid changes" in output
    assert "Invalid reference fits also count conservatively in the upper tail." in output


def test_cli_date_column_error_explains_annual_options(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    sample = tmp_path / "cedar.csv"
    sample.write_text("peak_date,discharge\n2024-11-23,1520\n", encoding="utf-8")

    assert main([str(sample), "--column", "discharge", "--date-column", "peak_date",
                 "--period", "50", "--seed", "26012021"]) == 2
    error = capsys.readouterr().err
    assert str(sample) in error and "peak_date" in error
    assert "--daily for daily readings" in error
    assert "For annual peaks, add --year-column, --station-column or --summary-csv." in error


@pytest.mark.parametrize("values", [[0, 0, 1, 2], [0, 1, 1, 2]])
def test_cli_keeps_gumbel_when_record_withheld_gev_fails(
    values: list[int], tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    sample = tmp_path / "ties.csv"
    sample.write_text("x\n" + "\n".join(map(str, values)) + "\n")
    assert main([str(sample), "--column", "x", "--period", "50", "--draws", "19", "--seed", "1", "--json"]) == 0
    report = json.loads(capsys.readouterr().out)
    row = report["periods"][0]
    gumbel, gev = row["models"]
    assert gumbel["status"] == "ok" and gumbel["delta"] is not None
    assert row["calibration"]["gumbel_p"] is not None
    assert gev["status"] == "unavailable" and "record-withheld" in gev["reason"]
    assert gev["before"] is None and gev["delta"] is None
    cal = row["calibration"]
    assert cal["gev_grid_p"] == [None] * len(cal["grid_shapes"])
    assert cal["gev_grid_max_p"] is cal["gev_bonferroni_p"] is cal["statistic_gev"] is None


@pytest.mark.parametrize("scale", [1, 8])
def test_audit_keeps_signed_shift_after_large_representable_translation(scale: int) -> None:
    values = np.array([0, 2, 4, 8, 12, 14], dtype=float)
    baseline = analyze(values, [50], [0], draws=99, seed=10)["periods"][0]
    translated = analyze(scale * values + 1e16, [50], [0], draws=99, seed=10)["periods"][0]
    for fitted, moved, key in zip(
        baseline["models"], translated["models"], ("statistic_gumbel", "statistic_gev")
    ):
        assert moved["delta"] == pytest.approx(scale * fitted["delta"], rel=0, abs=1e-12)
        score = translated["calibration"][key]
        assert score == pytest.approx(baseline["calibration"][key], rel=0, abs=1e-12)
        assert moved["delta"] == score * moved["parameters_before"]["scale"]


@pytest.mark.parametrize(("values", "unit"), [
    ([-5, -3, -2, 4], 2.0**1021),
    ([2, 4, 6, 12], 2.0**-1074),
])
def test_audit_preserves_ranks_when_input_units_are_extreme(values, unit) -> None:
    standard = analyze(values, [2], draws=99, seed=17)["periods"][0]
    converted = [value * unit for value in values]
    row = analyze(converted, [2], draws=99, seed=17)["periods"][0]
    assert row["calibration"] == standard["calibration"]
    for fitted, expected in zip(row["models"], standard["models"]):
        assert fitted["status"] == "ok"
        for key in ("before", "after", "delta"):
            assert fitted[key] == pytest.approx(expected[key] * unit, rel=1e-14, abs=0)
        assert fitted["support_ok"] == expected["support_ok"]


def test_large_record_does_not_erase_variation_in_small_remaining_values() -> None:
    report = analyze([1e-307, 2e-307, 3e-307, 1e308], [2], draws=19, seed=17)
    gumbel = report["periods"][0]["models"][0]
    assert gumbel["status"] == "ok"
    assert gumbel["after"] == pytest.approx(1.7973467971120203e-307, rel=1e-13, abs=0)


@pytest.mark.parametrize(("values", "message"), [
    ([0, 0, 0, 0], "all block maxima are equal"),
    ([0, 0, 0, 1000], "all maxima left after removing the record are equal"),
])
def test_constant_block_maxima_error_describes_the_missing_variation(values, message) -> None:
    with pytest.raises(ValueError, match=message + ".*varied maxima"):
        analyze(values, [50], draws=9, seed=17)


def test_default_uses_new_seed_and_explicit_seed_replays_same_reference(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    seeds = iter([444, 555])
    monkeypatch.setattr(secrets, "randbits", lambda bits: next(seeds))
    first, second = (analyze(VALUES, [50], [0], draws=19) for _ in range(2))
    assert [result["reference_seed"] for result in (first, second)] == [444, 555]
    assert first["reference_sampling"] == second["reference_sampling"] == "fresh_random"
    replay = analyze(VALUES, [50], [0], draws=19, seed=first["reference_seed"])
    assert replay["reference_sampling"] == "fixed_seed"
    assert first["periods"] == replay["periods"]


def test_reordering_observations_keeps_the_stationary_comparisons() -> None:
    sample = [1, 2, 2, 3, 7]
    first = analyze(sample, [50], [0], draws=19, seed=2)
    reordered = analyze([sample[-1], *sample[:-1]], [50], [0], draws=19, seed=2)
    assert (first["record_index"], reordered["record_index"]) == (4, 0)
    assert first["periods"] == reordered["periods"]


def test_large_seed_survives_binary64_json_and_replays() -> None:
    seed = 2**53 + 1
    first = analyze(VALUES, [50], [0], draws=19, seed=seed)
    serialized = json.loads(json.dumps(first), parse_int=float)
    assert serialized["reference_seed"] == str(seed)
    assert analyze(VALUES, [50], [0], draws=19, seed=serialized["reference_seed"]) == first
    safe = analyze(VALUES, [50], [0], draws=19, seed=2**53 - 1)
    assert safe["reference_seed"] == 2**53 - 1


def test_known_measurement_rounds_references_and_uses_observed_bin_scores() -> None:
    from fractions import Fraction
    from itertools import combinations

    from record_leverage import RoundedReference, gev_ppf, rank_p, score_samples

    measurement = RoundedReference(0.2, 0.72, 0.6, 0.1)
    bins = np.asarray([0, 1, 2, 4, 5, 8, 11])
    values = [float(str((1 + 2 * code) / 10)) for code in bins]
    report = analyze(values, [50], [0], draws=199, seed=123, measurement=measurement)
    assert report["reference_measurement"] == {
        "kind": "nearest", "quantum": 0.2, "location": 0.72, "scale": 0.6, "origin": 0.1,
    }
    row = report["periods"][0]
    draws = gev_ppf(np.random.default_rng(123).random((199, len(values))), 0.0)
    reference = np.rint((0.72 - 0.1) / 0.2 + (0.6 / 0.2) * draws)

    def record_order(values):
        ordered = sorted(map(int, values))
        if ordered[0] == ordered[-2]:
            return None
        gaps = sum(b - a for a, b in combinations(ordered, 2))
        return Fraction(len(ordered) * ordered[-1] - sum(ordered), gaps)

    observed_order = record_order(bins)
    assert observed_order is not None
    expected_tail = sum(value is None or value >= observed_order for value in map(record_order, reference))
    assert row["calibration"]["gumbel_p"] == (expected_tail + 1) / (len(reference) + 1)
    gev_observed = score_samples(bins[None, :], [50], "gev")[0, 0]
    assert row["calibration"]["gev_grid_max_p"] == rank_p(score_samples(reference, [50], "gev")[:, 0], gev_observed)
    for name, result in zip(("gumbel", "gev"), row["models"]):
        score = score_samples(bins[None, :], [50], name)[0, 0]
        assert row["calibration"][f"statistic_{name}"] == score
        assert result["delta"] == pytest.approx(score * result["parameters_before"]["scale"])
    continuous = analyze(values, [50], [0], draws=199, seed=123)
    assert "reference_measurement" not in continuous
    assert continuous["periods"][0]["models"][0]["before"] == pytest.approx(row["models"][0]["before"])


def test_known_measurement_requires_an_observation_on_the_declared_grid() -> None:
    from record_leverage import RoundedReference

    with pytest.raises(ValueError, match="quantum and reference scale must be positive"):
        RoundedReference(0.0, 1.0, 1.0)
    with pytest.raises(ValueError, match="declared rounding grid"):
        analyze([0, 1, 2, 3.2, 5], [50], draws=19, seed=1, measurement=RoundedReference(1.0, 0.0, 1.0))


@pytest.mark.parametrize("values,quantum,location,scale,seed,draws,expected", [
    ([1, 3, 0, 1, 5, 1, 1, 1], 1.0, 0.5, 0.5, 105, 999, 0.055),
    ([0, 0, 0, 1, 3.5], 0.5, 0.0, 1.0, 4, 9999, 0.0504),
])
def test_rounded_gumbel_inclusive_rank_near_five_percent(
    values, quantum, location, scale, seed, draws, expected,
) -> None:
    from record_leverage import RoundedReference

    report = analyze(values, [50], [0], draws=draws, seed=seed,
                     measurement=RoundedReference(quantum, location, scale))
    assert report["periods"][0]["calibration"]["gumbel_p"] == expected


def test_rounded_gumbel_counts_identical_ratios_from_different_samples(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from record_leverage import RoundedReference
    from record_leverage import audit

    # Both exact scores have record-order ratio 3/7. The reference's first
    # value is also a maximum, so its deliberate first deletion ties too.
    monkeypatch.setattr(audit, "gev_ppf", lambda uniforms, shape: np.array([[5, 0, 1, 2, 5]]))
    report = analyze([0, 0, 4, 4, 5], [50], [0], draws=1, seed=1,
                     measurement=RoundedReference(1, 0, 1), include_mismatched=True)
    assert report["periods"][0]["calibration"]["gumbel_p"] == 1.0
    assert report["periods"][0]["demonstration"]["gumbel_mismatched_rank"] == 1.0


def test_rounded_gumbel_distinguishes_adjacent_ratios_and_reverses_for_short_period(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from record_leverage import RoundedReference
    from record_leverage import audit

    # The fraction (2s - 1)/(4s - 1) increases strictly with s. These two
    # integer spreads differ by one, but the fractions round to the same float.
    high_bin = 2**52 - 1
    reference = np.array([[-high_bin, -high_bin + 1, high_bin - 1, high_bin - 1]])
    monkeypatch.setattr(audit, "gev_ppf", lambda uniforms, shape: reference)
    values = [-high_bin, -high_bin + 1, high_bin, high_bin]
    report = analyze(values, [50, 1.01], [0], draws=1, seed=1,
                     measurement=RoundedReference(1, 0, 1))
    assert [row["calibration"]["gumbel_p"] for row in report["periods"]] == [0.5, 1.0]


def test_rounded_gumbel_invalid_references_depend_on_the_deletion_rule(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from record_leverage import RoundedReference
    from record_leverage import audit

    observed = [0, 0, 4, 4, 5]
    reference = np.array([observed, [0, 0, 0, 0, 5], [5, 0, 0, 0, 0]])
    monkeypatch.setattr(audit, "gev_ppf", lambda uniforms, shape: reference)
    report = analyze(observed, [50], [0], draws=3, seed=1,
                     measurement=RoundedReference(1, 0, 1), include_mismatched=True)
    row = report["periods"][0]
    assert row["calibration"]["gumbel_invalid_reference_fits"] == 2
    assert row["calibration"]["gumbel_p"] == 1.0
    assert row["demonstration"]["gumbel_mismatched_rank"] == 0.5


def test_cli_fails_when_both_models_are_unavailable(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    sample = tmp_path / "ties.csv"
    sample.write_text("x\n0\n0\n0\n2\n")
    assert main([str(sample), "--column", "x", "--draws", "9"]) == 2
    output = capsys.readouterr()
    assert output.out == ""
    assert "neither Gumbel nor GEV" in output.err


@pytest.mark.parametrize("kwargs", [{"draws": 1.5}, {"seed": 1.5}])
def test_audit_requires_integer_draws_and_seed(kwargs: dict[str, float]) -> None:
    with pytest.raises(ValueError, match="must be integers"):
        analyze(VALUES, [50], [0], **kwargs)


def test_cli_record_identifies_source_line_after_filtering(tmp_path: Path, capsys) -> None:
    sample = tmp_path / "peaks.csv"
    sample.write_text('x,complete_summer,note\n4,true,\n9,false,\n\n5,true,\n6,true,\n7,true,"one\ntwo"\n')
    assert main([str(sample), "--column", "x", "--period", "50", "--draws", "19", "--seed", "2", "--json"]) == 0
    report = json.loads(capsys.readouterr().out)
    assert report["record_index"] == 3
    assert report["record_csv_line"] == 7
    assert report["record_value"] == 7


def test_mismatched_rank_is_an_explicit_demonstration() -> None:
    options = {"periods": [50], "draws": 49, "seed": 2}
    period = analyze(VALUES, **options)["periods"][0]
    assert "naive_p" not in period["calibration"]
    assert "demonstration" not in period
    with_demo = analyze(VALUES, **options, include_mismatched=True)["periods"][0]
    assert with_demo["calibration"] == period["calibration"]
    assert with_demo["demonstration"]["valid_for_alerts"] is False
    assert 0 < with_demo["demonstration"]["gumbel_mismatched_rank"] <= 1
