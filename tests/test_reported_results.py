"""Check that the displayed release example stays synchronized with validation."""

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
README = (ROOT / "README.md").read_text(encoding="utf-8")


def test_readme_case_table_rounds_estimates_and_shifts_independently() -> None:
    case = json.loads((ROOT / "validation/case.json").read_text(encoding="utf-8"))
    period = next(row for row in case["periods"] if row["period"] == 50)
    rows = [line for line in README.splitlines() if line.startswith(("| Gumbel", "| GEV"))]
    assert len(rows) == len(period["models"])
    for text, model in zip(rows, period["models"]):
        _, before, after, shift, interval = [part.strip() for part in text.strip("|").split("|")]
        assert before == f"{model['before']:.3f}"
        assert after == f"{model['after']:.3f}"
        assert shift == f"{model['delta']:+.3f}"
        if model["support_ok"]:
            lo, hi = model["interval"]
            assert interval == f"{lo:.3f}–{hi:.3f}"
        else:
            assert "Withheld" in interval
            assert f"{model['endpoint_before']:.2f}°C" in README
    assert f"{case['record']['value']:.1f}°C" in README
    assert f"{period['calibration']['gev_grid_max_p']:.2%}" in README


def test_readme_simulated_rates_match_the_study_results() -> None:
    study = json.loads((ROOT / "validation/study_summary.json").read_text(encoding="utf-8"))
    rates = study["gumbel_50"]
    assert f"{rates['matched']['rate']:.2%}" in README
    assert f"{rates['arbitrary_year_reference']['rate']:.2%}" in README
    low, high = study["readme_numbers"]["range_known_shape_gev_D"]
    assert f"{low:.2%}–{high:.2%}" in README
