"""Paper figure: accuracy vs. reasoning-token cost for each route (RB2+BFF, 3-judge mean), styled like Figure 1.

Reads results/cost_panels.json (from cost_agg.py); writes results/fig_budget.pdf (one ACL column wide) and a PNG preview.
"""
import json
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt

HERE = Path(__file__).resolve().parent
P = json.load(open(HERE / "results" / "cost_panels.json"))

ROUTES = [  # key, label, color, style, width, marker
    ("cascade_cal", "Ours", "#1f6fd1", "-", 1.6, "o"),
    ("gut_think", "Escalation", "#e8692f", "-", 1.0, None),
    ("router_think", "Learned router", "#1aa36f", "-", 1.0, None),
    ("random_think", "Random", "#9a9a9a", "-", 1.0, None),
]
PANELS = [("orig|recognize", "(a) Holistic"), ("orig|solve", "(b) Checkable")]
AT20 = 4  # index of the 20% budget in qs

plt.rcParams.update({
    "font.family": "DejaVu Sans", "font.size": 6.5, "axes.titlesize": 6.5, "axes.labelsize": 6.5,
    "xtick.labelsize": 6, "ytick.labelsize": 6, "legend.fontsize": 6, "axes.linewidth": 0.6,
    "xtick.major.width": 0.6, "ytick.major.width": 0.6, "pdf.fonttype": 42,
})

fig, axes = plt.subplots(1, 2, figsize=(3.04, 1.95), sharey=True)
for ax, (key, title) in zip(axes, PANELS):
    p = P[key]
    for k, lab, c, ls, lw, mk in ROUTES[::-1]:
        x = [v * 100 for v in p["cost"][k]]
        y = [v * 100 for v in p["acc"][k]]
        if k == "cascade_cal":
            lo, hi = ([v * 100 for v in b] for b in p["band"][k])
            ax.fill_between(x, lo, hi, color=c, alpha=0.15, lw=0)
        ax.plot(x, y, ls, color=c, lw=lw, label=lab, zorder=3 if k == "cascade_cal" else 2)
        if k == "cascade_cal":
            ax.plot(x[AT20], y[AT20], "o", ms=4, mfc="white", mec=c, mew=1.1, zorder=4)
            ax.annotate("20%", (x[AT20], y[AT20]), xytext=(-13, 4) if key.endswith("solve") else (3, 4),
                        textcoords="offset points", fontsize=5.5, color="#333")
    ta = p["fixed"]["think_1024"]["acc"] * 100
    ax.axhline(ta, color="#222", ls=(0, (3, 2)), lw=0.8, label="Think all", zorder=1)
    ax.set_title(title, loc="left", pad=3)
    ax.set_xlim(0, 100)
    ax.set_xticks([0, 50, 100])
    ax.grid(axis="y", color="#e6e6e6", lw=0.5)
    ax.spines[["top", "right"]].set_visible(False)
axes[0].set_ylabel("Accuracy (%)")
axes[0].set_ylim(69, 86)
axes[0].set_yticks([70, 75, 80, 85])
h, l = axes[0].get_legend_handles_labels()
order = [3, 2, 1, 0, 4]
fig.supxlabel("Reasoning tokens (% of thinking on every item)", x=0.55, y=0.02, fontsize=6.5)
fig.legend([h[i] for i in order], [l[i] for i in order], loc="upper center", ncol=3, frameon=False,
           bbox_to_anchor=(0.55, 1.01), handlelength=1.2, columnspacing=0.6, handletextpad=0.3)
fig.subplots_adjust(left=0.13, right=0.965, bottom=0.2, top=0.77, wspace=0.2)
fig.savefig(HERE / "results" / "fig_budget.pdf")
fig.savefig(HERE / "results" / "fig_budget_preview.png", dpi=300)
