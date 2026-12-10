"""Draw the case comparisons from frozen results."""

from __future__ import annotations

import json
from pathlib import Path

from figure_style import COLORS, SANS, style_axes
import matplotlib.pyplot as plt
from matplotlib.lines import Line2D

ROOT = Path(__file__).resolve().parents[1]
DOCS = ROOT / "docs"


def load_result(name: str) -> dict:
    return json.loads((ROOT / "validation" / name).read_text(encoding="utf-8"))


def render_period(case: dict, period: dict, *, variant: str) -> None:
    years = int(period["period"])
    models = period["models"]
    record = case["record"]
    standalone = variant == "readme"
    narrow = variant == "narrow"
    if standalone:
        width, height = 1600, 700
        axes = [0.286, 0.26, 0.58, 0.69]
    elif narrow:
        width, height = 700, 650
        axes = [0.045, 0.09, 0.71, 0.88]
    else:
        width, height = 1200, 575
        axes = [0.275, 0.12, 0.58, 0.83]
    fig = plt.figure(figsize=(width / 160, height / 160), dpi=160, facecolor="white")
    ax = fig.add_axes(axes)
    style_axes(ax, 1.23 if narrow else 1.0)

    axis_color = COLORS["ink"]
    full_color = COLORS["main"]
    empty_color = COLORS["dek"]
    interval_color = COLORS["neutral"]
    font_size = 12.7 if narrow else 10.4
    label_x = 0 if narrow else -0.43
    delta_x = 1.31 if narrow else 1.16
    header_y = 5.15 if narrow else 3.69
    unit_suffix = "" if standalone else "°C"
    label_style = {"family": SANS, "color": axis_color, "fontsize": font_size}
    if narrow:
        label_style["bbox"] = {"facecolor": "white", "edgecolor": "none", "pad": 0.8}

    x = float(record["value"])
    ax.axvline(x, color=COLORS["muted"], linestyle=(0, (3, 3)), linewidth=1)
    record_label = f"{record['year']} record · {x:g}{unit_suffix}"
    ax.annotate(record_label, (x, header_y),
                xytext=(-4, 0), textcoords="offset points", ha="right", va="center",
                color=COLORS["dek"], family=SANS, fontsize=font_size - 1)
    ax.text(delta_x, header_y, "Change (°C)" if standalone else "Record shift",
            transform=ax.get_yaxis_transform(),
            ha="right", va="center", family=SANS, color=COLORS["dek"], fontsize=font_size - 1)

    for i, row in enumerate(models):
        y = (len(models) - i - 1) * (1.42 if narrow else 1)
        label_y = y + 0.5 if narrow else y
        before, after = row["before"], row["after"]
        supported = row["support_ok"]
        label = row["label"].replace(" · ", ", ")
        if standalone and row["id"] == "gev-trend":
            label += f" ({case['reference_year']})"
        if not supported and not standalone:
            label += "*"
        ax.text(label_x, label_y, label,
                transform=ax.get_yaxis_transform(), ha="left",
                va="bottom" if not supported and standalone else "center", **label_style)
        if not supported and standalone:
            ax.text(label_x, y - 0.08, f"Record outside support (limit {row['endpoint_before']:.2f})",
                    transform=ax.get_yaxis_transform(), ha="left", va="top",
                    family=SANS, color=COLORS["dek"], fontsize=font_size - 1)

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
        delta = f"{row['delta']:+.3f}{unit_suffix}"
        ax.text(delta_x, label_y, delta, transform=ax.get_yaxis_transform(),
                ha="right", va="center", **label_style)

    ax.set_xlim(39, 48)
    ax.set_ylim((-0.55, 5.4) if narrow else (-0.42, 3.97))
    ax.set_yticks([])
    ax.set_xticks([40, 42, 44, 46, 48], labels=["40", "42", "44", "46", f"48{unit_suffix}"])
    if standalone:
        ax.set_xlabel(f"{years}-year return level (°C)", labelpad=8, **label_style)
        nominal = case["bootstrap"]["nominal_level"]
        handles = [
            Line2D([], [], color=empty_color, marker="o", markerfacecolor="white",
                   linestyle="none", label="Without the record"),
            Line2D([], [], color=full_color, marker="o", linestyle="none", label="With the record"),
            Line2D([], [], color=interval_color, linewidth=4.2,
                   label=f"Nominal {nominal:.0%} interval with the record"),
        ]
        fig.legend(handles=handles, loc="lower left", bbox_to_anchor=(0.038, 0.083),
                   ncol=3, frameon=False, labelcolor=COLORS["dek"], prop={"family": SANS, "size": 9.4})
        fig.text(0.038, 0.044, "Source: Environment and Climate Change Canada, CanHomT V3.1",
                 family=SANS, fontsize=8.5, color=COLORS["dek"])
        src = "record-leverage.png"
    else:
        suffix = "-narrow" if narrow else ""
        src = f"record-leverage-{years}{suffix}.png"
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
