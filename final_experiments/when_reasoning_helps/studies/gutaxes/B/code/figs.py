"""BRIEF34 Stage B figures from the frozen outputs (PROTOCOL 3.8). Run from interp_oct17/:
    ../.venv/bin/python -W ignore overturn/gutaxes/B/code/figs.py
Reads B/out/b_dev_summary.json, b_conf_summary.json and b_conf_wide.csv. Subset rows use frozen_b.core on the wide table
(same cluster bootstrap). Writes overturn/gutaxes/figs/B_pooled.png and overturn/gutaxes/figs/B_by_benchmark.png."""
import json, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common as C            # noqa: E402,F401  (chdir to interp_oct17)
import frozen_b as FB         # noqa: E402
import numpy as np, pandas as pd  # noqa: E402
import matplotlib; matplotlib.use("Agg"); import matplotlib.pyplot as plt  # noqa: E401,E402
O, FG = "overturn/gutaxes/B/out", "overturn/gutaxes/figs"; os.makedirs(FG, exist_ok=True)
CELL = [("acc_G0", "gut, no ref"), ("acc_R0", "reasoned, no ref"), ("acc_G1", "gut + ref"), ("acc_R1", "reasoned + ref")]
CCOL = ["#f4a582", "#ca0020", "#92c5de", "#0571b0"]
EST = [("gain0", "gain, no ref\nR0 - G0"), ("gain1", "gain, with ref\nR1 - G1"), ("A", "A = gain0 - gain1\n(B1)"), ("G1_R1", "G1 - R1\n(B2)")]


def err(v): return np.array([[v[0] - v[1]], [v[2] - v[0]]])


def load(s): return json.load(open(f"{O}/b_{s}_summary.json"))


def pooled():
    Dv, Cf = load("dev"), load("conf"); F = Cf["floor"]
    fig, ax = plt.subplots(1, 2, figsize=(14, 4.8), gridspec_kw=dict(width_ratios=[1, 1.15]))
    for si, (nm, R) in enumerate((("dev (discovery)", Dv), ("confirmation (held-out)", Cf))):
        p = R["pooled"]
        for ci, (k, lab) in enumerate(CELL):
            x = si * 5 + ci; v = p[k]
            ax[0].bar(x, v[0], color=CCOL[ci], yerr=err(v), capsize=3, label=lab if si == 0 else None)
            ax[0].text(x, v[2] + 0.8, f"{v[0]:.1f}", ha="center", fontsize=7)
    ax[0].set_xticks([1.5, 6.5]); ax[0].set_xticklabels([f"dev\n{Dv['pooled']['n']:,} reads, {Dv['pooled']['n_q']} clusters",
                                                         f"confirmation\n{Cf['pooled']['n']:,} reads, {Cf['pooled']['n_q']} clusters"])
    ax[0].set_ylim(50, 100); ax[0].set_ylabel("accuracy, % (tuned gut, juror x item)"); ax[0].legend(fontsize=8, loc="lower right")
    ax[0].set_title("The 2 x 2: checkable items, FinanceBench + PPE, 3 jurors", fontsize=10)
    for si, (nm, R, off, c) in enumerate((("dev", Dv, -0.18, "#999"), ("confirmation", Cf, 0.18, "#16325c"))):
        for ei, (k, lab) in enumerate(EST):
            v = R["pooled"][k]; ax[1].errorbar(ei + off, v[0], yerr=err(v), fmt="o", color=c, capsize=4, label=nm if ei == 0 else None)
            ax[1].text(ei + off + 0.05, v[0], f" {v[0]:+.1f}", fontsize=7, va="center", color=c)
    ax[1].axhline(0, color="k", lw=0.7)
    ax[1].hlines(3.0, 1.6, 2.4, color="#c0392b", ls="--", lw=1); ax[1].text(2.42, 3.0, "B1 bar +3", fontsize=7, color="#c0392b", va="center")
    if F.get("F_A") is not None: ax[1].hlines(F["F_A"], 1.6, 2.4, color="#c0392b", ls=":", lw=1); ax[1].text(2.42, F["F_A"], f"F_A {F['F_A']:.2f}", va="center", fontsize=7, color="#c0392b")
    ax[1].hlines(-1.0, 2.6, 3.4, color="#c0392b", ls="--", lw=1); ax[1].text(3.42, -1.0, "B2 bar -1\n(lower bound - F_B2)", fontsize=7, color="#c0392b", va="center")
    ax[1].set_xticks(range(len(EST))); ax[1].set_xticklabels([l for _, l in EST], fontsize=8); ax[1].set_ylabel("points")
    ax[1].legend(fontsize=8); ax[1].set_title("Estimands, 95% question-cluster intervals", fontsize=10)
    fig.suptitle("BRIEF34 Stage B: does an expert reference absorb reasoning's gain? (pooled)", fontsize=11)
    fig.tight_layout(); fig.savefig(f"{FG}/B_pooled.png", dpi=150); plt.close(fig)


def by_bench():
    Cf = load("conf"); W = pd.read_csv(f"{O}/b_conf_wide.csv"); W = W[W.split == "test"]
    rows = []
    for b in ("financebench", "ppe"):
        for fam in ("gptoss", "qwen"):
            rows.append((f"{b}\n{fam}", FB.core(W[(W.bench == b) & (W.family == fam)])))
        rows.append((f"{b}\nboth families", Cf["by_bench"][b]))
    for s in sorted(W[W.bench == "ppe"].subset.unique()):
        rows.append((f"ppe {s}\nboth families", FB.core(W[(W.bench == "ppe") & (W.subset == s)])))
    rows.append(("pooled", Cf["pooled"]))
    fig, ax = plt.subplots(1, 2, figsize=(15, 5.4), sharey=True)
    for a, k, title, bar in ((ax[0], "A", "A = gain0 - gain1 (B1: point >= +3, lower bound > F_A)", 3.0),
                             (ax[1], "G1_R1", "G1 - R1 with the reference (B2: lower bound - F_B2 >= -1)", -1.0)):
        y = np.arange(len(rows))[::-1]
        for yi, (lab, c) in zip(y, rows):
            if not c.get("n"): continue
            v = c[k]; col = "#16325c" if "both" in lab or lab == "pooled" else "#7aa6d6"
            a.errorbar(v[0], yi, xerr=err(v), fmt="o", color=col, capsize=3)
            a.text(v[2] + 0.6, yi, f"{v[0]:+.1f} [{v[1]:+.1f}, {v[2]:+.1f}]  n={c['n']}", fontsize=7, va="center")
        a.axvline(0, color="k", lw=0.7); a.axvline(bar, color="#c0392b", ls="--", lw=1)
        lo, hi = a.get_xlim(); a.set_xlim(lo, hi + 0.45 * (hi - lo))
        a.set_yticks(y); a.set_yticklabels([l for l, _ in rows], fontsize=8); a.set_xlabel("points"); a.set_title(title, fontsize=10)
    fig.suptitle("BRIEF34 Stage B confirmation by benchmark and family (FinanceBench = prose reference, PPE = answer key; 95% cluster intervals)", fontsize=11)
    fig.tight_layout(); fig.savefig(f"{FG}/B_by_benchmark.png", dpi=150); plt.close(fig)


if __name__ == "__main__":
    pooled(); by_bench(); print("wrote", f"{FG}/B_pooled.png", f"{FG}/B_by_benchmark.png")
