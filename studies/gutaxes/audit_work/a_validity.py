"""SAUD: rebuild the objective solve measures from source files and recompute the validity gate, QA kappa and Cramer's V."""
import sys, os, json, glob, re
import numpy as np, pandas as pd
from scipy.stats import spearmanr
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from a_core import *  # noqa
jl = lambda p: [json.loads(l) for l in open(p, encoding="utf-8") if l.strip()]
I = pd.read_parquet(f"{CR}/data/items_all.parquet")
R = pd.read_parquet(f"{CR}/data/reads_all.parquet", columns=["item_key", "gold"]).drop_duplicates("item_key")
I = I.merge(R, on="item_key", how="left")
O = []
for b, how in (("financebench", "comp"), ("bff", "text"), ("mtbench_math_verdicts", "text")):
    S = I[I.bench == b].copy(); S["comp"] = S.item_id.str.rsplit("-", n=1).str[1] if how == "comp" else S.answer
    C = S.drop_duplicates(["qid", "comp"])[["qid", "comp", "gold"]]
    vals = []
    for r in S.itertuples():
        oth = C[(C.qid == r.qid) & (C.comp != r.comp)]
        vals.append(1 - oth.gold.mean() if len(oth) >= 2 else np.nan)
    S["solve"] = vals; S["stratum"] = b; O.append(S)
B2 = pd.DataFrame(jl("overturn/bench/B2/items.jsonl")).set_index("item_id")
S = I[(I.bench == "ppe") & (I.subset != "hp")].copy(); S["solve"] = 1 - pd.to_numeric(B2.mean_score.reindex(S.item_id).values, errors="coerce")
S["stratum"] = "ppe"; O.append(S)
B3 = pd.DataFrame(jl("overturn/bench/B3/data/items.jsonl")).set_index("item_id")
S = I[I.bench == "processbench"].copy(); S["solve"] = pd.to_numeric(B3.level.reindex(S.item_id).values, errors="coerce")
S["stratum"] = "pb:" + S.subset; O.append(S)
NJ = ["qwen3.5-4b", "qwen3.5-9b", "nemotron3-nano-30b", "nemotron3-super-120b", "deepseek-v3.1"]
BB = pd.read_parquet("fleet_oct15/data/bbeh_solve.parquet"); BB = BB[BB.model.isin(NJ)]
rate = BB.groupby("qid").correct.mean()
S = I[I.bench == "bbeh"].copy(); qq = S.qid.str.replace("bbeh:", "", regex=False); ex = S.item_id.str.split("|").str[1]
S["solve"] = 1 - rate.reindex(qq).values; S["stratum"] = "bbeh"
S["solve_loo"] = [1 - BB[(BB.qid == a) & (BB.model != e)].correct.mean() for a, e in zip(qq, ex)]; O.append(S)
O = pd.concat(O, ignore_index=True)
_, _, dif = load()
sc = {"EASY": 0, "MEDIUM": 1, "HARD": 2}; O["score"] = O.uid.map(dif).map(sc)
O = O[O.solve.notna()].reset_index(drop=True)
# compare with the team's objective.parquet
TO = pd.read_parquet(f"{GX}/A/data/objective.parquet")[["item_key", "solve_diff"]]
J = O.merge(TO, on="item_key"); cmp = dict(n=len(J), max_abs_diff=float((J.solve - J.solve_diff).abs().max()))

def rho(x, y):
    if len(x) < 5 or np.std(x) == 0 or np.std(y) == 0: return np.nan
    return spearmanr(x, y).correlation
def brho(G, col="solve"):
    vals, ws = [], []
    for _, Sx in G.groupby("stratum"):
        if (Sx.format == "absolute").all():
            r = [rho(g.score.values, g[col].values) for _, g in Sx.groupby("gold")]; r = [v for v in r if np.isfinite(v)]; v = np.mean(r) if r else np.nan
        else: v = rho(Sx.score.values, Sx[col].values)
        if np.isfinite(v): vals.append(v); ws.append(len(Sx))
    return (np.average(vals, weights=ws), len(G)) if vals else (np.nan, 0)
def gate(benches, col="solve", nb=1000, seed=99):
    per = {b: brho(O[O.bench == b], col) for b in benches}
    w = np.array([per[b][1] for b in benches], float); pt = np.average([per[b][0] for b in benches], weights=w)
    rng = np.random.default_rng(seed); draws = []
    G = {b: O[O.bench == b].reset_index(drop=True) for b in benches}
    idx = {b: G[b].groupby("qid").indices for b in benches}
    for _ in range(nb):
        vs = []
        for b in benches:
            ks = list(idx[b].keys()); pick = rng.integers(0, len(ks), len(ks))
            vs.append(brho(G[b].iloc[np.concatenate([idx[b][ks[i]] for i in pick])], col)[0])
        vs = np.array(vs); ok = np.isfinite(vs); draws.append(np.average(vs[ok], weights=w[ok]))
    return dict(rho=round(pt, 4), ci=[round(float(v), 4) for v in np.percentile(draws, [2.5, 97.5])], per={b: round(per[b][0], 3) for b in benches},
                items={b: per[b][1] for b in benches})
DEVM = ["mtbench_math_verdicts", "bbeh", "bff", "processbench"]; HELDM = ["ppe", "financebench"]
res = dict(compare_objective=cmp, dev=gate(DEVM), held=gate(HELDM), both=gate(DEVM + HELDM))
Ol = O.copy(); O.loc[O.bench == "bbeh", "solve"] = O.loc[O.bench == "bbeh", "solve_loo"]; res["dev_bbeh_loo"] = gate(DEVM); O = Ol
# QA agreement
qa, _ = jsonl_labels([p for p in glob.glob(f"{GX}/labels/Q*.jsonl") if re.search(r"/Q\d{2}\.jsonl$", p)], ["diff", "difficulty"])
k = [u for u in qa if u in dif]; a = np.array([sc[dif[u]] for u in k]); b = np.array([sc[qa[u]] for u in k])
def qwk(a, b):
    Om = np.zeros((3, 3)); np.add.at(Om, (a, b), 1); Wm = np.array([[(i - j) ** 2 / 4 for j in range(3)] for i in range(3)])
    E = np.outer(Om.sum(1), Om.sum(0)) / Om.sum(); return 1 - (Wm * Om).sum() / (Wm * E).sum()
po = (a == b).mean(); pe = sum((a == c).mean() * (b == c).mean() for c in range(3))
rng = np.random.default_rng(5); bs = [qwk(a[i], b[i]) for i in (rng.integers(0, len(a), len(a)) for _ in range(2000))]
res["qa"] = dict(n=len(k), exact=round(po, 4), kappa=round((po - pe) / (1 - pe), 4), qwk=round(qwk(a, b), 4),
                 qwk_ci=[round(float(v), 3) for v in np.percentile(bs, [2.5, 97.5])], within1=round(float((abs(a - b) <= 1).mean()), 4))
chk, _ = jsonl_labels(glob.glob(f"{CR}/labels/B*.jsonl"), ["label"])
X = pd.DataFrame(dict(uid=list(dif), d=list(dif.values()))); X["c"] = X.uid.map(chk)
ct = pd.crosstab(X.d, X.c).values; n = ct.sum(); E = np.outer(ct.sum(1), ct.sum(0)) / n
res["cramers_v"] = round(float(np.sqrt(((ct - E) ** 2 / E).sum() / (n * (min(ct.shape) - 1)))), 4)
res["holistic_hard_units"] = int(((X.c == "HOLISTIC") & (X.d == "HARD")).sum()); res["holistic_units"] = int((X.c == "HOLISTIC").sum())
json.dump(res, open(f"{W}/a_validity.json", "w"), indent=1, default=float); print(json.dumps(res, indent=1, default=float))
