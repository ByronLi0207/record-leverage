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
from scipy.optimize import minimize_scalar

from record_leverage.audit import PERIODS, REFERENCE_SEED, SHAPES, analyze, compare_fits
from record_leverage.core import Fit, fit_lmom, fit_lmom_batch, fit_mle, gev_log_likelihood, gev_ppf, score_samples
from record_leverage.data import summer_maxima, verify_station_member, write_maxima

REPO = Path(__file__).resolve().parents[1]
VALIDATION = REPO / "validation"
FIRST_YEAR, LAST_YEAR, REFERENCE_YEAR = 1951, 2023, 2021
BOOTSTRAP_DRAWS = 1599
LMOM_BOOTSTRAP_DRAWS = 6399
BOOTSTRAP_SEED = 2026120201
BOOTSTRAP_LEVEL = 0.95
BOOTSTRAP_MIN_VALID = 0.90
SOURCE_STEP_YEAR = 2013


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


def lmom_return_levels(parameters: NDArray[np.float64], periods: tuple[float, ...]) -> NDArray[np.float64]:
    """Return stationary fitted quantiles by fit and period, retaining missing fits."""
    probabilities = 1 - 1 / np.asarray(periods)
    shape = np.where(np.isfinite(parameters[:, 2]), parameters[:, 2], 0.0)
    return parameters[:, :1] + parameters[:, 1:2] * gev_ppf(probabilities, shape[:, None])


def lmom_bootstrap_statistics(
    samples: NDArray[np.float64], periods: tuple[float, ...], model: str,
) -> tuple[NDArray[np.float64], NDArray[np.float64]]:
    """Get full levels and paired maximum-deletion shifts for simulated iid samples."""
    parameters = fit_lmom_batch(samples, model)
    shifts = score_samples(samples, periods, model)[:, :len(periods)] * parameters[:, 1:2]
    return lmom_return_levels(parameters, periods), shifts


def percentile_interval(rows: NDArray[np.float64]) -> tuple[list[list[float]] | None, int, int]:
    valid = rows[np.isfinite(rows).all(axis=1)]
    if not len(valid) or len(valid) < BOOTSTRAP_MIN_VALID * len(rows):
        return None, len(valid), len(rows)
    alpha = 1 - BOOTSTRAP_LEVEL
    return np.quantile(valid, (alpha / 2, 1 - alpha / 2), axis=0).T.tolist(), len(valid), len(rows)


def bootstrap_case_intervals(
    fit: Fit,
    periods: tuple[float, ...],
    model_id: str,
    uniforms: NDArray[np.float64],
    times: NDArray[np.float64] | None,
    *,
    support_ok: bool,
) -> dict[str, Any]:
    """Form level intervals and a repeated-sample range of the deletion shift at time zero."""
    total = len(uniforms) if support_ok else 0
    levels = np.full((total, len(periods)), np.nan)
    shifts = np.full_like(levels, np.nan)
    if support_ok:
        trend = 0.0 if times is None else fit.slope * times
        samples = fit.location + trend + fit.scale * gev_ppf(uniforms, fit.shape)
        if model_id.endswith("lmom"):
            levels, shifts = lmom_bootstrap_statistics(samples, periods, model_id.split("-")[0])
        else:
            for i, sample in enumerate(samples):
                try:
                    full = fit_mle(sample, times)
                    levels[i] = [full.return_level(period) for period in periods]
                    omitted = int(np.argmax(sample))
                    kept_times = None if times is None else np.delete(times, omitted)
                    withheld = fit_mle(np.delete(sample, omitted), kept_times)
                    shifts[i] = levels[i] - [withheld.return_level(period) for period in periods]
                except (ValueError, RuntimeError, FloatingPointError):
                    continue
    interval, valid, total = percentile_interval(levels)
    paired, paired_valid, paired_total = percentile_interval(shifts)
    return {"interval": interval, "bootstrap_valid": valid, "bootstrap_total": total,
            "paired_shift_interval": paired, "paired_bootstrap_valid": paired_valid,
            "paired_bootstrap_total": paired_total}


def bootstrap_levels(
    fit: Fit,
    periods: tuple[float, ...],
    model_id: str,
    uniforms: NDArray[np.float64],
    times: NDArray[np.float64] | None,
    *,
    support_ok: bool,
) -> tuple[list[list[float]] | None, int, int]:
    summary = bootstrap_case_intervals(fit, periods, model_id, uniforms, times, support_ok=support_ok)
    return summary["interval"], summary["bootstrap_valid"], summary["bootstrap_total"]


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


def bootstrap_seed_check(fit: Fit, n: int) -> dict[str, Any]:
    """Measure endpoint variability across identical seeds at two draw counts."""
    seeds = (1, 2, 3, 4, 5)
    checks = {}
    for draws in (399, BOOTSTRAP_DRAWS, LMOM_BOOTSTRAP_DRAWS):
        uppers = []
        for seed in seeds:
            uniforms = np.random.default_rng(seed).random((draws, n))
            uniforms = np.maximum(uniforms, np.nextafter(0.0, 1.0))
            intervals, _, _ = bootstrap_levels(fit, (50,), "gumbel-lmom", uniforms,
                                               None, support_ok=True)
            if intervals is None:
                raise RuntimeError("Gumbel bootstrap precision check could not form an interval")
            uppers.append(intervals[0][1])
        checks[str(draws)] = {"upper_endpoints_c": uppers, "span_c": max(uppers) - min(uppers)}
    return {"seeds": list(seeds), "by_draw_count": checks}


def source_step_sensitivity(
    values: NDArray[np.float64], years: NDArray[np.int_], record: int,
    trending: tuple[Fit, Fit],
) -> dict[str, Any]:
    """Profile a fixed source-year step in the location trend, on both sample sets."""
    keep = np.arange(len(values)) != record
    all_times = (years - REFERENCE_YEAR) / 10
    all_post = years >= SOURCE_STEP_YEAR
    bound = float(np.ptp(values))

    def profile(sample, times, post, trend):
        def evaluate(step):
            adjusted = sample - step * post
            fit = fit_mle(adjusted, times)
            return -gev_log_likelihood(fit, adjusted, times), fit

        baseline = gev_log_likelihood(trend, sample, times)
        grid = np.linspace(-bound, bound, 13)
        losses = [evaluate(step)[0] for step in grid]
        best = int(np.argmin(losses))
        optimum = minimize_scalar(lambda step: evaluate(step)[0], method="bounded",
                                  bounds=(grid[max(0, best - 1)], grid[min(len(grid) - 1, best + 1)]))
        step = float(optimum.x) if optimum.success and optimum.fun < losses[best] else float(grid[best])
        loss, fit = evaluate(step)
        if -loss < baseline:
            step, loss, fit = 0.0, -baseline, trend
        return {
            "step_c": step, "parameters": {"location": fit.location, "scale": fit.scale,
                                          "shape": fit.shape, "slope": fit.slope},
            "log_likelihood": -loss, "trend_only_log_likelihood": baseline,
        }, [fit.return_level(period) + step * (REFERENCE_YEAR >= SOURCE_STEP_YEAR)
            for period in PERIODS]

    full, full_levels = profile(values, all_times, all_post, trending[0])
    withheld, withheld_levels = profile(values[keep], all_times[keep], all_post[keep], trending[1])
    return {"step_year": SOURCE_STEP_YEAR, "step_search_bound_c": bound,
            "full": full, "withheld": withheld,
            "periods": [{"period": period, "full": before, "withheld": after, "shift": before - after}
                        for period, before, after in zip(PERIODS, full_levels, withheld_levels)]}


def build_case() -> None:
    frozen = verify_station_member(REPO / "data/kamloops-tmax.txt.gz", REPO / "data/provenance.json")
    summers = summer_maxima(frozen, FIRST_YEAR, LAST_YEAR)
    complete = [row for row in summers if row.complete_summer]
    x = np.asarray([row.maximum_c for row in complete], dtype=float)
    years = np.asarray([row.year for row in complete])
    times = (years - REFERENCE_YEAR) / 10
    report = analyze(x, seed=REFERENCE_SEED)
    index = report["record_index"]
    record = complete[index]
    kept = np.delete(x, index)
    kept_times = np.delete(times, index)

    mle = fit_mle(x)
    stationary = (mle, fit_mle(kept))
    trending = (fit_mle(x, times), fit_mle(kept, kept_times))
    reference_draws = np.random.default_rng(BOOTSTRAP_SEED).random((LMOM_BOOTSTRAP_DRAWS, len(x)))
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
        draws = LMOM_BOOTSTRAP_DRAWS if model["id"].endswith("lmom") else BOOTSTRAP_DRAWS
        summary = bootstrap_case_intervals(fit, PERIODS, model["id"], reference_draws[:draws],
                                           model_times, support_ok=model["support_ok"])
        for j, row in enumerate(report["periods"]):
            this_period = dict(summary)
            for key in ("interval", "paired_shift_interval"):
                bounds = summary[key]
                this_period[key] = None if bounds is None else bounds[j]
            row["models"][row_index].update(this_period)

    checks = compare_independent(x, PERIODS)
    unconstrained_shape, _, _ = stats.genextreme.fit(x)
    report.update(
        station="Kamloops", climate_id="1163781", years=[FIRST_YEAR, LAST_YEAR],
        reference_year=REFERENCE_YEAR, complete_summers=len(complete),
        excluded_years=[row.year for row in summers if not row.complete_summer],
        record={"value": record.maximum_c, "year": record.year, "date": record.maximum_date.isoformat()},
        bootstrap={"seed": BOOTSTRAP_SEED, "draws_by_estimator": {"lmom": LMOM_BOOTSTRAP_DRAWS,
                                                               "mle": BOOTSTRAP_DRAWS},
                   "nominal_level": BOOTSTRAP_LEVEL, "minimum_retained_fraction": BOOTSTRAP_MIN_VALID,
                   "paired_shift_target": "shift in an independent series under the fitted full model",
                   "gumbel_50_seed_check": bootstrap_seed_check(fit_lmom(x, "gumbel"), len(x))},
        source_step_sensitivity=source_step_sensitivity(x, years, index, trending),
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
            paired = model["paired_shift_interval"] or [None, None]
            rows.append({
                "return_period": period["period"], "model": model["id"],
                "full_c": model["before"], "withheld_c": model["after"], "shift_c": model["delta"],
                "ci_lower_c": interval[0], "ci_upper_c": interval[1],
                "paired_shift_lower_c": paired[0], "paired_shift_upper_c": paired[1],
                "upper_endpoint_full_c": model["endpoint_before"], "support_ok_full": model["support_ok"],
                "upper_endpoint_withheld_c": model["endpoint_after"],
                "support_ok_withheld": model["withheld_support_ok"],
                "bootstrap_valid": model["bootstrap_valid"], "bootstrap_total": model["bootstrap_total"],
                "paired_bootstrap_valid": model["paired_bootstrap_valid"],
                "paired_bootstrap_total": model["paired_bootstrap_total"],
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
