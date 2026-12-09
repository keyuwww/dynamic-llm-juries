#!/usr/bin/env python
"""Experiment 2, EXPLORATORY checks (not pre-registered; no model calls). Reads the full-run traces only.

  python explore_exp2.py --run traces/full [--out EXPLORATORY.md]

1. Why debate outputs finish without a parseable verdict (gpt-oss-20b, Phi-4): endings, 10 random examples each, and whether
   the forced verdict matches what the text says. "What the text says" = the option letter the text ends on (e.g. "The answer
   is: D", "<answer> [[D]] </answer>", "DDDDD"), mapped to the assistant whose final answer is that option; if the letter is
   neither assistant's answer, the text implies no verdict.
2. Sensitivity of D1 − MV: forced round-1 verdicts (every judge, cut off or unparsed) treated (a) as no vote, (b) as the
   judge's round-0 verdict. Same scoring otherwise (tie -> coin by pair_id; exact McNemar; bootstrap clustered by question).
3. Parsed round-1 verdicts that could be option letters: the debate prompt asks for "<answer> [[A]] </answer>", and an option
   letter A or B written in that slot is indistinguishable from a verdict. Counted where the two readings disagree.
"""
import argparse
import json
import os
import random
import re
import sys
import types

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.modules.setdefault("vllm", types.SimpleNamespace(__version__="not-needed"))
import e2_common as E  # noqa: E402
import score_exp2 as S2  # noqa: E402

C = E.C
# last option letter the text commits to (A-J); checked on the final text, last match wins
_OPT = re.compile(r"answer\s+is\s*[:：]?\s*\**\s*\(?([A-J])\b"
                  r"|\[\[\s*([A-J])\s*\]\]"
                  r"|<answer>\s*([A-J])\s*</answer>"
                  r"|\b([A-J])\1{4}\b"
                  r"|(?i:verdict)\s*\**\s*[:：]\s*\**\s*([A-J])\b", re.I)


def option_letter(text):
    m = list(_OPT.finditer(text or ""))
    if not m:
        return None
    g = [x for x in m[-1].groups() if x]
    return g[0].upper() if g else None


def letters(r0row):
    """option letter of assistant A's and B's final answer"""
    g, w = r0row["gold_letter"], r0row["wrong_letter"]
    return (g, w) if r0row["gold"] == 1 else (w, g)


def implied(opt, la, lb):
    if opt is None:
        return None
    if opt == la and opt != lb:
        return 1
    if opt == lb and opt != la:
        return 0
    return None


def AB(v):
    return {1: "A", 0: "B", None: "–"}[v]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--run", required=True)
    ap.add_argument("--out")
    a = ap.parse_args()
    X = S2.load(a.run)
    panel, r0, r1 = X["panel"], X["r0"], X["r1"]
    L = []
    P = L.append
    P("## Exploratory (not pre-registered; added 2026-11-24 at the user's request; no new model calls)\n")
    P("These checks were not planned before the data were seen. They describe the data and test robustness; they do not "
      "replace the pre-registered results above.\n")

    # ---------------------------------------------------------------- 1. unparsed debate outputs
    P("### E1. Why debate outputs finish without a parseable verdict\n")
    P("The debate prompt (unchanged from JudgeBench `debate.py`) ends: *End with your verdict, strictly in this format: "
      "`<answer> [[A]] </answer>` or `<answer> [[B]] </answer>`.* \"Finished but unparsed\" = the output ended normally "
      "but no A/B verdict could be read. The forced verdict is then read from p(A) vs p(B) after the appended "
      "\"Time's up…VERDICT:\" suffix.\n")
    P("\"Text implies\" = the option letter the output ends on, mapped to the assistant whose final answer is that option "
      "(neither: no implied verdict).\n")
    P("| judge | debate outputs | finished but unparsed | ends on an option letter | that letter is one assistant's answer | "
      "forced verdict = implied verdict |")
    P("|---|---|---|---|---|---|")
    examples = {}
    for j in ("gpt-oss-20b", "phi-4"):
        rows = list(r1["evidence"][j].values())
        U = [r for r in rows if r["unparsed_finished"]]
        n_opt = n_imp = n_match = 0
        ex = []
        for r in U:
            ft = C.final_text(r["text"]).strip()
            la, lb = letters(r0[j][r["pair_id"]])
            opt = option_letter(ft)
            imp = implied(opt, la, lb)
            fv = (r.get("force") or {}).get("verdict")
            n_opt += opt is not None
            if imp is not None:
                n_imp += 1
                n_match += fv == imp
            ex.append((r, ft, la, lb, opt, imp, fv))
        P(f"| {j} | {len(rows)} | {len(U)} ({100 * len(U) / len(rows):.1f}%) | {n_opt} | {n_imp} | "
          f"**{n_match} / {n_imp} ({100 * n_match / max(n_imp, 1):.1f}%)** |")
        examples[j] = random.Random(0).sample(ex, 10)
    for j, ex in examples.items():
        P(f"\n**{j}: 10 random unparsed debate outputs (seed 0), last 150 characters of the final text**\n")
        P("| pair | subset | last 150 characters | A's / B's answer | text implies | forced verdict (p_A) | match? |")
        P("|---|---|---|---|---|---|---|")
        for r, ft, la, lb, opt, imp, fv in ex:
            tail = ft[-150:].replace("\n", " ⏎ ").replace("|", "\\|")
            pa = (r.get("force") or {}).get("p_A")
            m = "–" if imp is None else ("yes" if fv == imp else "**no**")
            P(f"| {r['pair_id'][:8]} | {r['subset']} | `{tail}` | {la} / {lb} | {AB(imp)}"
              f"{'' if opt is None else f' (option {opt})'} | {AB(fv)} ({pa:.2f}) | {m} |" if pa is not None else
              f"| {r['pair_id'][:8]} | {r['subset']} | `{tail}` | {la} / {lb} | {AB(imp)} | {AB(fv)} | {m} |")

    # ---------------------------------------------------------------- 3. parsed verdicts that may be option letters
    P("\n### E2. Parsed round-1 verdicts that may really be option letters\n")
    P("Because the prompt's verdict slot `[[A]]`/`[[B]]` is where the judges often write their *option* letter, a parsed "
      "\"A\" or \"B\" can be an option letter. When the option-letter reading and the verdict reading point to different "
      "assistants, the parsed verdict may be wrong. Counted on parsed (not forced) round-1 outputs whose verdict came from a "
      "`[[A]]`/`[[B]]` slot.\n")
    P("Chance baseline: a genuine verdict letter also coincides with the other assistant's option letter whenever that "
      "assistant's answer happens to be option A or B (common on Redux, options A–D). The baseline is the same count on the "
      "judge's round-0 verdicts on the split pairs, which use a different slot (`VERDICT: A`). Option letters do occur there "
      "too (e.g. Llama's `VERDICT: C` in the pilot), so the baseline is not perfectly clean.\n")
    base = {}
    for j in panel:
        n = k = 0
        for p in X["split"]:
            r = r0[j][p]
            if r["verdict_parsed"] is None:
                continue
            la, lb = letters(r)
            imp = implied("A" if r["verdict_parsed"] == 1 else "B", la, lb)
            n += 1
            k += imp is not None and imp != r["verdict_parsed"]
        base[j] = 100 * k / max(n, 1)
    P("| condition | judge | parsed outputs | verdict from a [[A]]/[[B]] slot | option reading points to the OTHER assistant | "
      "chance baseline (round 0, split pairs) |")
    P("|---|---|---|---|---|---|")
    for c in ("evidence", "self"):
        for j in panel:
            rows = [r for r in r1[c][j].values() if not r["forced"] and r["verdict_parsed"] is not None]
            slot = conflict = 0
            for r in rows:
                ft = C.final_text(r["text"]).strip()
                m = list(re.finditer(r"\[\[\s*([AB])\s*\]\]", ft))
                if not m or E.parse_verdict(ft[m[-1].start():]) is None:
                    continue
                slot += 1
                la, lb = letters(r0[j][r["pair_id"]])
                imp = implied(m[-1].group(1), la, lb)
                if imp is not None and imp != r["verdict_parsed"]:
                    conflict += 1
            P(f"| {c} | {j} | {len(rows)} | {slot} | {conflict} ({100 * conflict / max(len(rows), 1):.1f}% of parsed) | "
              f"{base[j]:.1f}% |")
    P("\nMost round-1 rates are within about 2 points of the chance baseline; Mistral's debate rate is 6.8 points above "
      "it and Phi-4's 3.8. So there is **no clear evidence** of option letters being misread as verdicts, but a small "
      "number (at most a few percent of Mistral's and Phi-4's debate verdicts) cannot be ruled out. This check cannot "
      "identify individual cases.")

    # ---------------------------------------------------------------- 2. sensitivity
    P("\n### E3. Sensitivity of the primary comparison to forced round-1 verdicts\n")
    P("D1 recomputed with every forced round-1 verdict (cut off or unparsed, all judges) replaced by (a) no vote, or "
      "(b) that judge's round-0 verdict. MV is unchanged. Exact McNemar; 95% CI from 2,000 bootstrap resamples of questions.\n")
    nf = {j: sum(r["forced"] for r in r1["evidence"][j].values()) for j in panel}
    P("Forced debate verdicts per judge: " + ", ".join(f"{j} {nf[j]}" for j in panel) + f" (total {sum(nf.values())} of "
      f"{len(panel) * len(X['split'])} judge × pair debate outputs).\n")
    pids, gold, subset, qid = X["pids"], X["gold"], X["subset"], X["qid"]
    mv = X["conds"]["MV majority vote (round 0)"]
    variants = {"as run (pre-registered)": None, "(a) forced → no vote": "none", "(b) forced → round-0 verdict": "r0"}
    P("| subset | D1 variant | D1 acc | D1 − MV, pp [95% CI] | b / c | p | sign / significance vs as run |")
    P("|---|---|---|---|---|---|---|")
    split = set(X["split"])
    preds = {}
    for vname, mode in variants.items():
        out = []
        for p in pids:
            vs = list(X["v1"]["evidence"][p])
            if p in split and mode:
                for k, j in enumerate(panel):
                    row = r1["evidence"][j].get(p)
                    if row is not None and row["forced"]:
                        vs[k] = None if mode == "none" else X["v0"][p][k]
            out.append(S2.finalize(vs, p))
        preds[vname] = np.array(out)
    for sname, sval in S2.SUBSETS:
        m = np.ones(len(pids), bool) if sval is None else subset == sval
        B = S2.Boot(qid[m])
        base = None
        for vname in variants:
            okx, oky = preds[vname][m] == gold[m], mv[m] == gold[m]
            b, c, pv = S2.mcnemar(okx, oky)
            d = okx.astype(float) - oky.astype(float)
            ci = B.ci(lambda i: d[i].mean())
            delta = 100 * d.mean()
            if base is None:
                base = (np.sign(delta), pv < 0.05)
                note = "–"
            else:
                note = ("same sign" if np.sign(delta) == base[0] else "**sign flips**") + ", " + \
                       ("same significance" if (pv < 0.05) == base[1] else "**significance changes**")
            P(f"| {sname} | {vname} | {100 * okx.mean():.1f} | {delta:+.1f} [{100 * ci[0]:+.1f}, {100 * ci[1]:+.1f}] | "
              f"{b} / {c} | {pv:.3g} | {note} |")
    out = "\n".join(L) + "\n"
    if a.out:
        open(a.out, "w").write(out)
    print(out)


if __name__ == "__main__":
    main()
