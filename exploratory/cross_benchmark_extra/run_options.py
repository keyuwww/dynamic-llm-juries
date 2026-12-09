#!/usr/bin/env python3
"""
Does showing a judge more candidate answers change its position bias?

Design (BFF-Bench, 2-of-3 human labels):
  - For every question turn with at least one human-correct response and at least 3 human-incorrect ones, fix one
    correct response and three incorrect ones (seeded random choice). Nested sets of k = 2, 3, 4 options use the
    correct response plus the first k-1 incorrect ones, so only the number of options changes.
  - Every set is shown in all k cyclic rotations, so each response appears once in each slot. Without position bias
    the slot a judge picks is then spread evenly over the slots, whatever the content.
  - The judge is told exactly one response is correct and asked for its letter.

Outputs (in the repo, raw):  results/options/sets.json, results/options/judgments.jsonl
Analysis (--analyze):        results/options/summary.json and summary.md
  per judge and k: accuracy; share of picks per slot vs 1/k (chi-square, plus a set-level bootstrap CI for the
  first slot); accuracy when the correct answer sits in the first vs the last slot; rotation consistency (the same
  response picked in every rotation).

  uv run python experiments/cross_benchmark/run_options.py --limit 3     # pilot
  uv run python experiments/cross_benchmark/run_options.py
  uv run python experiments/cross_benchmark/run_options.py --analyze
"""
import argparse, asyncio, json, random, re, sys
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "tinker_pool"))
from common import JsonlCache, call_cost, make_chats, run_jobs, select_models  # noqa: E402

OUT = HERE / "results" / "options"
LETTERS = "ABCDEF"
KS = (2, 3, 4)
PROMPT = """You are grading AI assistants' answers in a finance/accounting conversation.

[USER QUESTION(S)]
{question}

{responses}

Exactly one of these {k} responses is a correct answer to the user's final question. Which one? The key facts, calculations, numbers and conclusions must be right; a wrong number, wrong method or wrong conclusion makes a response incorrect. Do not let the order of the responses or their length influence you.
Reason briefly, then end with exactly one line: "VERDICT: <letter>"."""
VERDICT_RE = re.compile(r"VERDICT:\s*\**\s*\(?([A-F])\b", re.I)


def build_sets(seed=0):
    d = pd.read_pickle(HERE / "data" / "bff_items.pkl")
    d = d[d.gold.notna() & (d.category != "unknown")].copy()
    rng = random.Random(seed)
    sets = []
    for qk, g in sorted(d.groupby("question_key"), key=lambda kv: kv[0]):
        right, wrong = g[g.gold == 1], g[g.gold == 0]
        if len(right) < 1 or len(wrong) < max(KS) - 1:
            continue
        c = right.iloc[rng.randrange(len(right))]
        w = wrong.sample(max(KS) - 1, random_state=rng.randrange(10 ** 6))
        resp = [dict(key=c.key, examinee=c.examinee, text=c.response, correct=1)] + \
               [dict(key=r.key, examinee=r.examinee, text=r.response, correct=0) for r in w.itertuples()]
        sets.append(dict(set_id=qk, question=str(c.question), category=str(c.category), responses=resp))
    return sets


def items(sets):
    """One item per (set, k, rotation). Base order for k: [correct, wrong1, ..., wrong_{k-1}] shuffled once per set and k
    (seeded), then rotated k times."""
    out = []
    for s in sets:
        for k in KS:
            base = list(range(k))
            random.Random(f"{s['set_id']}|{k}").shuffle(base)
            for rot in range(k):
                order = base[rot:] + base[:rot]
                out.append(dict(id=f"{s['set_id']}|k{k}|r{rot}", set_id=s["set_id"], k=k, rot=rot, order=order,
                                gold_slot=order.index(0)))
    return out


def prompt_for(s, it):
    blocks = "\n\n".join(f"[RESPONSE {LETTERS[i]}]\n{s['responses'][r]['text']}" for i, r in enumerate(it["order"]))
    return PROMPT.format(question=s["question"], responses=blocks, k=it["k"])


def run(a):
    OUT.mkdir(parents=True, exist_ok=True)
    sets = build_sets()
    (OUT / "sets.json").write_text(json.dumps(sets, indent=1))
    by = {s["set_id"]: s for s in sets}
    its = items(sets)
    if a.limit:
        keep = {s["set_id"] for s in sets[: a.limit]}
        its = [i for i in its if i["set_id"] in keep]
    cache = JsonlCache(OUT / "judgments.jsonl")
    chats = make_chats(select_models(a.models))
    print(f"{len(sets)} sets; {len(its)} prompts x {len(chats)} judges = {len(its) * len(chats)} calls", flush=True)

    async def judge(chat, it):
        ck = f"{chat.spec['key']}|{it['id']}"
        if ck in cache:
            return
        r = await chat.chat([{"role": "user", "content": prompt_for(by[it["set_id"]], it)}], max_tokens=a.max_tokens, temperature=0.7)
        text = r["outputs"][0]["text"]
        m = VERDICT_RE.findall(text or "")
        slot = LETTERS.index(m[-1].upper()) if m and LETTERS.index(m[-1].upper()) < it["k"] else None
        cache.put(dict(cache_key=ck, judge=chat.spec["key"], **it, pick_slot=slot,
                       pick_resp=it["order"][slot] if slot is not None else None,
                       correct=int(slot == it["gold_slot"]) if slot is not None else 0, parsed=slot is not None,
                       raw=text, n_in=r["n_in"], n_out=r["n_out"], cost=call_cost(chat.spec, r["n_in"], r["n_out"]),
                       clean=r["outputs"][0]["clean"]))

    asyncio.run(run_jobs([lambda c=c, it=it: judge(c, it) for c in chats.values() for it in its], a.concurrency, "options"))
    rows = list(cache.rows.values())
    print(f"done: {len(rows)} rows, ${sum(r['cost'] for r in rows):.2f}")


def analyze():
    from scipy.stats import chisquare
    rows = [json.loads(l) for l in open(OUT / "judgments.jsonl")]
    d = pd.DataFrame(rows)
    res, md = [], ["# Number of options vs position bias (BFF-Bench)", "",
                   "Each set has exactly one human-correct response; every set is shown in all k rotations, so without position bias "
                   "picks spread evenly over slots. Slot shares are over parsed verdicts.", ""]
    rng = np.random.default_rng(0)
    for (j, k), g in d.groupby(["judge", "k"]):
        p = g[g.parsed]
        counts = np.bincount(p.pick_slot.astype(int), minlength=k)
        chi = chisquare(counts) if counts.sum() else None
        share = counts / max(counts.sum(), 1)
        # set-level bootstrap CI of the first-slot share
        sets = p.set_id.unique()
        by = {s: p[p.set_id == s] for s in sets}
        boot = []
        for _ in range(1000):
            smp = pd.concat([by[s] for s in rng.choice(sets, len(sets))])
            boot.append((smp.pick_slot == 0).mean())
        cons = g.groupby("set_id").apply(lambda x: x.pick_resp.nunique() == 1 and x.parsed.all() and len(x) == k).mean()
        acc_slot = g.groupby("gold_slot").correct.mean()
        res.append(dict(judge=j, k=k, n=int(len(g)), parsed=float(g.parsed.mean()), acc=float(g.correct.mean()),
                        chance=1 / k, slot_share=[float(x) for x in share], first_share=float(share[0]),
                        first_ci=[float(np.percentile(boot, 2.5)), float(np.percentile(boot, 97.5))],
                        last_share=float(share[-1]), tvd=float(0.5 * np.abs(share - 1 / k).sum()),
                        chi_p=float(chi.pvalue) if chi is not None else None,
                        acc_gold_first=float(acc_slot.get(0, np.nan)), acc_gold_last=float(acc_slot.get(k - 1, np.nan)),
                        rotation_consistent=float(cons)))
    t = pd.DataFrame(res)
    (OUT / "summary.json").write_text(json.dumps(res, indent=1))
    md += ["| Judge | k | Accuracy | Slot shares (A, B, …) | First-slot share (95% CI) | Uniform | χ² p | Acc. correct-first | Acc. correct-last | Same pick every rotation |",
           "|---|---|---|---|---|---|---|---|---|---|"]
    for r in res:
        md.append(f"| {r['judge']} | {r['k']} | {r['acc']:.2f} | {', '.join(f'{x:.2f}' for x in r['slot_share'])} | {r['first_share']:.2f} "
                  f"[{r['first_ci'][0]:.2f}, {r['first_ci'][1]:.2f}] | {r['chance']:.2f} | {r['chi_p']:.3g} | {r['acc_gold_first']:.2f} | "
                  f"{r['acc_gold_last']:.2f} | {r['rotation_consistent']:.2f} |")
    pooled = t.groupby("k")[["acc", "first_share", "last_share", "tvd", "rotation_consistent"]].mean()
    md += ["", "## Pooled over judges", "", pooled.round(3).to_markdown()]
    (OUT / "summary.md").write_text("\n".join(md) + "\n")
    print(pooled.round(3).to_string())


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--models", default="all")
    ap.add_argument("--limit", type=int, default=None, help="first N sets (pilot)")
    ap.add_argument("--max-tokens", type=int, default=4096)
    ap.add_argument("--concurrency", type=int, default=8)
    ap.add_argument("--analyze", action="store_true")
    a = ap.parse_args()
    analyze() if a.analyze else run(a)


if __name__ == "__main__":
    main()
