#!/usr/bin/env python
"""Pilot health report from traces copied back from the Modal volume.

  python pilot_report.py --run traces/pilot [--out PILOT_REPORT.md]

Rates per judge (cut off, unparsed, forced, own-answer follow-up), accuracy, time per item, and one example trace per call
type (round 0, own-answer follow-up, forced verdict, debate, self-revision) with a check that each has a finish reason, a
timestamp and the model revision.
"""
import argparse
import json
import os

import numpy as np

JUDGES = ["qwen3.5-4b", "qwen3.5-9b", "gpt-oss-20b"]


def rows(path):
    out = {}
    if os.path.exists(path):
        for line in open(path):
            try:
                r = json.loads(line)
                out[r["pair_id"]] = r
            except json.JSONDecodeError:
                pass
    return list(out.values())


def short(v, n=160):
    if isinstance(v, str):
        v = v.replace("\n", "⏎")
        return v if len(v) <= n else v[:n // 2] + f" …[{len(v)} chars]… " + v[-n // 2:]
    if isinstance(v, dict):
        return {k: short(x, n) for k, x in v.items()}
    return v


def check(d, parent=None):
    """finish_reason, ts, revision present (sub-traces inherit the parent row's settings.revision)."""
    rev = d.get("revision") or (d.get("settings") or {}).get("revision")
    return dict(finish_reason=d.get("finish_reason"), ts=d.get("ts"), revision=rev,
                ok=all(x is not None for x in (d.get("finish_reason"), d.get("ts"), rev)))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--run", required=True)
    ap.add_argument("--out")
    a = ap.parse_args()
    L = []
    P = L.append
    P("# Experiment 1 pilot: health report\n")
    P("| judge | n | acc (no verdict = wrong) | solved % | cut off % | finished but unparsed % | forced % | no verdict after forcing | "
      "own answer via follow-up % | no own answer | median out tokens | prompts truncated |")
    P("|---|---|---|---|---|---|---|---|---|---|---|---|")
    examples = {}
    for j in JUDGES:
        R = rows(os.path.join(a.run, "round0", f"{j}__round0.jsonl"))
        if not R:
            P(f"| {j} | 0 | | | | | | | | | | |")
            continue
        P(f"| {j} | {len(R)} | {100 * np.mean([r['verdict'] == r['gold'] for r in R]):.0f} | "
          f"{100 * np.mean([r['solved'] for r in R]):.0f} | {100 * np.mean([r['finish_reason'] == 'length' for r in R]):.0f} | "
          f"{100 * np.mean([r['unparsed_finished'] for r in R]):.0f} | {100 * np.mean([r['forced'] for r in R]):.0f} | "
          f"{sum(r['verdict'] is None for r in R)} | {100 * np.mean([r['own_answer_source'] == 'followup' for r in R]):.0f} | "
          f"{sum(r['own_answer'] is None for r in R)} | {int(np.median([r['n_tokens'] for r in R]))} | "
          f"{sum(r['prompt_truncated'] for r in R)} |")
        for r in R:
            examples.setdefault("round 0", (r, None))
            if r.get("followup"):
                examples.setdefault("own-answer follow-up", (r["followup"], r))
            if r.get("force"):
                examples.setdefault("forced verdict (round 0)", (r["force"], r))
    P("\n| step | judge | n | cut off % | finished but unparsed % | forced % | kept previous | verdict changed % | median out tokens |")
    P("|---|---|---|---|---|---|---|---|---|")
    for c in ("evidence", "self"):
        for j in JUDGES:
            R = rows(os.path.join(a.run, "round1", f"{c}_r1__{j}.jsonl"))
            if not R:
                P(f"| {c} r1 | {j} | 0 | | | | | | |")
                continue
            P(f"| {c} r1 | {j} | {len(R)} | {100 * np.mean([r['finish_reason'] == 'length' for r in R]):.0f} | "
              f"{100 * np.mean([r['unparsed_finished'] for r in R]):.0f} | {100 * np.mean([r['forced'] for r in R]):.0f} | "
              f"{sum(r['kept_previous'] for r in R)} | {100 * np.mean([r['verdict_after'] != r['verdict_before'] for r in R]):.0f} | "
              f"{int(np.median([r['n_tokens'] for r in R]))} |")
            for r in R:
                examples.setdefault("debate (evidence r1)" if c == "evidence" else "self-revision r1", (r, None))
                if r.get("force"):
                    examples.setdefault("forced verdict (round 1)", (r["force"], r))
    tp = os.path.join(a.run, "timings.jsonl")
    if os.path.exists(tp):
        P("\n| step | judge | items | model load s | generation s | s per item (generation) | container wall s | output tokens |")
        P("|---|---|---|---|---|---|---|---|")
        for line in open(tp):
            t = json.loads(line)
            P(f"| {t['step']} | {t['model']} | {t['n']} | {t['load_s']} | {t['gen_s']:.0f} | "
              f"{t['gen_s'] / max(t['n'], 1):.2f} | {t['wall_s']} | {t['out_tokens']} |")
    P("\n## One trace per call type (long strings shortened for display; full text is in the JSONL)\n")
    for kind in ["round 0", "own-answer follow-up", "forced verdict (round 0)", "debate (evidence r1)", "self-revision r1",
                 "forced verdict (round 1)"]:
        if kind not in examples:
            P(f"### {kind}\nNo call of this type occurred in the pilot.\n")
            continue
        d, parent = examples[kind]
        ck = check(d, parent)
        where = f"pair {parent['pair_id']}, {parent['model']}" if parent else f"pair {d['pair_id']}, {d['model']}"
        P(f"### {kind} ({where})\nfinish_reason = `{ck['finish_reason']}`, ts = `{ck['ts']}`, revision = `{ck['revision']}` "
          f"→ **{'OK' if ck['ok'] else 'MISSING FIELD'}**\n")
        P("```json\n" + json.dumps(short({k: v for k, v in d.items()}), indent=1, ensure_ascii=False)[:6000] + "\n```\n")
    out = "\n".join(L) + "\n"
    if a.out:
        open(a.out, "w").write(out)
    print(out)


if __name__ == "__main__":
    main()
