"""Draw the case comparisons and the calibration cover from frozen results."""

from __future__ import annotations

from hashlib import sha256
import json
from pathlib import Path

from figure_style import COLORS, SANS, finish, new_figure
from matplotlib.ticker import PercentFormatter

ROOT = Path(__file__).resolve().parents[1]
DOCS = ROOT / "docs"
CREDIT = "ByronLi0207/record-leverage"


def load_result(name: str) -> dict:
    return json.loads((ROOT / "validation" / name).read_text(encoding="utf-8"))


def render_period(case: dict, period: dict) -> dict:
    years = int(period["period"])
    models = period["models"]
    minimum = min(row["delta"] for row in models)
    maximum = max(row["delta"] for row in models)
    record = case["record"]
    title = (f"Including the {record['year']} record raised the {years}-year "
             f"heat return levels by {minimum:.3f}°C to {maximum:.3f}°C.")
    subtitle = (f"Fitted summer maximum (°C) from {case['complete_summers']} complete "
                f"{case['station']} summers, {case['years'][0]}–{case['years'][1]}")
    fig, ax = new_figure(title, subtitle, height_px=1000, title_chars=63)
    pos = ax.get_position()
    ax.set_position([0.305, 0.179, 0.53, pos.y1 - 0.179])

    axis_color = COLORS["ink"]
    full_color = COLORS["main"]
    empty_color = COLORS["dek"]
    interval_color = COLORS["neutral"]
    label_style = {"family": SANS, "color": axis_color, "fontsize": 10.4}

    x = float(record["value"])
    ax.axvline(x, color=COLORS["muted"], linestyle=(0, (3, 3)), linewidth=1)
    ax.annotate(f"{record['year']} record · {x:g}°C", (x, 3.69),
                xytext=(-4, 0), textcoords="offset points", ha="right", va="center",
                color=COLORS["dek"], family=SANS, fontsize=9.3)
    ax.text(1.16, 3.69, "Shift", transform=ax.get_yaxis_transform(),
            ha="right", va="center", family=SANS, color=COLORS["dek"], fontsize=9.3)

    plotted = []
    for i, row in enumerate(models):
        y = len(models) - i - 1
        before, after = row["before"], row["after"]
        supported = row["support_ok"]
        ax.text(-0.43, y, row["label"].replace(" · ", ", "),
                transform=ax.get_yaxis_transform(), ha="left",
                va="bottom" if not supported else "center", **label_style)
        if not supported:
            ax.text(-0.43, y - 0.08, f"Record outside support · endpoint {row['endpoint_before']:.2f}°C",
                    transform=ax.get_yaxis_transform(), ha="left", va="top",
                    family=SANS, color=COLORS["contrast"], fontsize=7.4)

        bounds = None
        if row["interval"] is not None:
            lo, hi = row["interval"]
            interval_artist = ax.hlines(y, lo, hi, color=interval_color, linewidth=4.2, zorder=2)
            bounds = interval_artist.get_segments()[0][:, 0].tolist()

        ax.hlines(y, after, before, color=empty_color, linewidth=1.1, zorder=3)
        without, = ax.plot(after, y, "o", color=empty_color, markerfacecolor="white",
                           markersize=6, markeredgewidth=1, zorder=4)
        with_record, = ax.plot(before, y, "o", color=full_color, markersize=6, zorder=4)
        ax.annotate(f"{after:.3f}", (after, y), xytext=(-7, 6), textcoords="offset points",
                    ha="right", va="bottom", family=SANS, color=COLORS["dek"], fontsize=9.4)
        ax.annotate(f"{before:.3f}", (before, y), xytext=(7, 6), textcoords="offset points",
                    ha="left", va="bottom", family=SANS, color=full_color, fontsize=9.4)
        ax.text(1.16, y, f"{row['delta']:+.3f}°C", transform=ax.get_yaxis_transform(),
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
    ax.set_ylim(-0.42, 3.97)
    ax.set_yticks([])
    ax.set_xticks([40, 42, 44, 46, 48], labels=["40", "42", "44", "46", "48°C"])
    source = "validation/case.json · Environment and Climate Change Canada, CanHomT V3.1"
    src = "record-leverage.png" if years == 50 else f"record-leverage-{years}.png"
    finish(fig,
           note="Open dot: record withheld. Blue dot: all summers. Grey bar: 95% full-fit bootstrap interval.",
           source=source, credit=CREDIT, path=DOCS / src)
    return {"src": src, "rows": plotted}


def render_cover(study: dict) -> dict:
    experiment = study["gumbel_50"]
    matched = experiment["matched"]["rate"]
    arbitrary = experiment["arbitrary_year_reference"]["rate"]
    nominal = study["settings"]["alpha"]
    trials = experiment["matched"]["attempted"]
    title = f"Arbitrary-year calibration raised false alerts from {matched:.2%} to {arbitrary:.2%}."
    subtitle = f"Share of {trials:,} stationary Gumbel evaluations flagged at a nominal {nominal:.0%} level"
    fig, ax = new_figure(title, subtitle, title_chars=55)
    pos = ax.get_position()
    ax.set_position([0.31, pos.y0, 0.56, pos.height])

    bars = ax.barh([1, 0], [matched, arbitrary], height=0.37,
                   color=[COLORS["neutral"], COLORS["main"]])
    for bar in bars:
        x = bar.get_width()
        y = bar.get_y() + bar.get_height() / 2
        ax.text(max(x, nominal) + 0.018, y, f"{x:.2%}", ha="left", va="center",
                family=SANS, color=COLORS["ink"], fontsize=11.5)
    ax.axvline(nominal, color=COLORS["ink"], linewidth=1)
    ax.text(nominal + 0.015, 1.48, f"Nominal level, {nominal:.0%}",
            family=SANS, color=COLORS["ink"], fontsize=9.8, va="center")
    ax.set_yticks([1, 0], labels=["Reselect the hottest summer", "Delete an arbitrary summer"])
    ax.tick_params(axis="y", labelsize=10.8, colors=COLORS["ink"], pad=8)
    for label in ax.get_yticklabels():
        label.set_family(SANS)
    ax.set_xlim(0, 1.12)
    ax.set_ylim(-0.64, 1.79)
    ax.set_xticks([0, 0.25, 0.5, 0.75, 1.0])
    ax.xaxis.set_major_formatter(PercentFormatter(xmax=1, decimals=0))
    output = {"src": "cover.png", "matched": float(bars[0].get_width()),
              "arbitrary": float(bars[1].get_width())}
    finish(fig, note="Both sets of evaluations withheld the hottest summer.",
           source="validation/study_summary.json · Gumbel calibration experiment",
           credit=CREDIT, path=DOCS / output["src"])
    return output


def main() -> None:
    case = load_result("case.json")
    figures = {str(int(period["period"])): render_period(case, period)
               for period in case["periods"]}
    figures["cover"] = render_cover(load_result("study_summary.json"))
    for figure in figures.values():
        figure["sha256"] = sha256((DOCS / figure["src"]).read_bytes()).hexdigest()
    manifest = json.dumps(figures, indent=2, allow_nan=False) + "\n"
    (DOCS / "figure-points.json").write_text(manifest, encoding="utf-8")
    print("Wrote three return-level figures, the study cover, and plotted values.")


if __name__ == "__main__":
    main()
