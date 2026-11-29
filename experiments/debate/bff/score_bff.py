#!/usr/bin/env python
"""BFF scoring in the pre-registered format (PROGRESS.md: pre-registration v2, 2026-11-22, and amendment 1).

  python score_bff.py --r0 runs/full --debate runs/full/debate --out RESULTS.md

Primary: D1 after 1 round (equal vote) vs majority vote B2, exact two-sided McNemar, alpha 0.05.
Secondary (no multiplicity correction): D1 r1 vs each single judge (amendment 1); D1 r1 vs S r1; D1 r2 vs D1 r1.
Also: kappa vs human labels, 95% bootstrap CIs clustered by question (2,000 resamples, seed 0), verdict-change table by
solved / unsolved judge. Non-split items keep their round-0 verdicts in every condition.
Vote rule (pre-registered): majority of the 3 verdicts; tie (a missing verdict, the other two split) -> best single judge
(gpt-oss-20b); if that is missing too, the remaining verdict; none at all -> INCORRECT.
"""
import argparse
import collections
import json
import math
import os
import random
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import bff_common as B  # noqa: E402
from progress_log import log  # noqa: E402

J = list(B.MODELS)
BEST = B.BEST_SINGLE


def jl(p):
    return [json.loads(l) for l in open(p)] if os.path.exists(p) else []


def vote(vs):
    """vs: dict judge -> 1/0/None."""
    s = sum(1 if vs[j] == 1 else -1 for j in J if vs[j] is not None)
    if s > 0:
        return 1
    if s < 0:
        return 0
    if vs[BEST] is not None and any(vs[j] is not None and vs[j] != vs[BEST] for j in J):
        return vs[BEST]
    p = [vs[j] for j in J if vs[j] is not None]
    return p[0] if p else 0


def load_round0(r0):
    items = B.load_items()
    if os.environ.get("BFF_PILOT"):  # smoke test on the 20 pilot items only
        items = {i: items[i] for i in B.pilot_ids(items)}
    R = {j: {r["item_id"]: r for r in jl(os.path.join(r0, f"{j}__round0.jsonl"))} for j in J}
    G = collections.defaultdict(dict)  # (item, judge) -> grader -> verdict
    for g in J:
        for r in jl(os.path.join(r0, f"grades__by_{g}.jsonl")):
            G[(r["item_id"], r["judge"])][g] = r["verdict"]
    solved = {}
    for i in items:
        for j in J:
            gr = G.get((i, j), {})
            solved[(i, j)] = len(gr) == 2 and all(v == 1 for v in gr.values())
    return items, R, G, solved


def check_complete(items, R, G):
    """Problems that should stop the chain (the round-0/grade batch jobs can exit 0 after a Python error)."""
    probs = []
    for j in J:
        miss = set(items) - set(R[j])
        if miss:
            probs.append(f"round 0 for {j} is missing {len(miss)} of {len(items)} items")
    for g in J:
        need = {(i, j) for j in J if j != g for i, r in R[j].items() if r.get("own_answer")}
        have = {k for k, v in G.items() if g in v}
        if need - have:
            probs.append(f"grader {g} is missing {len(need - have)} of {len(need)} grades")
    return probs


def headroom(items, R, solved):
    out = collections.Counter()
    for i, x in items.items():
        vs = {j: R[j][i]["verdict"] for j in J}
        g = x["gold"]
        right = [j for j in J if vs[j] == g]
        mv = vote(vs)
        maj = sum(vs[j] == g for j in J)
        out["n"] += 1
        out["split"] += all(vs[j] is not None for j in J) and len({vs[j] for j in J}) == 2
        out["mv_wrong_some_right"] += mv != g and len(right) > 0
        out["competence_backed"] += mv != g and any(solved[(i, j)] for j in right)
        out["minority_correct"] += len(right) == 1 and all(vs[j] is not None for j in J)
        out[f"cat_{ {3: 'unanimous', 2: 'majority', 1: 'minority', 0: 'allwrong'}[maj] }"] += 1
    return out


def kappa(pred, gold):
    n = len(gold)
    po = sum(p == g for p, g in zip(pred, gold)) / n
    p1, g1 = sum(pred) / n, sum(gold) / n
    pe = p1 * g1 + (1 - p1) * (1 - g1)
    return (po - pe) / (1 - pe) if pe < 1 else float("nan")


def mcnemar(ok_x, ok_y):
    """Exact two-sided McNemar on paired correctness. Returns (x right & y wrong, x wrong & y right, p)."""
    b = sum(a and not c for a, c in zip(ok_x, ok_y))
    c = sum(c and not a for a, c in zip(ok_x, ok_y))
    n = b + c
    if n == 0:
        return b, c, 1.0
    k = min(b, c)
    p = sum(math.comb(n, i) for i in range(k + 1)) / 2 ** n
    return b, c, min(1.0, 2 * p)


def boot(ids, qid, f, B_=2000, seed=0):
    byq = collections.defaultdict(list)
    for i in ids:
        byq[qid[i]].append(i)
    qs = sorted(byq)
    rng = random.Random(seed)
    vals = []
    for _ in range(B_):
        s = [i for q in (rng.choice(qs) for _ in qs) for i in byq[q]]
        vals.append(f(s))
    vals.sort()
    return vals[int(0.025 * B_)], vals[int(0.975 * B_) - 1]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--r0", default=os.path.join(HERE, "runs", "full"))
    ap.add_argument("--debate", default=os.path.join(HERE, "runs", "full", "debate"))
    ap.add_argument("--out", default=os.path.join(HERE, "RESULTS.md"))
    a = ap.parse_args()
    items, R, G, solved = load_round0(a.r0)
    probs = check_complete(items, R, G)
    assert not probs, "; ".join(probs)
    split = json.load(open(os.path.join(a.r0, "split_items.json")))
    ids = sorted(items)
    gold = {i: items[i]["gold"] for i in ids}
    qid = {i: items[i]["qid"] for i in ids}
    r0v = {i: {j: R[j][i]["verdict"] for j in J} for i in ids}

    def after(cond, rnd):
        """Per-item verdicts of each judge after round rnd of cond (non-split items keep round 0)."""
        st = {i: dict(r0v[i]) for i in ids}
        for k in range(1, rnd + 1):
            for j in J:
                rows = jl(os.path.join(a.debate, f"{cond}_r{k}__{j}.jsonl"))
                got = {r["item_id"] for r in rows}
                assert set(split) <= got, f"{cond} round {k} for {j}: missing {len(set(split) - got)} split items"
                for r in rows:
                    st[r["item_id"]][j] = r["verdict_after"]
        return st

    states = {("r0", 0): {i: dict(r0v[i]) for i in ids}}
    for cond in ["evidence", "self"]:
        for rnd in [1, 2]:
            states[(cond, rnd)] = after(cond, rnd)
    pred = {"B2 majority vote (round 0)": {i: vote(r0v[i]) for i in ids}}
    for j in J:
        pred[f"B1 {j} alone (round 0)"] = {i: (r0v[i][j] if r0v[i][j] is not None else 0) for i in ids}
    pred["D1 evidence debate, 1 round"] = {i: vote(states[("evidence", 1)][i]) for i in ids}
    pred["D1 evidence debate, 2 rounds"] = {i: vote(states[("evidence", 2)][i]) for i in ids}
    pred["S self-revision, 1 round"] = {i: vote(states[("self", 1)][i]) for i in ids}
    pred["S self-revision, 2 rounds"] = {i: vote(states[("self", 2)][i]) for i in ids}
    ok = {k: {i: int(v[i] == gold[i]) for i in ids} for k, v in pred.items()}
    hr = headroom(items, R, solved)
    N = len(ids)
    L = []
    P = L.append
    P("# BFF-Bench confirmation test: results\n")
    dev = os.path.join(HERE, "DEVIATION.md")
    if os.path.exists(dev):  # disclosed deviation: the stop rule failed and the debate was run anyway (PROGRESS.md)
        P(open(dev).read().strip() + "\n")
        P("The original stop-rule record is in `runs/full/RESULTS_stop_rule_record.md`.\n\n---\n")
    P(f"Generated {time.strftime('%Y-%m-%d %H:%M UTC', time.gmtime())} by `score_bff.py` (pre-registration v2 + amendment 1, PROGRESS.md, 2026-11-22). "
      f"Status: **COMPLETED**.\n")
    P(f"- Items: {N} BFF-Bench responses with unanimous human labels ({sum(gold.values())} Correct, {N - sum(gold.values())} Incorrect), "
      f"{len(set(qid.values()))} questions (bootstrap clusters).")
    P(f"- Split items (round-0 verdicts disagree; debate and self-revision run only on these): **{len(split)}** ({100 * len(split) / N:.1f}%).")
    P(f"- Headroom (stop rule): majority wrong or tied and at least one right judge solved the item: **{hr['competence_backed']} "
      f"({100 * hr['competence_backed'] / N:.1f}%)** (threshold 5%). Majority wrong with at least one right judge: {hr['mv_wrong_some_right']} "
      f"({100 * hr['mv_wrong_some_right'] / N:.1f}%). Exactly one judge right (all three verdicts present): {hr['minority_correct']} "
      f"({100 * hr['minority_correct'] / N:.1f}%).\n")

    P("## Primary test (pre-registered)\n")
    d1, b2 = ok["D1 evidence debate, 1 round"], ok["B2 majority vote (round 0)"]
    x, y, p = mcnemar([d1[i] for i in ids], [b2[i] for i in ids])
    x1, y1, p1 = x, y, p
    lo, hi = boot(ids, qid, lambda s: 100 * sum(d1[i] - b2[i] for i in s) / len(s))
    verdict = "significant at α = 0.05" if p < 0.05 else "not significant at α = 0.05"
    P(f"**D1 after 1 round vs majority vote:** {100 * sum(d1.values()) / N:.1f}% vs {100 * sum(b2.values()) / N:.1f}%; "
      f"Δ = {100 * (sum(d1.values()) - sum(b2.values())) / N:+.1f} points [95% CI {lo:+.1f}, {hi:+.1f}]; "
      f"fixed {x} / broken {y}; exact two-sided McNemar p = {p:.3g}: **{verdict}**.\n")

    P("## All conditions\n\n| condition | accuracy [95% CI] | κ vs human labels | accuracy on split items |\n|---|---|---|---|")
    for k, v in ok.items():
        lo, hi = boot(ids, qid, lambda s, v=v: 100 * sum(v[i] for i in s) / len(s))
        sp = 100 * sum(v[i] for i in split) / max(1, len(split))
        P(f"| {k} | {100 * sum(v.values()) / N:.1f} [{lo:.1f}, {hi:.1f}] | {kappa([pred[k][i] for i in ids], [gold[i] for i in ids]):.3f} | {sp:.1f} |")

    P("\n## Secondary comparisons (pre-registered; no multiplicity correction)\n")
    P("| comparison | Δ accuracy [95% CI] | D1 right, other wrong | D1 wrong, other right | exact McNemar p |\n|---|---|---|---|---|")
    pairs = [("D1 evidence debate, 1 round", f"B1 {j} alone (round 0)") for j in J]
    pairs += [("D1 evidence debate, 1 round", "S self-revision, 1 round"), ("D1 evidence debate, 2 rounds", "D1 evidence debate, 1 round")]
    for A_, B_ in pairs:
        u, w = ok[A_], ok[B_]
        x, y, p = mcnemar([u[i] for i in ids], [w[i] for i in ids])
        lo, hi = boot(ids, qid, lambda s: 100 * sum(u[i] - w[i] for i in s) / len(s))
        P(f"| {A_} − {B_} | {100 * (sum(u.values()) - sum(w.values())) / N:+.1f} [{lo:+.1f}, {hi:+.1f}] | {x} | {y} | {p:.3g} |")
    P("\nFirst column of counts = the first-named condition right and the second wrong.\n")

    P("## Round 0\n\n| judge | accuracy | κ | verdicts forced | own answer: line / follow-up / none | solved (both graders CORRECT) |\n|---|---|---|---|---|---|")
    for j in J:
        rr = [R[j][i] for i in ids]
        src = [r.get("own_answer_source") for r in rr]
        P(f"| {j} | {100 * sum(ok[f'B1 {j} alone (round 0)'].values()) / N:.1f} | "
          f"{kappa([pred[f'B1 {j} alone (round 0)'][i] for i in ids], [gold[i] for i in ids]):.3f} | {sum(r['forced'] for r in rr)} | "
          f"{src.count('line')} / {src.count('followup')} / {src.count(None)} | {sum(solved[(i, j)] for i in ids)} ({100 * sum(solved[(i, j)] for i in ids) / N:.0f}%) |")
    both = [v for v in G.values() if len(v) == 2]
    P(f"\nGrader agreement (cross-grading): {sum(len(set(v.values())) == 1 for v in both)} of {len(both)} answers "
      f"({100 * sum(len(set(v.values())) == 1 for v in both) / max(1, len(both)):.0f}%).")
    P(f"\nRound-0 categories (all {N} items): unanimous correct {hr['cat_unanimous']}, majority correct {hr['cat_majority']}, "
      f"one judge right {hr['cat_minority']}, all wrong {hr['cat_allwrong']}.\n")

    P("## Verdict changes by solved / unsolved judge (split items, per judge and item)\n")
    P("| condition | step | changes | wrong→right by solved | wrong→right by unsolved | right→wrong by solved | right→wrong by unsolved |\n|---|---|---|---|---|---|---|")
    for cond, name in [("evidence", "D1 evidence"), ("self", "S self-revision")]:
        for s0, s1, lab in [(("r0", 0), (cond, 1), "round 0 → 1"), ((cond, 1), (cond, 2), "round 1 → 2"), (("r0", 0), (cond, 2), "round 0 → 2")]:
            c = collections.Counter()
            for i in split:
                for j in J:
                    b, e = states[s0][i][j], states[s1][i][j]
                    if b is None or e is None or b == e:
                        continue
                    c["n"] += 1
                    kind = "w2r" if e == gold[i] else "r2w"
                    c[(kind, solved[(i, j)])] += 1
            P(f"| {name} | {lab} | {c['n']} | {c[('w2r', True)]} | {c[('w2r', False)]} | {c[('r2w', True)]} | {c[('r2w', False)]} |")

    P("\n## Debate health\n\n| condition | round | judge | rows | cut off | forced | still no verdict | median tokens |\n|---|---|---|---|---|---|---|---|")
    for cond in ["evidence", "self"]:
        for rnd in [1, 2]:
            for j in J:
                rr = jl(os.path.join(a.debate, f"{cond}_r{rnd}__{j}.jsonl"))
                if rr:
                    P(f"| {cond} | {rnd} | {j} | {len(rr)} | {sum(r['finish_reason'] == 'length' for r in rr)} | {sum(r['forced'] for r in rr)} | "
                      f"{sum(r['verdict_parsed'] is None for r in rr)} | {sorted(r['n_tokens'] for r in rr)[len(rr) // 2]} |")
    P("\n## Limitations noted in advance\n")
    P("- Panel diversity: in the team's Tinker preview our panel's mean pairwise error correlation is 0.48 (top triples 0.22–0.36), "
      "so a lone right judge is relatively rare (amendment 1).")
    P("- \"Solved\" is graded by the two other judges against free-text references; the pilot hand check found 1 clear grader error "
      "and 2 borderline calls in 20, and one wrong reference (item 81d6e210, portfolio price return).")
    P("- Secondary comparisons are not corrected for multiplicity.")
    open(a.out, "w").write("\n".join(L) + "\n")
    if not os.environ.get("BFF_PILOT"):
        log(f"scoring done. Primary: D1 r1 {100 * sum(d1.values()) / N:.1f}% vs majority {100 * sum(b2.values()) / N:.1f}%, "
            f"fixed {x1} / broken {y1}, McNemar p = {p1:.3g}. Full results: bff/RESULTS.md.")
    print("\n".join(L))


if __name__ == "__main__":
    main()
