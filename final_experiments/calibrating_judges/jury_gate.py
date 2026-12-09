#!/usr/bin/env python
"""Dynamic jury gated by self-contradiction. Saved records only. BFF, cheap judge Qwen3.5-4B / 9B (our own runs).

Jurors: the other 7 judges of the saved 8-judge pool (condition "none"; the cheap judge's own model excluded), one saved verdict each.
Self-contradiction (gate): the cheap judge's grade goes against its first own solve (team anchoring data, GLM-5.3-Flash matching);
unfinished grades also count as gated.
Policies (accuracy vs the human label; cost = judge calls per answer, the own solve counted as 1 per question = 0.35 per answer):
  cheap alone                         1
  fixed jury of n (cheap + n-1 random others, majority, ties -> cheap's grade), n = 3, 5, 8; 50 random draws
  GATED-k: consistent -> keep the cheap grade; gated -> majority of cheap + k random others (ties -> majority of others, then cheap), k = 2, 4, 6
  RANDOM-GATE-k / CONF-GATE-k: same jury call, but on the same NUMBER of answers chosen at random / by lowest verdict-token confidence
Jurors are drawn at random (not picked by accuracy on labels). Pre-registered primary test: GATED-6 vs the full fixed 8-judge jury;
pass = GATED-6 accuracy is not lower by more than 1 point (lower bound of the 95% paired bootstrap CI of GATED-6 minus full jury above -1),
at under half the calls. Secondary: GATED-k beats RANDOM-GATE-k and CONF-GATE-k (CI above 0).
"""
import json, os, numpy as np, pandas as pd
AD = "../dynamic-llm-juries/experiments/anchoring_early_answer/out/"
K = pd.DataFrame([dict(zip(["judge", "item", "x", "s"], r["cache_key"].split("|")), v=r["verdict"]) for r in map(json.loads, open(AD + "matches_glm5.3-flash_k.jsonl"))])
K = K.sort_values("x").drop_duplicates(["judge", "item", "s"]); K = K[K.s == "s1"]
P = pd.read_json("../tinker_pool_8models_judgments_bff.jsonl", lines=True); P = P[P.condition == "none"]
P["z"] = P.votes.map(lambda v: v[0] if len(v) else np.nan)
Z = P.pivot_table(index="item_id", columns="judge", values="z", aggfunc="first"); GOLD = P.drop_duplicates("item_id").set_index("item_id").gold
NB, ND = 1000, 50


def maj(cols, tieb):
    s = np.nansum(cols, 1); n = np.sum(~np.isnan(cols), 1); out = np.where(s * 2 > n, 1, np.where(s * 2 < n, 0, tieb)); return out


rows, cis = [], []
for J, j in [("Qwen3.5-4B", "qwen3.5-4b"), ("Qwen3.5-9B", "qwen3.5-9b")]:
    L = pd.read_json(f"local_results/{J}__bff__uncertainty__n1_t0.0/{J}__bff__uncertainty__n1_t0.0_gen.jsonl", lines=True, dtype={"item_id": str}).set_index("item_id")
    T = pd.read_csv(f"local_results/{J}__bff__uncertainty__n1_t0.0/{J}__bff__uncertainty__n1_t0.0_tokstats.csv", dtype={"item_id": str}).set_index("item_id")
    it = np.array([i for i in L.index if i in Z.index]); y = GOLD.loc[it].values.astype(int); fin = L.loc[it, "verdict"].notna().values
    cv = np.where(fin, L.loc[it, "verdict"].fillna(0).values, 1 - y)                       # unfinished = wrong grade (as in all other tests)
    others = [c for c in Z.columns if c != j]; O = Z.loc[it, others].values.astype(float); n = len(it)
    m0 = K[K.judge == j].set_index("item").v.reindex(it); same = (m0 == "SAME").values; has = m0.notna().values
    gate = ~fin | (has & ((cv == 1) != same)); ng = gate.sum(); conf = np.nan_to_num(T.reindex(it).verdict_prob.values, nan=0.0)
    q = 160 / 459; rng = np.random.default_rng(0); draws = [rng.permutation(len(others)) for _ in range(ND)]
    def jury(mask, k, d):                                                                    # answers in mask get cheap + k jurors (draw d)
        Os = O[:, d[:k]]; oth = maj(Os, cv); full = maj(np.c_[cv, Os], oth); return np.where(mask, full, cv)
    def fixed(nj, d): Os = O[:, d[:nj - 1]]; return maj(np.c_[cv, Os], cv)
    def pick(score, cnt, s):                                                                 # lowest score first, unfinished first, random ties
        t = np.random.default_rng(s).random(n); k_ = np.lexsort((t, np.where(~fin, -1e9, score))); m = np.zeros(n, bool); m[k_[:cnt]] = True; return m
    R = {"cheap alone": (np.tile(cv, (ND, 1)), 1.0)}
    for nj in [3, 5, 8]: R[f"fixed jury of {nj}"] = (np.array([fixed(nj, d) for d in draws]), float(nj))
    for k in [2, 4, 6]:
        c = 1 + q + ng / n * k
        R[f"GATED-{k}"] = (np.array([jury(gate, k, d) for d in draws]), c)
        R[f"RANDOM-GATE-{k}"] = (np.array([jury(pick(np.zeros(n), ng, s), k, d) for s, d in enumerate(draws)]), 1 + ng / n * k)
        R[f"CONF-GATE-{k}"] = (np.array([jury(pick(conf, ng, s), k, d) for s, d in enumerate(draws)]), 1 + ng / n * k)
    for name, (pred, c) in R.items(): rows.append(dict(judge=J, policy=name, calls_per_answer=c, accuracy=(pred == y).mean() * 100))
    g = np.array([i.split("-t")[0] for i in it]); gi = {x: np.where(g == x)[0] for x in np.unique(g)}; ug = np.array(list(gi)); rb = np.random.default_rng(7)
    C = {k: (v[0] == y).mean(0) for k, v in R.items()}                                         # per-answer accuracy averaged over draws
    for a_, b_ in [("GATED-6", "fixed jury of 8"), ("GATED-6", "RANDOM-GATE-6"), ("GATED-6", "CONF-GATE-6"), ("GATED-2", "RANDOM-GATE-2"), ("GATED-2", "CONF-GATE-2")]:
        D = [(C[a_][ix] - C[b_][ix]).mean() * 100 for ix in (np.concatenate([gi[x] for x in rb.choice(ug, len(ug))]) for _ in range(NB))]
        cis.append(dict(judge=J, comparison=f"{a_} - {b_}", diff=(C[a_] - C[b_]).mean() * 100, lo=np.percentile(D, 2.5), hi=np.percentile(D, 97.5)))
    print(f"{J}: {n} answers, gated {ng} ({ng / n * 100:.1f}%), no solve for {int((~has).sum())}", flush=True)
pd.set_option("display.width", 220); A = pd.DataFrame(rows); C_ = pd.DataFrame(cis); print(A.round(2).to_string(index=False)); print(C_.round(2).to_string(index=False))
f = C_[C_.comparison == "GATED-6 - fixed jury of 8"]; print("PRE-REGISTERED (GATED-6 within 1 point of full jury, CI lower bound > -1):", ["PASS" if l > -1 else "FAIL" for l in f.lo])
os.makedirs("results_jury_gate", exist_ok=True); A.to_csv("results_jury_gate/policies.csv", index=False); C_.to_csv("results_jury_gate/cis.csv", index=False)
