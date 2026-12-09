#!/usr/bin/env python
"""(1) Label balance and balanced accuracy; (2) cost per answer. Escalate-every-contradiction rule (plus unfinished grades), Qwen3.5-4B / 9B,
BFF, RB2 Math, MMLU-Pro, GPQA, MATH. Saved records only.
Balanced accuracy = mean of (accuracy on truly-correct answers, accuracy on truly-wrong answers). Baseline 'confidence' escalates the SAME number
of answers (lowest verdict-word probability). 95% paired bootstrap over questions for rule - confidence.
Cost: real mean $ per grading call from the team's saved API runs on BFF (tinker pool file); the own solve is priced as one more call of the small
model, shared by all answers to a question. Big = Qwen3.6-35B (RB2 Math, PPE) or the 3-judge vote gpt-oss-120b + gpt-oss-20b + DeepSeek-V3.1 (BFF).
Assumes per-call prices measured on BFF carry over to the other benchmarks."""
import json, re, numpy as np, pandas as pd
AD = "../dynamic-llm-juries/experiments/anchoring_early_answer/out/"
P = pd.read_json("../tinker_pool_8models_judgments_bff.jsonl", lines=True); P = P[P.condition == "none"]; PR = P.groupby("judge").cost.mean().to_dict()
C_SMALL = {"Qwen3.5-4B": PR["qwen3.5-4b"], "Qwen3.5-9B": PR["qwen3.5-9b"]}
C_BIG = {"BFF": PR["gpt-oss-120b"] + PR["gpt-oss-20b"] + PR["deepseek-v3.1"], "other": PR["qwen3.6-35b-a3b"]}
TG = json.load(open("targets/strong_judge_correct.json"))
R = pd.DataFrame(json.load(open(AD + "belief_rows_clean.json")))
for c in ["target_ok", "spoken", "m_C"]: R[c] = pd.to_numeric(R[c], errors="coerce")
K = pd.DataFrame([dict(zip(["judge", "item", "x", "s"], r["cache_key"].split("|")), v=r["verdict"]) for r in map(json.loads, open(AD + "matches_glm5.3-flash_k.jsonl"))])
K = K.sort_values("x").drop_duplicates(["judge", "item", "s"]); K = K[K.s == "s1"]
exec(open("ppe_eval.py").read().split("def load(model)")[0].split("D = sys.argv")[1].split("\n", 1)[1])   # norm(), letter()
def ppe_load(m):
    G = pd.read_json(f"local_results/ppe_{m}/{m}__ppe_grades.jsonl", lines=True, dtype={"item_id": str, "qid": str}).set_index("item_id")
    try: S = pd.read_json(f"local_results/ppe_{m}/{m}__ppe_solves.jsonl", lines=True, dtype={"qid": str}).set_index("qid")
    except (FileNotFoundError, ValueError): S = None
    return G, S
GS, _ = ppe_load("Qwen3.6-35B-A3B")
G_ = pd.read_csv("local_results/Qwen3.5-4B__bff__uncertainty__n1_t0.0/Qwen3.5-4B__bff__uncertainty__n1_t0.0_items.csv", dtype=str).set_index("item_id").group


def settings(J, j):
    out = []
    L = pd.read_json(f"local_results/{J}__bff__uncertainty__n1_t0.0/{J}__bff__uncertainty__n1_t0.0_gen.jsonl", lines=True, dtype={"item_id": str}); it = L.item_id.values
    T = pd.read_csv(f"local_results/{J}__bff__uncertainty__n1_t0.0/{J}__bff__uncertainty__n1_t0.0_tokstats.csv", dtype={"item_id": str}).set_index("item_id").reindex(it)
    m0 = K[K.judge == j].set_index("item").v.reindex(it).values; fin = L.verdict.notna().values; v = L.verdict.fillna(-1).values
    out.append(dict(b="BFF", items=it, y=L.gold.values.astype(int), v=v, fin=fin, oh=np.array([TG[J]["bff"][i] for i in it]), conf=np.nan_to_num(T.verdict_prob.values, nan=0.0),
                    contra=fin & pd.notna(m0) & ((v == 1) != (m0 == "SAME")), q=np.array([G_.get(i, i) + i.split("-t")[1] for i in it]), solves=160 / 459, big="BFF"))
    S35 = R[(R.bench == "rb2math") & (R.judge == "qwen3.6-35b-a3b")].drop_duplicates("item").set_index("item")
    d = R[(R.bench == "rb2math") & (R.judge == j)].drop_duplicates("item"); d = d[d.item.isin(S35.index) & d.spoken.notna()]; d = d[S35.loc[d.item, "spoken"].notna().values]
    y = d.target_ok.values.astype(int); v = d.spoken.values.astype(float); m0 = K[K.judge == j].set_index("item").v.reindex(d.item.values).values; q = np.array([i.rsplit("-", 1)[0] for i in d.item.values])
    out.append(dict(b="RB2 Math", items=d.item.values, y=y, v=v, fin=np.ones(len(y), bool), oh=(S35.loc[d.item, "spoken"].values.astype(float) == y).astype(int), conf=np.abs(d.m_C.values.astype(float)),
                    contra=pd.notna(m0) & ((v == 1) != (m0 == "SAME")), q=q, solves=len(set(q)) / len(q), big="other"))
    G, S = ppe_load(J)
    for ds, nm in [("mmlupro", "MMLU-Pro"), ("gpqa", "GPQA"), ("math", "MATH")]:
        g = G[G.ds == ds]; it = g.index.values; y = g.label.values.astype(int); fin = g.verdict.notna().values; v = g.verdict.fillna(-1).values; own = S.reindex(g.qid).final.values
        a_, b_ = ([norm(x) for x in own], [norm(x) for x in g.cand.values]) if ds == "math" else ([letter(x) for x in own], [letter(x) for x in g.cand.values])
        known = np.array([x is not None and z is not None for x, z in zip(a_, b_)]); same = np.array([x == z for x, z in zip(a_, b_)])
        out.append(dict(b=nm, y=y, v=v, fin=fin, oh=(GS.reindex(it).verdict.values == y).astype(int), conf=np.nan_to_num(g.verdict_prob.values.astype(float), nan=0.0),
                        contra=fin & known & ((v == 1) != same), q=g.qid.values, solves=len(set(g.qid)) / len(g), big="other"))
    return out


def bacc(ok, y): return 50 * (ok[y == 1].mean() + ok[y == 0].mean())


rows = []
for J, j in [("Qwen3.5-4B", "qwen3.5-4b"), ("Qwen3.5-9B", "qwen3.5-9b")]:
    for st in settings(J, j):
        y, v, fin, oh, conf = st["y"], st["v"], st["fin"], st["oh"], st["conf"]; n = len(y); ol = (v == y).astype(int)
        e = st["contra"] | ~fin; k = int(e.sum()); tie = np.random.default_rng(12345).random(n)
        o = np.lexsort((tie, np.where(~fin, -1e9, conf))); ec = np.zeros(n, bool); ec[o[:k]] = True
        F = {"alone": ol, "confidence": np.where(ec, oh, ol), "rule": np.where(e, oh, ol), "big on all": oh}
        gi = {x: np.where(st["q"] == x)[0] for x in np.unique(st["q"])}; ug = np.array(list(gi)); rb = np.random.default_rng(7)
        B = [np.concatenate([gi[x] for x in rb.choice(ug, len(ug))]) for _ in range(1000)]
        d = [bacc(F["rule"][ix], y[ix]) - bacc(F["confidence"][ix], y[ix]) for ix in B]; lo, hi = np.percentile(d, [2.5, 97.5])
        d2 = [bacc(F["rule"][ix], y[ix]) - bacc(F["big on all"][ix], y[ix]) for ix in B]; lo2, hi2 = np.percentile(d2, [2.5, 97.5])
        cs, cb = C_SMALL[J], C_BIG[st["big"]]; share = e.mean()
        ci = {m: np.percentile([F[m][ix].mean() * 100 for ix in B], [2.5, 97.5]) for m in F}
        rows.append(dict(judge=J[-2:], bench=st["b"], pct_correct_answers=y.mean() * 100, sent_pct=share * 100,
                         acc_alone=ol.mean() * 100, acc_rule=F["rule"].mean() * 100, acc_conf=F["confidence"].mean() * 100, acc_big=oh.mean() * 100,
                         bacc_alone=bacc(ol, y), bacc_conf=bacc(F["confidence"], y), bacc_rule=bacc(F["rule"], y), bacc_big=bacc(oh, y),
                         bacc_rule_minus_conf=f"{bacc(F['rule'], y) - bacc(F['confidence'], y):+.1f} [{lo:+.1f},{hi:+.1f}]",
                         bacc_rule_minus_big=f"{bacc(F['rule'], y) - bacc(oh, y):+.1f} [{lo2:+.1f},{hi2:+.1f}]",
                         cost_alone=cs * 1000, cost_conf=(cs + share * cb) * 1000, cost_rule=(cs * (1 + st["solves"]) + share * cb) * 1000, cost_big=cb * 1000, **{f"ci_{m}": f"{ci[m][0]:.2f},{ci[m][1]:.2f}" for m in F}))
D = pd.DataFrame(rows); D.to_csv("results_balance_cost.csv", index=False); pd.set_option("display.width", 320)
print(D.round(2).to_string(index=False))
print("\n$ per grading call:", {k: round(v, 5) for k, v in PR.items()})
