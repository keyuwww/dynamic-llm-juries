#!/usr/bin/env python
"""ROUGH PREVIEW (CPU): headroom on BFF from the team's 8-judge Tinker run (condition "none" = no reference).
Different prompts and settings from our pre-registered pipeline; does not change the BFF plan.

  python3 tinker_preview.py > TINKER_PREVIEW_tables.md

Input: ~/experiment/external/tinker_pool_8models_judgments.jsonl (read-only). Gold: VERDICTS unanimous labels, minus fc9858ab (456 items).
Unparsed verdicts: main policy = abstain (as in Step 0); sensitivity = count as INCORRECT (the team's rule).
Majority vote: majority of parsed verdicts; tie or no parsed verdict -> INCORRECT (team rule, Step 0 follow-up).
"""
import collections
import itertools
import json
import math
import os
import random
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import bff_common as B  # noqa: E402

SRC = os.path.join(HERE, "..", "..", "external", "tinker_pool_8models_judgments.jsonl")
FAMILY = {"qwen3.5-4b": "Qwen", "qwen3.5-9b": "Qwen", "qwen3.6-35b-a3b": "Qwen", "gpt-oss-20b": "gpt-oss", "gpt-oss-120b": "gpt-oss",
          "nemotron3-nano-30b": "Nemotron", "nemotron3-super-120b": "Nemotron", "deepseek-v3.1": "DeepSeek"}
FITS_L4 = {"qwen3.5-4b", "qwen3.5-9b", "gpt-oss-20b"}  # confirmed on our L4s; nemotron3-nano-30b unverified (needs quantisation)
OURS = ("qwen3.5-4b", "qwen3.5-9b", "gpt-oss-20b")

items = B.load_items()
V = collections.defaultdict(dict)
mism = 0
for line in open(SRC):
    r = json.loads(line)
    if r["condition"] != "none" or r["item_id"] not in items:
        continue
    v = json.loads(r["votes"]) if isinstance(r["votes"], str) else r["votes"]
    V[r["item_id"]][r["judge"]] = v[0]
    mism += int(r["gold"]) != items[r["item_id"]]["gold"]
J = sorted(FAMILY)
ids = sorted(i for i in items if all(j in V[i] for j in J))
gold = {i: items[i]["gold"] for i in ids}
qid = {i: items[i]["qid"] for i in ids}
N = len(ids)


def ok(j, i, pol):
    v = V[i][j]
    if v is None:
        v = None if pol == "abstain" else 0
    return v


def cats(panel, pol):
    c = collections.Counter()
    for i in ids:
        vs = [ok(j, i, pol) for j in panel]
        p = [v for v in vs if v is not None]
        g = gold[i]
        r = sum(v == g for v in p)
        n = len(p)
        if len(set(p)) > 1:
            c["disagree"] += 1
        if n == 0:
            c["no verdict"] += 1
        elif r == n:
            c["unanimous correct"] += 1
        elif 2 * r > n:
            c["majority correct"] += 1
        elif 2 * r == n:
            c["split (tie, half right)"] += 1
        elif r > 0:
            c["minority correct"] += 1
        else:
            c["all wrong"] += 1
        mv = (1 if sum(p) * 2 > n else 0) if n and sum(p) * 2 != n else 0
        c["mv_ok"] += mv == g
    return c


def acc(j, pol="abstain"):
    """abstain: unparsed counts as wrong; 'unparsed = INCORRECT': unparsed is an INCORRECT verdict (team summary rule)."""
    return sum((ok(j, i, pol) if ok(j, i, pol) is not None else -1) == gold[i] for i in ids) / N


def phi(a, b, pol="abstain"):
    x = [int(ok(a, i, pol) == gold[i]) for i in ids]
    y = [int(ok(b, i, pol) == gold[i]) for i in ids]
    mx, my = sum(x) / N, sum(y) / N
    cov = sum((xi - mx) * (yi - my) for xi, yi in zip(x, y)) / N
    return cov / math.sqrt(mx * (1 - mx) * my * (1 - my))


def boot_ci(panel, pol, key="minority correct", B_=2000):
    """95% CI for a category share, resampling questions (clusters)."""
    byq = collections.defaultdict(list)
    for i in ids:
        byq[qid[i]].append(i)
    qs = sorted(byq)
    per = {}
    for i in ids:
        vs = [ok(j, i, pol) for j in panel]
        p = [v for v in vs if v is not None]
        r = sum(v == gold[i] for v in p)
        per[i] = int(len(p) > 0 and 0 < r and 2 * r < len(p))
    rng = random.Random(0)
    out = []
    for _ in range(B_):
        s = [i for q in (rng.choice(qs) for _ in qs) for i in byq[q]]
        out.append(sum(per[i] for i in s) / len(s))
    out.sort()
    return 100 * out[int(0.025 * B_)], 100 * out[int(0.975 * B_)]


def pct(x):
    return f"{100 * x / N:.1f}"


print(f"# ROUGH PREVIEW: BFF headroom from the team's 8-judge Tinker run (condition 'none')\n")
print(f"Different prompts/settings from our pipeline (one verdict per judge, no solve step). Items: {N} (unanimous labels, "
      f"minus fc9858ab); gold mismatches between the file and VERDICTS: {mism}.\n")
print("## Per judge\n\n| judge | family | fits L4 | accuracy, unparsed = wrong | accuracy, unparsed = INCORRECT (team rule) | unparsed |\n|---|---|---|---|---|---|")
for j in sorted(J, key=lambda j: acc(j, "unparsed = INCORRECT"), reverse=True):
    print(f"| {j} | {FAMILY[j]} | {'✓' if j in FITS_L4 else ''} | {100 * acc(j):.1f} | {100 * acc(j, 'unparsed = INCORRECT'):.1f} | {sum(V[i][j] is None for i in ids)} |")

print("\n## Our panel: Qwen3.5-4B, Qwen3.5-9B, gpt-oss-20b\n")
print("| policy | unanimous correct | majority correct | minority correct [95% CI] | split (tie, half right) | all wrong | no verdict | judges disagree | MV accuracy |\n|---|---|---|---|---|---|---|---|---|")
for pol in ["abstain", "unparsed = INCORRECT"]:
    c = cats(OURS, pol)
    lo, hi = boot_ci(OURS, pol)
    print(f"| {pol} | {pct(c['unanimous correct'])} | {pct(c['majority correct'])} | **{pct(c['minority correct'])}** [{lo:.1f}, {hi:.1f}] | "
          f"{pct(c['split (tie, half right)'])} | {pct(c['all wrong'])} | {pct(c['no verdict'])} | {pct(c['disagree'])} | {pct(c['mv_ok'])} |")
allp = sum(all(V[i][j] is not None for j in OURS) for i in ids)
print(f"\nItems where all three of our judges parsed: {allp} of {N}.")


def table(k, pol="abstain", top=None):
    rows = []
    for panel in itertools.combinations(J, k):
        c = cats(panel, pol)
        best = max(panel, key=lambda j: acc(j, pol))
        pairs = list(itertools.combinations(panel, 2))
        rows.append(dict(panel=panel, mv=100 * c["mv_ok"] / N, best=best, best_acc=100 * acc(best, pol),
                         mino=100 * c["minority correct"] / N, split=100 * c["split (tie, half right)"] / N,
                         dis=100 * c["disagree"] / N, phi=sum(phi(a, b, pol) for a, b in pairs) / len(pairs),
                         fam=len({FAMILY[j] for j in panel}), fits=all(j in FITS_L4 for j in panel)))
    rows.sort(key=lambda r: -r["mino"])
    print(f"\n## All {len(rows)} {k}-judge panels (policy: {pol}), sorted by minority-correct share\n")
    print("| rank | panel | families | fits L4 | MV acc | best judge (acc) | MV − best | minority correct | split | disagree | mean pairwise error corr. |\n|---|---|---|---|---|---|---|---|---|---|---|")
    for n_, r in enumerate(rows[:top] if top else rows, 1):
        mark = " **(ours)**" if set(r["panel"]) == set(OURS) else ""
        print(f"| {n_} | {', '.join(r['panel'])}{mark} | {r['fam']}{' ✓' if r['fam'] >= 3 else ''} | {'✓' if r['fits'] else ''} | "
              f"{r['mv']:.1f} | {r['best']} ({r['best_acc']:.1f}) | {r['mv'] - r['best_acc']:+.1f} | {r['mino']:.1f} | {r['split']:.1f} | "
              f"{r['dis']:.1f} | {r['phi']:.2f} |")
    return rows


for pol in ["abstain", "unparsed = INCORRECT"]:
    r3 = table(3, pol)
    ours_rank = [n for n, r in enumerate(r3, 1) if set(r["panel"]) == set(OURS)][0]
    print(f"\nOur panel ranks {ours_rank} of {len(r3)} triples on minority-correct share ({pol}).")
    table(5, pol)
