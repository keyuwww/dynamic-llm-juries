#!/usr/bin/env python
"""Score the new benchmarks (newbench.py outputs) with the escalate-every-contradiction rule. Cheap judges Qwen3.5-4B / 9B; stronger judge
Qwen3.6-35B-A3B (its grades). Contradiction: the judge's own final answer matches the candidate's final answer (newbench.match) but the judge
graded it incorrect, or does not match but the judge graded it correct; unfinished grades are always escalated.
Comparisons: the judge's own confidence and the "correct"-first rule escalating the SAME number of answers; the stronger judge grading everything.
95% paired bootstrap over questions. Usage: nb_eval.py <dir with items.json and the grades/solves files> <bench>"""
import json, sys, numpy as np, pandas as pd
from newbench import match
D, BENCH = sys.argv[1], sys.argv[2]


def rd(p): return pd.read_json(p, lines=True, dtype={"item_id": str, "qid": str})


def topk(score, fin, tie, k):
    o = np.lexsort((tie, np.where(~fin, -1e9, score))); m = np.zeros(len(score), bool); m[o[:k]] = True; return m


SG = rd(f"{D}/Qwen3.6-35B-A3B__grades.jsonl").set_index("item_id")
for J in ["Qwen3.5-4B", "Qwen3.5-9B"]:
    G = rd(f"{D}/{J}__grades.jsonl"); G = G[G.bench == BENCH]; S = rd(f"{D}/{J}__solves.jsonl").set_index("qid")
    it = G.item_id.values; y = G.label.values.astype(int); fin = G.verdict.notna().values; v = G.verdict.fillna(-1).values; n = len(it)
    ol = (v == y).astype(int); oh = (SG.reindex(it).verdict.values == y).astype(int); conf = np.nan_to_num(G.verdict_prob.values.astype(float), nan=0.0)
    own = S.reindex(G.qid.values).final.values; mm = [match(o, c) for o, c in zip(own, G.cand.values)]
    known = np.array([m is not None for m in mm]); same = np.array([bool(m) for m in mm])
    contra = fin & known & ((v == 1) != same); e = contra | ~fin; k = int(e.sum()); tie = np.random.default_rng(12345).random(n)
    P = {"rule": np.where(e, oh, ol), "confidence": np.where(topk(conf, fin, tie, k), oh, ol),
         "correct-first": np.mean([np.where(topk(np.where(v == 1, 0, 1) + 0.5 * np.random.default_rng(s).random(n), fin, tie, k), oh, ol) for s in range(20)], 0),
         "stronger judge on everything": oh.astype(float)}
    q = G.qid.values; gi = {x: np.where(q == x)[0] for x in np.unique(q)}; ug = np.array(list(gi)); rb = np.random.default_rng(7)
    B = [np.concatenate([gi[x] for x in rb.choice(ug, len(ug))]) for _ in range(1000)]
    print(f"{BENCH} {J}: {n} answers, {y.mean() * 100:.0f}% of candidates right; judge alone {ol.mean() * 100:.1f}; escalated {e.mean() * 100:.1f}% "
          f"(unfinished {(~fin).mean() * 100:.1f}%); contradicting grades wrong {(1 - ol[contra]).mean() * 100:.0f}% vs consistent wrong {(1 - ol[fin & ~contra]).mean() * 100:.0f}%")
    print(f"   rule accuracy {P['rule'].mean() * 100:.1f}")
    for b in ["confidence", "correct-first", "stronger judge on everything"]:
        d = [(P["rule"][ix] - P[b][ix]).mean() * 100 for ix in B]; lo, hi = np.percentile(d, [2.5, 97.5])
        print(f"   minus {b:30s} {P[b].mean() * 100:5.1f} -> {(P['rule'].mean() - P[b].mean()) * 100:+.1f} [{lo:+.1f}, {hi:+.1f}]{'  significant' if lo > 0 else ''}")
