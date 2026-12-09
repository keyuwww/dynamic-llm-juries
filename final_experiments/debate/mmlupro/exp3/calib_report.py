#!/usr/bin/env python
"""Experiment 3 calibration report: per-judge round-0 accuracy on the 200 MMLU-Redux calibration pairs, paired comparison
with gpt-oss-20b, health, and the panel chosen by the PRE-SET rule (PROGRESS.md, fixed before calibration).

  python calib_report.py --calib calibration --exp2 ../exp2/traces/full [--out CALIBRATION.md]

New candidates: traces in <calib>/round0/. Reused judges (gpt-oss-20b, Mistral-Small-3.2, Phi-4, Gemma-3-12B): Exp 2 full-run
round-0 traces restricted to the same 200 pairs (same code and settings). Accuracy = round-0 verdict accuracy, no verdict =
wrong (Phi-4 abstentions included as wrong). CIs: 2,000 bootstrap resamples of pairs (200 distinct questions), percentile.
Paired difference vs gpt-oss: exact two-sided McNemar.
"""
import argparse
import itertools
import json
import os
import sys
import types

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.modules.setdefault("vllm", types.SimpleNamespace(__version__="not-needed"))
import e3_common as M3  # noqa: E402

E = M3.E
sys.path.insert(0, os.path.join(HERE, "..", "exp2"))
import score_exp2 as S2  # noqa: E402

N_BOOT = 2000
ANCHOR = "gpt-oss-20b"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--calib", required=True)
    ap.add_argument("--exp2", required=True)
    ap.add_argument("--out")
    ap.add_argument("--set", default="calibration_pro", choices=["calibration", "calibration_pro"])
    a = ap.parse_args()
    ids = json.load(open(os.path.join(a.calib, "pairs.json")))
    assert ids == M3.CALIB_SETS[a.set]()
    label = "MMLU-Pro LABEL_OK (calibration part of the seed-0 200/849 split, amendment E3-1)" if a.set == "calibration_pro" \
        else "MMLU-Redux (seed 0)"
    judges = M3.REUSED + M3.CANDIDATES + sorted(f.split("__")[0] for f in os.listdir(os.path.join(a.calib, "round0"))
                                              if f.split("__")[0] not in M3.REUSED + M3.CANDIDATES)
    rows = {}
    for j in judges:
        src = os.path.join(a.exp2, "round0", f"{j}__round0.jsonl") if j in M3.REUSED else \
            os.path.join(a.calib, "round0", f"{j}__round0.jsonl")
        R = E.M.read_rows(src) if os.path.exists(src) else {}
        rows[j] = [R.get(p) for p in ids]
    have = [j for j in judges if all(r is not None for r in rows[j])]
    ok = {j: np.array([r["verdict"] == r["gold"] for r in rows[j]]) for j in have}
    rng = np.random.default_rng(0)
    idx = rng.integers(0, len(ids), size=(N_BOOT, len(ids)))
    L = []
    P = L.append
    P(f"# Experiment 3 calibration: 200 {label} pairs, round 0\n")
    P("Same prompt (v3, A/B labels) and settings as Experiments 1–2: greedy, cap 4,096 (gpt-oss 2,048, reasoning low), thinking "
      "off, forced verdict on cut-off or unparsed, own-answer follow-up. New candidates were run for this calibration; the other "
      "judges' rows are their Exp 2 round-0 traces on the same pairs. " + ("These 200 pairs are excluded from all Exp 3 "
      "analysis, which uses only the other 849 Pro pairs.\n" if a.set == "calibration_pro" else "Record only; superseded "
      "by the MMLU-Pro calibration (amendment E3-1).\n"))
    missing = [j for j in judges if j not in have]
    if missing:
        P(f"**Missing or incomplete:** {', '.join(missing)}\n")
    P("## Accuracy and paired comparison with gpt-oss-20b\n")
    P("| judge | family | source | acc % [95% CI] | Δ vs gpt-oss, pp [95% CI] | b / c | McNemar p | |gap| |")
    P("|---|---|---|---|---|---|---|---|")
    stats = {}
    for j in have:
        o = ok[j]
        ci = np.percentile(o[idx].mean(1), [2.5, 97.5])
        d = o.astype(float) - ok[ANCHOR].astype(float)
        dci = np.percentile(d[idx].mean(1), [2.5, 97.5])
        b, c, pv = S2.mcnemar(o, ok[ANCHOR])
        gap = abs(100 * d.mean())
        stats[j] = dict(acc=100 * o.mean(), gap=gap, delta=100 * d.mean())
        P(f"| {j} | {M3.FAMILY[j]} | {'Exp 2 traces' if j in M3.REUSED else 'calibration run'} | {100 * o.mean():.1f} "
          f"[{100 * ci[0]:.1f}, {100 * ci[1]:.1f}] | " + ("anchor | | | |" if j == ANCHOR else
          f"{100 * d.mean():+.1f} [{100 * dci[0]:+.1f}, {100 * dci[1]:+.1f}] | {b} / {c} | {pv:.3g} | {gap:.1f} |"))
    P("\n## Health (round 0, before forcing)\n")
    P("| judge | cut off % | finished but unparsed % | **cut off or unparsed %** | no verdict after forcing | own answer via follow-up % | "
      "abstained (prompt too long) | median out tokens |")
    P("|---|---|---|---|---|---|---|---|")
    for j in have:
        R = rows[j]
        cu = np.mean([r["finish_reason"] == "length" or r["unparsed_finished"] for r in R])
        stats[j]["cu"] = cu
        P(f"| {j} | {100 * np.mean([r['finish_reason'] == 'length' for r in R]):.1f} | "
          f"{100 * np.mean([r['unparsed_finished'] for r in R]):.1f} | **{100 * cu:.1f}** | {sum(r['verdict'] is None for r in R)} | "
          f"{100 * np.mean([r['own_answer_source'] == 'followup' for r in R]):.1f} | "
          f"{sum(bool(r.get('abstained_too_long')) for r in R)} | {int(np.median([r['n_tokens'] for r in R]))} |")

    # ---- pre-set rule
    P("\n## Panel under the pre-set rule (PROGRESS.md, fixed before calibration)\n")
    P("1. gpt-oss-20b is the anchor. 2. Exclude candidates cut off or unparsed on > 20% of the 200 pairs. 3. At most one judge "
      "per family (Google = Gemma 3 + Gemma 4). 4. Among admissible sets of four, minimise the largest |gap| to gpt-oss; ties → "
      "smaller sum of gaps → lower estimated cost.\n")
    elig = [j for j in have if j != ANCHOR and stats[j]["cu"] <= 0.20]
    excl = [j for j in have if j != ANCHOR and stats[j]["cu"] > 0.20]
    P(f"Excluded by the health gate: {', '.join(excl) if excl else 'none'}.\n")

    def best(sets):
        sc = sorted(sets, key=lambda s: (round(max(stats[j]["gap"] for j in s), 6), round(sum(stats[j]["gap"] for j in s), 6)))
        return sc

    fam_ok = [s for s in itertools.combinations(elig, 4) if len({M3.FAMILY[j] for j in s}) == 4]
    n_fam = len({M3.FAMILY[j] for j in elig})
    if not fam_ok:  # fewer than four families eligible: one per family first, then next-closest regardless of family
        fam_ok = [s for s in itertools.combinations(elig, 4) if len({M3.FAMILY[j] for j in s}) == min(n_fam, 4)]
    ranked = best(fam_ok)
    P("| rank | set of four (+ gpt-oss) | largest gap | sum of gaps |\n|---|---|---|---|")
    for k, s in enumerate(ranked[:6], 1):
        P(f"| {k} | {', '.join(s)} | {max(stats[j]['gap'] for j in s):.1f} | {sum(stats[j]['gap'] for j in s):.1f} |")
    tie = len(ranked) > 1 and round(max(stats[j]["gap"] for j in ranked[0]), 6) == round(max(stats[j]["gap"] for j in ranked[1]), 6) \
        and round(sum(stats[j]["gap"] for j in ranked[0]), 6) == round(sum(stats[j]["gap"] for j in ranked[1]), 6)
    pick = [ANCHOR] + list(ranked[0])
    P(f"\n**Proposed panel (pre-set rule): {', '.join(pick)}**" + (" — tie with rank 2 on both gap criteria; the cost "
                                                                   "tie-break decides." if tie else "."))
    accs = [stats[j]["acc"] for j in pick]
    P(f"Accuracy range of the proposed panel: {min(accs):.1f}–{max(accs):.1f}% (gpt-oss {stats[ANCHOR]['acc']:.1f}%).\n")
    low = [j for j in pick if stats[j]["delta"] < -6 - 1e-9]
    P("**Strength floor (amendment E3-1): " + (f"FAILED: {', '.join(f'{j} ({stats[j]['delta']:+.1f})' for j in low)} "
      "more than 6 points below gpt-oss: stop and report before the pilot.**\n" if low else
      "passed: no selected judge is more than 6 points below gpt-oss.**\n"))
    free = best(list(itertools.combinations(elig, 4)))
    P(f"For information only (NOT the pre-set rule): without the one-per-family limit the closest four would be "
      f"{', '.join(free[0])} (largest gap {max(stats[j]['gap'] for j in free[0]):.1f}).")
    json.dump(dict(set=a.set, stats=stats, proposed=pick, floor_failed=low, ranked=[list(s) for s in ranked[:6]], no_family_limit=list(free[0])),
              open(os.path.join(a.calib, "calibration_summary.json"), "w"), indent=1)
    out = "\n".join(L) + "\n"
    if a.out:
        open(a.out, "w").write(out)
    print(out)


if __name__ == "__main__":
    main()
