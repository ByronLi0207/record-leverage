"""Draw the case comparisons from frozen results."""

from __future__ import annotations

import json
from pathlib import Path

from figure_style import COLORS, SANS, finish, new_figure, style_axes
import matplotlib.pyplot as plt

ROOT = Path(__file__).resolve().parents[1]
DOCS = ROOT / "docs"
CREDIT = None


def load_result(name: str) -> dict:
    return json.loads((ROOT / "validation" / name).read_text(encoding="utf-8"))


def render_period(case: dict, period: dict, *, variant: str) -> None:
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

        if row["interval"] is not None:
            lo, hi = row["interval"]
            ax.hlines(y, lo, hi, color=interval_color, linewidth=4.2, zorder=2)

        ax.hlines(y, after, before, color=empty_color, linewidth=1.1, zorder=3)
        ax.plot(after, y, "o", color=empty_color, markerfacecolor="white",
                markersize=6, markeredgewidth=1, zorder=4)
        ax.plot(before, y, "o", color=full_color, markersize=6, zorder=4)
        decimals = 2 if narrow else 3
        label_offset = -6 if narrow else 6
        label_alignment = "top" if narrow else "bottom"
        ax.annotate(f"{after:.{decimals}f}", (after, y), xytext=(-7, label_offset), textcoords="offset points",
                    ha="right", va=label_alignment, family=SANS, color=COLORS["dek"], fontsize=font_size - 1)
        ax.annotate(f"{before:.{decimals}f}", (before, y), xytext=(7, label_offset), textcoords="offset points",
                    ha="left", va=label_alignment, family=SANS, color=full_color, fontsize=font_size - 1)
        ax.text(delta_x, label_y, f"{row['delta']:+.3f}°C", transform=ax.get_yaxis_transform(),
                ha="right", va="center", **label_style)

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


def main() -> None:
    case = load_result("case.json")
    for period in case["periods"]:
        render_period(case, period, variant="embedded")
        render_period(case, period, variant="narrow")
        if period["period"] == 50:
            render_period(case, period, variant="readme")
    print("Wrote responsive return-level figures and the README figure to docs/.")


if __name__ == "__main__":
    main()
