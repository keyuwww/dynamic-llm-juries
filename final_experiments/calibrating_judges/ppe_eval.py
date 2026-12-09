#!/usr/bin/env python
"""Belief rule on PPE (MMLU-Pro, MATH, GPQA), from ppe_belief.py outputs. Cheap judges Qwen3.5-4B / 9B; stronger judge Qwen3.6-35B-A3B (its grades).
Contradiction: the judge's own final answer (one solve per question) matches the candidate's final answer (dataset's parsed_outputs) but the judge
graded it incorrect, or does not match but the judge graded it correct. Matching: multiple choice = same letter; MATH = same answer after
normalisation (strip $, \\boxed, spaces, \\left/\\right, \\! , trailing '.', 'dfrac'->'frac'; numeric compare when both parse as numbers).
A missing own answer or missing candidate answer -> no contradiction call (item treated as consistent).
Accuracy with 20% escalated to the 35B grade (unfinished grades first). Signals: random, "correct"-first rule, judge's own confidence (verdict-word
probability), belief rule. Also the production version (escalate every contradiction, share escalated as it comes).
Pre-registered: belief rule beats BOTH confidence and the "correct"-first rule at 20% with 95% paired bootstrap CIs (over questions) above 0
in at least 4 of the 6 judge x dataset settings."""
import json, re, sys, numpy as np, pandas as pd
D = sys.argv[1] if len(sys.argv) > 1 else "local_results"


def norm(s):
    if s is None: return None
    s = str(s).strip(); m = re.findall(r"\\boxed\{(.*)\}", s); s = m[-1] if m else s
    for a, b in [("\\left", ""), ("\\right", ""), ("\\!", ""), ("dfrac", "frac"), ("tfrac", "frac"), ("$", ""), (" ", ""), ("\\%", ""), ("%", ""), ("^\\circ", ""), ("^{\\circ}", "")]: s = s.replace(a, b)
    s = s.rstrip(".").strip("*").strip()
    try: return f"{float(s.replace(',', '')):.6g}"
    except ValueError: return s.lower()


def letter(s):
    if s is None: return None
    m = re.match(r"\s*\(?\*{0,2}([A-J])\b", str(s).strip()); return m.group(1) if m else None


def load(model):
    G = pd.read_json(f"{D}/ppe_{model}/{model}__ppe_grades.jsonl", lines=True, dtype={"item_id": str, "qid": str}).set_index("item_id")
    try: S = pd.read_json(f"{D}/ppe_{model}/{model}__ppe_solves.jsonl", lines=True, dtype={"qid": str}).set_index("qid")
    except (FileNotFoundError, ValueError): S = None
    return G, S


def esc(trust, ol, oh, fin, tie, rate=0.2):
    n = len(ol); m = int(round(rate * n)); k = np.lexsort((tie, np.where(~fin, -1e9, trust))); e = np.zeros(n, bool); e[k[:m]] = True; return np.where(e, oh, ol).mean()


GS, _ = load("Qwen3.6-35B-A3B")
rows, passes = [], 0
for J in ["Qwen3.5-4B", "Qwen3.5-9B"]:
    G, S = load(J)
    for ds in ["mmlupro", "math", "gpqa"]:
        g = G[G.ds == ds]; it = g.index.values; y = g.label.values.astype(int); fin = g.verdict.notna().values; v = g.verdict.fillna(-1).values
        ol = (v == y).astype(int); sv = GS.reindex(it).verdict.values; oh = (sv == y).astype(int)       # missing 35B grade counts as wrong
        conf = np.nan_to_num(g.verdict_prob.values.astype(float), nan=0.0); q = g.qid.values; n = len(it)
        own = S.reindex(q).final.values
        if ds == "math": a_, b_ = [norm(x) for x in own], [norm(x) for x in g.cand.values]
        else: a_, b_ = [letter(x) for x in own], [letter(x) for x in g.cand.values]
        known = np.array([x is not None and z is not None for x, z in zip(a_, b_)]); same = np.array([x == z for x, z in zip(a_, b_)])
        contra = fin & known & ((v == 1) != same)
        tie = np.random.default_rng(12345).random(n)
        f = {"belief rule": lambda bi: np.mean([esc((~contra).astype(float)[bi] + 0.5 * np.random.default_rng(s).random(n)[bi], ol[bi], oh[bi], fin[bi], tie[bi]) for s in range(20)]),
             "confidence": lambda bi: esc(conf[bi], ol[bi], oh[bi], fin[bi], tie[bi]),
             "correct-first": lambda bi: np.mean([esc((np.where(v == 1, 0, 1) + 0.5 * np.random.default_rng(s).random(n))[bi], ol[bi], oh[bi], fin[bi], tie[bi]) for s in range(20)])}
        al = np.arange(n); e = contra | ~fin
        row = dict(judge=J, ds=ds, n=n, cheap=ol.mean() * 100, strong=oh.mean() * 100, random=(ol.mean() + 0.2 * (oh.mean() - ol.mean())) * 100, **{k: fn(al) * 100 for k, fn in f.items()},
                   own_answer_known=known.mean() * 100, contra_pct=contra.mean() * 100, wrong_when_contra=(1 - ol[contra]).mean() * 100 if contra.any() else np.nan,
                   prod_escalated=e.mean() * 100, prod_acc=np.where(e, oh, ol).mean() * 100)
        gi = {x: np.where(q == x)[0] for x in np.unique(q)}; ug = np.array(list(gi)); rb = np.random.default_rng(7)
        B = [np.concatenate([gi[x] for x in rb.choice(ug, len(ug))]) for _ in range(1000)]
        for base in ["confidence", "correct-first"]:
            d = [(f["belief rule"](bi) - f[base](bi)) * 100 for bi in B]; lo, hi = np.percentile(d, [2.5, 97.5]); row[f"minus_{base}"] = f"{row['belief rule'] - row[base]:+.1f} [{lo:+.1f},{hi:+.1f}]"; row[f"_lo_{base}"] = lo
        passes += (row["_lo_confidence"] > 0) and (row["_lo_correct-first"] > 0); rows.append(row)
R = pd.DataFrame(rows).drop(columns=[c for c in ["_lo_confidence", "_lo_correct-first"]]); pd.set_option("display.width", 300); print(R.round(1).to_string(index=False))
print(f"\nPRE-REGISTERED (belief beats confidence AND correct-first, CIs above 0, in >= 4 of 6): {passes} -> {'PASS' if passes >= 4 else 'FAIL'}")
R.to_csv("results_ppe_belief.csv", index=False)
