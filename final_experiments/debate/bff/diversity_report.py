#!/usr/bin/env python
"""Write DIVERSITY_PILOT.md: feasibility of phi-4 (FP8) and granite-3.3-8b with the frozen round-0 prompt on the 20 pilot items,
compared with our three judges' pilot verdicts (runs/pilot). Rough: n = 20, no grading."""
import json
import math
import os
import re
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import bff_common as B  # noqa: E402
from progress_log import log  # noqa: E402

NEW = ["phi-4", "granite-3.3-8b"]
OURS = list(B.MODELS)
D = os.path.join(HERE, "runs", "diversity_pilot")
P = os.path.join(HERE, "runs", "pilot")


def jl(p):
    return [json.loads(l) for l in open(p)] if os.path.exists(p) else []


def phi(x, y):
    n = len(x)
    mx, my = sum(x) / n, sum(y) / n
    if mx in (0, 1) or my in (0, 1):
        return float("nan")
    return (sum(a * b for a, b in zip(x, y)) / n - mx * my) / math.sqrt(mx * (1 - mx) * my * (1 - my))


items = B.load_items()
ids = B.pilot_ids(items)
R = {m: {r["item_id"]: r for r in jl(os.path.join(P if m in OURS else D, f"{m}__round0.jsonl"))} for m in OURS + NEW}
T = {t["model"]: t for t in jl(os.path.join(D, "timings.jsonl"))}
logs = {}
for f in sorted(os.listdir(os.path.join(HERE, "runs"))):
    m = re.match(r"slurm-bff-div-(.+)-(\d+)\.out", f)
    if m:
        logs[m.group(1)] = (m.group(2), open(os.path.join(HERE, "runs", f), errors="replace").read())
L = ["# Diversity pilot: phi-4 (FP8) and granite-3.3-8b (feasibility only)\n",
     f"{time.strftime('%Y-%m-%d %H:%M UTC', time.gmtime())}. Frozen BFF round-0 prompt (`run_round0.py`, unchanged; run via `diversity_round0.py`), "
     "greedy, 4,096-token cap, the 20 pilot items. One NVIDIA L4 (23 GB) each. Not graded and not run further, as instructed. "
     "n = 20, so the accuracy and correlation numbers are only a sanity check.\n",
     "| model | loads on L4 | load time | cut off | finished, no verdict | forced | own answer line / follow-up / none | accuracy vs human (20) | median tokens | job |",
     "|---|---|---|---|---|---|---|---|---|---|"]
for m in NEW:
    rr = [R[m][i] for i in ids if i in R[m]]
    job, logtxt = logs.get(m, ("—", ""))
    loaded = "[load]" in logtxt
    if not rr:
        err = [l for l in logtxt.splitlines() if re.search(r"Error|error|OOM|out of memory", l)][-3:]
        L.append(f"| {m} | {'yes' if loaded else 'NO'} | | | | | | | | {job} |")
        if err:
            L.append(f"\n{m} errors: " + " / ".join(e.strip()[:300] for e in err) + "\n")
        continue
    src = [r.get("own_answer_source") for r in rr]
    L.append(f"| {m} | yes | {T.get(m, {}).get('load_s', '?')} s | {sum(r['finish_reason'] == 'length' for r in rr)} | "
             f"{sum(r['finish_reason'] != 'length' and r['verdict_parsed'] is None for r in rr)} | {sum(r['forced'] for r in rr)} | "
             f"{src.count('line')} / {src.count('followup')} / {src.count(None)} | {sum(r['verdict'] == r['gold'] for r in rr)}/{len(rr)} | "
             f"{sorted(r['n_tokens'] for r in rr)[len(rr) // 2]} | {job} |")
for m in OURS:
    rr = [R[m][i] for i in ids]
    L.append(f"| {m} (ours, pilot) | yes | | {sum(r['finish_reason'] == 'length' for r in rr)} | "
             f"{sum(r['finish_reason'] != 'length' and r['verdict_parsed'] is None for r in rr)} | {sum(r['forced'] for r in rr)} | | "
             f"{sum(r['verdict'] == r['gold'] for r in rr)}/20 | {sorted(r['n_tokens'] for r in rr)[10]} | |")
have = [m for m in NEW if len(R[m]) == len(ids)]
if have:
    L.append("\n## Agreement and error correlation with our judges (20 pilot items; correctness vs human labels)\n")
    L.append("| new judge | " + " | ".join(f"same verdict as {o}" for o in OURS) + " | " + " | ".join(f"error corr. with {o}" for o in OURS) + " |")
    L.append("|---|" + "---|" * (2 * len(OURS)))
    for m in have:
        ag = [sum(R[m][i]["verdict"] == R[o][i]["verdict"] for i in ids) for o in OURS]
        cm = [int(R[m][i]["verdict"] == R[m][i]["gold"]) for i in ids]
        ph = [phi(cm, [int(R[o][i]["verdict"] == R[o][i]["gold"]) for i in ids]) for o in OURS]
        L.append(f"| {m} | " + " | ".join(f"{a}/20" for a in ag) + " | " + " | ".join(f"{p:.2f}" for p in ph) + " |")
    pairs = [(a, b) for k, a in enumerate(OURS) for b in OURS[k + 1:]]
    L.append("\nFor reference, among our three judges on the same items: " + "; ".join(
        f"{a} vs {b} {phi([int(R[a][i]['verdict'] == R[a][i]['gold']) for i in ids], [int(R[b][i]['verdict'] == R[b][i]['gold']) for i in ids]):.2f}"
        for a, b in pairs) + ".")
L.append("\nCaveat: 20 items is far too few to rank panels; this only shows whether each model loads on an L4, follows the format, "
         "and finishes within the cap.")
open(os.path.join(HERE, "DIVERSITY_PILOT.md"), "w").write("\n".join(L) + "\n")
log("diversity pilot report written: bff/DIVERSITY_PILOT.md (" + ", ".join(f"{m}: {len(R[m])}/20 items" for m in NEW) + ").")
print("\n".join(L))
