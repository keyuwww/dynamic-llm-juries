#!/usr/bin/env python
"""Poster Figure 3: cost-accuracy curves with an expensive stronger judge, Qwen3.6-35B-A3B with thinking. Cheap judge Qwen3.5-4B.
BFF-Bench and RewardBench 2 Math: thinking grades from the team's anchoring runs; MMLU-Pro: our own run (ppe_belief.py --think).
Cost per call: cheap judge from the pool API runs; thinking 35B = fitted 35B per-token price x mean input tokens (pool) and its own mean
output tokens. Prints the star-vs-diamond numbers with 95% paired bootstrap intervals over questions.
Usage: cost_curve_think.py <poster dir with fonts/> <out pdf>"""
import sys, numpy as np, pandas as pd, matplotlib
matplotlib.use("Agg"); import matplotlib.pyplot as plt
from matplotlib import font_manager as fm
exec(open("balance_cost.py").read().split("def bacc")[0])
PD, OUT = sys.argv[1], sys.argv[2]
for w in ["Regular", "Bold", "SemiBold", "Medium"]: fm.fontManager.addfont(f"{PD}/fonts/IBMPlexSans-{w}.ttf")
plt.rcParams.update({"font.family": "IBM Plex Sans"})
CR, GR2, INK, MU = "#A51C30", "#A9A39E", "#1E1E1E", "#5F5B58"
q = P[P.judge == "qwen3.6-35b-a3b"][["n_in", "n_out", "cost"]].dropna(); (pin, pout), *_ = np.linalg.lstsq(np.c_[q.n_in, q.n_out], q.cost.values, rcond=None)
T = pd.read_json("../dynamic-llm-juries/experiments/anchoring_early_answer/out_open/qwen3.6-35b-a3b-think/judgments.jsonl", lines=True, dtype={"item_id": str})
T["spoken"] = pd.to_numeric(T.spoken, errors="coerce"); T["n_out"] = pd.to_numeric(T.n_out, errors="coerce")
M = pd.read_json("local_results/ppe_Qwen3.6-35B-A3B_think/Qwen3.6-35B-A3B-think__ppe_grades.jsonl", lines=True, dtype={"item_id": str}).set_index("item_id")
J = "Qwen3.5-4B"; S = {st["b"]: st for st in settings(J, "qwen3.5-4b")}
G4 = pd.read_json(f"local_results/ppe_{J}/{J}__ppe_grades.jsonl", lines=True, dtype={"item_id": str, "qid": str}); G4 = G4[G4.ds == "mmlupro"]
S["MMLU-Pro"]["items"] = G4.item_id.values
panels = [("BFF", "Finance (BFF)"), ("RB2 Math", "Math (RB2)"), ("MMLU-Pro", "MMLU-Pro")]
fig, axs = plt.subplots(1, 3, figsize=(16.7, 6.2))
for ax, (b, title) in zip(axs, panels):
    st = S[b]; y, v, fin, conf = st["y"], st["v"], st["fin"], st["conf"]; n = len(y); ol = (v == y).astype(int)
    if b == "MMLU-Pro": bv = M.verdict.reindex(st["items"]).values; nout = M.n_out.mean()
    else:
        t = T[T.bench == ("bff" if b == "BFF" else "rb2math")].drop_duplicates("item_id").set_index("item_id"); bv = t.spoken.reindex(st["items"]).values; nout = t.n_out.mean()
    oh = (bv == y).astype(int); cb = pin * q.n_in.mean() + pout * nout; cs = C_SMALL[J]
    e = st["contra"] | ~fin; tie = np.random.default_rng(12345).random(n)
    oc = np.lexsort((tie, np.where(~fin, -2, 0) + conf)); orr = np.lexsort((tie, conf, ~e))
    for order, extra, col, lw in [(oc, 0.0, GR2, 4), (orr, st["solves"], CR, 4.5)]:
        xs, ys = [], []
        for k in range(0, n + 1, max(1, n // 150)):
            m = np.zeros(n, bool); m[order[:k]] = True; xs.append((cs * (1 + extra) + k / n * cb) * 1000); ys.append(np.where(m, oh, ol).mean() * 100)
        ax.plot(xs, ys, color=col, lw=lw)
    rule = np.where(e, oh, ol); rc = (cs * (1 + st["solves"]) + e.mean() * cb) * 1000
    ax.scatter(rc, rule.mean() * 100, marker="*", s=1500, color=CR, edgecolor="white", lw=2, zorder=5)
    ax.scatter(cb * 1000, oh.mean() * 100, marker="D", s=380, color=INK, zorder=5)
    gi = {x: np.where(st["q"] == x)[0] for x in np.unique(st["q"])}; ug = np.array(list(gi)); rb = np.random.default_rng(7)
    d = [(rule[ix].mean() - oh[ix].mean()) * 100 for ix in (np.concatenate([gi[x] for x in rb.choice(ug, len(ug))]) for _ in range(1000))]
    print(f"{b}: sent {e.mean()*100:.0f}% | rule {rule.mean()*100:.1f} at ${rc:.2f} | big {oh.mean()*100:.1f} at ${cb*1000:.2f} | "
          f"diff {(rule.mean()-oh.mean())*100:+.1f} [{np.percentile(d,2.5):+.1f},{np.percentile(d,97.5):+.1f}] | {(1-rc/(cb*1000))*100:.0f}% cheaper | big missing {int(np.isnan(bv.astype(float)).sum())}")
    ax.set_title(title, fontsize=32, fontweight="bold", color=INK, pad=10); ax.grid(color="#ECEAE8", lw=1.5); ax.set_axisbelow(True)
    for sp in ["top", "right"]: ax.spines[sp].set_visible(False)
    for sp in ["left", "bottom"]: ax.spines[sp].set_color("#BDB8B3")
    ax.tick_params(labelsize=26, colors=INK)
axs[1].set_xlabel("\\$ per 1,000 answers (real API prices)", fontsize=27, color=MU, labelpad=8); axs[0].set_ylabel("Accuracy (%)", fontsize=28, color=MU)
H = [plt.Line2D([], [], color=CR, lw=5), plt.Line2D([], [], color=GR2, lw=4.5), plt.Line2D([], [], marker="*", ls="", color=CR, ms=32, mec="white"), plt.Line2D([], [], marker="D", ls="", color=INK, ms=16)]
fig.tight_layout(rect=(0, 0.1, 1, 1), w_pad=2.2)
fig.legend(H, ["Ours: contradictions first", "Least confident first", "All contradictions sent", "Stronger judge on all"], loc="lower center", bbox_to_anchor=(0.5, -0.01), ncol=4, frameon=False, fontsize=23, handletextpad=0.3, columnspacing=1.2)
fig.savefig(OUT, bbox_inches="tight"); print("saved", OUT)
