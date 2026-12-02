"""Regenerate the public case, comparison fits and independent numerical audit."""

from __future__ import annotations

import csv
import json
import math
from pathlib import Path
from typing import Any

from lmoments3 import distr
import numpy as np
from numpy.typing import NDArray
from scipy import stats

from record_leverage.audit import PERIODS, SHAPES, analyze, compare_fits
from record_leverage.core import Fit, fit_lmom, fit_mle, gev_log_likelihood, gev_ppf
from record_leverage.data import summer_maxima, verify_station_member, write_maxima

REPO = Path(__file__).resolve().parents[1]
VALIDATION = REPO / "validation"
FIRST_YEAR, LAST_YEAR, REFERENCE_YEAR = 1951, 2023, 2021
BOOTSTRAP_DRAWS = 399
BOOTSTRAP_SEED = 2026120201


def write_json(path: Path, payload: Any) -> None:
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2, allow_nan=False) + "\n",
                    encoding="utf-8")


def write_rows(path: Path, rows: list[dict[str, Any]]) -> None:
    with path.open("w", newline="", encoding="utf-8") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def compare_independent(values: NDArray[np.float64], periods: tuple[float, ...]) -> list[dict[str, Any]]:
    """Match the full and withheld L-moment paths to a separate implementation."""
    rows: list[dict[str, Any]] = []
    withheld = np.delete(values, int(np.argmax(values)))
    for name, distribution in (("gumbel", distr.gum), ("gev", distr.gev)):
        for subset, sample in (("full", values), ("withheld", withheld)):
            estimate = fit_lmom(sample, name)
            independent = distribution.lmom_fit(sample)
            location, scale = map(float, (independent["loc"], independent["scale"]))
            shape = -float(independent.get("c", 0.0))
            entries: list[tuple[str, float | None, float | None]] = [
                ("location", estimate.location, location),
                ("scale", estimate.scale, scale),
                ("shape", estimate.shape, shape),
                ("upper_endpoint", estimate.upper_endpoint() if estimate.shape < 0 else None,
                 location - scale / shape if shape < 0 else None),
            ]
            for period in periods:
                entries.append((f"q{period:g}", estimate.return_level(period),
                                float(distribution.ppf(1 - 1 / period, **independent))))
            for quantity, actual, target in entries:
                if actual is None or target is None:
                    if actual != target:
                        raise AssertionError(f"Unbounded endpoint disagreement for {name} {subset}")
                    error = 0.0
                else:
                    error = abs(actual - target)
                    if not math.isclose(actual, target, rel_tol=1e-6, abs_tol=1e-5):
                        raise AssertionError(f"Independent fit mismatch for {name} {subset} {quantity}: "
                                             f"{actual} vs {target}")
                rows.append({"model": name, "sample": subset, "quantity": quantity,
                             "estimate": actual, "independent": target, "abs_error": error})
    return rows


def bootstrap_levels(
    fit: Fit,
    periods: tuple[float, ...],
    model_id: str,
    uniforms: NDArray[np.float64],
    times: NDArray[np.float64] | None,
    *,
    support_ok: bool,
) -> tuple[list[list[float]] | None, int, int]:
    """Percentile intervals under the fitted full-sample model at time zero."""
    if not support_ok:
        return None, 0, 0
    unit = gev_ppf(uniforms, fit.shape)
    trend = 0.0 if times is None else fit.slope * times
    samples = fit.location + trend + fit.scale * unit
    rows = []
    for sample in samples:
        try:
            if model_id.endswith("lmom"):
                generated_fit = fit_lmom(sample, model_id.split("-")[0])
            else:
                generated_fit = fit_mle(sample, times)
            levels = [generated_fit.return_level(period) for period in periods]
        except (ValueError, RuntimeError, FloatingPointError):
            continue
        if np.isfinite(levels).all():
            rows.append(levels)
    if len(rows) < 0.9 * len(samples):
        return None, len(rows), len(samples)
    return np.quantile(rows, (0.025, 0.975), axis=0).T.tolist(), len(rows), len(samples)


def shape_profile(values: NDArray[np.float64], best: Fit) -> dict[str, Any]:
    best_value = gev_log_likelihood(best, values)
    offsets, independent_offsets = [], []
    location = float(np.median(values))
    for shape in SHAPES:
        fitted = gev_log_likelihood(fit_mle(values, shape=shape), values)
        scale = max(float(np.std(values)), 1.2 * float(np.max(-shape * (values - location))))
        independent = stats.genextreme.fit(values, f0=-shape, loc=location, scale=scale)
        reference = float(stats.genextreme.logpdf(values, *independent).sum())
        if not math.isclose(fitted, reference, abs_tol=1e-6, rel_tol=1e-8):
            raise AssertionError(f"Fixed-shape likelihood disagrees at shape {shape:g}")
        offsets.append(fitted - best_value)
        independent_offsets.append(reference - best_value)
    return {"grid_shapes": list(SHAPES), "relative_log_likelihood": offsets,
            "scipy_relative_log_likelihood": independent_offsets,
            "MLE_shape": best.shape, "reference_log_likelihood": best_value}


def fixed_scale_check(values: NDArray[np.float64]) -> dict[str, float]:
    """Independent direct maximization identity for the known-scale subproblem."""
    beta = 1.0
    shifted = (values - values.mean()) / beta
    weights = np.exp(-shifted)
    record = int(np.argmax(values))
    direct = beta * (np.log(len(values) / weights.sum())
                     - np.log((len(values) - 1) / np.delete(weights, record).sum()))
    ratio = weights.min() / weights.sum()
    identity = beta * (np.log(len(values) / (len(values) - 1)) + np.log1p(-ratio))
    if abs(direct - identity) > 1e-12:
        raise AssertionError("fixed-scale analytic and direct fits differ")
    return {"scale": beta, "direct": float(direct), "identity": float(identity),
            "absolute_error": float(abs(direct - identity))}


def build_case() -> None:
    frozen = verify_station_member(REPO / "data/kamloops-tmax.txt.gz", REPO / "data/provenance.json")
    summers = summer_maxima(frozen, FIRST_YEAR, LAST_YEAR)
    complete = [row for row in summers if row.complete_summer]
    x = np.asarray([row.maximum_c for row in complete], dtype=float)
    years = np.asarray([row.year for row in complete])
    times = (years - REFERENCE_YEAR) / 10
    report = analyze(x)
    index = report["record_index"]
    record = complete[index]
    kept = np.delete(x, index)
    kept_times = np.delete(times, index)

    mle = fit_mle(x)
    stationary = (mle, fit_mle(kept))
    trending = (fit_mle(x, times), fit_mle(kept, kept_times))
    reference_draws = np.random.default_rng(BOOTSTRAP_SEED).random((BOOTSTRAP_DRAWS, len(x)))
    reference_draws = np.maximum(reference_draws, np.nextafter(0.0, 1.0))
    for row in report["periods"]:
        row["models"] += [
            compare_fits("GEV · Stationary MLE", "gev-mle", *stationary, x, index, row["period"]),
            compare_fits("GEV · Location trend", "gev-trend", *trending, x, index, row["period"], times),
        ]
    if not all(row["support_ok"] and row["withheld_support_ok"] for row in report["periods"][0]["models"][2:]):
        raise AssertionError("support-constrained likelihood fit excluded a fitted observation")
    for row_index, model in enumerate(report["periods"][0]["models"]):
        fit = Fit(**model["parameters_before"])
        model_times = times if model["id"] == "gev-trend" else None
        intervals, successful, total = bootstrap_levels(fit, PERIODS, model["id"], reference_draws,
                                                       model_times, support_ok=model["support_ok"])
        for j, row in enumerate(report["periods"]):
            row["models"][row_index].update(
                interval=None if intervals is None else intervals[j],
                bootstrap_valid=successful, bootstrap_total=total,
            )

    checks = compare_independent(x, PERIODS)
    unconstrained_shape, _, _ = stats.genextreme.fit(x)
    report.update(
        station="Kamloops", climate_id="1163781", years=[FIRST_YEAR, LAST_YEAR],
        reference_year=REFERENCE_YEAR, complete_summers=len(complete),
        excluded_years=[row.year for row in summers if not row.complete_summer],
        record={"value": record.maximum_c, "year": record.year, "date": record.maximum_date.isoformat()},
        bootstrap={"seed": BOOTSTRAP_SEED, "draws_per_model": BOOTSTRAP_DRAWS, "nominal_level": 0.95,
                   "minimum_retained_fraction": 0.90},
        stationary_shape_profile=shape_profile(x, mle),
        independent_checks={
            "lmoments3_cases": len(checks),
            "lmoments3_max_absolute_error": max(row["abs_error"] for row in checks),
            "fixed_scale_gumbel": fixed_scale_check(x),
            "stationary_shape_from_scipy_unconstrained_fit": -float(unconstrained_shape),
        },
    )
    write_maxima(VALIDATION / "kamloops-summer-maxima.csv", summers)
    write_rows(VALIDATION / "independent-lmom.csv", checks)
    rows = []
    for period in report["periods"]:
        for model in period["models"]:
            interval = model["interval"] or [None, None]
            rows.append({
                "return_period": period["period"], "model": model["id"],
                "full_c": model["before"], "withheld_c": model["after"], "shift_c": model["delta"],
                "ci_lower_c": interval[0], "ci_upper_c": interval[1],
                "upper_endpoint_full_c": model["endpoint_before"], "support_ok_full": model["support_ok"],
                "upper_endpoint_withheld_c": model["endpoint_after"],
                "support_ok_withheld": model["withheld_support_ok"],
                "bootstrap_valid": model["bootstrap_valid"], "bootstrap_total": model["bootstrap_total"],
            })
    write_rows(VALIDATION / "case-fits.csv", rows)
    write_json(VALIDATION / "case.json", report)
    browser = REPO / "docs/case-data.js"
    browser.write_text("window.recordLeverage = " + (VALIDATION / "case.json").read_text().strip() + ";\n",
                       encoding="utf-8")
    print(f"Case: {len(complete)} complete summers; record {record.year} at {record.maximum_c:g} °C")
    print(f"Independent L-moments: {len(checks)} matched quantities; max absolute error "
          f"{report['independent_checks']['lmoments3_max_absolute_error']:.3g}")


if __name__ == "__main__":
    build_case()
