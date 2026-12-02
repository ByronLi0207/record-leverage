"""Draw the case comparisons and the calibration cover from frozen results."""

from __future__ import annotations

from hashlib import sha256
import json
from pathlib import Path

from figure_style import COLORS, SANS, finish, new_figure, style_axes
import matplotlib.pyplot as plt
from matplotlib.ticker import PercentFormatter

ROOT = Path(__file__).resolve().parents[1]
DOCS = ROOT / "docs"
CREDIT = "ByronLi0207/record-leverage"


def load_result(name: str) -> dict:
    return json.loads((ROOT / "validation" / name).read_text(encoding="utf-8"))


def render_period(case: dict, period: dict, *, variant: str) -> dict:
    years = int(period["period"])
    models = period["models"]
    minimum = min(row["delta"] for row in models)
    maximum = max(row["delta"] for row in models)
    record = case["record"]
    title = (f"Including the {record['year']} record raised the {years}-year "
             f"heat return levels by {minimum:.3f}°C to {maximum:.3f}°C.")
    standalone = variant == "readme"
    narrow = variant == "narrow"
    if standalone:
        subtitle = (f"{case['complete_summers']} complete {case['station']} summers, "
                    f"{case['years'][0]}–{case['years'][1]}. Trend evaluated in {case['reference_year']}.")
        fig, ax = new_figure(title, subtitle, height_px=1000, title_chars=63)
        pos = ax.get_position()
        ax.set_position([0.305, 0.179, 0.53, pos.y1 - 0.179])
    else:
        width, height = (700, 650) if narrow else (1200, 575)
        fig = plt.figure(figsize=(width / 160, height / 160), dpi=160, facecolor="white")
        ax = fig.add_axes([0.045, 0.09, 0.71, 0.88] if narrow else [0.275, 0.12, 0.58, 0.83])
        style_axes(ax, 1.23 if narrow else 1.0)

    axis_color = COLORS["ink"]
    full_color = COLORS["main"]
    empty_color = COLORS["dek"]
    interval_color = COLORS["neutral"]
    font_size = 12.7 if narrow else 10.4
    label_x = 0 if narrow else -0.43
    delta_x = 1.31 if narrow else 1.16
    header_y = 5.15 if narrow else 3.69
    label_style = {"family": SANS, "color": axis_color, "fontsize": font_size}
    if narrow:
        label_style["bbox"] = {"facecolor": "white", "edgecolor": "none", "pad": 0.8}

    x = float(record["value"])
    ax.axvline(x, color=COLORS["muted"], linestyle=(0, (3, 3)), linewidth=1)
    ax.annotate(f"{record['year']} record · {x:g}°C", (x, header_y),
                xytext=(-4, 0), textcoords="offset points", ha="right", va="center",
                color=COLORS["dek"], family=SANS, fontsize=font_size - 1)
    ax.text(delta_x, header_y, "Record shift", transform=ax.get_yaxis_transform(),
            ha="right", va="center", family=SANS, color=COLORS["dek"], fontsize=font_size - 1)

    plotted = []
    for i, row in enumerate(models):
        y = (len(models) - i - 1) * (1.42 if narrow else 1)
        label_y = y + 0.5 if narrow else y
        before, after = row["before"], row["after"]
        supported = row["support_ok"]
        label = row["label"].replace(" · ", ", ")
        if not supported and not standalone:
            label += "*"
        ax.text(label_x, label_y, label,
                transform=ax.get_yaxis_transform(), ha="left",
                va="bottom" if not supported and standalone else "center", **label_style)
        if not supported and standalone:
            ax.text(label_x, y - 0.08, f"Outside support · limit {row['endpoint_before']:.2f}°C",
                    transform=ax.get_yaxis_transform(), ha="left", va="top",
                    family=SANS, color="#8f3834", fontsize=10.2)

        bounds = None
        if row["interval"] is not None:
            lo, hi = row["interval"]
            interval_artist = ax.hlines(y, lo, hi, color=interval_color, linewidth=4.2, zorder=2)
            bounds = interval_artist.get_segments()[0][:, 0].tolist()

        ax.hlines(y, after, before, color=empty_color, linewidth=1.1, zorder=3)
        without, = ax.plot(after, y, "o", color=empty_color, markerfacecolor="white",
                           markersize=6, markeredgewidth=1, zorder=4)
        with_record, = ax.plot(before, y, "o", color=full_color, markersize=6, zorder=4)
        decimals = 2 if narrow else 3
        label_offset = -6 if narrow else 6
        label_alignment = "top" if narrow else "bottom"
        ax.annotate(f"{after:.{decimals}f}", (after, y), xytext=(-7, label_offset), textcoords="offset points",
                    ha="right", va=label_alignment, family=SANS, color=COLORS["dek"], fontsize=font_size - 1)
        ax.annotate(f"{before:.{decimals}f}", (before, y), xytext=(7, label_offset), textcoords="offset points",
                    ha="left", va=label_alignment, family=SANS, color=full_color, fontsize=font_size - 1)
        ax.text(delta_x, label_y, f"{row['delta']:+.3f}°C", transform=ax.get_yaxis_transform(),
                ha="right", va="center", **label_style)

        plotted.append({
            "id": row["id"],
            "before": float(with_record.get_xdata()[0]),
            "after": float(without.get_xdata()[0]),
            "delta": row["delta"],
            "interval": bounds,
            "endpoint_before": row["endpoint_before"],
            "support_ok": supported,
        })

    ax.set_xlim(39, 48)
    ax.set_ylim((-0.55, 5.4) if narrow else (-0.42, 3.97))
    ax.set_yticks([])
    ax.set_xticks([40, 42, 44, 46, 48], labels=["40", "42", "44", "46", "48°C"])
    source = "validation/case.json · Environment and Climate Change Canada, CanHomT V3.1"
    suffix = "-narrow" if narrow else ""
    src = "record-leverage.png" if standalone else f"record-leverage-{years}{suffix}.png"
    if standalone:
        nominal = case["bootstrap"]["nominal_level"]
        finish(fig,
               note=f"Open dot: record withheld. Blue dot: all summers. Gray bar: nominal {nominal:.0%} percentile interval.",
               source=source, credit=CREDIT, path=DOCS / src)
    else:
        fig.savefig(DOCS / src, dpi=fig.dpi, facecolor="white")
        plt.close(fig)
    return {"src": src, "rows": plotted, "reference_year": case["reference_year"]}


def render_cover(study: dict) -> dict:
    experiment = study["gumbel_50"]
    matched = experiment["matched"]["rate"]
    arbitrary = experiment["arbitrary_year_reference"]["rate"]
    nominal = study["settings"]["alpha"]
    trials = experiment["matched"]["attempted"]
    title = f"Deleting an arbitrary reference summer raised false alerts from {matched:.2%} to {arbitrary:.2%}."
    subtitle = (f"50-year diagnostic in {trials:,} Gumbel evaluations per fixed reference. "
                "Each evaluation removes its hottest summer.")
    fig, ax = new_figure(title, subtitle, title_chars=53, subtitle_chars=89)
    pos = ax.get_position()
    ax.set_position([0.31, pos.y0, 0.56, pos.height])

    centers = [0.46, 0.10]
    bars = ax.barh(centers, [matched, arbitrary], height=0.31,
                   color=[COLORS["neutral"], COLORS["main"]])
    for bar in bars:
        x = bar.get_width()
        y = bar.get_y() + bar.get_height() / 2
        offset = 0.060 if x <= nominal else 0.018
        ax.text(max(x, nominal) + offset, y, f"{x:.2%}", ha="left", va="center",
                family=SANS, color=COLORS["ink"], fontsize=13.4)
    ax.vlines(nominal, -0.085, 0.67, color=COLORS["ink"], linewidth=1)
    ax.text(nominal, 0.705, f"{nominal:.0%} nominal", ha="center", va="bottom",
            family=SANS, color=COLORS["ink"], fontsize=11)
    ax.set_yticks(centers, labels=["Hottest summer in reference", "Arbitrary summer in reference"])
    ax.tick_params(axis="y", labelsize=11.5, colors=COLORS["ink"], pad=8)
    for label in ax.get_yticklabels():
        label.set_family(SANS)
    ax.set_xlim(0, 1.12)
    ax.set_ylim(-0.32, 0.94)
    ax.set_xticks([0, 0.25, 0.5, 0.75, 1.0])
    ax.xaxis.set_major_formatter(PercentFormatter(xmax=1, decimals=0))
    output = {"src": "cover.png", "matched": float(bars[0].get_width()),
              "arbitrary": float(bars[1].get_width())}
    finish(fig, note="",
           source="validation/study_summary.json",
           credit=CREDIT, path=DOCS / output["src"])
    return output


def main() -> None:
    case = load_result("case.json")
    figures = {}
    for period in case["periods"]:
        key = str(int(period["period"]))
        figures[key] = render_period(case, period, variant="embedded")
        figures[f"{key}-narrow"] = render_period(case, period, variant="narrow")
        if period["period"] == 50:
            figures["readme"] = render_period(case, period, variant="readme")
    figures["cover"] = render_cover(load_result("study_summary.json"))
    for figure in figures.values():
        figure["sha256"] = sha256((DOCS / figure["src"]).read_bytes()).hexdigest()
    manifest = json.dumps(figures, indent=2, allow_nan=False) + "\n"
    (DOCS / "figure-points.json").write_text(manifest, encoding="utf-8")
    print("Wrote responsive return-level figures, the README figure, the cover, and plotted values.")


if __name__ == "__main__":
    main()
