#!/usr/bin/env python
"""Experiment 3 pilot report (E3-2): health per judge and round, the 5% unreadable-verdict gate, descriptive accuracies.

  python pilot_report_exp3.py --run traces/pilot [--out PILOT_REPORT.md]

Unreadable = the judge's own output has no readable `VERDICT: 1/2` line or was cut off (counted BEFORE the re-ask).
Gate: every judge < 5% unreadable in round 0, in the evidence round and in the self-revision round. Also reported: re-ask
failures (= no vote). Accuracies on 50 pairs are descriptive only (MV/D1/S: majority of votes; no vote is skipped; a tie is
broken by a seeded coin, sha256(pair_id), for this description only).
"""
import argparse
import hashlib
import json
import os
import sys
import types

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.modules.setdefault("vllm", types.SimpleNamespace(__version__="not-needed"))
import e3_run as R  # noqa: E402

GATE = 0.05


def read(p):
    return {json.loads(l)["pair_id"]: json.loads(l) for l in open(p)} if os.path.exists(p) else {}


def vote(vs, pid):
    s = sum(1 if v == 1 else -1 for v in vs if v is not None)
    return int(s > 0) if s else int(hashlib.sha256(pid.encode()).hexdigest(), 16) % 2


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--run", required=True)
    ap.add_argument("--out")
    a = ap.parse_args()
    panel = json.load(open(os.path.join(a.run, "panel.json")))
    ids = json.load(open(os.path.join(a.run, "pairs.json")))
    r0 = {j: read(os.path.join(a.run, "round0", f"{j}__round0.jsonl")) for j in panel}
    r1 = {c: {j: read(os.path.join(a.run, "round1", f"{c}_r1__{j}.jsonl")) for j in panel} for c in ("evidence", "self")}
    L = []
    P = L.append
    P(f"# Experiment 3 pilot: {len(ids)} MMLU-Pro pairs (from the 849 test pairs, seed 0)\n")
    P("Format: Response 1 / Response 2, `VERDICT: 1|2`, one re-ask restricted to 1 or 2 (E3-2). **Gate: every judge < 5% "
      "unreadable verdicts (own output, before the re-ask) in every round.**\n")
    P("| judge | round | n | unreadable % (no VERDICT line / cut off) | re-ask failed = no vote | abstained | median out tokens "
      "| p90 out tokens | gate |")
    P("|---|---|---|---|---|---|---|---|---|")
    fails, missing = [], []
    for j in panel:
        for rnd, rows in (("round 0", r0[j]), ("evidence r1", r1["evidence"][j]), ("self r1", r1["self"][j])):
            R_ = [r for r in rows.values() if not r.get("abstained_too_long")]
            n = len(R_)
            if rnd == "round 0" and len(rows) != len(ids):
                missing.append(f"{j} {rnd}: {len(rows)}/{len(ids)}")
            if n == 0:
                P(f"| {j} | {rnd} | 0 | – | – | {len(rows) - n} | – | – | – |")
                continue
            un = [r for r in R_ if r["unreadable"]]
            nl = sum(r["unreadable_reason"] == "no_verdict_line" for r in un)
            co = sum(r["unreadable_reason"] == "cut_off" for r in un)
            fail = sum(r["verdict"] is None for r in R_)
            rate = len(un) / n
            ok = rate < GATE
            if not ok:
                fails.append(f"{j} {rnd} ({100 * rate:.1f}%)")
            toks = [r["n_tokens"] for r in R_]
            P(f"| {j} | {rnd} | {n} | {100 * rate:.1f} ({nl} / {co}) | {fail} | {len(rows) - n} | {int(np.median(toks))} | "
              f"{int(np.percentile(toks, 90))} | {'pass' if ok else '**FAIL**'} |")
    if missing:
        P(f"\n**Incomplete:** {'; '.join(missing)}")
    P(f"\n**Gate: {'PASSED' if not fails and not missing else 'FAILED: ' + '; '.join(fails + missing)}**\n")

    # descriptive accuracies
    have = [p for p in ids if all(p in r0[j] for j in panel)]
    gold = {p: r0[panel[0]][p]["gold"] for p in have}
    v0 = {p: [r0[j][p]["verdict"] for j in panel] for p in have}
    split = [p for p in have if {v for v in v0[p] if v is not None} == {0, 1}]
    P(f"## Descriptive (not a test; {len(have)} pairs, {len(split)} split)\n")
    P("| judge | round-0 acc % | evidence r1 changed verdict (of split) | self r1 changed |\n|---|---|---|---|")
    for j in panel:
        acc = np.mean([r0[j][p]["verdict"] == gold[p] for p in have])
        ch = {c: sum(1 for p in split if p in r1[c][j] and r1[c][j][p]["verdict_after"] != r0[j][p]["verdict"])
              for c in ("evidence", "self")}
        P(f"| {j} | {100 * acc:.1f} | {ch['evidence']} | {ch['self']} |")

    def cond(c):
        out = {}
        for p in have:
            vs = list(v0[p])
            if p in split:
                vs = [r1[c][j][p]["verdict_after"] if p in r1[c][j] else vs[k] for k, j in enumerate(panel)]
            out[p] = vote(vs, p)
        return out
    mv = {p: vote(v0[p], p) for p in have}
    P("\n| condition | acc % |\n|---|---|")
    for name, pred in (("MV (round 0)", mv), ("D1 evidence debate", cond("evidence")), ("S self-revision", cond("self"))):
        P(f"| {name} | {100 * np.mean([pred[p] == gold[p] for p in have]):.1f} |")
    s = "\n".join(L) + "\n"
    if a.out:
        open(a.out, "w").write(s)
    print(s)


if __name__ == "__main__":
    main()
