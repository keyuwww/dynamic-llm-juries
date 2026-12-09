#!/usr/bin/env python
"""Cost-accuracy curves for the write-up (section 6.4). Saved records only. For each benchmark and cheap judge, sweep the share of answers
sent to the stronger judge from 0 to 100%:
  confidence curve : send the answers with the lowest verdict-word probability first (unfinished grades first)
  our rule curve   : send unfinished and self-contradicting grades first, then the rest by lowest confidence;
                     the marked point = send exactly the contradictions (no budget set)
Cost = $ per 1,000 answers from real per-call prices (balance_cost.py); our rule also pays one own solve per question.
Writes results_cost_curve.csv and figures/minh_cost_curve.pdf/.png."""
import numpy as np, pandas as pd, matplotlib
matplotlib.use("Agg"); import matplotlib.pyplot as plt
exec(open("balance_cost.py").read().split("def bacc")[0])
rows, pts = [], []
for J, j in [("Qwen3.5-4B", "qwen3.5-4b"), ("Qwen3.5-9B", "qwen3.5-9b")]:
    for st in settings(J, j):
        y, v, fin, oh, conf = st["y"], st["v"], st["fin"], st["oh"], st["conf"]; n = len(y); ol = (v == y).astype(int)
        cs, cb = C_SMALL[J], C_BIG[st["big"]]; tie = np.random.default_rng(12345).random(n); e = st["contra"] | ~fin
        oc = np.lexsort((tie, np.where(~fin, -2, 0) + conf)); orr = np.lexsort((tie, conf, ~e))      # confidence order; rule order (contradictions first)
        for name, order, extra in [("confidence", oc, 0.0), ("our rule", orr, st["solves"])]:
            for k in range(0, n + 1, max(1, n // 100)):
                m = np.zeros(n, bool); m[order[:k]] = True
                rows.append(dict(judge=J, bench=st["b"], method=name, sent=k / n * 100, acc=np.where(m, oh, ol).mean() * 100, cost=(cs * (1 + extra) + k / n * cb) * 1000))
        pts.append(dict(judge=J, bench=st["b"], alone_acc=ol.mean() * 100, alone_cost=cs * 1000, big_acc=oh.mean() * 100, big_cost=cb * 1000,
                        rule_acc=np.where(e, oh, ol).mean() * 100, rule_cost=(cs * (1 + st["solves"]) + e.mean() * cb) * 1000, rule_sent=e.mean() * 100))
R = pd.DataFrame(rows); P = pd.DataFrame(pts); R.to_csv("results_cost_curve.csv", index=False); P.to_csv("results_cost_points.csv", index=False)
BEN = ["BFF", "RB2 Math", "MMLU-Pro", "GPQA", "MATH"]; JC = {"Qwen3.5-4B": "#2f5bd3", "Qwen3.5-9B": "#7a4fd3"}
fig, axs = plt.subplots(2, 3, figsize=(10.5, 6.6)); axs = axs.ravel()
for i, b in enumerate(BEN):
    ax = axs[i]
    for J in ["Qwen3.5-4B", "Qwen3.5-9B"]:
        c = JC[J]; p = P[(P.judge == J) & (P.bench == b)].iloc[0]
        for meth, ls in [("confidence", ":"), ("our rule", "-")]:
            r = R[(R.judge == J) & (R.bench == b) & (R.method == meth)]; ax.plot(r.cost, r.acc, ls=ls, color=c, lw=1.6 if meth == "our rule" else 1.2)
        ax.scatter([p.alone_cost], [p.alone_acc], marker="o", s=30, color="white", edgecolor=c, zorder=4)
        ax.scatter([p.rule_cost], [p.rule_acc], marker="*", s=150, color=c, edgecolor="#1b2230", lw=0.6, zorder=5)
    p = P[P.bench == b].iloc[0]; ax.scatter([p.big_cost], [p.big_acc], marker="D", s=40, color="#e08a2c", zorder=5)
    ax.set_title(b, fontsize=11.5, fontweight="bold"); ax.grid(color="#eef1f6", lw=0.8); ax.set_axisbelow(True)
    for sp in ["top", "right"]: ax.spines[sp].set_visible(False)
    ax.tick_params(labelsize=8.5, colors="#5d6676")
    if i in (0, 3): ax.set_ylabel("accuracy (%)", fontsize=10)
    if i >= 2: ax.set_xlabel("\\$ per 1,000 answers", fontsize=10)
axs[5].axis("off")
H = [plt.Line2D([], [], color="#5d6676", ls="-", lw=1.6), plt.Line2D([], [], color="#5d6676", ls=":", lw=1.2),
     plt.Line2D([], [], marker="*", ls="", color="#5d6676", ms=12, mec="#1b2230"), plt.Line2D([], [], marker="o", ls="", mfc="white", mec="#5d6676", ms=6),
     plt.Line2D([], [], marker="D", ls="", color="#e08a2c", ms=6), plt.Line2D([], [], color=JC["Qwen3.5-4B"], lw=3), plt.Line2D([], [], color=JC["Qwen3.5-9B"], lw=3)]
axs[5].legend(H, ["contradictions first, then confidence", "lowest confidence first", "send exactly the contradictions", "cheap judge alone",
                  "stronger judge on everything", "cheap = Qwen3.5-4B", "cheap = Qwen3.5-9B"], loc="center", frameon=False, fontsize=9.5)
fig.tight_layout(h_pad=1.6)
fig.savefig("figures/minh_cost_curve.pdf", bbox_inches="tight"); fig.savefig("figures/minh_cost_curve.png", dpi=180, bbox_inches="tight", facecolor="white")
print(P.round(2).to_string(index=False))
