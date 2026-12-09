"""Figures for RESULTS.md (ANA, Nov 23, 2026). Reads data/fig_pooled.csv and data/fig_by_benchmark.csv (written by exploratory.py
from the frozen outputs). Run from interp_oct17: ../.venv/bin/python -W ignore overturn/checkroute/analysis/figs.py"""
import os
import numpy as np, pandas as pd, matplotlib
matplotlib.use("Agg"); import matplotlib.pyplot as plt  # noqa: E402
P = "overturn/checkroute"; os.makedirs(f"{P}/figs", exist_ok=True)
C = {"gut": "#bdbdbd", "tuned": "#6baed6", "reasoned": "#08519c"}
LAB = {"gut": "raw gut", "tuned": "tuned gut", "reasoned": "reasoned"}

# ---------------------------------------------------------------- pooled
d = pd.read_csv(f"{P}/data/fig_pooled.csv"); ks = ["HOLISTIC", "MIXED", "REASONING"]
fig, ax = plt.subplots(1, 2, figsize=(11, 4.2), gridspec_kw=dict(width_ratios=[1.6, 1]))
w = 0.26
for i, m in enumerate(["gut", "tuned", "reasoned"]):
    s = d[d.metric == m].set_index("klass").loc[ks]; x = np.arange(3) + (i - 1) * w
    ax[0].bar(x, s.point, w, color=C[m], label=LAB[m], yerr=[s.point - s.lo, s.hi - s.point], capsize=3, error_kw=dict(lw=1))
n = d[d.metric == "gut"].set_index("klass").loc[ks].n_rows
ax[0].set_xticks(range(3)); ax[0].set_xticklabels([f"{'REASONING + MIXED' if k == 'REASONING' else k}\n({int(v):,} reads)" for k, v in zip(ks, n)])
ax[0].set_ylim(60, 86); ax[0].set_ylabel("accuracy on test reads (%)"); ax[0].legend(frameon=False, loc="upper left", ncol=3)
ax[0].set_title("Accuracy by Claude label, 14 benchmarks pooled")
g = d[d.metric == "gain"].set_index("klass").loc[ks]
ax[1].errorbar(g.point, range(3), xerr=[g.point - g.lo, g.hi - g.point], fmt="o", color="#08519c", capsize=4)
ax[1].axvline(0, color="k", lw=0.8); ax[1].set_yticks(range(3)); ax[1].set_yticklabels(["HOLISTIC", "MIXED", "REASONING\n+ MIXED"]); ax[1].set_xlabel("reasoned minus tuned gut (points)")
ax[1].set_title("Reasoning's gain, 95% CI"); ax[1].set_ylim(-0.5, 2.5)
for a in ax: a.spines[["top", "right"]].set_visible(False)
fig.text(0.01, 0.01, "95% question-cluster bootstrap, judges pooled. MIXED is routed as REASONING; the REASONING bar includes MIXED.", fontsize=8, color="#555")
fig.tight_layout(rect=(0, 0.04, 1, 1)); fig.savefig(f"{P}/figs/pooled.png", dpi=160); plt.close(fig)

# ---------------------------------------------------------------- by benchmark
b = pd.read_csv(f"{P}/data/fig_by_benchmark.csv").sort_values("share_holistic_items").reset_index(drop=True)
y = np.arange(len(b)); fig, ax = plt.subplots(1, 2, figsize=(12, 6.8), sharey=True)
for k, col, off in (("REASONING", "#08519c", -0.17), ("HOLISTIC", "#e6550d", 0.17)):
    ok = b[f"n_rows_{k}"] > 0; s = b[ok]
    ax[0].errorbar(s[f"gain_{k}"], y[ok] + off, xerr=[s[f"gain_{k}"] - s[f"gain_{k}_lo"], s[f"gain_{k}_hi"] - s[f"gain_{k}"]],
                   fmt="o", ms=4, color=col, capsize=2, lw=1, label="REASONING + MIXED items" if k == "REASONING" else "HOLISTIC items")
ax[0].axvline(0, color="k", lw=0.8); ax[0].set_xlabel("reasoned minus tuned gut (points)"); ax[0].set_xlim(-30, 36)
ax[0].set_yticks(y); ax[0].set_yticklabels([f"{r.bench} ({100 * r.share_holistic_items:.0f}% H)" for r in b.itertuples()])
ax[0].set_title("Reasoning's gain by label"); ax[0].legend(frameon=False, loc="upper center", bbox_to_anchor=(0.5, -0.09), ncol=2, fontsize=8)
for c, col, off, lab in (("CLAUDE-ROUTE_minus_ALWAYS", "#31a354", -0.17, "CLAUDE-ROUTE"), ("TOPIC_minus_ALWAYS", "#756bb1", 0.17, "TOPIC")):
    ax[1].errorbar(b[c], y + off, xerr=[b[c] - b[c + "_lo"], b[c + "_hi"] - b[c]], fmt="o", ms=4, color=col, capsize=2, lw=1, label=lab)
for r in b.itertuples():
    ax[1].text(8.6, r.Index, f"{getattr(r, 'tokens_saved_CLAUDE'):.0f}% / {getattr(r, 'tokens_saved_TOPIC'):.0f}%", va="center", fontsize=7.5, color="#333")
ax[1].text(8.6, len(b) - 0.55, "tokens saved\nCLAUDE / TOPIC", fontsize=7.5, va="bottom", color="#333", weight="bold"); ax[1].set_ylim(-0.6, len(b) + 0.5)
ax[1].axvline(0, color="k", lw=0.8); ax[1].axvline(-1, color="k", lw=0.6, ls=":"); ax[1].set_xlim(-11, 13.5)
ax[1].set_xlabel("policy minus ALWAYS-R (points)"); ax[1].set_title("Routing vs reasoning on everything"); ax[1].legend(frameon=False, loc="upper center", bbox_to_anchor=(0.5, -0.09), ncol=2, fontsize=8)
for a in ax: a.spines[["top", "right"]].set_visible(False)
fig.text(0.01, 0.01, "95% question-cluster bootstrap. Sorted by share of items labelled HOLISTIC (H). Dotted line: the -1.0 point bar.", fontsize=8, color="#555")
fig.tight_layout(rect=(0, 0.03, 1, 1)); fig.savefig(f"{P}/figs/by_benchmark.png", dpi=160); plt.close(fig)
print("ok")
