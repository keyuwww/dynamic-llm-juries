#!/usr/bin/env python
"""Escalation with an expensive stronger judge: Qwen3.6-35B-A3B with thinking (team's saved runs, anchoring_early_answer/out_open), on
BFF-Bench and RewardBench 2 Math. Cheap judges Qwen3.5-4B / 9B, escalate-every-contradiction rule (balance_cost.settings). Cost per call:
cheap judges from the pool API runs; thinking 35B priced from its saved output tokens with the 35B per-token price fitted on the pool runs.
95% paired bootstrap over questions. Saves results_think_big.csv."""
import numpy as np, pandas as pd
exec(open("balance_cost.py").read().split("def bacc")[0])
T = pd.read_json("../dynamic-llm-juries/experiments/anchoring_early_answer/out_open/qwen3.6-35b-a3b-think/judgments.jsonl", lines=True, dtype={"item_id": str})
T["spoken"] = pd.to_numeric(T.spoken, errors="coerce"); T["n_out"] = pd.to_numeric(T.n_out, errors="coerce")
q = P[P.judge == "qwen3.6-35b-a3b"][["n_in", "n_out", "cost"]].dropna(); (pin, pout), *_ = np.linalg.lstsq(np.c_[q.n_in, q.n_out], q.cost.values, rcond=None)
rows = []
for J, j in [("Qwen3.5-4B", "qwen3.5-4b"), ("Qwen3.5-9B", "qwen3.5-9b")]:
    S = settings(J, j)
    for st in S[:2]:
        bk = "bff" if st["b"] == "BFF" else "rb2math"; t = T[T.bench == bk].drop_duplicates("item_id").set_index("item_id")
        st_items = st["items"]
        y, v, fin, conf = st["y"], st["v"], st["fin"], st["conf"]; n = len(y); ol = (v == y).astype(int)
        tv = t.spoken.reindex(st_items).values; oh = (tv == y).astype(int)
        cb = (pin * q.n_in.mean() + pout * t.n_out.mean()); cs = C_SMALL[J]
        e = st["contra"] | ~fin; k = int(e.sum()); tie = np.random.default_rng(12345).random(n)
        o = np.lexsort((tie, np.where(~fin, -1e9, conf))); ec = np.zeros(n, bool); ec[o[:k]] = True
        F = {"rule": np.where(e, oh, ol), "conf": np.where(ec, oh, ol), "big": oh.astype(float)}
        gi = {x: np.where(st["q"] == x)[0] for x in np.unique(st["q"])}; ug = np.array(list(gi)); rb = np.random.default_rng(7)
        B = [np.concatenate([gi[x] for x in rb.choice(ug, len(ug))]) for _ in range(1000)]
        row = dict(judge=J, bench=st["b"], n=n, missing_big=int(np.isnan(tv).sum()), sent=e.mean() * 100, alone=ol.mean() * 100, conf=F["conf"].mean() * 100,
                   rule=F["rule"].mean() * 100, big=oh.mean() * 100, cost_small=cs * 1000, cost_rule=(cs * (1 + st["solves"]) + e.mean() * cb) * 1000, cost_big=cb * 1000)
        for b_ in ["conf", "big"]:
            d = [(F["rule"][ix].mean() - F[b_][ix].mean()) * 100 for ix in B]; lo, hi = np.percentile(d, [2.5, 97.5]); row[f"rule_minus_{b_}"] = f"{(F['rule'].mean()-F[b_].mean())*100:+.1f} [{lo:+.1f},{hi:+.1f}]"
        rows.append(row)
D = pd.DataFrame(rows); D.to_csv("results_think_big.csv", index=False); pd.set_option("display.width", 250); print(D.round(2).to_string(index=False))
