"""BRIEF34 Stage A figures from the frozen outputs (no new numbers). Run from interp_oct17/:
    ../.venv/bin/python -W ignore overturn/gutaxes/A/code/figs.py
Writes overturn/gutaxes/figs/A_pooled.png and overturn/gutaxes/figs/A_by_benchmark.png."""
import ast, os
import numpy as np, pandas as pd
import matplotlib; matplotlib.use("Agg"); import matplotlib.pyplot as plt  # noqa: E401
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "../../../..")); os.chdir(ROOT)
O, FG = "overturn/gutaxes/A/out", "overturn/gutaxes/figs"; os.makedirs(FG, exist_ok=True)
LEV = ["EASY", "MEDIUM", "HARD"]; COL = {"EASY": "#8fc1e3", "MEDIUM": "#3f88c5", "HARD": "#16325c"}
lit = lambda s: ast.literal_eval(s) if isinstance(s, str) and s.startswith("[") else None  # noqa: E731

def err(v): return np.array([[v[0] - v[1]], [v[2] - v[0]]])

def pooled():
    fig, ax = plt.subplots(1, 3, figsize=(15, 4.6), gridspec_kw=dict(width_ratios=[1, 1, 1.25]))
    for a, tag, title in ((ax[0], "dev", "Dev half (discovery, 8 benchmarks)"), (ax[1], "a", "Held-out half (confirmation, 6 benchmarks)")):
        S = pd.read_csv(f"{O}/{tag}_shape.csv")
        for gi, k in enumerate(("CHECKABLE", "HOLISTIC")):
            for li, lev in enumerate(LEV):
                r = S[(S.klass == k) & (S["diff"] == lev)]
                if not len(r) or not r.n_rows.iloc[0] or pd.isna(r.gain.iloc[0]): continue
                v = lit(r.gain.iloc[0]); x = gi * 4 + li
                a.bar(x, v[0], color=COL[lev], yerr=err(v), capsize=3, label=lev if gi == 0 else None)
                a.text(x, min(v[1], 0) - 1.2, f"n={int(r.n_rows.iloc[0])}", ha="center", fontsize=7, rotation=90, va="top")
        a.axhline(0, color="k", lw=0.7); a.set_xticks([1, 5]); a.set_xticklabels(["checkable (REASONING + MIXED)", "HOLISTIC"])
        a.set_ylabel("reasoned minus tuned gut, points"); a.set_title(title, fontsize=10); a.legend(fontsize=8, title="Claude difficulty", title_fontsize=8)
    R = pd.read_csv(f"{O}/a_routers.csv"); keep = ["C@30", "D@30", "CD@30", "CL@30", "L@30", "CF@30", "RANDOM@30", "CLAUDE-ROUTE (BRIEF33, natural cut)"]
    R = R[R.router.isin(keep)].set_index("router").loc[keep]
    y = np.arange(len(R))[::-1]
    for yi, (nm, r) in zip(y, R.iterrows()):
        v = lit(r.minus_ALWAYS); c = "#c0392b" if nm.startswith(("D@", "CD@")) else "#555"
        ax[2].errorbar(v[0], yi, xerr=err(v), fmt="o", color=c, capsize=3)
        ax[2].text(0.15, yi, f"{r.tokens_saved:.0f}% saved", fontsize=7, va="center")
    ax[2].set_yticks(y); ax[2].set_yticklabels([k.replace(" (BRIEF33, natural cut)", " (13%)") for k in R.index], fontsize=8)
    ax[2].axvline(0, color="k", lw=0.7); ax[2].axvline(-1, color="k", lw=0.7, ls="--")
    ax[2].set_xlim(-4.6, 1.3); ax[2].set_xlabel("accuracy minus ALWAYS-R, points (held-out; TUNED-GUT is -11.6)"); ax[2].set_title("Routers at 30% of reasoning tokens saved", fontsize=10)
    fig.suptitle("BRIEF34 Stage A: reasoning's gain by Claude-rated difficulty, and difficulty routers (95% question-cluster intervals)", fontsize=11)
    fig.tight_layout(); fig.savefig(f"{FG}/A_pooled.png", dpi=150); plt.close(fig)

def by_bench():
    D = pd.concat([pd.read_csv(f"{O}/dev_by_bench.csv").assign(half="dev"), pd.read_csv(f"{O}/a_by_bench.csv").assign(half="held-out")])
    D = D.sort_values(["half", "bench"]).reset_index(drop=True)
    fig, ax = plt.subplots(2, 1, figsize=(15, 8.5), sharex=True)
    for a, k, title in ((ax[0], "chk", "checkable items (REASONING + MIXED)"), (ax[1], "hol", "HOLISTIC items")):
        for i, r in D.iterrows():
            for li, lev in enumerate(LEV):
                v = lit(r.get(f"gain_{k}_{lev}"))
                if v is None: continue
                a.bar(i + (li - 1) * 0.27, v[0], width=0.26, color=COL[lev], yerr=err(v), capsize=2, label=lev if i == 0 or (lev not in a.get_legend_handles_labels()[1]) else None)
        a.axhline(0, color="k", lw=0.7); a.set_ylabel("reasoned minus tuned gut, points"); a.set_title(title + " (cells under 30 reads omitted)", fontsize=10)
        nd = int((D.half == "dev").sum()); a.axvline(nd - 0.5, color="grey", ls=":")
        h, l = a.get_legend_handles_labels(); u = dict(zip(l, h)); a.legend([u[x] for x in LEV if x in u], [x for x in LEV if x in u], fontsize=8, ncol=3)
    ax[1].set_xticks(range(len(D))); ax[1].set_xticklabels([f"{b}\n({h})" for b, h in zip(D.bench, D.half)], rotation=40, ha="right", fontsize=8)
    fig.suptitle("BRIEF34 Stage A by benchmark: gain by Claude-rated difficulty (left of dotted line dev, right held-out; 95% cluster intervals)", fontsize=11)
    fig.tight_layout(); fig.savefig(f"{FG}/A_by_benchmark.png", dpi=150); plt.close(fig)

if __name__ == "__main__":
    pooled(); by_bench(); print("wrote", f"{FG}/A_pooled.png", f"{FG}/A_by_benchmark.png")
