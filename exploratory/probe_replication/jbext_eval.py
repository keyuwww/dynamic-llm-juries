#!/usr/bin/env python
"""Score JudgeBench-ext (jbext_run.py outputs, 600 pairs). Each pair has one response with the right letter (gold) and one with a wrong
letter. Contradiction: the judge's own letter equals one response's letter but the judge picked the other response. Unfinished picks are
always escalated. Baseline: the judge's verdict-letter probability, escalating the SAME number of pairs. Stronger judge: Qwen3.6-35B-A3B.
95% paired bootstrap over pairs. Usage: jbext_eval.py <dir>"""
import json, sys, numpy as np, pandas as pd
D = sys.argv[1]
def rd(p): return pd.read_json(p, lines=True, dtype={"pair_id": str}).set_index("pair_id")
SG = rd(f"{D}/Qwen3.6-35B-A3B__grades.jsonl")
for J in ["Qwen3.5-4B", "Qwen3.5-9B"]:
    G = rd(f"{D}/{J}__grades.jsonl"); S = rd(f"{D}/{J}__solves.jsonl").reindex(G.index); ids = G.index.values; n = len(ids)
    right = np.where(G.label.str.startswith("A>"), "A", "B")                       # which response is correct
    v = G.verdict.values; fin = pd.notna(v); ol = (v == right).astype(int); oh = (SG.reindex(ids).verdict.values == right).astype(int)
    own = S.own.values; good_resp = right; bad_resp = np.where(right == "A", "B", "A")
    own_pick = np.where(own == G.gold.values, good_resp, np.where(own == G.wrong.values, bad_resp, None))   # response matching the own letter
    contra = fin & pd.notna(own_pick) & (own_pick != v); e = contra | ~fin; k = int(e.sum())
    conf = np.nan_to_num(G.vprob.values.astype(float), nan=0.0); tie = np.random.default_rng(12345).random(n)
    o = np.lexsort((tie, np.where(~fin, -1e9, conf))); ec = np.zeros(n, bool); ec[o[:k]] = True
    P = {"rule": np.where(e, oh, ol), "confidence": np.where(ec, oh, ol), "stronger on all": oh.astype(float)}
    rb = np.random.default_rng(7); B = [rb.integers(0, n, n) for _ in range(1000)]
    print(f"{J}: {n} pairs; judge alone {ol.mean()*100:.1f}; unfinished {(~fin).mean()*100:.1f}%; own letter matches a response {pd.notna(own_pick).mean()*100:.0f}%; "
          f"sent {e.mean()*100:.1f}%; contradicting picks wrong {(1-ol[contra]).mean()*100:.0f}% vs consistent wrong {(1-ol[fin & ~contra]).mean()*100:.0f}%")
    print(f"   rule {P['rule'].mean()*100:.1f}")
    for b in ["confidence", "stronger on all"]:
        d = [(P["rule"][ix].mean() - P[b][ix].mean()) * 100 for ix in B]; lo, hi = np.percentile(d, [2.5, 97.5])
        print(f"   minus {b:16s} {P[b].mean()*100:5.1f} -> {(P['rule'].mean()-P[b].mean())*100:+.1f} [{lo:+.1f}, {hi:+.1f}]{'  significant' if lo > 0 else ''}")
