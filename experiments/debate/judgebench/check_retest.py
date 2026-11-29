#!/usr/bin/env python
"""Summarise a solvejudge run (e.g. runs/pilot_v2) per model and apply the >20%-cut-off rule.

  python check_retest.py runs/pilot_v2
"""
import json
import os
import statistics as st
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import jb_common as C  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
run = sys.argv[1] if len(sys.argv) > 1 else os.path.join(HERE, "runs", "pilot_v2")
keys = {json.loads(l)["qid"]: json.loads(l) for l in open(os.path.join(HERE, "answer_key.jsonl"))}
T = [json.loads(l) for l in open(os.path.join(run, "timings.jsonl"))] if os.path.exists(os.path.join(run, "timings.jsonl")) else []
print("| model | pairs | cut off (forced) | forced w/o verdict | no own answer | own via follow-up | own answer = key | verdict acc (all) | "
      "verdict acc (not forced) | median tokens | tok/s | load s | rule |")
print("|---|---|---|---|---|---|---|---|---|---|---|---|---|")
for m in C.MODELS:
    p = os.path.join(run, f"{m}__solvejudge.jsonl")
    if not os.path.exists(p):
        print(f"| {m} | — | not run | | | | | | | | | |")
        continue
    rr = [json.loads(l) for l in open(p)]
    n = len(rr)
    cut = sum(r["finish_reason"] == "length" for r in rr)
    fnv = sum(r.get("forced") and r["verdict"] is None for r in rr)
    noown = sum(r.get("own_answer") is None for r in rr)
    fol = sum(r.get("own_answer_source") == "followup" for r in rr)
    cert = sum(r.get("own_answer") == keys[r["qid"]]["key"] for r in rr)
    acc = sum(r["verdict"] == r["gold"] for r in rr)
    nf = [r for r in rr if not r.get("forced")]
    accnf = sum(r["verdict"] == r["gold"] for r in nf)
    t = [x for x in T if x["model"] == m]
    rule = "OK (≤20%)" if cut / n <= 0.20 else "RAISE CAP TO 4096"
    print(f"| {m} | {n} | {cut} ({100 * cut / n:.0f}%) | {fnv} | {noown} | {fol} | {cert}/{n} | {acc}/{n} | {accnf}/{len(nf)} | "
          f"{int(st.median(r['n_tokens'] for r in rr))} | {t[-1]['tok_per_s'] if t else ''} | {t[-1]['load_s'] if t else ''} | {rule} |")
