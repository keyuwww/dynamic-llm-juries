#!/usr/bin/env python
"""Score round 0 (gate) and the debate conditions.

  python score.py --r0 runs/full --gate                 # headroom check after round 0 only
  python score.py --r0 runs/full --debate runs/debate   # full results table + flip matrix

Round 0 = <judge>__solvejudge.jsonl (one greedy call: own solution, MY ANSWER, A/B verdict).
certified[j, pair] = judge's own answer == official key (answer_key.jsonl). Symbolic-LaTeX keys: None (unknown).
Competence weight (predicted) = P(own answer string) = exp(ans_logprob_sum), floor 0.01 if no answer.
Oracle weight = 1 if certified else 0.01 (unknown -> 1).
Final verdict of a weighted vote: sign(sum_j w_j * (+1 if A, -1 if B)); a zero score falls back to the equal
majority, then to the best single judge, then to A.
Conditions:
  B1 best single judge (round 0; chosen in-sample: optimistic)   B2 majority of round 0 (tie -> best judge)
  B3 competence-weighted round 0, no debate                       B3o oracle-weighted round 0, no debate
  B4 plain debate, equal vote                                     D1 evidence debate, equal vote
  D2 evidence debate, competence-weighted                         D3 evidence debate, oracle-weighted
Debate only changes split pairs; other pairs keep their round-0 votes.
"""
import argparse
import json
import math
import os
import sys
from collections import Counter, defaultdict

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import jb_common as C  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
JUDGES = list(C.MODELS)
RNG = np.random.default_rng(0)
N_BOOT = 2000


def jl(p):
    return [json.loads(l) for l in open(p)]


def is_symbolic(k):
    return (C.family(k["source"]) == "livebench-math" and len(k["key"]) > 1
            and not k["key"].lstrip("-").replace(".", "").isdigit())


def mcnemar(ok_x, ok_y):
    """Exact two-sided McNemar test. b = x right & y wrong, c = x wrong & y right."""
    b = int(np.sum(ok_x & ~ok_y))
    c = int(np.sum(~ok_x & ok_y))
    n = b + c
    if n == 0:
        return b, c, 1.0
    k = min(b, c)
    p = 2 * sum(math.comb(n, i) for i in range(k + 1)) / 2 ** n
    return b, c, min(1.0, p)


def kappa(pred, g):
    pred, g = np.asarray(pred), np.asarray(g)
    po = np.mean(pred == g)
    pe = np.mean(pred == 1) * np.mean(g == 1) + np.mean(pred == 0) * np.mean(g == 0)
    return (po - pe) / (1 - pe) if pe < 1 else float("nan")


def majority(votes):
    s = sum(1 if v == 1 else -1 for v in votes if v is not None)
    return None if s == 0 else int(s > 0)


def weighted(votes, w):
    s = sum(wi * (1 if v == 1 else -1) for v, wi in zip(votes, w) if v is not None)
    return None if abs(s) < 1e-12 else int(s > 0)


def finalize(v, votes, best_idx):
    if v is not None:
        return v
    m = majority(votes)
    if m is not None:
        return m
    if votes[best_idx] is not None:
        return votes[best_idx]
    return 1


def load_round0(r0):
    keys = {k["qid"]: k for k in jl(os.path.join(HERE, "answer_key.jsonl"))}
    pairs, _ = C.load_items()
    pmap = {p["pair_id"]: p for p in pairs}
    R = defaultdict(dict)
    for j in JUDGES:
        for r in jl(os.path.join(r0, f"{j}__solvejudge.jsonl")):
            k = keys[r["qid"]]
            cert = None if is_symbolic(k) else (r.get("own_answer") is not None and r["own_answer"] == k["key"])
            cert_line = None if is_symbolic(k) else (cert and r.get("own_answer_source", "line") == "line")
            lp = r.get("ans_logprob_sum")
            R[r["pair_id"]][j] = dict(verdict=r["verdict"], own=r.get("own_answer"), certified=cert, certified_line=cert_line,
                                      own_src=r.get("own_answer_source", "line" if r.get("own_answer") else None),
                                      w_pred=math.exp(lp) if lp is not None else 0.01,
                                      n_tokens=r["n_tokens"], finish=r["finish_reason"], forced=bool(r.get("forced")))
    pids = sorted(p for p in R if len(R[p]) == len(JUDGES))
    return pids, R, pmap


def categorize(votes, gold):
    right = [v is not None and v == gold for v in votes]
    maj = majority(votes)
    if all(right):
        return "unanimous_correct", right, maj
    if maj == gold:
        return "majority_correct", right, maj
    if not any(right):
        return "all_wrong", right, maj
    return ("minority_correct" if maj is not None else "tie_some_right"), right, maj


def boot(vals, groups):
    vals = np.asarray(vals, float)
    ug, inv = np.unique(groups, return_inverse=True)
    s, n = np.bincount(inv, weights=vals), np.bincount(inv)
    d = RNG.integers(0, len(ug), size=(N_BOOT, len(ug)))
    e = s[d].sum(1) / n[d].sum(1)
    return np.percentile(e, [2.5, 97.5])


def gate(pids, R, pmap, out_lines):
    P = out_lines.append
    groups = np.array([pmap[p]["qid"] for p in pids])
    cats, cb, cb_line = [], [], []
    for p in pids:
        votes = [R[p][j]["verdict"] for j in JUDGES]
        c, right, maj = categorize(votes, pmap[p]["gold"])
        cats.append(c)
        cb.append(maj != pmap[p]["gold"] and any(rt and R[p][j]["certified"] for j, rt in zip(JUDGES, right)))
        cb_line.append(maj != pmap[p]["gold"] and any(rt and R[p][j]["certified_line"] for j, rt in zip(JUDGES, right)))
    n = len(pids)
    P(f"## Round-0 headroom ({n} pairs × 3 judges)\n")
    P("| category | n | % |\n|---|---|---|")
    for c in ["unanimous_correct", "majority_correct", "minority_correct", "tie_some_right", "all_wrong"]:
        P(f"| {c} | {cats.count(c)} | {100 * cats.count(c) / n:.1f} |")
    lo, hi = boot(cb, groups)
    P(f"\n**Competence-backed headroom** (majority wrong or tied, and at least one right judge certified): "
      f"**{100 * np.mean(cb):.1f}%** [{100 * lo:.1f}, {100 * hi:.1f}] ({sum(cb)} pairs). Gate: >= 5%.")
    lo2, hi2 = boot(cb_line, groups)
    P(f"Sensitivity, certified from the `MY ANSWER:` line only (no follow-up answers): "
      f"{100 * np.mean(cb_line):.1f}% [{100 * lo2:.1f}, {100 * hi2:.1f}] ({sum(cb_line)} pairs).")
    split = [p for p in pids if {R[p][j]["verdict"] for j in JUDGES} - {None} == {0, 1}]
    P(f"\nSplit pairs (judges disagree, will be debated): {len(split)} ({100 * len(split) / n:.1f}%)")
    P("\n| judge | acc | acc, not forced | abstain % | cut off (forced) % | certified % | certified, line only % | own answer via follow-up % | median tokens |\n|---|---|---|---|---|---|---|---|---|")
    for j in JUDGES:
        v = [R[p][j] for p in pids]
        nf = [(x, p) for x, p in zip(v, pids) if not x["forced"]]
        P(f"| {j} | {np.mean([x['verdict'] == pmap[p]['gold'] for x, p in zip(v, pids)]):.3f} | "
          f"{np.mean([x['verdict'] == pmap[p]['gold'] for x, p in nf]) if nf else float('nan'):.3f} | "
          f"{100 * np.mean([x['verdict'] is None for x in v]):.1f} | {100 * np.mean([x['finish'] == 'length' for x in v]):.1f} | "
          f"{100 * np.mean([bool(x['certified']) for x in v]):.1f} | {100 * np.mean([bool(x['certified_line']) for x in v]):.1f} | "
          f"{100 * np.mean([x['own_src'] == 'followup' for x in v]):.1f} | {int(np.median([x['n_tokens'] for x in v]))} |")
    return np.mean(cb), split, cats


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--r0", required=True)
    ap.add_argument("--debate")
    ap.add_argument("--gate", action="store_true")
    a = ap.parse_args()
    pids, R, pmap = load_round0(a.r0)
    lines = []
    cb, split, cats = gate(pids, R, pmap, lines)
    if a.gate or not a.debate:
        out = "\n".join(lines)
        open(os.path.join(a.r0, "GATE.md"), "w").write("# Round-0 gate\n\n" + out + "\n")
        print(out)
        return

    gold = np.array([pmap[p]["gold"] for p in pids])
    groups = np.array([pmap[p]["qid"] for p in pids])
    r0v = {p: [R[p][j]["verdict"] for j in JUDGES] for p in pids}
    accs = [np.mean([r0v[p][k] == pmap[p]["gold"] for p in pids]) for k in range(len(JUDGES))]
    best = int(np.argmax(accs))
    wpred = {p: [R[p][j]["w_pred"] for j in JUDGES] for p in pids}
    word = {p: [1.0 if R[p][j]["certified"] in (True, None) else 0.01 for j in JUDGES] for p in pids}

    # final votes per debate condition (after round 2), per pair
    fin = {c: {p: list(r0v[p]) for p in pids} for c in ["evidence", "plain", "self"]}
    rounds = {c: {1: {}, 2: {}} for c in fin}
    dtok = Counter()
    for c in fin:
        for rnd in (1, 2):
            for j in JUDGES:
                path = os.path.join(a.debate, f"{c}_r{rnd}__{j}.jsonl")
                if not os.path.exists(path):
                    continue
                for r in jl(path):
                    rounds[c][rnd].setdefault(r["pair_id"], {})[j] = r
                    dtok[c] += r["n_tokens"]
                    if rnd == 2 or not os.path.exists(os.path.join(a.debate, f"{c}_r2__{j}.jsonl")):
                        fin[c][r["pair_id"]][JUDGES.index(j)] = r["verdict_after"]

    def agg(votes_of, how):
        out = []
        for p in pids:
            v = votes_of[p]
            if how == "equal":
                x = majority(v)
            elif how == "pred":
                x = weighted(v, wpred[p])
            else:
                x = weighted(v, word[p])
            out.append(finalize(x, v, best))
        return np.array(out)

    conds = {
        "B1 best single judge": np.array([finalize(r0v[p][best], r0v[p], best) for p in pids]),
        "B2 majority vote": agg(r0v, "equal"),
        "B3 competence-weighted, no debate": agg(r0v, "pred"),
        "B3o oracle-weighted, no debate": agg(r0v, "oracle"),
        "B4 plain debate": agg(fin["plain"], "equal"),
        "D1 evidence debate, equal vote": agg(fin["evidence"], "equal"),
        "D2 evidence debate, competence-weighted": agg(fin["evidence"], "pred"),
        "D3 evidence debate, oracle-weighted": agg(fin["evidence"], "oracle"),
    }
    if rounds["self"][1]:
        conds["S self-revision, equal vote"] = agg(fin["self"], "equal")
    r0tok = sum(R[p][j]["n_tokens"] for p in pids for j in JUDGES)
    mc = np.array([c == "minority_correct" for c in cats])
    sp = np.array([p in set(split) for p in pids])
    P = lines.append
    P(f"\n## Results ({len(pids)} pairs; best single judge = {JUDGES[best]}, chosen in-sample)\n")
    P(f"Debated (split) pairs: {sp.sum()} ({100 * sp.mean():.1f}%). Minority-correct pairs: {mc.sum()}.\n")
    P("| condition | acc [95% CI] | κ | acc on minority-correct | acc on split | output tokens |\n|---|---|---|---|---|---|")
    for name, pred in conds.items():
        ok = pred == gold
        lo, hi = boot(ok, groups)
        tok = r0tok + (dtok["plain"] if name.startswith("B4") else dtok["evidence"] if name.startswith("D")
                       else dtok["self"] if name.startswith("S ") else 0)
        if name.startswith("B1"):
            tok = sum(R[p][JUDGES[best]]["n_tokens"] for p in pids)
        P(f"| {name} | {100 * ok.mean():.1f} [{100 * lo:.1f}, {100 * hi:.1f}] | {kappa(pred, gold):.3f} | "
          f"{100 * ok[mc].mean() if mc.any() else float('nan'):.1f} | {100 * ok[sp].mean() if sp.any() else float('nan'):.1f} | {tok:,} |")

    P(f"\n### Paired differences (percentage points, 95% bootstrap CI over questions; B1 = {JUDGES[best]} alone)\n")
    P("| comparison | Δ acc | CI | McNemar b (x✓ y✗) / c (x✗ y✓) | exact p |\n|---|---|---|---|---|")
    for x, y in [("D1", "B2"), ("D1", "B1"), ("D1", "B3"), ("B4", "B2"), ("B4", "B1"), ("B4", "B3"), ("D1", "B4"),
                 ("S", "B2"), ("S", "B1"), ("S", "B3"), ("D1", "S"), ("B4", "S"),
                 ("B3", "B2"), ("B3o", "B2"), ("D2", "B2"), ("D3", "B2"), ("D2", "B3"), ("D2", "B1"), ("D3", "D2")]:
        if not any(k.startswith(x + " ") for k in conds) or not any(k.startswith(y + " ") for k in conds):
            continue
        kx = next(k for k in conds if k.startswith(x + " "))
        ky = next(k for k in conds if k.startswith(y + " "))
        d = (conds[kx] == gold).astype(float) - (conds[ky] == gold).astype(float)
        lo, hi = boot(d, groups)
        b_, c_, pv = mcnemar(conds[kx] == gold, conds[ky] == gold)
        P(f"| {x} − {y} | {100 * d.mean():+.1f} | [{100 * lo:+.1f}, {100 * hi:+.1f}] | {b_} / {c_} | {pv:.3g} |")

    # flip matrix: verdict changes per judge, split by whether the judge that changed had solved the question
    P("\n### Verdict changes on split pairs (per judge-pair; 'solved' = own answer matched the key)\n")
    P("| condition | step | changes | wrong→right (solved / not solved) | right→wrong (solved / not solved) | "
      "other (to/from no verdict) | wrong→right toward a solved judge | right→wrong toward a solved judge |\n|---|---|---|---|---|---|---|---|")
    for c in ["evidence", "plain", "self"]:
        if not rounds[c][1]:
            continue
        steps = [("r0→r1", lambda p, k, j: r0v[p][k], lambda p, k, j: rounds[c][1].get(p, {}).get(j, {}).get("verdict_after", r0v[p][k])),
                 ("r1→r2", lambda p, k, j: rounds[c][1].get(p, {}).get(j, {}).get("verdict_after", r0v[p][k]),
                  lambda p, k, j: rounds[c][2].get(p, {}).get(j, {}).get("verdict_after",
                                  rounds[c][1].get(p, {}).get(j, {}).get("verdict_after", r0v[p][k]))),
                 ("r0→final", lambda p, k, j: r0v[p][k], lambda p, k, j: fin[c][p][k])]
        for sname, fb, fe in steps:
            f = Counter()
            for p in split:
                g = pmap[p]["gold"]
                for k, j in enumerate(JUDGES):
                    b, e = fb(p, k, j), fe(p, k, j)
                    if b == e:
                        continue
                    f["n"] += 1
                    sol = "s" if R[p][j]["certified"] else "u"
                    toward = [jj for kk, jj in enumerate(JUDGES) if kk != k and r0v[p][kk] == e]
                    if b is not None and e is not None and b != g and e == g:
                        f["w2r_" + sol] += 1
                        f["w2r_tc"] += int(any(R[p][jj]["certified"] for jj in toward))
                    elif b is not None and e is not None and b == g and e != g:
                        f["r2w_" + sol] += 1
                        f["r2w_tc"] += int(any(R[p][jj]["certified"] for jj in toward))
                    else:
                        f["other"] += 1
            P(f"| {c} | {sname} | {f['n']} | {f['w2r_s'] + f['w2r_u']} ({f['w2r_s']} / {f['w2r_u']}) | "
              f"{f['r2w_s'] + f['r2w_u']} ({f['r2w_s']} / {f['r2w_u']}) | {f['other']} | {f['w2r_tc']} | {f['r2w_tc']} |")

    def state(c, r, p):
        v = list(r0v[p])
        for rr in range(1, r + 1):
            for kk, j in enumerate(JUDGES):
                x = rounds[c][rr].get(p, {}).get(j)
                if x is not None:
                    v[kk] = x["verdict_after"]
        return v

    # ---- round 1 vs round 2 ----
    P("\n### Round 1 vs round 2 (equal vote; does the second round help or cause more caving?)\n")
    P("| condition | acc after r1 | acc after r2 | Δ r2 − r1 [CI] | McNemar b (r2✓ r1✗) / c (r2✗ r1✓), p | acc on minority-correct r1 → r2 | "
      "r1→r2 changes: wrong→right / right→wrong | judge agreement on split r0 → r1 → r2 | mean judge acc on split r0 → r1 → r2 |"
      "\n|---|---|---|---|---|---|---|---|---|")
    sp_list = list(split)
    for c, label in [("evidence", "D1 evidence"), ("plain", "B4 plain"), ("self", "S self-revision")]:
        if not rounds[c][1] or not rounds[c][2]:
            P(f"| {label} | {'run' if rounds[c][1] else 'not run'} | {'run' if rounds[c][2] else 'not run'} | | | | | | |")
            continue
        s1 = {p: state(c, 1, p) for p in pids}
        s2 = {p: state(c, 2, p) for p in pids}
        a1, a2 = agg(s1, "equal") == gold, agg(s2, "equal") == gold
        d = a2.astype(float) - a1.astype(float)
        lo, hi = boot(d, groups)
        b_, c_, pv = mcnemar(a2, a1)
        w2r = sum(s1[p][kk] != s2[p][kk] and s1[p][kk] is not None and s1[p][kk] != pmap[p]["gold"] and s2[p][kk] == pmap[p]["gold"]
                  for p in sp_list for kk in range(3))
        r2w = sum(s1[p][kk] != s2[p][kk] and s1[p][kk] == pmap[p]["gold"] and s2[p][kk] is not None
                  for p in sp_list for kk in range(3))

        def ag(st):
            return np.mean([np.mean([st[p][i] == st[p][m] for i in range(3) for m in range(i + 1, 3)]) for p in sp_list])

        def ja(st):
            return np.mean([np.mean([v == pmap[p]["gold"] for v in st[p]]) for p in sp_list])
        P(f"| {label} | {100 * a1.mean():.1f} | {100 * a2.mean():.1f} | {100 * d.mean():+.1f} [{100 * lo:+.1f}, {100 * hi:+.1f}] | "
          f"{b_}/{c_}, p={pv:.3g} | {100 * a1[mc].mean():.1f} → {100 * a2[mc].mean():.1f} | {w2r} / {r2w} | "
          f"{ag(r0v):.2f} → {ag(s1):.2f} → {ag(s2):.2f} | {ja(r0v):.3f} → {ja(s1):.3f} → {ja(s2):.3f} |")

    # ---- oracle gate (upper bound, uses the key) ----
    P("\n### Oracle gate (CPU-only upper bound; uses the answer key)\n")
    P("Rule: block every right→wrong verdict change by a judge that solved the question (own round-0 answer = key); that judge "
      "keeps its round-0 verdict. All other changes stand. Same transcripts (the other judges still saw the unblocked "
      "messages). Shows what a perfect 'who solved it' signal would add on top of the debate. Equal vote.\n")
    P("| condition | after round | acc (debate) | acc oracle-gated [95% CI] | Δ gated − B2 [CI] | McNemar b/c, p (gated vs B2) | "
      "Δ gated − debate | acc on minority-correct (debate → gated) | right→wrong changes blocked |\n|---|---|---|---|---|---|---|---|---|")
    b2ok = conds["B2 majority vote"] == gold
    gated = {}
    for c, label in [("evidence", "D1 evidence"), ("plain", "B4 plain")]:
        for r in (1, 2):
            if not rounds[c][r]:
                P(f"| {label} | {r} | not run | | | | | | |")
                continue
            un, gt = {}, {}
            nb = 0
            for p in pids:
                v = state(c, r, p)
                g = pmap[p]["gold"]
                gv = list(v)
                for kk, j in enumerate(JUDGES):
                    if R[p][j]["certified"] and r0v[p][kk] == g and v[kk] != g:
                        gv[kk] = r0v[p][kk]
                        nb += 1
                un[p], gt[p] = v, gv
            okd, okg = agg(un, "equal") == gold, agg(gt, "equal") == gold
            gated[(c, r)] = okg
            lo1, hi1 = boot(okg, groups)
            d = okg.astype(float) - b2ok.astype(float)
            lo2, hi2 = boot(d, groups)
            b_, c_, pv = mcnemar(okg, b2ok)
            P(f"| {label} | {r} | {100 * okd.mean():.1f} | {100 * okg.mean():.1f} [{100 * lo1:.1f}, {100 * hi1:.1f}] | "
              f"{100 * d.mean():+.1f} [{100 * lo2:+.1f}, {100 * hi2:+.1f}] | {b_}/{c_}, p={pv:.3g} | "
              f"{100 * (okg.mean() - okd.mean()):+.1f} | {100 * okd[mc].mean():.1f} → {100 * okg[mc].mean():.1f} | {nb} |")

    if ("evidence", 2) in gated:
        oo = conds["B3o oracle-weighted, no debate"] == gold
        og = gated[("evidence", 2)]
        d = oo.astype(float) - og.astype(float)
        lo, hi = boot(d, groups)
        b_, c_, pv = mcnemar(oo, og)
        P(f"\n**Both oracle results are upper bounds (they use the key).** B3o, an oracle-weighted vote with no debate "
          f"(w = 1 if the judge solved the question, else 0.01): {100 * oo.mean():.1f}% vs oracle-gated D1 after round 2 "
          f"{100 * og.mean():.1f}%. Δ B3o − gated D1 = {100 * d.mean():+.1f} [{100 * lo:+.1f}, {100 * hi:+.1f}], McNemar "
          f"{b_}/{c_}, p={pv:.3g}. Minority-correct: B3o {100 * oo[mc].mean():.1f}% vs gated D1 {100 * og[mc].mean():.1f}%.")

    # ---- exploratory: round 1 only ----
    P("\n### Round 1 only vs majority vote (**exploratory**: the pre-planned protocol is 2 rounds)\n")
    P("| condition | acc after r1 [95% CI] | Δ − B2 [CI] | McNemar b (x✓ B2✗) / c (x✗ B2✓) | exact p | acc on minority-correct |"
      "\n|---|---|---|---|---|---|")
    for c, label in [("evidence", "D1 evidence"), ("plain", "B4 plain"), ("self", "S self-revision")]:
        if not rounds[c][1]:
            continue
        ok1 = agg({p: state(c, 1, p) for p in pids}, "equal") == gold
        lo1, hi1 = boot(ok1, groups)
        d = ok1.astype(float) - b2ok.astype(float)
        lo2, hi2 = boot(d, groups)
        b_, c_, pv = mcnemar(ok1, b2ok)
        P(f"| {label} | {100 * ok1.mean():.1f} [{100 * lo1:.1f}, {100 * hi1:.1f}] | {100 * d.mean():+.1f} [{100 * lo2:+.1f}, "
          f"{100 * hi2:+.1f}] | {b_} / {c_} | {pv:.3g} | {100 * ok1[mc].mean():.1f} |")

    P("\n### Agreement on split pairs: among judges vs with gold\n")
    P("| state | mean pairwise judge agreement | mean judge accuracy |\n|---|---|---|")

    def agree(vs):
        a_ = [np.mean([v[i] == v[k] for i in range(3) for k in range(i + 1, 3)]) for v in vs]
        return np.mean(a_)
    states_ag = [("round 0", {p: r0v[p] for p in split}), ("evidence, after r2", {p: fin["evidence"][p] for p in split}),
                 ("plain, after r2", {p: fin["plain"][p] for p in split})]
    if rounds["self"][1]:
        states_ag.append(("self-revision, after r2", {p: fin["self"][p] for p in split}))
    for name, vv in states_ag:
        vs = list(vv.values())
        if not vs:
            continue
        ja = np.mean([np.mean([v == pmap[p]["gold"] for v in vv[p]]) for p in vv])
        P(f"| {name} | {agree(vs):.3f} | {ja:.3f} |")
    out = "\n".join(lines)
    open(os.path.join(a.debate, "RESULTS_TABLES.md"), "w").write("# JudgeBench debate: full tables (generated by score.py)\n\n" + out + "\n")
    print(out)


if __name__ == "__main__":
    main()
