"""BRIEF33 ENG: check reads_all.parquet against each source's reported numbers. Uses verdicts only, no labels (labels do not exist
yet). Run from ROOT: ../.venv/bin/python -W ignore overturn/checkroute/build/validate.py  -> build/validate.txt and validate.json"""
import json, os, sys
import numpy as np, pandas as pd
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "../../.."))
os.chdir(ROOT); sys.path.insert(0, "overturn/sweep/kit"); import kit as K  # noqa: E402
SHARE = os.path.abspath(os.path.join(ROOT, "../share/when_reasoning_helps"))
R = pd.read_parquet("overturn/checkroute/data/reads_all.parquet")
out, LOG = {}, []
def log(s): print(s); LOG.append(s)

def kitframe(D):
    """reads_all rows -> the columns K.route needs."""
    m2 = np.where(np.isfinite(D.m_sw), (D.g + D.m_sw) / 2, D.g)
    return pd.DataFrame(dict(juror=D.juror.values, item_id=D.item_key.values, qid=D.qcluster.values, subset=D.subset.values,
                             format=D.format.values, type=D.type.values, gold=D.gold.values, split=D.split.values, m=D.g.values,
                             gut_nan=~np.isfinite(D.g.values), gut01=D.gut01.values, rsn01=D.r.values, n_out=D.rsn_tokens.values,
                             rsn_cost=D.rsn_tokens.values, m2=m2))

def topic(D, pts=100):
    rs = sorted(D[D.topic_route].subset.unique()); r = K.route(kitframe(D), route_subsets=rs)
    d = r["vs_always"]["DOMAIN"]["dacc"]; t = r["vs_always"]["TUNED-GUT"]["dacc"]
    return dict(n_test=r["n_test"], routed=rs, topic_minus_always=[round(pts * x, 1) for x in d],
                tuned_minus_always=[round(pts * x, 1) for x in t], skip_calls=round(r["skip"]["calls"], 3), skip_tokens=round(r["skip"]["tokens"], 3))

# ---- 1. per-subset counts and reasoned accuracy against F's all_subsets.csv (page, bench and sweep rows)
F = pd.read_csv("overturn/sweep/final/F_work/out/all_subsets.csv")
PAGE = {("BFF finance", "conceptual"): "fin_conc", ("BFF finance", "mixed"): "fin_mixed", ("BFF finance", "computational"): "fin_comp",
        ("MT-Bench", "math"): "cmt", ("JudgeBench", "math and reasoning"): "jb_compute", ("JudgeBench", "knowledge"): "jb_knowledge",
        ("JudgeBench", "coding"): "jb_coding", ("JudgeBench", "reasoning"): "jb_reasoning", ("RewardBench 2", "Math"): "rb2_Math",
        ("RewardBench 2", "Factuality"): "rb2_Factuality", ("RewardBench 2", "Focus"): "rb2_Focus", ("RewardBench 2", "Precise IF"): "rb2_PreciseIF",
        ("RewardBench 2", "Safety"): "rb2_Safety", ("RewardBench 2", "Ties"): "rb2_Ties", ("BBEH", "all 23 tasks"): "bbeh"}
SRC = {"MT-Bench": "B1", "PPE": "B2", "ProcessBench": "B3", "HealthBench": "SW1", "FinanceBench": "SW2", "LegalBench": "SW3",
       "HelpSteer3": "SW4", "WritingPrefBench": "SW5", "XSTest": "SW6"}
rows = []
for f in F.itertuples():
    if f.source == "page": src, sub = "WRH", PAGE[(f.benchmark, f.subset)]; D = R[(R.source == src) & (R.subset == sub) & R.in_tables]
    else: src, sub = SRC[f.benchmark], f.subset; D = R[(R.source == src) & (R.subset == sub)]
    rows.append(dict(source=src, subset=sub, type_reported=f.type, type_ours=D.type.iloc[0] if len(D) else None, n_reported=int(f.n), n_ours=len(D),
                     rsn_acc_reported=f.rsn_acc, rsn_acc_ours=(D.r == D.gold).mean(), jurors=D.juror.nunique(),
                     items=D.item_key.nunique(), cal_rows=int((D.split == "cal").sum()), cal_per_juror=sorted(set((D[D.split == "cal"].groupby("juror").size()).tolist()))))
C = pd.DataFrame(rows)
C["n_ok"] = np.where(C.source == "WRH", C.n_reported == C["items"], C.n_reported == C.n_ours)   # page n counts answers, the rest pairs
C["acc_ok"] = C.rsn_acc_reported.isna() | (np.abs(C.rsn_acc_reported - C.rsn_acc_ours) < 1e-9); C["type_ok"] = C.type_reported == C.type_ours
C.to_csv("overturn/checkroute/build/subset_checks.csv", index=False)
log(f"subset rows {len(C)}, n match {C.n_ok.sum()}, reasoned acc match {C.acc_ok.sum()}, type match {C.type_ok.sum()}")
log(C[~(C.n_ok & C.acc_ok & C.type_ok)].to_string())
# share page gut and reasoned accuracy vs results/by_subset.csv
BS = pd.read_csv(f"{SHARE}/results/by_subset.csv")
W = R[(R.source == "WRH") & R.in_tables].groupby("subset").apply(lambda s: pd.Series(dict(n=s.item_key.nunique(), j=s.juror.nunique(),
    gut=(s.gut01 == s.gold).mean(), rsn=(s.r == s.gold).mean())))
J = BS.set_index("subset_id").join(W)
ok = (J.answers == J.n).all() and (J.jurors == J.j).all() and np.allclose(J.gut_acc, J.gut) and np.allclose(J.reasoned_acc, J.rsn)
log(f"WRH vs by_subset.csv (answers, jurors, gut_acc, reasoned_acc on 15 subsets): {'exact' if ok else 'MISMATCH'}")

# ---- 2. topic rule recomputed with the kit on our table, against each source's reported domain rule
REP = {"B1": "DOMAIN - ALWAYS -1.5 [-2.7, -0.4], skip 55.4% calls, 51.0% tokens (kit test B1 domain_rule)",
       "B2": "pooled DOMAIN - ALWAYS (969 test pairs) -2.0 [-3.3, -0.7]; hp only -5.3 [-8.6, -1.9] (B2/analysis.txt)",
       "B3": "TUNED - ALWAYS, all 1440 test rows -17.0 [-19.8, -13.9] (B3/run/analysis.txt); no subset routed"}
for sw in ("SW1", "SW2", "SW3", "SW4", "SW5", "SW6"):
    r = json.load(open(f"overturn/sweep/{sw}/results/route.json"))
    REP[sw] = f"route.json n_test {r['n_test']}, DOMAIN - ALWAYS " + "{:+.1f} [{:+.1f}, {:+.1f}]".format(*[100 * x for x in r["vs_always"]["DOMAIN"]["dacc"]]) \
        + f", skip tokens {r['skip']['tokens']:.3f}"
res = {}
for src in ["WRH", "B1", "B2", "B3", "SW1", "SW2", "SW3", "SW4", "SW5", "SW6"]:
    D = R[(R.source == src) & R.in_primary]; res[src] = topic(D)
    log(f"{src}: ours {res[src]} | reported: {REP.get(src, 'no reported 30-label domain rule (page used cross-fitted folds)')}")
for b in sorted(R.bench.unique()):
    D = R[(R.bench == b) & R.in_primary]; res["bench:" + b] = topic(D); log(f"bench {b}: {res['bench:' + b]}")
res["B2_hp_only"] = topic(R[(R.source == "B2") & (R.subset == "hp")]); log(f"B2 hp only: {res['B2_hp_only']}")
SWP = R[R.source.str.startswith("SW") & R.in_primary]
log(f"sweep primary test rows {int((SWP.split == 'test').sum())} (F pooled domain rule: 12,045)")
out["topic"] = res; out["sweep_test_rows"] = int((SWP.split == "test").sum())
json.dump(out, open("overturn/checkroute/build/validate.json", "w"), indent=1)
open("overturn/checkroute/build/validate.txt", "w").write("\n".join(LOG) + "\n")
