"""The two PNG charts of results.md, drawn only from results/by_subset.csv, never from the read rows.

    from lib import charts
    charts.draw_all()     # reads results/by_subset.csv, writes results/figures/*.png

The look is the house palette of this series (share/grading_like_experts and share/gut_check). Subsets are coloured by the kind
of question: navy for checkable, light blue for mixed, silver for holistic. Orange is a right gut verdict that reasoning broke,
navy one it fixed. Reference lines are dark grey and dashed, 95% intervals thin lines. Open dots are the five subsets run on
Nov 9, 2026, filled dots the ten saved ones. Labels are direct, with no footnotes, as results.md holds the definitions. Each PNG is
the same bytes on every rerun on the same machine: no date or software stamp is written into the file.
"""
from __future__ import annotations

import csv
from pathlib import Path

import matplotlib as mpl
from matplotlib.figure import Figure

ROOT = Path(__file__).resolve().parents[1]
RESULTS = ROOT / "results"

NAVY, LIGHT_BLUE, SILVER, SLATE, REF = "#1f4e79", "#8fb3d9", "#adb5bd", "#6c757d", "#555555"
ORANGE, ORANGE_TEXT, TEXT_2 = "#e07a5f", "#b85c43", "#333333"
WIDTH, DPI = 8.2, 160
STYLE = {"font.family": "sans-serif", "font.sans-serif": ["Inter", "Helvetica Neue", "Helvetica", "Arial", "DejaVu Sans"],
         "font.size": 10.5, "axes.titlesize": 13, "axes.titleweight": "bold", "axes.titlelocation": "left", "axes.titlepad": 14,
         "axes.edgecolor": "#cccccc", "axes.labelcolor": "#333333", "xtick.color": "#333333", "ytick.color": "#333333",
         "axes.grid": True, "axes.grid.axis": "x", "grid.color": "#eeeeee", "axes.axisbelow": True, "axes.spines.top": False,
         "axes.spines.right": False, "axes.spines.left": False, "ytick.left": False, "axes.unicode_minus": False,
         "figure.dpi": 110, "savefig.dpi": DPI}
TYPE_COLOR = {"holistic": SILVER, "mixed": LIGHT_BLUE, "checkable": NAVY}
SHORT = {"BFF finance": "BFF-Bench finance"}
NAMES = {"bits_by_subset": "bits_by_subset.png", "broken_and_fixed_by_subset": "broken_and_fixed_by_subset.png"}
ALT = {   # alternative text for each chart, for the notebook and the write-up
    "bits_by_subset": "Dot chart of the bits per answer the reasoned verdict adds beyond the gut read, with 95% intervals, for 15 "
                      "benchmark subsets, grouped holistic, mixed and checkable, with a dashed line at 0. A column at the right gives "
                      "each subset's accuracy gain beyond a gut with a tuned cut-off, in points.",
    "broken_and_fixed_by_subset": "Two-sided bar chart per subset: to the left, the share of answers where the gut was right and "
                                  "reasoning made it wrong, to the right, the share where the gut was wrong and reasoning fixed it, "
                                  "with 95% intervals.",
}


def _rows(results, name: str) -> list[dict]:
    with open(Path(results) / f"{name}.csv", newline="") as fh:
        return list(csv.DictReader(fh))


def _f(v: str) -> float:
    return float(v)


def _sg(v: float, d: int = 2) -> str:
    return f"{v:+.{d}f}"


def _label(r: dict) -> str:
    return f"{SHORT.get(r['bench'], r['bench'])}: {r['subset']}"


def _text_color(color: str) -> str:
    return SLATE if color in (SILVER, LIGHT_BLUE) else color   # labels next to light marks are slate, so they stay readable


def _title(fig, text):
    fig.suptitle(text, x=0.01, ha="left", fontsize=13, fontweight="bold")


def _save(fig, path: Path) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(path, dpi=DPI, bbox_inches="tight", facecolor="white", metadata={"Software": None})
    return path


def _figures(results, out) -> Path:
    return Path(out) if out is not None else Path(results) / "figures"


def _subset_rows(results) -> list[dict]:
    """by_subset.csv in its own order: holistic, then mixed, then checkable, each by bits from low to high. Drawn top down."""
    return _rows(results, "by_subset")


def _type_legend(ax, y):
    """Name the three colours once, above the first row."""
    x0 = ax.get_xlim()[0]; span = ax.get_xlim()[1] - x0; x = x0 + 0.16 * span
    for t in ("holistic", "mixed", "checkable"):
        ax.scatter([x], [y], s=34, color=TYPE_COLOR[t], zorder=3, clip_on=False)
        ax.text(x + 0.015 * span, y, t, va="center", fontsize=9, color=_text_color(TYPE_COLOR[t]), clip_on=False)
        x += (0.04 + 0.012 * len(t)) * span
    ax.scatter([x], [y], s=34, facecolor="white", edgecolor=SLATE, lw=1.4, zorder=3, clip_on=False)
    ax.text(x + 0.015 * span, y, "open dot: run on Nov 9", va="center", fontsize=9, color=SLATE, clip_on=False)


def _dot_rows(ax, R, v, lo, hi, scale, fmt, xlim, extra=None):
    ax.set_xlim(*xlim)
    Y = list(range(len(R)))[::-1]; pad = 0.012 * (xlim[1] - xlim[0])
    for y, r in zip(Y, R):
        col = TYPE_COLOR[r["type"]]
        p, a, b = (_f(r[k]) * scale for k in (v, lo, hi))
        ax.hlines(y, a, b, color=col, lw=1.6, zorder=2)
        if r["run"] == "new":
            ax.scatter([p], [y], s=40, facecolor="white", edgecolor=col, lw=1.8, zorder=3)
        else:
            ax.scatter([p], [y], s=40, color=col, zorder=3)
        txt = fmt(p) + (extra(r) if extra else "")
        ax.text(b + pad, y, txt, ha="left", va="center", fontsize=9.5, color=_text_color(col), zorder=4)
    ax.axvline(0, color=REF, lw=1, ls=(0, (4, 3)), zorder=1)
    ax.set_yticks(Y); ax.set_yticklabels([_label(r) for r in R]); ax.set_ylim(-1.1, len(R) + 0.4)
    return Y


def bits_by_subset(results=RESULTS, out=None) -> Path:
    """Bits per answer the reasoned verdict adds beyond the gut read, per subset, with the 95% interval, and a right-hand column
    with the accuracy gain beyond a tuned gut, in points (by_subset.csv: bits, bits_lo, bits_hi, gain_beyond_tuned)."""
    R = _subset_rows(results)
    with mpl.rc_context(STYLE):
        fig = Figure(figsize=(WIDTH + 0.8, 5.8))
        ax = fig.subplots()
        Y = _dot_rows(ax, R, "bits", "bits_lo", "bits_hi", 1, _sg, (-0.1, 0.62))
        for y, r in zip(Y, R):
            g = 100 * _f(r["gain_beyond_tuned"])
            ax.text(0.70, y, ("0.0" if round(g, 1) == 0 else f"{g:+.1f}") + " pts", ha="right", va="center", fontsize=9.5,
                    color=_text_color(TYPE_COLOR[r["type"]]), clip_on=False)
        ax.text(0.006, -0.8, "0 = nothing new", ha="left", va="center", fontsize=9, color=REF)
        ax.set_xticks([-0.1, 0, 0.1, 0.2, 0.3, 0.4, 0.5]); ax.set_xticklabels(["-0.1", "0", "+0.1", "+0.2", "+0.3", "+0.4", "+0.5"])
        ax.set_xlabel("bits added per answer beyond the gut")
        _type_legend(ax, Y[0] + 1.0)
        fig.suptitle("Bits the reasoned verdict adds beyond the gut read, by subset (95% interval)", x=0.01, y=0.995, ha="left",
                     fontsize=13, fontweight="bold")
        fig.text(0.01, 0.95, "Right column: accuracy gain beyond a gut with a tuned cut-off, in points", ha="left", va="top", fontsize=10, color=SLATE)
        fig.tight_layout(rect=(0, 0, 1, 0.93))
        return _save(fig, _figures(results, out) / NAMES["bits_by_subset"])


def broken_and_fixed_by_subset(results=RESULTS, out=None) -> Path:
    """Per subset, the share of answers reasoning broke (gut right, reasoning wrong) to the left in orange and fixed (gut wrong,
    reasoning right) to the right in navy, with 95% intervals (by_subset.csv)."""
    R = _subset_rows(results)
    with mpl.rc_context(STYLE):
        fig = Figure(figsize=(WIDTH, 5.6))
        ax = fig.subplots()
        ax.set_xlim(-24, 44)
        Y = list(range(len(R)))[::-1]
        for y, r in zip(Y, R):
            br, bl, bh = (100 * _f(r[k]) for k in ("broken", "broken_lo", "broken_hi"))
            fx, fl, fh = (100 * _f(r[k]) for k in ("fixed", "fixed_lo", "fixed_hi"))
            ax.barh(y, -br, height=0.55, color=ORANGE, zorder=2); ax.barh(y, fx, height=0.55, color=NAVY, zorder=2)
            ax.hlines(y, -bh, -bl, color=TEXT_2, lw=1, zorder=3); ax.hlines(y, fl, fh, color=TEXT_2, lw=1, zorder=3)
            if br > 0:
                ax.text(-bh - 0.6, y, f"{-br:.1f}", ha="right", va="center", fontsize=9, color=ORANGE_TEXT)
            ax.text(fh + 0.6, y, f"{fx:+.1f}", ha="left", va="center", fontsize=9, color=TEXT_2)
        ax.axvline(0, color=REF, lw=1.2, zorder=4)
        ax.text(-1, Y[0] + 1.0, "broken: gut right, reasoning wrong", ha="right", va="center", fontsize=9, color=ORANGE_TEXT)
        ax.text(1, Y[0] + 1.0, "fixed: gut wrong, reasoning right", ha="left", va="center", fontsize=9, color=NAVY)
        ax.set_yticks(Y); ax.set_yticklabels([_label(r) for r in R]); ax.set_ylim(-0.6, len(R) + 0.4)
        ax.set_xticks([-20, -10, 0, 10, 20, 30, 40]); ax.set_xticklabels(["20", "10", "0", "10", "20", "30", "40"])
        ax.set_xlabel("share of answers whose verdict reasoning flipped, in points")
        _title(fig, "How often reasoning flips the gut's verdict, and which way, by subset (95% interval)")
        fig.tight_layout(rect=(0, 0, 1, 0.97))
        return _save(fig, _figures(results, out) / NAMES["broken_and_fixed_by_subset"])


def draw_all(results=RESULTS, out=None) -> list[Path]:
    """Draw the two charts from results/ into results/figures/ (or out). Returns the paths, in the order of results.md."""
    return [bits_by_subset(results, out), broken_and_fixed_by_subset(results, out)]
