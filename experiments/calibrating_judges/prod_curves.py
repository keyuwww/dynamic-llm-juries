#!/usr/bin/env python
"""Two checks on saved records only (no new generation), Qwen3.5-4B / 9B.

(A) Production version of the belief rule: no fixed budget, no ranking over the whole set. Each grade is decided on its own:
    escalate if the judge did not finish, or if the grade contradicts the judge's first own solve (said correct but its answer differs from the
    candidate's, or said incorrect but its answer matches). Reports the share escalated and the accuracy, and compares with random escalation,
    the judge's own confidence and the "correct"-first rule at the SAME share. BFF and RB2 Math.
(B) Cost vs accuracy for reruns: for k = 1..10 reruns (temperature 0.7), trust = share of the k reruns that agree with the greedy grade; accuracy
    with 20% escalated (unfinished first). k reruns are drawn at random from the 10 saved ones, 20 draws averaged. BFF and RB2 Safety.
    The belief rule's cost on BFF is one solve per question (shared by all answers to it), reported per item for comparison.
"""
import json, os, numpy as np, pandas as pd
AD = "../dynamic-llm-juries/experiments/anchoring_early_answer/out/"
R = pd.DataFrame(json.load(open(AD + "belief_rows_clean.json")))
for c in ["belief", "target_ok", "spoken", "m_C", "match0"]: R[c] = pd.to_numeric(R[c], errors="coerce")
K = pd.DataFrame([dict(zip(["judge", "item", "x", "s"], r["cache_key"].split("|")), v=r["verdict"]) for r in map(json.loads, open(AD + "matches_glm5.3-flash_k.jsonl"))])
K = K.sort_values("x").drop_duplicates(["judge", "item", "s"]); K["si"] = K.s.str[1:].astype(int); K["same"] = (K.v == "SAME").astype(float)
TG = json.load(open("targets/strong_judge_correct.json"))
JUDGES = [("Qwen3.5-4B", "qwen3.5-4b"), ("Qwen3.5-9B", "qwen3.5-9b")]


def first_match(j, items):
    d = K[(K.judge == j) & (K.si == 1)].set_index("item").same; return np.array([d.get(i, np.nan) for i in items])


def escmask(trust, fin, tie, rate):
    n = len(trust); m = int(round(rate * n)); k = np.lexsort((tie, np.where(~fin, -1e9, trust))); e = np.zeros(n, bool); e[k[:m]] = True; return e


def acc(ol, oh, esc): return np.where(esc, oh, ol).mean()


def gen(p): return pd.read_json(p, lines=True, dtype={"item_id": str})


settings = []
for J, j in JUDGES:
    p = f"local_results/{J}__bff__uncertainty__n1_t0.0/{J}__bff__uncertainty__n1_t0.0"; L = gen(p + "_gen.jsonl"); it = L.item_id.values
    T = pd.read_csv(p + "_tokstats.csv", dtype={"item_id": str}).set_index("item_id").reindex(it)
    settings.append(dict(name=f"BFF {J}", j=j, items=it, ol=L.correct.values.astype(int), fin=L.verdict.notna().values, v=(L.verdict.values == 1.0).astype(float),
                         oh=np.array([TG[J]["bff"][i] for i in it]), n_q=len({i.split("-t")[0] for i in it}), conf=np.nan_to_num(T.verdict_prob.values, nan=0.0)))
S35 = R[(R.bench == "rb2math") & (R.judge == "qwen3.6-35b-a3b")].drop_duplicates("item").set_index("item")
for J, j in JUDGES:
    d = R[(R.bench == "rb2math") & (R.judge == j)].drop_duplicates("item"); d = d[d.item.isin(S35.index) & d.spoken.notna()]; d = d[S35.loc[d.item, "spoken"].notna().values]
    y = d.target_ok.values.astype(int); v = d.spoken.values.astype(float)
    settings.append(dict(name=f"RB2 Math {J}", j=j, items=d.item.values, ol=(v == y).astype(int), fin=np.ones(len(y), bool), v=v,
                         oh=(S35.loc[d.item, "spoken"].values.astype(float) == y).astype(int), n_q=len({i.rsplit("-", 1)[0] for i in d.item.values}), conf=np.abs(d.m_C.values.astype(float))))

print("== (A) production rule: escalate every unfinished or contradicting grade (no fixed budget)")
rows = []
for st in settings:
    ol, oh, fin, v = st["ol"], st["oh"], st["fin"], st["v"]; n = len(ol); m0 = first_match(st["j"], st["items"]); tie = np.random.default_rng(12345).random(n)
    contra = (~np.isnan(m0)) & ((v == 1) != (m0 == 1)); esc = contra | ~fin; rate = esc.mean()
    rows.append(dict(setting=st["name"], items=n, no_solve=int(np.isnan(m0).sum()), escalated_pct=rate * 100, real_errors_in_escalated_pct=(1 - ol[esc]).mean() * 100,
                     errors_caught_pct=(1 - ol[esc]).sum() / max(1, (1 - ol).sum()) * 100, cheap_alone=ol.mean() * 100, rule=acc(ol, oh, esc) * 100,
                     random_same_share=(ol.mean() + rate * (oh.mean() - ol.mean())) * 100, confidence_same_share=acc(ol, oh, escmask(st["conf"], fin, tie, rate)) * 100,
                     correct_first_same_share=np.mean([acc(ol, oh, escmask(np.where(v == 1, 0, 1) + 0.5 * np.random.default_rng(s).random(n), fin, tie, rate)) for s in range(20)]) * 100,
                     stronger_alone=oh.mean() * 100))
A = pd.DataFrame(rows); pd.set_option("display.width", 260); print(A.round(1).to_string(index=False))

print("\n== (B) reruns: accuracy at 20% escalated vs number of reruns (extra generations per item)")
rows = []
for J, j in JUDGES:
    for b in ["bff", "rb2safety"]:
        p = f"local_results/{J}__{b}__uncertainty__n1_t0.0/{J}__{b}__uncertainty__n1_t0.0"; L = gen(p + "_gen.jsonl").set_index("item_id"); it = L.index.values
        ol = L.correct.values.astype(int); fin = L.verdict.notna().values; gv = L.verdict.values; oh = np.array([TG[J][b][i] for i in it]); n = len(it); tie = np.random.default_rng(12345).random(n)
        S = gen(f"local_results/{J}__{b}__uncertainty__n10_t0.7/{J}__{b}__uncertainty__n10_t0.7_gen.jsonl")
        V = S.pivot_table(index="item_id", columns="sample", values="verdict", aggfunc="first").reindex(it).values      # n x 10, NaN = unparsed
        agree = (V == gv[:, None]).astype(float)
        row = dict(setting=f"{b.upper()} {J}", random=(ol.mean() + 0.2 * (oh.mean() - ol.mean())) * 100)
        for k in range(1, 11):
            accs = []
            for s in range(20 if k < 10 else 1):
                cols = np.random.default_rng(100 + s).permutation(10)[:k]; accs.append(acc(ol, oh, escmask(agree[:, cols].mean(1), fin, tie, 0.2)))
            row[f"k{k}"] = np.mean(accs) * 100
        rows.append(row)
Bt = pd.DataFrame(rows); print(Bt.round(1).to_string(index=False))
for st in settings[:2]:
    print(f"belief rule cost, {st['name']}: {st['n_q']} solves for {len(st['ol'])} items = {st['n_q'] / len(st['ol']):.2f} extra generations per item")
os.makedirs("results_prod", exist_ok=True); A.to_csv("results_prod/production_rule.csv", index=False); Bt.to_csv("results_prod/rerun_curve.csv", index=False)
