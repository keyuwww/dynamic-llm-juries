#!/usr/bin/env python3
"""
How many judges should a majority-vote jury have? For each odd jury size k, pick the best-agreeing subset of
k judges on the training conversations and score it on held-out conversations (20x 5-fold grouped by
conversation, the same folds as the report's "Best combination of judges"). Also: the in-sample best subset of
each size (hindsight), and which sizes the unrestricted selector picks.

  uv run python experiments/judge_decisions/jury_size.py [--pool all|tinker]
"""
import argparse
from itertools import combinations
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--pool", default="all", choices=["all", "tinker"])
    ap.add_argument("--repeats", type=int, default=20)
    ap.add_argument("--folds", type=int, default=5)
    a = ap.parse_args()
    dec = pd.read_parquet(HERE / "results/decisions.parquet")
    if a.pool == "tinker":
        dec = dec[dec.judge_source == "tinker"]
    L = [f"# Jury size for majority-vote combinations — pool `{a.pool}`", ""]
    for cond in ["none", "human"]:
        d = dec[dec.condition == cond]
        V = d.pivot_table(index="item_id", columns="judge", values="verdict").dropna()
        judges = list(V.columns)
        info = d.drop_duplicates("item_id").set_index("item_id").loc[V.index]
        y, conv = info.human.values.astype(int), info.uid.values
        Vm = V.values.astype(int)
        subs = [c for r in range(1, len(judges) + 1, 2) for c in combinations(range(len(judges)), r)]
        S = np.zeros((len(subs), len(judges)), int)
        for i, c in enumerate(subs):
            S[i, list(c)] = 1
        size = S.sum(1)
        H = ((((Vm @ S.T) * 2) > size).astype(int) == y[:, None]).astype(float)   # responses x subsets
        sizes = sorted(set(size))
        convs = np.unique(conv)

        def pick(rows, allowed, member):
            acc = H[rows][:, allowed].mean(0)
            order = np.lexsort((-(S[allowed] @ member), size[allowed], -acc))
            return allowed[order[0]]

        cv = {k: [] for k in sizes + ["any"]}
        chosen = []
        for rep in range(a.repeats):
            rng = np.random.default_rng(rep)
            fold = dict(zip(rng.permutation(convs), np.arange(len(convs)) % a.folds))
            f = np.array([fold[c] for c in conv])
            hit = {k: np.zeros(len(y)) for k in cv}
            for k in range(a.folds):
                tr, te = np.where(f != k)[0], np.where(f == k)[0]
                member = (Vm[tr] == y[tr, None]).mean(0)
                for s in sizes:
                    best = pick(tr, np.where(size == s)[0], member)
                    hit[s][te] = H[te, best]
                best = pick(tr, np.arange(len(subs)), member)
                hit["any"][te] = H[te, best]
                chosen.append(int(size[best]))
            for k in cv:
                cv[k].append(hit[k].mean())
        rows = []
        for s in sizes:
            ins = np.where(size == s)[0][H[:, size == s].mean(0).argmax()]
            rows.append(dict(size=s, n_subsets=int((size == s).sum()), cv_acc=round(np.mean(cv[s]), 3),
                             cv_sd=round(np.std(cv[s]), 3), insample_best=round(H[:, ins].mean(), 3),
                             insample_members=" + ".join(judges[j] for j in subs[ins]),
                             picked_by_free_selector=f"{chosen.count(s)}/{len(chosen)}"))
        t = pd.DataFrame(rows)
        L += [f"## Condition `{cond}` ({len(y)} responses, {len(judges)} judges)", "", t.to_markdown(index=False), "",
              f"Unrestricted selector (any odd size): CV accuracy {np.mean(cv['any']):.3f}.", ""]
    out = HERE / "results" / f"jury_size_{a.pool}.md"
    out.write_text("\n".join(L))
    print("\n".join(L))


if __name__ == "__main__":
    main()
