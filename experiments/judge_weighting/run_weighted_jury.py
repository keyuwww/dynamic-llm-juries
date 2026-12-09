#!/usr/bin/env python3
"""
Domain strength profiles for judges: weight each judge's vote by how reliable it is in the question's domain.

Every profile is fitted on training conversations only and scored on held-out conversations (5-fold, grouped by
BFF conversation, repeated), so a gain here is not hindsight. Inputs: judge_decisions/results/decisions.parquet.

Methods (binary verdicts; pool = 8 Tinker judges by default):
  best_single          the judge with the highest training agreement, on every response
  majority             unweighted majority vote (ties -> INCORRECT)
  weighted_global      vote weight log(a/(1-a)), a = the judge's overall training accuracy (Nitzan-Paroush weights)
  weighted_domain_m*   same, a = the judge's accuracy in the response's domain, shrunk towards its overall accuracy
                       with m pseudo-responses: a = (k + m * a_all) / (n + m). m = 0 means no shrinkage.
  profile_domain_m*    supervised Dawid-Skene: per judge x domain sensitivity P(says Correct | Correct) and
                       specificity P(says Incorrect | Incorrect), plus the domain's base rate, all shrunk the same way;
                       predict Correct when the posterior log-odds > 0.
  stacked_logistic     reference: logistic regression on the judges' verdicts + domain indicators

  uv run --with scikit-learn --with tabulate python experiments/judge_weighting/run_weighted_jury.py [--cond none|human]
"""
import argparse, json
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.linear_model import LogisticRegression

HERE = Path(__file__).resolve().parent
# Routing pool = the 8 Tinker judges: Jev is a router itself, and Jeff, Laya and CLM give near-constant verdicts that
# act as a difficulty prior rather than judging (all four stay in the decisions table and as single-judge reference bars).
NOT_ROUTED = ["jev", "jeff", "laya", "clm"]
DEC = HERE.parent / "judge_decisions/results/decisions.parquet"
EPS = 1e-3


def kappa(y, v):
    y, v = np.asarray(y, float), np.asarray(v, float)
    pe = y.mean() * v.mean() + (1 - y.mean()) * (1 - v.mean())
    return float(((y == v).mean() - pe) / (1 - pe)) if pe < 1 else np.nan


def logit(p):
    p = np.clip(p, EPS, 1 - EPS)
    return np.log(p / (1 - p))


def shrunk(k, n, prior, m):
    return (k + m * prior) / (n + m) if n + m > 0 else prior


class Fold:
    """Everything a method may learn, computed from the training rows only."""
    def __init__(self, V, y, dom, tr):
        self.V, self.y, self.dom, self.tr = V, y, dom, tr
        Vt, yt, dt = V[tr], y[tr], dom[tr]
        self.agree_all = (Vt == yt[:, None]).mean(0)
        self.sens_all = Vt[yt == 1].mean(0)
        self.spec_all = 1 - Vt[yt == 0].mean(0)
        self.base_all = yt.mean()
        self.stats = {}
        for d in np.unique(dom):
            m = dt == d
            self.stats[d] = dict(n=m.sum(), k=(Vt[m] == yt[m, None]).sum(0),
                                 n1=(yt[m] == 1).sum(), s1=Vt[m][yt[m] == 1].sum(0),
                                 n0=(yt[m] == 0).sum(), s0=(1 - Vt[m][yt[m] == 0]).sum(0))

    def best_single(self, te):
        return self.V[te, self.agree_all.argmax()]

    def majority(self, te):
        return (self.V[te].mean(1) > 0.5).astype(int)

    def weighted(self, te, m=None):
        out = np.zeros(len(te), int)
        for i, r in enumerate(te):
            if m is None:
                a = self.agree_all
            else:
                s = self.stats.get(self.dom[r])
                a = self.agree_all if s is None else shrunk(s["k"], s["n"], self.agree_all, m)
            w = logit(a)
            out[i] = int((w * (2 * self.V[r] - 1)).sum() > 0)
        return out

    def profile(self, te, m):
        out = np.zeros(len(te), int)
        for i, r in enumerate(te):
            s = self.stats.get(self.dom[r])
            if s is None:
                sens, spec, base = self.sens_all, self.spec_all, self.base_all
            else:
                sens = shrunk(s["s1"], s["n1"], self.sens_all, m)
                spec = shrunk(s["s0"], s["n0"], self.spec_all, m)
                base = shrunk(s["n1"], s["n"], self.base_all, m)
            sens, spec = np.clip(sens, EPS, 1 - EPS), np.clip(spec, EPS, 1 - EPS)
            v = self.V[r]
            llr = np.where(v == 1, np.log(sens / (1 - spec)), np.log((1 - sens) / spec)).sum()
            out[i] = int(logit(base) + llr > 0)
        return out


def stacked(V, dom, y, tr, te):
    D = pd.get_dummies(pd.Series(dom), dtype=float).values
    X = np.hstack([V, D])
    return LogisticRegression(C=1.0, max_iter=2000).fit(X[tr], y[tr]).predict(X[te])


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--cond", default="none", choices=["none", "human"])
    ap.add_argument("--pool", default="tinker", choices=["tinker", "all"])
    ap.add_argument("--repeats", type=int, default=20)
    ap.add_argument("--folds", type=int, default=5)
    ap.add_argument("--shrink", default="0,5,20,50", help="pseudo-response counts m to try")
    ap.add_argument("--boot", type=int, default=2000)
    a = ap.parse_args()
    shrinks = [int(x) for x in a.shrink.split(",")]

    dec = pd.read_parquet(DEC)
    dec = dec[dec.condition == a.cond]
    if a.pool == "tinker":
        dec = dec[dec.judge_source == "tinker"]
    dec = dec[~dec.judge.isin(NOT_ROUTED)]
    V_df = dec.pivot_table(index="item_id", columns="judge", values="verdict").dropna()
    judges = list(V_df.columns)
    info = dec.drop_duplicates("item_id").set_index("item_id").loc[V_df.index]
    V, y = V_df.values.astype(int), info.human.values.astype(int)
    dom, conv = info.primary_domain.values, info.uid.values
    convs = np.unique(conv)

    methods = ["best_single", "majority", "weighted_global"] + [f"weighted_domain_m{m}" for m in shrinks] \
        + [f"profile_domain_m{m}" for m in shrinks] + ["stacked_logistic"]
    preds = {k: [] for k in methods}
    for rep in range(a.repeats):
        rng = np.random.default_rng(rep)
        fold = dict(zip(rng.permutation(convs), np.arange(len(convs)) % a.folds))
        f = np.array([fold[c] for c in conv])
        P = {k: np.zeros(len(y), int) for k in methods}
        for k in range(a.folds):
            tr, te = np.where(f != k)[0], np.where(f == k)[0]
            F = Fold(V, y, dom, tr)
            P["best_single"][te] = F.best_single(te)
            P["majority"][te] = F.majority(te)
            P["weighted_global"][te] = F.weighted(te)
            for m in shrinks:
                P[f"weighted_domain_m{m}"][te] = F.weighted(te, m)
                P[f"profile_domain_m{m}"][te] = F.profile(te, m)
            P["stacked_logistic"][te] = stacked(V, dom, y, tr, te)
        for k in methods:
            preds[k].append(P[k])

    acc = pd.DataFrame({k: [(p == y).mean() for p in preds[k]] for k in methods})
    kap = pd.DataFrame({k: [kappa(y, p) for p in preds[k]] for k in methods})
    delta = acc.sub(acc.best_single, axis=0)
    # conversation bootstrap on repeat 0 for the CI of (method - best_single)
    rng = np.random.default_rng(0)
    rows_of = [np.where(conv == c)[0] for c in convs]
    corr = {k: (preds[k][0] == y).astype(float) - (preds["best_single"][0] == y) for k in methods}
    boot = {k: [] for k in methods}
    for _ in range(a.boot):
        idx = np.concatenate([rows_of[i] for i in rng.integers(0, len(convs), len(convs))])
        for k in methods:
            boot[k].append(corr[k][idx].mean())

    # descriptive strength profile on all data (what the weights look like)
    prof = []
    for d in sorted(np.unique(dom)):
        m = dom == d
        row = {"domain": d, "n": int(m.sum()), "share_correct": round(y[m].mean(), 3)}
        for j, name in enumerate(judges):
            row[name] = round(float((V[m, j] == y[m]).mean()), 3)
        prof.append(row)
    prof = pd.DataFrame(prof)

    out = HERE / "results" / f"{a.cond}_{a.pool}"
    out.mkdir(parents=True, exist_ok=True)
    L = [f"# Domain strength profiles for judge votes — condition `{a.cond}`, pool `{a.pool}`", "",
         f"{len(y)} unanimous-label BFF responses, {len(convs)} conversations, judges: {', '.join(judges)}. "
         f"Profiles fitted on training conversations only; {a.repeats}× {a.folds}-fold CV grouped by conversation.", "",
         "| Method | Accuracy (mean ± sd) | Cohen's κ | Δ vs best single | 95% CI of Δ | Repeats beating best single |",
         "|---|---|---|---|---|---|"]
    for k in methods:
        lo, hi = np.percentile(boot[k], [2.5, 97.5])
        L.append(f"| {k} | {acc[k].mean():.3f} ± {acc[k].std():.3f} | {kap[k].mean():.3f} | {delta[k].mean():+.3f} | "
                 f"[{lo:+.3f}, {hi:+.3f}] | {(delta[k] > 0).mean():.0%} |")
    L += ["", "`m` = pseudo-responses of shrinkage towards the judge's overall rate (m = 0: raw domain rates).", "",
          "## Strength profile: agreement by domain (all data, descriptive)", "", prof.to_markdown(index=False)]
    (out / "summary.md").write_text("\n".join(L))
    json.dump(dict(acc=acc.mean().to_dict(), kappa=kap.mean().to_dict(), delta=delta.mean().to_dict(),
                   ci={k: list(np.percentile(boot[k], [2.5, 97.5])) for k in methods}),
              (out / "metrics.json").open("w"), indent=2)
    print("\n".join(L[:len(methods) + 6]))


if __name__ == "__main__":
    main()
