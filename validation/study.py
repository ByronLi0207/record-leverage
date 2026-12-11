"""Run the seeded selection-calibration and diagnostic performance experiments."""

from __future__ import annotations

import argparse
from collections.abc import Iterable, Sequence
import csv
from io import StringIO
import json
import math
import os
from pathlib import Path
from typing import Any

import numpy as np
from numpy.typing import NDArray
from scipy.special import ndtr

from record_leverage.core import fit_lmom_batch, gev_ppf, score_samples

FloatArray = NDArray[np.float64]
BoolArray = NDArray[np.bool_]
Row = dict[str, Any]

HERE = Path(__file__).resolve().parent
SEED = 20261202
BLOCKS = 70
REFERENCE_RUNS = 8191
EVALUATION_RUNS = 6000
ALPHA = 0.05
PERIODS = (20, 50, 100)
SHAPE_GRID = (-0.45, -0.30, -0.15, 0.0, 0.15, 0.30, 0.45)
SHAPE_MIDPOINTS = tuple(round((a + b) / 2, 3) for a, b in zip(SHAPE_GRID, SHAPE_GRID[1:]))
STRESS_SHAPE = -0.30
WARMING = 2.0
PERSISTENCE = 0.55
SHOCKS = (1.0, 2.0, 4.0, 6.0)
STATISTICS = (*(f"D{period}" for period in PERIODS), "max", "gap", "scan")
MATCH_TOLERANCE = 0.05


def pointwise_ranks(reference: FloatArray, observed: FloatArray) -> FloatArray:
    """Compute inclusive right-tail ranks by statistic, with failed ranks withheld."""
    upper_reference = np.where(np.isfinite(reference), reference, np.inf)
    ordered = np.sort(upper_reference, axis=0)
    first_ge = np.column_stack([
        np.searchsorted(ordered[:, j], observed[:, j], side="left")
        for j in range(observed.shape[1])
    ])
    ranks = (1 + len(reference) - first_ge) / (1 + len(reference))
    return np.where(np.isfinite(observed), ranks, np.nan)


def calibrate(references: Iterable[FloatArray], observed: FloatArray) -> FloatArray:
    """Return the maximum of the pointwise ranks for a fixed reference grid."""
    return np.maximum.reduce([pointwise_ranks(reference, observed) for reference in references])


def scan_p(period_p: FloatArray) -> FloatArray:
    """Adjust for looking across all prespecified periods with Bonferroni."""
    safe = np.where(np.isfinite(period_p), period_p, 1.0)
    adjusted = np.minimum(1.0, period_p.shape[1] * safe.min(axis=1))
    return np.where(np.isfinite(period_p).any(axis=1), adjusted, np.nan)


def summarize_indicators(indicator: BoolArray) -> Row:
    """Report evaluation Monte Carlo error conditional on the shared reference."""
    attempts = len(indicator)
    rejects = int(np.count_nonzero(indicator))
    proportion = rejects / attempts
    z = 1.959963984540054
    z_squared = z * z
    centre = (proportion + z_squared / (2 * attempts)) / (1 + z_squared / attempts)
    half = z * math.sqrt(
        proportion * (1 - proportion) / attempts + z_squared / (4 * attempts**2)
    ) / (1 + z_squared / attempts)
    return {
        "attempted": attempts,
        "rejects": rejects,
        "rate": proportion,
        "mcse": math.sqrt(proportion * (1 - proportion) / attempts),
        "wilson_lower": max(0.0, centre - half),
        "wilson_upper": min(1.0, centre + half),
    }


def fit_flags(samples: FloatArray, fits: FloatArray) -> tuple[BoolArray, BoolArray]:
    """Identify finite fitted parameters and finite fits that exclude an observation."""
    location = fits[:, 0, None]
    scale = fits[:, 1, None]
    shape = fits[:, 2, None]
    valid = np.isfinite(fits).all(axis=1) & (fits[:, 1] > 0)
    support = 1 + shape * (samples - location) / scale
    return valid, valid & np.any(support <= 0, axis=1)


def failure_counts(samples: FloatArray, fits: FloatArray) -> dict[str, int]:
    """Count failed L-moment fits separately from fitted support violations."""
    valid, violations = fit_flags(samples, fits)
    return {
        "full_fit_failures": int(np.count_nonzero(~valid)),
        "full_support_violations": int(np.count_nonzero(violations)),
    }


def quality_for(
    samples: FloatArray, fits: FloatArray, model: str, selection: str = "max"
) -> dict[str, int]:
    full_counts = failure_counts(samples, fits)
    retained = samples[:, 1:] if selection == "first" else np.sort(samples, axis=1)[:, :-1]
    omitted_counts = failure_counts(retained, fit_lmom_batch(retained, model=model))
    return {
        **full_counts,
        "omit_fit_failures": omitted_counts["full_fit_failures"],
        "omit_support_violations": omitted_counts["full_support_violations"],
    }


def draw_gev(
    rng: np.random.Generator, shape: float, runs: int, blocks: int
) -> FloatArray:
    uniforms = rng.random((runs, blocks))
    return gev_ppf(np.maximum(uniforms, np.finfo(float).tiny), shape)


def ar1_samples(
    rng: np.random.Generator, shape: float, runs: int, blocks: int
) -> FloatArray:
    normal = rng.standard_normal((runs, blocks))
    innovation_sd = math.sqrt(1 - PERSISTENCE**2)
    for j in range(1, blocks):
        normal[:, j] = PERSISTENCE * normal[:, j - 1] + innovation_sd * normal[:, j]
    eps = np.finfo(float).eps
    return gev_ppf(np.clip(ndtr(normal), eps, 1 - eps), shape)


def comparison_rows(
    metadata: Row, p_values: FloatArray, scores: FloatArray, quality: Row,
    support_conflicts: BoolArray | None = None,
) -> list[Row]:
    scan = scan_p(p_values[:, :len(PERIODS)])
    p = np.column_stack((p_values, scan))
    raw = np.column_stack((scores, np.where(np.isfinite(scan), 1.0, np.nan)))
    alerts = p <= ALPHA
    result = []
    for index, name in enumerate(STATISTICS):
        reject = alerts[:, index]
        comparisons = {}
        if support_conflicts is not None:
            comparisons["support_conflict_alerts"] = int(np.count_nonzero(reject & support_conflicts))
        if name.startswith("D"):
            for comparator in ("max", "gap"):
                base = alerts[:, STATISTICS.index(comparator)]
                delta = reject.astype(float) - base
                comparisons.update({
                    f"difference_vs_{comparator}": float(delta.mean()),
                    f"mcse_difference_vs_{comparator}": float(
                        delta.std(ddof=1) / math.sqrt(len(delta))
                    ),
                })
        result.append({
            **metadata,
            "statistic": name,
            **summarize_indicators(reject),
            "diagnostic_failures": int(np.count_nonzero(~np.isfinite(raw[:, index]))),
            **quality,
            **comparisons,
        })
    return result


def fitted_grid_ranks(
    grid: FloatArray, all_grid_ranks: FloatArray, fit_shape: FloatArray
) -> FloatArray:
    """Select a reference by rounded fitted shape as a descriptive baseline."""
    closest = np.argmin(abs(grid[:, None] - fit_shape), axis=0)
    ranks = all_grid_ranks[closest, np.arange(len(fit_shape))]
    return np.where(np.isfinite(fit_shape[:, None]), ranks, np.nan)


def case_metadata(
    scenario: str, shape: float, model: str, reference: str, **details: Any
) -> Row:
    fields: Row = {
        "scenario": scenario,
        "generating_shape": shape,
        "model": model,
        "reference": reference,
        "warming_span": None,
        "latent_ar1": None,
        "fixed_index_shock": None,
        "shocked_block_selected_rate": None,
    }
    return {**fields, **details}


def similar_record_examples(
    samples: FloatArray, fits: FloatArray, scores: FloatArray, reference: FloatArray
) -> list[Row]:
    """Find a descriptive pair where the deletion statistic changes the alert."""
    maximum = samples.max(axis=1)
    normalized_max = scores[:, STATISTICS.index("max")]
    normalized_gap = scores[:, STATISTICS.index("gap")]
    d50 = scores[:, STATISTICS.index("D50")]
    ranks = pointwise_ranks(reference, scores)
    alert = ranks[:, STATISTICS.index("D50")] <= ALPHA
    support = 1 + fits[:, 2, None] * (samples - fits[:, 0, None]) / fits[:, 1, None]
    usable = (
        np.isfinite(d50) & (support.min(axis=1) > 0)
        & (ranks[:, STATISTICS.index("max")] > ALPHA)
        & (ranks[:, STATISTICS.index("gap")] > ALPHA)
    )
    order = np.flatnonzero(usable)
    order = order[np.argsort(maximum[order], kind="stable")]
    best_gap = -np.inf
    chosen: tuple[int, int] | None = None
    ordered_max = maximum[order]
    for position, row in enumerate(order[:-1]):
        right = np.searchsorted(ordered_max, maximum[row] + MATCH_TOLERANCE, side="right")
        candidates = order[position + 1:right]
        close = candidates[
            (abs(normalized_max[candidates] - normalized_max[row]) <= MATCH_TOLERANCE)
            & (abs(normalized_gap[candidates] - normalized_gap[row]) <= MATCH_TOLERANCE)
            & (alert[candidates] != alert[row])
        ]
        if close.size:
            differences = abs(d50[close] - d50[row])
            largest = int(np.argmax(differences))
            if differences[largest] > best_gap:
                best_gap = differences[largest]
                chosen = int(row), int(close[largest])
    if chosen is None:
        return []
    selected = np.array(sorted(chosen, key=lambda row: d50[row]))
    reduced = np.sort(samples[selected], axis=1)[:, :-1]
    dropped_fits = fit_lmom_batch(reduced, model="gev")
    examples = []
    for example, row in enumerate(selected):
        examples.append({
            "trial": int(row),
            "record_height": float(maximum[row]),
            "standardized_maximum": float(normalized_max[row]),
            "standardized_top_two_gap": float(scores[row, STATISTICS.index("gap")]),
            "D50": float(d50[row]),
            "fitted_shape_full": float(fits[row, 2]),
            "fitted_shape_omit": float(dropped_fits[example, 2]),
            "D50_known_shape_p": float(ranks[row, STATISTICS.index("D50")]),
            "maximum_known_shape_p": float(ranks[row, STATISTICS.index("max")]),
            "gap_known_shape_p": float(ranks[row, STATISTICS.index("gap")]),
            "sample": samples[row].tolist(),
        })
    return examples


def simulate(
    reference_runs: int = REFERENCE_RUNS, evaluation_runs: int = EVALUATION_RUNS
) -> tuple[list[Row], list[Row], list[Row]]:
    if reference_runs < 1 or evaluation_runs < 2:
        raise ValueError("Use at least one reference draw and two evaluation trials.")
    reference_seed, evaluation_seed, stress_seed = np.random.SeedSequence(SEED).spawn(3)
    shapes = sorted((*SHAPE_GRID, *SHAPE_MIDPOINTS))
    reference_rng = np.random.default_rng(reference_seed)
    evaluation_rng = np.random.default_rng(evaluation_seed)
    stress_rng = np.random.default_rng(stress_seed)

    rates: list[Row] = []
    reference_quality: list[Row] = []
    references: dict[float, FloatArray] = {}
    gumbel_references: dict[str, FloatArray] = {}
    stress_sample = None
    matched_examples: list[Row] = []

    for shape in shapes:
        reference = draw_gev(reference_rng, shape, reference_runs, BLOCKS)
        references[shape] = score_samples(reference, PERIODS)
        fit = fit_lmom_batch(reference, model="gev")
        reference_quality.append({
            "generating_shape": shape,
            "model": "gev",
            "selection": "max",
            "attempted": reference_runs,
            "D50_reference_failures": int(np.count_nonzero(~np.isfinite(references[shape][:, 1]))),
            **quality_for(reference, fit, "gev"),
        })
        if shape == 0:
            fit = fit_lmom_batch(reference, model="gumbel")
            for label, selection in (("matched", "max"), ("arbitrary_year_reference", "first")):
                ref = score_samples(reference, PERIODS, model="gumbel", selection=selection)
                gumbel_references[label] = ref
                reference_quality.append({
                    "generating_shape": shape,
                    "model": "gumbel",
                    "selection": selection,
                    "attempted": reference_runs,
                    "D50_reference_failures": int(np.count_nonzero(~np.isfinite(ref[:, 1]))),
                    **quality_for(reference, fit, "gumbel", selection),
                })

    def run_gev(
        samples: FloatArray, shape: float, scenario: str, **details: Any
    ) -> tuple[FloatArray, FloatArray]:
        fit = fit_lmom_batch(samples, model="gev")
        scores = score_samples(samples, PERIODS)
        quality = quality_for(samples, fit, "gev")
        _, violations = fit_flags(samples, fit)
        all_grid_ranks = np.stack([pointwise_ranks(references[value], scores) for value in SHAPE_GRID])
        individual = (
            all_grid_ranks[SHAPE_GRID.index(shape)]
            if shape in SHAPE_GRID
            else pointwise_ranks(references[shape], scores)
        )
        for reference, ranks in (
            ("known_shape", individual),
            ("grid_envelope", all_grid_ranks.max(axis=0)),
            ("rounded_fit_shape", fitted_grid_ranks(np.array(SHAPE_GRID), all_grid_ranks, fit[:, 2])),
        ):
            metadata = case_metadata(scenario, shape, "gev", reference, **details)
            rates.extend(comparison_rows(metadata, ranks, scores, quality, violations))
        return fit, scores

    for shape in shapes:
        observed = draw_gev(evaluation_rng, shape, evaluation_runs, BLOCKS)
        scenario = "stationary_grid" if shape in SHAPE_GRID else "stationary_midpoint"
        fit, scores = run_gev(observed, shape, scenario)
        if shape == STRESS_SHAPE:
            stress_sample = observed
            matched_examples = similar_record_examples(observed, fit, scores, references[shape])
        if shape == 0:
            gumbel_fit = fit_lmom_batch(observed, model="gumbel")
            gumbel_scores = score_samples(observed, PERIODS, model="gumbel")
            quality = quality_for(observed, gumbel_fit, "gumbel")
            for label, reference in gumbel_references.items():
                p = pointwise_ranks(reference, gumbel_scores)
                rates.extend(comparison_rows(case_metadata(scenario, shape, "gumbel", label),
                                             p, gumbel_scores, quality))

    assert stress_sample is not None
    warming = np.linspace(0, WARMING, BLOCKS)
    run_gev(stress_sample + warming, STRESS_SHAPE, "warming", warming_span=WARMING)
    persistent = ar1_samples(stress_rng, STRESS_SHAPE, evaluation_runs, BLOCKS)
    run_gev(persistent, STRESS_SHAPE, "serial", latent_ar1=PERSISTENCE)
    for amount in SHOCKS:
        shifted = stress_sample.copy()
        index = BLOCKS // 2
        shifted[:, index] += amount
        selected = shifted.argmax(axis=1) == index
        run_gev(shifted, STRESS_SHAPE, "shock", fixed_index_shock=amount,
                shocked_block_selected_rate=float(selected.mean()))
    return rates, reference_quality, matched_examples


def select_one(rows: Sequence[Row], **conditions: Any) -> Row:
    """Return the one output row that matches a declared set of keys."""
    matched, = [
        row for row in rows if all(row.get(key) == value for key, value in conditions.items())
    ]
    return matched


def compact_summary(
    rates: Sequence[Row], examples: Sequence[Row], reference_runs: int, evaluation_runs: int
) -> Row:
    settings = {
        "seed": SEED,
        "annual_blocks": BLOCKS,
        "reference_runs": reference_runs,
        "evaluation_runs": evaluation_runs,
        "alpha": ALPHA,
        "periods": PERIODS,
        "shape_grid": SHAPE_GRID,
        "shape_midpoints": SHAPE_MIDPOINTS,
        "stress_shape": STRESS_SHAPE,
        "warming_span": WARMING,
        "latent_ar1": PERSISTENCE,
        "shock_index_zero_based": BLOCKS // 2,
        "shocks": SHOCKS,
        "matched_example_tolerance": MATCH_TOLERANCE,
    }
    keys = ("rate", "mcse", "rejects", "attempted")
    gumbel: Row = {}
    for name in ("matched", "arbitrary_year_reference"):
        row = select_one(rates, model="gumbel", statistic="D50", reference=name)
        gumbel[name] = {key: row[key] for key in keys}

    def reduced(row: Row) -> Row:
        return {key: row[key] for key in ("scenario", "generating_shape", "reference", "statistic", *keys)}

    power = []
    for shock in (0.0, *SHOCKS):
        scenario = "stationary_grid" if shock == 0 else "shock"
        shock_key = {"fixed_index_shock": shock} if shock else {}
        comparison = {
            key: select_one(rates, scenario=scenario, generating_shape=STRESS_SHAPE,
                            model="gev", reference="known_shape", statistic=key, **shock_key)
            for key in ("D50", "max", "gap")
        }
        grid = select_one(rates, scenario=scenario, generating_shape=STRESS_SHAPE,
                          model="gev", reference="grid_envelope", statistic="D50", **shock_key)
        power.append({
            "shock": shock,
            "record_selected_rate": comparison["D50"]["shocked_block_selected_rate"],
            "grid_D50": {key: grid[key] for key in keys},
            "D50_alerts": comparison["D50"]["rejects"],
            "D50_support_conflicts": comparison["D50"]["support_conflict_alerts"],
            **{key: row["rate"] for key, row in comparison.items()},
            **{key + "_mcse": row["mcse"] for key, row in comparison.items()},
        })
    stationary_rates = [
        reduced(row) for row in rates if row["scenario"].startswith("stationary")
        and row["model"] == "gev" and row["statistic"] in ("D20", "D50", "D100", "scan")
    ]
    known_rates = [row["rate"] for row in stationary_rates
                   if row["reference"] == "known_shape" and row["statistic"] != "scan"]
    return {
        "settings": settings,
        "gumbel_50": gumbel,
        "power_gev_50": power,
        "matched_examples": [
            {key: value for key, value in case.items() if key != "sample"} for case in examples
        ],
        "readme_numbers": {
            "range_known_shape_gev_D": [min(known_rates), max(known_rates)],
            "max_grid_envelope_at_midpoints_D50": max(
                row["rate"] for row in stationary_rates if row["statistic"] == "D50"
                and row["reference"] == "grid_envelope" and row["scenario"] == "stationary_midpoint"
            ),
        },
        "stationary_gev": stationary_rates,
        "stress_gev_50": [reduced(row) for row in rates if row["scenario"] in ("warming", "serial")
                          and row["statistic"] == "D50"],
    }


def write_csv(path: Path, rows: Sequence[Row]) -> None:
    keys = list(dict.fromkeys(key for row in rows for key in row))
    with path.open("w", encoding="utf-8", newline="") as target:
        writer = csv.DictWriter(target, fieldnames=keys, lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def write_json(path: Path, values: Any) -> None:
    path.write_text(json.dumps(values, indent=2, allow_nan=False) + "\n", encoding="utf-8")


def read_published_summary() -> Row:
    """Read the checked-in study data served by the offline case page."""
    script = (HERE.parent / "docs/study-data.js").read_text(encoding="utf-8").strip()
    return json.loads(script.removeprefix("window.recordLeverageStudy = ").removesuffix(";"))


def make_plot(path: Path, summary: Row) -> None:
    os.environ.setdefault("MPLCONFIGDIR", str(Path(__file__).resolve().parents[1] / ".work" / "matplotlib"))
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib.ticker import PercentFormatter
    from figure_style import COLORS, SANS, finish, new_figure, style_axes

    plt.rcParams["svg.hashsalt"] = "record-leverage-validation"
    settings = summary["settings"]
    power_rows = summary["power_gev_50"]
    four_scale = next(row for row in power_rows if row["shock"] == 4.0)
    grid_four = four_scale["grid_D50"]
    fig, calibration = new_figure(
        title=f"The default shape grid flagged {grid_four['rejects']:,} of {grid_four['attempted']:,} four-scale shocks.",
        subtitle=(f"50-year deletion diagnostic at a nominal {settings['alpha']:.0%} level. "
                  f"The known-shape reference flagged {four_scale['D50']:.2%} at the same shock size."),
        height_px=1560, title_chars=43, subtitle_chars=94,
    )
    top = calibration.get_position().y1 - 0.045
    calibration.set_position([0.13, 0.555, 0.54, top - 0.555])
    power = fig.add_axes([0.13, 0.185, 0.54, 0.225])
    for axis in (calibration, power):
        style_axes(axis, grid_axis="y")

    colours = {"known_shape": COLORS["main"], "grid_envelope": COLORS["ink"],
               "D50": COLORS["main"], "max": "#595959", "gap": "#818181"}
    calibration_labels = {
        "known_shape": ("Known-shape reference", 0.30, 0.78, "-"),
        "grid_envelope": ("Finite-grid envelope", 0.375, 0.37, "--"),
    }
    all_d50 = [r for r in summary["stationary_gev"] if r["statistic"] == "D50"]
    for method, (label, label_shape, label_y, line_style) in calibration_labels.items():
        rows = sorted((r for r in all_d50 if r["reference"] == method),
                      key=lambda row: row["generating_shape"])
        x = [row["generating_shape"] for row in rows]
        y = [row["rate"] for row in rows]
        calibration.plot(x, y, color=colours[method], lw=1.3, linestyle=line_style)
        for is_midpoint, marker in ((False, "o"), (True, "D")):
            points = [row for row in rows if (row["scenario"] == "stationary_midpoint") == is_midpoint]
            calibration.errorbar(
                [row["generating_shape"] for row in points], [row["rate"] for row in points],
                yerr=[1.96 * row["mcse"] for row in points], fmt=marker, ms=4.5,
                color=colours[method], markerfacecolor="white" if is_midpoint else colours[method],
                linewidth=0.85, capsize=1.8, zorder=3,
            )
        label_row = next(row for row in rows if row["generating_shape"] == label_shape)
        calibration.annotate(
            label, xy=(label_shape, label_row["rate"]), xytext=(1.045, label_y),
            textcoords="axes fraction", ha="left", va="center",
            fontsize=9.0, family=SANS, color=colours[method],
            arrowprops={"arrowstyle": "-", "color": colours[method], "lw": 0.75, "relpos": (0, 0.5)},
        )
    calibration.set(
        xlabel="Generating GEV shape", ylim=(-0.003, 0.068),
        xticks=(-0.45, -0.3, -0.15, 0, 0.15, 0.3, 0.45), yticks=(0, 0.02, 0.04, 0.06),
    )
    calibration.set_title("Stationary samples", loc="left", pad=9, family=SANS,
                          fontsize=11.5, fontweight="bold", color=COLORS["ink"])

    for key, label, marker, line_style, label_y in (
        ("max", "Standardized maximum", "s", "--", 0.48),
        ("gap", "Standardized top-two gap", "^", ":", 0.62),
        ("D50", "Deletion shift", "o", "-", 0.76),
    ):
        power.errorbar(
            [row["shock"] for row in power_rows], [row[key] for row in power_rows],
            yerr=[1.96 * row[key + "_mcse"] for row in power_rows], color=colours[key],
            marker=marker, markersize=4.5, linewidth=1.3, linestyle=line_style, capsize=2,
        )
        power.annotate(
            f"{four_scale[key]:.2%} {label}", xy=(four_scale["shock"], four_scale[key]),
            xytext=(1.045, label_y), textcoords="axes fraction", ha="left", va="center",
            fontsize=9.0, family=SANS, color=colours[key],
            arrowprops={"arrowstyle": "-", "color": colours[key], "lw": 0.75, "relpos": (0, 0.5)},
        )
    grid_color = COLORS["ink"]
    power.errorbar(
        [row["shock"] for row in power_rows], [row["grid_D50"]["rate"] for row in power_rows],
        yerr=[1.96 * row["grid_D50"]["mcse"] for row in power_rows], color=grid_color,
        marker="D", markerfacecolor="white", markersize=4.5, linewidth=1.2, linestyle="-.", capsize=2,
    )
    power.annotate(
        f"{grid_four['rate']:.2%} Default-grid shift", xy=(four_scale["shock"], grid_four["rate"]),
        xytext=(1.045, 0.10), textcoords="axes fraction", ha="left", va="center",
        fontsize=9, family=SANS, color=grid_color,
        arrowprops={"arrowstyle": "-", "color": grid_color, "lw": 0.75, "relpos": (0, 0.5)},
    )
    alerts = four_scale["D50_alerts"]
    if alerts:
        share = four_scale["D50_support_conflicts"] / alerts
        power.text(1.045, 0.30, f"{share:.1%} of known-shape shift\nalerts had a support conflict",
                   transform=power.transAxes, va="center", fontsize=9, family=SANS, color=COLORS["dek"])
    power.set(
        xlabel="Heat added to one prespecified year (scale units)", ylim=(-0.035, 1.07),
        xticks=[row["shock"] for row in power_rows], yticks=(0, 0.25, 0.50, 0.75, 1.0),
    )
    power.set_title(f"Single-year additive shocks (generating ξ = {settings['stress_shape']:.2f})", loc="left",
                    pad=9, family=SANS, fontsize=11.5, fontweight="bold", color=COLORS["ink"])
    power.text(1.045, 0.92, "Four-scale shock", transform=power.transAxes,
               fontsize=9, fontweight="bold", family=SANS, color=COLORS["ink"])
    for axis in (calibration, power):
        axis.axhline(settings["alpha"], color=COLORS["muted"], lw=0.8, ls=(0, (2, 2)))
        axis.yaxis.set_major_formatter(PercentFormatter(1, decimals=0))
        axis.xaxis.label.set(family=SANS, fontsize=10, color=COLORS["dek"])

    with StringIO() as svg:
        finish(fig, note="Open diamonds in the upper plot mark shape midpoints. Bars show ±1.96 evaluation MCSE.",
               source="validation/study_summary.json and validation/simulation_rates.csv",
               credit="ByronLi0207/record-leverage", path=svg, format="svg", metadata={"Date": None})
        clean_svg = "\n".join(line.rstrip() for line in svg.getvalue().splitlines()) + "\n"
    path.write_text(clean_svg, encoding="utf-8")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--reference-runs", type=int, default=REFERENCE_RUNS)
    parser.add_argument("--evaluation-runs", type=int, default=EVALUATION_RUNS)
    parser.add_argument("--output-dir", type=Path, default=HERE)
    parser.add_argument("--figures-only", action="store_true",
                        help="Redraw the plots from the existing study summary.")
    args = parser.parse_args()
    if args.figures_only:
        try:
            summary = json.loads((args.output_dir / "study_summary.json").read_text(encoding="utf-8"))
        except FileNotFoundError:
            if args.output_dir.resolve() != HERE:
                raise
            summary = read_published_summary()
        make_plot(args.output_dir / "simulation.svg", summary)
        return
    rates, reference_quality, examples = simulate(args.reference_runs, args.evaluation_runs)
    summary = compact_summary(rates, examples, args.reference_runs, args.evaluation_runs)
    args.output_dir.mkdir(parents=True, exist_ok=True)
    write_csv(args.output_dir / "simulation_rates.csv", rates)
    write_csv(args.output_dir / "reference_quality.csv", reference_quality)
    write_json(args.output_dir / "matched_examples.json", examples)
    write_json(args.output_dir / "study_summary.json", summary)
    make_plot(args.output_dir / "simulation.svg", summary)
    print(
        f"Simulation: {len(rates)} rate rows; {len(reference_quality)} reference checks; "
        f"{args.reference_runs:,} reference draws and {args.evaluation_runs:,} evaluation trials per shape."
    )


if __name__ == "__main__":
    main()
