import os, numpy as np, pandas as pd, matplotlib; matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib import font_manager as fm
exec(open("balance_cost.py").read().split("def bacc")[0])
fm.fontManager.addfont(os.environ["FD"] + "/IBMPlexSans-Regular.ttf")
plt.rcParams.update({"font.family": "IBM Plex Sans", "font.weight": "normal"})
O = os.environ["O"]
CR, GR2, GR3, INK, MU = "#A51C30", "#A9A39E", "#8E8984", "#1E1E1E", "#5F5B58"
q = P[P.judge == "qwen3.6-35b-a3b"][["n_in", "n_out", "cost"]].dropna(); (pin, pout), *_ = np.linalg.lstsq(np.c_[q.n_in, q.n_out], q.cost.values, rcond=None)
T = pd.read_json("../dynamic-llm-juries/experiments/anchoring_early_answer/out_open/qwen3.6-35b-a3b-think/judgments.jsonl", lines=True, dtype={"item_id": str})
T["spoken"] = pd.to_numeric(T.spoken, errors="coerce"); T["n_out"] = pd.to_numeric(T.n_out, errors="coerce")
M = pd.read_json("local_results/ppe_Qwen3.6-35B-A3B_think/Qwen3.6-35B-A3B-think__ppe_grades.jsonl", lines=True, dtype={"item_id": str}).set_index("item_id")
J = "Qwen3.5-4B"; S = {st["b"]: st for st in settings(J, "qwen3.5-4b")}
G4 = pd.read_json(f"local_results/ppe_{J}/{J}__ppe_grades.jsonl", lines=True, dtype={"item_id": str}); S["MMLU-Pro"]["items"] = G4[G4.ds == "mmlupro"].item_id.values
WB = dict(boxstyle="square,pad=0.1", fc="white", ec="none")
UL, DR, D = ((-9, 9), "right", "bottom"), ((10, -10), "left", "top"), ((0, -12), "center", "top")
fig, axs = plt.subplots(1, 3, figsize=(17.5, 5.6))
for ax, (b, title) in zip(axs, [("BFF", "Finance (BFF)"), ("RB2 Math", "Math (RB2)"), ("MMLU-Pro", "MMLU-Pro")]):
    st = S[b]; y, v, fin, conf = st["y"], st["v"], st["fin"], st["conf"]; n = len(y); ol = (v == y).astype(int)
    if b == "MMLU-Pro": bv = M.verdict.reindex(st["items"]).values; nout = M.n_out.mean()
    else:
        t = T[T.bench == ("bff" if b == "BFF" else "rb2math")].drop_duplicates("item_id").set_index("item_id"); bv = t.spoken.reindex(st["items"]).values; nout = t.n_out.mean()
    oh = (bv == y).astype(int); cb = (pin * q.n_in.mean() + pout * nout) * 1000; cs = C_SMALL[J] * 1000
    e = st["contra"] | ~fin; k = int(e.sum()); tie = np.random.default_rng(12345).random(n)
    oc = np.lexsort((tie, np.where(~fin, -2, 0) + conf)); xs, ys = [], []
    acc_at = lambda kk: np.where(np.isin(np.arange(n), oc[:kk]), oh, ol).mean() * 100
    for kk in range(0, n + 1, max(1, n // 150)): xs.append(cs + kk / n * cb); ys.append(acc_at(kk))
    ax.plot(xs, ys, color=GR2, lw=4, zorder=2)
    p25, p50 = (D, D) if b == "MMLU-Pro" else (UL, DR if b == "RB2 Math" else UL)
    p100 = ((-4, 12), "left", "bottom") if b == "BFF" else ((0, 11), "center", "bottom")
    for f, lab, (off, ha, va) in [(0, "send 0%", ((11, 0), "left", "center")), (0.25, "25%", p25), (0.5, "50%", p50), (1.0, "100%", p100)]:
        kk = int(round(f * n)); px, py = cs + kk / n * cb, acc_at(kk)
        ax.scatter(px, py, s=110, color=GR3, zorder=3); ax.annotate(lab, (px, py), xytext=off, textcoords="offset points", ha=ha, va=va, fontsize=19, color=MU, bbox=WB, zorder=4)
    rx, ry = cs * (1 + st["solves"]) + k / n * cb, np.where(e, oh, ol).mean() * 100; bx, by = cb, oh.mean() * 100
    ax.scatter(rx, ry, marker="*", s=1500, color=CR, edgecolor="white", lw=2, zorder=5); ax.scatter(bx, by, marker="D", s=380, color=INK, zorder=5)
    lo = min(ys); hi = max(max(ys), ry, by); pad = hi - lo
    ax.text(rx, ry + pad * 0.09, f"Ours {ry:.1f}%\n(sends {k/n*100:.0f}%)", ha="center", va="bottom", fontsize=21, color=CR, linespacing=1.05, bbox=WB, zorder=6)
    ax.annotate(f"{by:.1f}%", (bx, by), xytext=(0, 16), textcoords="offset points", ha="center", va="bottom", fontsize=22, color=INK, bbox=WB, zorder=6)
    ax.set_xlim(min(xs) - (max(xs) - min(xs)) * 0.05, max(xs) + (max(xs) - min(xs)) * 0.1)
    ax.set_ylim(lo - pad * 0.06, min(hi + pad * 0.5, 100.3)); ax.set_title(title, fontsize=30, color=INK, pad=10)
    ax.grid(color="#ECEAE8", lw=1.5); ax.set_axisbelow(True)
    for sp in ["top", "right"]: ax.spines[sp].set_visible(False)
    for sp in ["left", "bottom"]: ax.spines[sp].set_color("#BDB8B3")
    ax.tick_params(labelsize=22, colors=INK); ax.yaxis.set_major_locator(plt.MaxNLocator(5, integer=True)); ax.set_xticks([1, 2, 3, 4])
axs[0].set_ylabel("Accuracy (%)", fontsize=25, color=MU); axs[1].set_xlabel("\\$ per 1,000 answers (real API prices)", fontsize=25, color=MU, labelpad=8)
H = [plt.Line2D([], [], marker="*", ls="", color=CR, ms=30, mec="white"), plt.Line2D([], [], marker="D", ls="", color=INK, ms=15), plt.Line2D([], [], color=GR2, lw=4.5, marker="o", mfc=GR3, mec=GR3, ms=10)]
fig.tight_layout(rect=(0, 0.15, 1, 1), w_pad=2.2)
fig.legend(H, ["Ours: send every contradiction", "Stronger judge on everything", "Usual: least confident first (% sent)"], loc="lower center", bbox_to_anchor=(0.5, -0.005), ncol=3, frameon=False, fontsize=22, handletextpad=0.3, columnspacing=1.2)
fig.savefig(f"{O}/c3_cost.pdf", bbox_inches="tight"); fig.savefig(f"{O}/c3_cost_preview.png", dpi=60, bbox_inches="tight", facecolor="white"); print("saved")
