#!/usr/bin/env python
"""Experiment 2 pilot report: per-judge rates, the pre-registered swap rule, timings, and trace checks.

  python pilot_report_exp2.py --run traces/pilot [--out PILOT_REPORT.md]

Swap rule (PROGRESS.md, pre-registered): after the 20-pair pilot, replace a judge with the backup (Granite-3.3-8B-Instruct) only if
it is cut off or unparsed on more than 20% of items, or its accuracy is more than 15 points below the panel median.
Applied to the round-0 call on each pilot pair: "cut off" = the output hit the token cap (before forcing); "unparsed" = the output
finished without an A/B verdict; accuracy = round-0 verdict accuracy (no verdict = wrong); panel median over the five judges.
"""
import argparse
import json
import os

import numpy as np

NEW = ["gemma-3-12b", "mistral-small-3.2-24b", "llama-3.1-8b", "phi-4", "granite-3.3-8b"]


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


def short(v, n=900):
    if isinstance(v, str):
        return v if len(v) <= n else v[:n // 2] + f"\n…[{len(v)} chars total; middle omitted here, full text in the JSONL]…\n" + v[-n // 2:]
    if isinstance(v, dict):
        return {k: short(x, n) for k, x in v.items()}
    return v


def has_fields(d):
    rev = d.get("revision") or (d.get("settings") or {}).get("revision")
    return all(x is not None for x in (d.get("finish_reason"), d.get("ts"), rev)), rev


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--run", required=True)
    ap.add_argument("--out")
    a = ap.parse_args()
    panel = json.load(open(os.path.join(a.run, "panel.json")))
    L = []
    P = L.append
    P("# Experiment 2 pilot: health report and swap rule\n")
    P(f"Panel: {', '.join(panel)}.\n")
    P("## Round 0 per judge (20 pairs: 10 MMLU-Pro + 10 Redux)\n")
    P("| judge | n | acc (no verdict = wrong) | acc Pro / Redux | cut off % | finished but unparsed % | **cut off or unparsed %** | "
      "forced % | no verdict after forcing | own answer via follow-up % | no own answer | median out tokens | abstained: prompt too long |")
    P("|---|---|---|---|---|---|---|---|---|---|---|---|---|")
    stats = {}
    for j in panel:
        R = rows(os.path.join(a.run, "round0", f"{j}__round0.jsonl"))
        if not R:
            P(f"| {j} | 0 |" + " |" * 11)
            continue
        acc = np.mean([r["verdict"] == r["gold"] for r in R])
        cu = np.mean([r["finish_reason"] == "length" or r["unparsed_finished"] for r in R])
        stats[j] = dict(acc=acc, cu=cu, n=len(R))
        sub = lambda s: [r for r in R if r["subset"] == s]  # noqa: E731
        ap_ = lambda rr: f"{100 * np.mean([r['verdict'] == r['gold'] for r in rr]):.0f}" if rr else "–"  # noqa: E731
        P(f"| {j} | {len(R)} | {100 * acc:.0f} | {ap_(sub('mmlu-pro'))} / {ap_(sub('mmlu-redux'))} | "
          f"{100 * np.mean([r['finish_reason'] == 'length' for r in R]):.0f} | {100 * np.mean([r['unparsed_finished'] for r in R]):.0f} | "
          f"**{100 * cu:.0f}** | {100 * np.mean([r['forced'] for r in R]):.0f} | {sum(r['verdict'] is None for r in R)} | "
          f"{100 * np.mean([r['own_answer_source'] == 'followup' for r in R]):.0f} | {sum(r['own_answer'] is None for r in R)} | "
          f"{int(np.median([r['n_tokens'] for r in R]))} | {sum(bool(r.get('abstained_too_long')) for r in R)} |")
    if len(stats) == len(panel):
        med = float(np.median([s["acc"] for s in stats.values()]))
        P(f"\n## Swap rule (pre-registered)\n\nPanel median accuracy: **{100 * med:.1f}%**. A judge is replaced if cut off or unparsed "
          f"on > 20% of items, or if its accuracy is < {100 * med - 15:.1f}% (more than 15 points below the median).\n")
        P("| judge | cut off or unparsed | > 20%? | accuracy | points below median | > 15? | **swap?** |\n|---|---|---|---|---|---|---|")
        flagged = []
        for j in panel:
            s = stats[j]
            c1 = s["cu"] > 0.20
            gap = round(100 * (med - s["acc"]), 6)  # exact: accuracies are k/20; avoids 100*(0.55-0.40) = 15.000000000000002
            c2 = gap > 15
            if c1 or c2:
                flagged.append(j)
            P(f"| {j} | {100 * s['cu']:.0f}% | {'yes' if c1 else 'no'} | {100 * s['acc']:.0f}% | {gap:+.1f} | {'yes' if c2 else 'no'} | "
              f"**{'SWAP' if (c1 or c2) else 'keep'}** |")
        if not flagged:
            P("\n**Result: no swap.** The panel stays as pre-registered.")
        elif len(flagged) == 1:
            P(f"\n**Result: replace {flagged[0]} with the backup, Granite-3.3-8B-Instruct.**")
        else:
            P(f"\n**Result: {len(flagged)} judges meet the rule ({', '.join(flagged)}), but there is only one backup.** The "
              f"pre-registration does not say what to do; this needs the user's decision.")
        json.dump(dict(median=med, flagged=flagged, stats=stats), open(os.path.join(a.run, "swap_rule.json"), "w"), indent=1)

    P("\n## Round 1 per judge\n")
    P("| step | judge | n | cut off % | finished but unparsed % | forced % | kept previous | verdict changed % | median out tokens | abstained: prompt too long |")
    P("|---|---|---|---|---|---|---|---|---|---|")
    for c in ("evidence", "self"):
        for j in panel:
            R = rows(os.path.join(a.run, "round1", f"{c}_r1__{j}.jsonl"))
            if not R:
                P(f"| {c} r1 | {j} | 0 |" + " |" * 7)
                continue
            P(f"| {c} r1 | {j} | {len(R)} | {100 * np.mean([r['finish_reason'] == 'length' for r in R]):.0f} | "
              f"{100 * np.mean([r['unparsed_finished'] for r in R]):.0f} | {100 * np.mean([r['forced'] for r in R]):.0f} | "
              f"{sum(r['kept_previous'] for r in R)} | {100 * np.mean([r['verdict_after'] != r['verdict_before'] for r in R]):.0f} | "
              f"{int(np.median([r['n_tokens'] for r in R]))} | {sum(bool(r.get('abstained_too_long')) for r in R)} |")

    tp = os.path.join(a.run, "timings.jsonl")
    if os.path.exists(tp):
        P("\n## Timings\n\n| step | judge | GPU | items | model load s | generation s | s per item | container wall s | output tokens |")
        P("|---|---|---|---|---|---|---|---|---|")
        for line in open(tp):
            t = json.loads(line)
            P(f"| {t['step']} | {t['model']} | {t['gpu']} | {t['n']} | {t['load_s']} | {t['gen_s']:.0f} | "
              f"{t['gen_s'] / max(t['n'], 1):.2f} | {t['wall_s']} | {t['out_tokens']} |")

    # ---- trace field checks for every call type, every judge
    P("\n## Trace check: every call type has finish_reason, ts and model revision\n")
    P("| judge | round 0 | own-answer follow-up | forced (round 0) | debate | self-revision | forced (round 1) |\n|---|---|---|---|---|---|---|")
    for j in panel:
        cells = []
        R0 = rows(os.path.join(a.run, "round0", f"{j}__round0.jsonl"))
        Rs = {c: rows(os.path.join(a.run, "round1", f"{c}_r1__{j}.jsonl")) for c in ("evidence", "self")}
        groups = [R0, [r["followup"] for r in R0 if r.get("followup")], [r["force"] for r in R0 if r.get("force")],
                  Rs["evidence"], Rs["self"], [r["force"] for c in Rs for r in Rs[c] if r.get("force")]]
        for g in groups:
            if not g:
                cells.append("none occurred")
            else:
                ok = sum(has_fields(d)[0] for d in g)
                cells.append(f"{ok}/{len(g)} OK")
        P(f"| {j} | " + " | ".join(cells) + " |")

    P("\n## One round-0 trace per new judge\n")
    P("Long strings are shortened here for display (start and end kept); the full prompt and raw output are in "
      "`round0/<judge>__round0.jsonl`. `text` is the raw model output as generated (special tokens kept for gpt-oss); "
      "`analysis` is gpt-oss's reasoning channel (null for models without a separate reasoning channel).\n")
    for j in [x for x in panel if x in NEW]:
        R = rows(os.path.join(a.run, "round0", f"{j}__round0.jsonl"))
        if not R:
            continue
        r = sorted(R, key=lambda x: x["pair_id"])[0]
        ok, rev = has_fields(r)
        P(f"### {j} (pair {r['pair_id']}, {r['subset']})\nfinish_reason = `{r['finish_reason']}`, ts = `{r['ts']}`, "
          f"revision = `{rev}` → **{'OK' if ok else 'MISSING FIELD'}**; prompt {r['n_prompt']} tokens, output {r['n_tokens']} tokens\n")
        show = {k: r[k] for k in ("pair_id", "model", "subset", "gold", "gold_letter", "prompt", "text", "analysis", "final",
                                  "finish_reason", "verdict_parsed", "verdict", "p_A", "p_B", "own_answer", "own_answer_source",
                                  "solved", "forced", "followup", "settings", "ts")}
        P("```json\n" + json.dumps(short(show), indent=1, ensure_ascii=False) + "\n```\n")
    out = "\n".join(L) + "\n"
    if a.out:
        open(a.out, "w").write(out)
    print(out)


if __name__ == "__main__":
    main()
