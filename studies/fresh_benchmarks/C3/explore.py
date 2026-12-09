"""C3 exploratory checks (not frozen, $0). Run from ROOT: ../.venv/bin/python -W ignore overturn/gutpaper/promote/C3/explore.py"""
import sys, json, numpy as np, pandas as pd
from scipy.stats import spearmanr
sys.argv = ["x"]; sys.path.insert(0, "overturn/gutpaper/promote/C3"); import analyze as A  # noqa: E402
S = pd.read_csv(f"{A.C3}/out/frame.csv")
G = pd.DataFrame(A.jl(f"{A.C3}/raw/gut.jsonl")); G = G[G.error.isna()] if "error" in G else G; G = G.drop_duplicates("item_key", keep="last").set_index("item_key")
def fz(X, a, b="fabs"):
    zs, ws = [], []
    for _, s in X.groupby("bench"):
        r = spearmanr(s[a], s[b]).correlation; zs.append(np.arctanh(np.clip(r, -.99, .99))); ws.append(len(s) - 3)
    return round(float(np.tanh(np.average(zs, weights=ws))), 3)
out = {}
out["average_ranks"] = fz(S, "open")
out["drop_cap"] = A.fisher(S[S.fabs < 27.6], "open")[0]
out["leave_one_bench_out"] = {b: round(A.fisher(S[S.bench != b], "open")[0], 3) for b in sorted(S.bench.unique())}
out["within_subset"] = round(A.fisher(S.assign(bench=S.bench + "|" + S.raw_subset), "open", nmin=8)[0], 3)
out["within_bench_x_mclass"] = round(A.fisher(S.assign(bench=S.bench + "|" + S.mcls), "open", nmin=8)[0], 3)
out["frontier_right_only"] = round(A.fisher(S[S.f_ok == 1], "open", nmin=8)[0], 3)
out["both_right_only"] = round(A.fisher(S[(S.f_ok == 1) & (S.open_ok == 1)], "open", nmin=8)[0], 3)
lp = S.id.map(G.lp); out["chosen_token_p_below_half"] = int((lp < np.log(0.5)).sum())
out["gut_tokens_first"] = G.toks.map(lambda t: "".join(t[:3])).value_counts().head(5).to_dict()
out["frontier_abs_g_values_top"] = S.fabs.round(2).value_counts().head(8).to_dict()
# disagreement slice: what kind of items
D = S[S.agree == 0]
out["disagree_by_bench"] = D.bench.value_counts().to_dict()
out["disagree_who_right"] = dict(frontier=int((D.f_ok == 1).sum()), open_majority=int((D.open_ok == 1).sum()))
out["disagree_open_vote_unanimous"] = int((((D[["g_oss20", "g_oss120", "g_q36"]] > 0).sum(1)).isin([0, 3])).sum())
out["agree_vs_disagree_mean_open_conf"] = dict(agree=float(S[S.agree == 1].open.mean()), disagree=float(D.open.mean()))
out["agree_vs_disagree_mean_fabs"] = dict(agree=float(S[S.agree == 1].fabs.mean()), disagree=float(D.fabs.mean()))
print(json.dumps(out, indent=1, default=str))
