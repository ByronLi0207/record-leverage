import importlib.util
from pathlib import Path

import numpy as np
import pytest

from record_leverage.core import Fit


def load_builder():
    path = Path(__file__).resolve().parents[1] / "validation/build_case.py"
    spec = importlib.util.spec_from_file_location("case_builder", path)
    assert spec is not None and spec.loader is not None
    builder = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(builder)
    return builder


def test_interval_withheld_when_fit_excludes_observations() -> None:
    builder = load_builder()
    result = builder.bootstrap_levels(Fit(0.0, 1.0, -0.2), (50,), "gev-lmom",
                                      np.full((9, 7), 0.5), None, support_ok=False)
    assert result == (None, 0, 0)


def test_gumbel_bootstrap_is_seeded_and_returns_ordered_bounds() -> None:
    builder = load_builder()
    u = np.random.default_rng(8).random((29, 15))
    fit = Fit(0.0, 1.0, 0.0)
    result = builder.bootstrap_levels(fit, (20, 50), "gumbel-lmom", u, None, support_ok=True)
    assert result == builder.bootstrap_levels(fit, (20, 50), "gumbel-lmom", u, None, support_ok=True)
    intervals, valid, total = result
    assert valid == total == 29
    assert all(lower < upper for lower, upper in intervals)
    assert intervals[1][1] > intervals[0][1]


def test_independent_lmom_audits_all_fit_parameters_and_periods() -> None:
    builder = load_builder()
    sample = np.array([0, 1, 2, 2.2, 2.5, 3, 3.4, 4.3, 4.7, 8.1])
    checks = builder.compare_independent(sample, (20, 50))
    assert len(checks) == 24
    assert {check["quantity"] for check in checks} >= {
        "location", "scale", "shape", "q20", "q50", "upper_endpoint"
    }
    assert max(row["abs_error"] for row in checks) < 1e-5
