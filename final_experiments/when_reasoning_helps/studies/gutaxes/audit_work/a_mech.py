"""SAUD: mechanism check (objective terciles), LegalBench 2 vs 4, gut-margin control."""
import sys, os, json
import numpy as np, pandas as pd
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from a_core import *  # noqa
T, _, _ = load()
I = pd.read_parquet(f"{CR}/data/items_all.parquet"); R0 = pd.read_parquet(f"{CR}/data/reads_all.parquet", columns=["item_key", "gold"]).drop_duplicates("item_key")
I = I.merge(R0, on="item_key")
fb = I[I.bench == "financebench"].copy(); fb["comp"] = fb.item_id.str.rsplit("-", n=1).str[1]
C = fb.drop_duplicates(["qid", "comp"]); g = C.groupby("qid").gold.agg(["sum", "size"])
own = C.set_index(["qid", "comp"]).gold
n_o = fb.qid.map(g["size"]) - 1; k_o = fb.qid.map(g["sum"]) - own.loc[list(zip(fb.qid, fb.comp))].values
fb["solve"] = np.where(n_o >= 2, 1 - k_o / n_o.clip(lower=1), np.nan)
B2 = pd.DataFrame([json.loads(l) for l in open("overturn/bench/B2/items.jsonl")]).set_index("item_id")
pp = I[(I.bench == "ppe") & (I.subset != "hp")].copy(); pp["solve"] = 1 - pd.to_numeric(B2.mean_score.reindex(pp.item_id).values, errors="coerce")
O = pd.concat([fb, pp])[["item_key", "bench", "solve"]].dropna()
O["ot"] = O.groupby("bench").solve.transform(lambda s: pd.qcut(s.rank(method="average"), 3, labels=False, duplicates="drop"))
Hh = T[T.bench.isin(["ppe", "financebench"]) & T.chk].merge(O[["item_key", "ot"]], on="item_key")
Hh["OT"] = Hh.ot.map({0: "EASY", 1: "MEDIUM", 2: "HARD"})
res = {}
r_obj = a1(Hh, col="OT"); r_rat = a1(Hh, col="D")
res["rows"] = len(Hh); res["A1_objective"] = [100 * v for v in r_obj[:3]]; res["A1_rating"] = [100 * v for v in r_rat[:3]]
res["A1_objective_goldbal"] = 50 * (a1(Hh[Hh.gold == 1], boot=False, col="OT")[0] + a1(Hh[Hh.gold == 0], boot=False, col="OT")[0])
res["A1_rating_g1"] = 100 * a1(Hh[Hh.gold == 1], boot=False)[0]; res["A1_rating_g0"] = 100 * a1(Hh[Hh.gold == 0], boot=False)[0]
# LegalBench 2 vs 4
SW3 = {json.loads(l)["id"]: json.loads(l)["meta"] for l in open("overturn/sweep/SW3/items.jsonl")}
L = T[T.bench == "legalbench"].copy(); L["npd"] = L.item_id.map(lambda i: SW3.get(i, {}).get("n_pd_pairs")); L = L[L.npd.notna()]
res["lb"] = dict(rows=len(L), gain4=100 * L[L.npd == 4].d.mean(), gain2=100 * L[L.npd == 2].d.mean(),
                 easy4=float((L[L.npd == 4].D == "EASY").mean()), easy2=float((L[L.npd == 2].D == "EASY").mean()))
# gut margin terciles
S = T[T.half == "held"].copy(); S["mt"] = S.g.abs().groupby([S.juror, S.cell]).transform(lambda s: pd.qcut(s.rank(method="first"), 3, labels=False))
res["margin"] = {int(t): [round(100 * v, 1) for v in a1(S[S.chk & (S.mt == t)])[:3]] for t in range(3)}
# LegalBench tuned gut on EASY checkable, majority rate on HARD
Sl = S[S.chk & (S.bench == "legalbench")]
res["lb_easy_tuned"] = 100 * Sl[Sl.D == "EASY"].okG.mean(); res["held_hard_tuned"] = 100 * S[S.chk & (S.D == "HARD")].okG.mean()
res["held_hard_majority"] = 100 * max(S[S.chk & (S.D == "HARD")].gold.mean(), 1 - S[S.chk & (S.D == "HARD")].gold.mean())
json.dump(res, open(f"{W}/a_mech.json", "w"), indent=1, default=float); print(json.dumps(res, indent=1, default=float))
