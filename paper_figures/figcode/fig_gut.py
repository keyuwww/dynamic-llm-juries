#!/usr/bin/env python3
"""figures/fig_gut.pdf, STEER version (Nov 30, 2026). Reads only recompute/fig_gut.csv (built by recompute/fig_gut_data.py).
(a) Thinking minus gut, checkable vs holistic, pooled and per judge, for the 14 benchmarks we built the method on and the 6 new ones.
(a) SR2FIX: the six new benchmarks (the pre-registered headline) sit on top (SR2RI 5, SR2RR2 5).
(b) One idea, 4 bars (SR2FIX): on the 14 benchmarks, the share of all gut verdicts thinking fixes (right of zero) and breaks (left),
coloured by class as in (a), so blue only ever means checkable. One base per row, so each row nets to its (a) point, printed under
the row label (SR2RI 2, SR2RF 1, SR2RR2 1).
No cost plane, no low-effort point, no marker-shape legend (STEER 1 and 4). The pre-STEER script is plan/steer_work/fig_gut_pre_steer.py.
Style matches original/figures/fig_budget.pdf: DejaVu Sans, fonttype 42, black 0.6 pt spines and ticks (3.5 pt, outward),
#e6e6e6 0.5 pt grid, 0.8 pt dashed #222 reference, 1.0 pt whiskers, fig_budget's blue and orange, no top or right spines, (a)/(b) titles.
Text is >= 7 pt (BRIEF47 floor).
Run from ../paper/v2:  ../../.venv/bin/python figcode/fig_gut.py"""
import csv, math, os, sys
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.lines import Line2D
import numpy as np

V2 = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(V2, "work", "figures", "fig_gut.pdf")
PNG = "/tmp/fig_gut.png"
W_IN, H_IN = 3.04, 3.30  # 218.88 x 237.6 pt, fig_budget's width, prints 1:1 in the column

BLUE, GREY, ORANGE, REF, GRID, TXT = "#1f6fd1", "#9a9a9a", "#e8692f", "#222222", "#e6e6e6", "#333333"
TICK, AX, TITLE = 7, 7.5, 7.5
LW_SPINE, LW_GRID, LW_REF, LW_WHISK = 0.6, 0.5, 0.8, 1.0
MS, MS_POOL = 3.5, 4.5

plt.rcParams.update({
    "font.family": "DejaVu Sans", "pdf.fonttype": 42, "font.size": TICK,
    "axes.linewidth": LW_SPINE, "axes.edgecolor": "black", "axes.labelcolor": "black",
    "axes.spines.top": False, "axes.spines.right": False,
    "xtick.major.width": LW_SPINE, "ytick.major.width": LW_SPINE, "xtick.major.size": 3.5, "ytick.major.size": 3.5,
    "xtick.labelsize": TICK, "ytick.labelsize": TICK, "axes.labelsize": AX, "legend.fontsize": TICK,
    "grid.color": GRID, "grid.linewidth": LW_GRID, "lines.solid_capstyle": "butt",
})

rows = list(csv.DictReader(open(os.path.join(V2, "recompute", "fig_gut.csv"))))
A = [r for r in rows if r["panel"] == "a"]
B = [r for r in rows if r["panel"] == "b"]
f = float

fig = plt.figure(figsize=(W_IN, H_IN))
LEFT_A, LAB_X = 0.35, 0.025
ax_a = fig.add_axes([LEFT_A, 0.525, 0.62, 0.385])
LEFT_B, W_B = 0.30, 0.67
ax_b = fig.add_axes([LEFT_B, 0.10, W_B, 0.20])

# ---------------- (a) forest ----------------
GAP = 0.55  # extra space between the two benchmark groups
ORDER = [5, 6, 7, 8, 1, 2, 3, 4]  # new benchmarks first (SR2FIX)
ROW_Y = {i: -k - (GAP if k >= 4 else 0.0) for k, i in enumerate(ORDER)}
OFF = {"checkable": 0.17, "holistic": -0.17}
for r in A:
    i = int(r["row"]); y = ROW_Y[i] + OFF[r["series"]]
    col = BLUE if r["series"] == "checkable" else GREY
    ms = MS_POOL if i in (1, 5) else MS
    ax_a.plot([f(r["x_lo"]), f(r["x_hi"])], [y, y], color=col, lw=LW_WHISK, zorder=2)
    ax_a.plot([f(r["x"])], [y], marker="o", ms=ms, mfc=col, mec=col, mew=0.9, ls="none", zorder=3)
ax_a.axvline(0, color=REF, lw=LW_REF, ls=(0, (3, 2)), zorder=1)
ax_a.axhline((ROW_Y[8] + ROW_Y[1]) / 2, color="#cccccc", lw=0.5, xmin=-0.55, xmax=1.0, clip_on=False, zorder=0)
lab = {int(r["row"]): r["label"] for r in A}
ax_a.set_yticks([ROW_Y[i] for i in ORDER])
ax_a.set_yticklabels([("" if i in (1, 5) else "   ") + lab[i] for i in ORDER])
ax_a.tick_params(axis="y", length=0, pad=(LEFT_A - LAB_X) * W_IN * 72)
for t in ax_a.get_yticklabels():
    t.set_ha("left")
ax_a.spines["left"].set_visible(False)
ax_a.set_ylim(ROW_Y[ORDER[-1]] - 0.5, ROW_Y[ORDER[0]] + 0.5)
ax_a.set_xlim(-12, 22)
ax_a.set_xticks([-10, 0, 10, 20]); ax_a.set_xticklabels(["\u221210", "0", "10", "20"])
ax_a.grid(axis="x", zorder=0); ax_a.set_axisbelow(True)
ax_a.set_xlabel("Thinking minus gut (points)", labelpad=2)
ax_a.set_title("(a) Gain from thinking", loc="left", fontsize=TITLE, pad=15, x=(LAB_X - LEFT_A) / 0.62)
leg = [Line2D([], [], marker="o", ms=MS_POOL, color=BLUE, lw=LW_WHISK, label="Checkable"),
       Line2D([], [], marker="o", ms=MS_POOL, color=GREY, lw=LW_WHISK, label="Holistic")]
ax_a.legend(handles=leg, loc="lower left", bbox_to_anchor=((LAB_X - LEFT_A) / 0.62 - 0.03, 1.01), ncol=2, frameon=False,
            handlelength=1.6, handletextpad=0.4, columnspacing=1.2, borderaxespad=0.0)

# ---------------- (b) fixes and breaks, the 14 benchmarks (SR2FIX) ----------------
# One encoding: colour is the item class, as in (a). Fixes go right of zero, breaks go left, both as a share of all gut verdicts in
# the class, so the halves share a base. Labels are counts. The net (fixed minus broken) sits under each row label. No legend.
get = lambda k, w: next(r for r in B if r["group"] == k and r["series"] == w)  # noqa: E731
YB = {"checkable": 1.0, "holistic": 0.0}; BH = 0.52
CLS = {"checkable": BLUE, "holistic": GREY}
for k in YB:
    for w, sg in (("fixed", 1), ("broken", -1)):
        r = get(k, w); y = YB[k]
        ax_b.barh([y], [sg * f(r["x"])], height=BH, color=CLS[k], lw=0, zorder=2)
        lo, hi = sorted((sg * f(r["x_lo"]), sg * f(r["x_hi"])))
        ax_b.plot([lo, hi], [y, y], color="#222222", lw=LW_WHISK, zorder=3)
        if sg > 0:
            ax_b.text(hi + 0.8, y, r["count"], fontsize=TICK, color=TXT, ha="left", va="center", zorder=4)
        else:
            ax_b.text(lo - 0.8, y, r["count"], fontsize=TICK, color=TXT, ha="right", va="center", zorder=4)
ax_b.axvline(0, color=REF, lw=LW_REF, ls=(0, (3, 2)), zorder=1)
ax_b.set_ylim(-0.55, 1.55); ax_b.set_xlim(-16, 27)
net = {k: get(k, "fixed")["net"] for k in YB}
assert net == {"checkable": "+10.5", "holistic": "+1.8"}, net  # must equal panel (a)'s "14 we built on" row
ax_b.set_yticks([1, 0])
ax_b.set_yticklabels([f"Checkable\nnet {net['checkable']}", f"Holistic\nnet {net['holistic']}"], linespacing=1.15)
ax_b.tick_params(axis="y", length=0, pad=(LEFT_B - LAB_X) * W_IN * 72)
for t in ax_b.get_yticklabels():
    t.set_ha("left")
ax_b.spines["left"].set_visible(False)
ax_b.set_xticks([-10, 0, 10, 20]); ax_b.set_xticklabels(["10%", "0", "10%", "20%"])
ax_b.grid(axis="x", zorder=0); ax_b.set_axisbelow(True)
ax_b.set_xlabel("Share of gut verdicts", labelpad=2)
ax_b.set_title("(b) The 14: what thinking does to the gut", loc="left", fontsize=TITLE, pad=13, x=(LAB_X - LEFT_B) / W_B)
ax_b.text(-1, 1.02, "Breaks a right one", transform=ax_b.get_xaxis_transform(), fontsize=TICK, color=TXT, ha="right", va="bottom")
ax_b.text(1, 1.02, "Fixes a wrong one", transform=ax_b.get_xaxis_transform(), fontsize=TICK, color=TXT, ha="left", va="bottom")

# ---------------- checks ----------------
fig.canvas.draw()
small = [(t.get_text(), t.get_fontsize()) for t in fig.findobj(matplotlib.text.Text) if t.get_text().strip() and t.get_fontsize() < 7]
if small:
    sys.exit(f"FAIL: text below 7 pt: {small}")
rend = fig.canvas.get_renderer()
vis = [t for t in fig.findobj(matplotlib.text.Text) if t.get_text().strip() and t.get_visible()]
for t in vis:
    bb = t.get_window_extent(rend)
    if bb.x0 < -0.5 or bb.y0 < -0.5 or bb.x1 > fig.bbox.x1 + 0.5 or bb.y1 > fig.bbox.y1 + 0.5:
        sys.exit(f"FAIL: text outside the figure: {t.get_text()!r} {bb}")
boxes = [(t.get_text(), t.get_window_extent(rend)) for t in vis]  # all text here is axis-aligned
for i in range(len(boxes)):
    for j in range(i + 1, len(boxes)):
        a, b = boxes[i][1], boxes[j][1]
        if a.x0 < b.x1 and b.x0 < a.x1 and a.y0 < b.y1 and b.y0 < a.y1:
            sys.exit(f"FAIL: text overlap {boxes[i][0]!r} and {boxes[j][0]!r}")
# panel (a)'s legend must sit above its axes, and panel (a)'s x label must clear panel (b)'s title and headers
lg = ax_a.get_legend()
if lg.get_window_extent(rend).y0 < ax_a.get_window_extent(rend).y1 - 0.5:
    sys.exit("FAIL: panel (a) legend sits inside its axes")
top_b = max(t.get_window_extent(rend).y1 for t in [ax_b.title] + list(ax_b.texts))
if ax_a.xaxis.label.get_window_extent(rend).y0 < top_b + 4:
    sys.exit("FAIL: panel (a) x label crowds panel (b)'s title")
xl, xh = ax_b.get_window_extent(rend).x0, ax_b.get_window_extent(rend).x1
for t in ax_b.texts:
    bb = t.get_window_extent(rend)
    if t.get_text() not in ("Breaks a right one", "Fixes a wrong one") and (bb.x0 < xl or bb.x1 > xh):
        sys.exit(f"FAIL: count label {t.get_text()!r} leaves panel (b)")
fig.savefig(OUT, metadata={"CreationDate": None})  # deterministic bytes
fig.savefig(PNG, dpi=300)
import pypdf
mb = pypdf.PdfReader(OUT).pages[0].mediabox
if (round(float(mb.width), 2), round(float(mb.height), 2)) != (round(W_IN * 72, 2), round(H_IN * 72, 2)):
    sys.exit(f"FAIL: MediaBox {mb}")
print("OK: wrote", OUT, "and", PNG, f"({W_IN * 72:.2f} x {H_IN * 72:.2f} pt)")
