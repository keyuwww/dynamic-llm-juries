#!/usr/bin/env python3
"""
Aspect-based judge selection and vote weighting, question by question.

Each BFF question has five 0-3 demand scores s_qa (knowledge, numerical execution, rule application,
information integration, conversation dependence). On the TRAINING conversations only we learn, per judge j:

  c_ja  demand-weighted competence = sum_q s_qa * agree_jq / sum_q s_qa   (questions that demand more of
        aspect a count more towards the judge's competence on a)
  then for a test question:  S_jq = sum_a s_qa * c_ja / sum_a s_qa        (the judge's expected agreement on
        this question's demand mix; questions with all-zero demand fall back to the judge's overall accuracy)

Variants (all cross-validated, grouped by conversation):
  best_single          judge with the highest overall training agreement
  weighted_global      every judge votes with weight logit(overall accuracy)          (reference from before)
  A_aspect_vote        every judge votes with question-specific weight logit(S_jq)
  B_aspect_select      only the judge with the highest S_jq decides
  C_level_vote         per-judge additive level profile: logit p_jq = logit a_j + sum_a [logit a_j(a = s_qa) - logit a_j],
                       level accuracies shrunk towards a_j with m pseudo-responses; every judge votes with logit p_jq
  C_level_select       only the judge with the highest p_jq decides
  C_level_vote_prior   C_level_vote plus an explicit difficulty prior: logit P(answer Correct | demand levels), built the
                       same additive, shrunk way from training labels. Near-constant judges (Laya says Correct on ~91% of
                       responses, CLM on ~4%) act as this prior implicitly once they get per-level weights, so compare
                       pools with and without them against this row.
Question 18 (demand scores do not describe the judged conversation) is excluded.

  uv run --with tabulate python experiments/judge_weighting/run_aspect_weighting.py --cond none|human --pool tinker|all
"""
import argparse, json
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
# Routing pool = the 8 Tinker judges: Jev is a router itself, and Jeff, Laya and CLM give near-constant verdicts that
# act as a difficulty prior rather than judging (all four stay in the decisions table and as single-judge reference bars).
NOT_ROUTED = ["jev", "jeff", "laya", "clm"]
DEC = HERE.parent / "judge_decisions/results/decisions.parquet"
ASPECTS = ["knowledge_0_3", "numerical_execution_0_3", "rule_application_0_3",
           "information_integration_0_3", "conversation_dependence_0_3"]
EPS = 1e-3


def logit(p):
    p = np.clip(p, EPS, 1 - EPS)
    return np.log(p / (1 - p))


def kappa(y, v):
    y, v = np.asarray(y, float), np.asarray(v, float)
    pe = y.mean() * v.mean() + (1 - y.mean()) * (1 - v.mean())
    return float(((y == v).mean() - pe) / (1 - pe)) if pe < 1 else np.nan


def vote(V, W):
    """Weighted vote: Correct when sum_j w_j * (+1 Correct / -1 Incorrect) > 0. W can be per-response."""
    return ((W * (2 * V - 1)).sum(1) > 0).astype(int)


def fit_predict(V, y, S, tr, te, m):
    A = (V == y[:, None]).astype(float)                    # agreement matrix, responses x judges
    a_all = A[tr].mean(0)                                  # overall training accuracy per judge
    best = a_all.argmax()
    # demand-weighted competence c[a, j]
    Str = S[tr]
    c = (Str.T @ A[tr]) / np.maximum(Str.sum(0)[:, None], EPS)
    tot = S[te].sum(1, keepdims=True)
    Sjq = np.where(tot > 0, (S[te] @ c) / np.maximum(tot, EPS), a_all[None, :])
    # level profile: additive log-odds shifts per aspect level, shrunk towards a_j
    lp = np.tile(logit(a_all), (len(te), 1))
    for k in range(S.shape[1]):
        for lv in range(4):
            mtr = Str[:, k] == lv
            acc = (A[tr][mtr].sum(0) + m * a_all) / (mtr.sum() + m)
            mte = S[te][:, k] == lv
            lp[mte] += logit(acc) - logit(a_all)
    p0 = y[tr].mean()
    prior = np.full(len(te), logit(p0))
    for k in range(S.shape[1]):
        for lv in range(4):
            mtr = Str[:, k] == lv
            prior[S[te][:, k] == lv] += logit((y[tr][mtr].sum() + m * p0) / (mtr.sum() + m)) - logit(p0)
    out = {
        "best_single": V[te, best],
        "weighted_global": vote(V[te], logit(a_all)[None, :]),
        "A_aspect_vote": vote(V[te], logit(Sjq)),
        "B_aspect_select": V[te, Sjq.argmax(1)] if len(te) else np.array([]),
        "C_level_vote": vote(V[te], lp),
        "C_level_select": V[te, lp.argmax(1)],
        "C_level_vote_prior": ((lp * (2 * V[te] - 1)).sum(1) + prior > 0).astype(int),
    }
    picks = {"B_aspect_select": Sjq.argmax(1), "C_level_select": lp.argmax(1)}
    return out, picks, c


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--cond", default="none", choices=["none", "human"])
    ap.add_argument("--pool", default="tinker", choices=["tinker", "all"])
    ap.add_argument("--repeats", type=int, default=20)
    ap.add_argument("--folds", type=int, default=5)
    ap.add_argument("--shrink", type=int, default=20, help="pseudo-responses for the level profile")
    ap.add_argument("--boot", type=int, default=2000)
    ap.add_argument("--drop", default="", help="comma list of judges to leave out (ablations)")
    ap.add_argument("--tag", default="", help="suffix for the results folder")
    a = ap.parse_args()

    dec = pd.read_parquet(DEC)
    dec = dec[(dec.condition == a.cond) & dec.comparable_to_question_annotation]
    if a.pool == "tinker":
        dec = dec[dec.judge_source == "tinker"]
    dec = dec[~dec.judge.isin(NOT_ROUTED + [j for j in a.drop.split(",") if j])]
    Vd = dec.pivot_table(index="item_id", columns="judge", values="verdict").dropna()
    judges = list(Vd.columns)
    info = dec.drop_duplicates("item_id").set_index("item_id").loc[Vd.index]
    V, y = Vd.values.astype(int), info.human.values.astype(int)
    S = info[ASPECTS].values.astype(float)
    conv = info.uid.values
    convs = np.unique(conv)

    methods = ["best_single", "weighted_global", "A_aspect_vote", "B_aspect_select", "C_level_vote", "C_level_select", "C_level_vote_prior"]
    preds, share = {k: [] for k in methods}, {k: np.zeros(len(judges)) for k in ["B_aspect_select", "C_level_select"]}
    for rep in range(a.repeats):
        rng = np.random.default_rng(rep)
        fold = dict(zip(rng.permutation(convs), np.arange(len(convs)) % a.folds))
        f = np.array([fold[c] for c in conv])
        P = {k: np.zeros(len(y), int) for k in methods}
        for k in range(a.folds):
            tr, te = np.where(f != k)[0], np.where(f == k)[0]
            out, picks, _ = fit_predict(V, y, S, tr, te, a.shrink)
            for mth, v in out.items():
                P[mth][te] = v
            for mth, p in picks.items():
                share[mth] += np.bincount(p, minlength=len(judges))
        for mth in methods:
            preds[mth].append(P[mth])

    acc = pd.DataFrame({k: [(p == y).mean() for p in preds[k]] for k in methods})
    kap = pd.DataFrame({k: [kappa(y, p) for p in preds[k]] for k in methods})
    delta = acc.sub(acc.best_single, axis=0)
    rng = np.random.default_rng(0)
    rows_of = [np.where(conv == c)[0] for c in convs]
    boot = {k: [] for k in methods}
    corr = {k: (preds[k][0] == y).astype(float) - (preds["best_single"][0] == y) for k in methods}
    for _ in range(a.boot):
        idx = np.concatenate([rows_of[i] for i in rng.integers(0, len(convs), len(convs))])
        for k in methods:
            boot[k].append(corr[k][idx].mean())

    # descriptive competence profile on all data
    _, _, c_all = fit_predict(V, y, S, np.arange(len(y)), np.arange(len(y)), a.shrink)
    prof = pd.DataFrame(c_all.T, index=judges, columns=[x.replace("_0_3", "") for x in ASPECTS]).round(3)
    prof.insert(0, "overall", (V == y[:, None]).mean(0).round(3))
    prof = prof.sort_values("overall", ascending=False)
    prof.loc["spread (max − min)"] = (prof.max() - prof.min()).round(3)

    out = HERE / "results" / f"aspect_{a.cond}_{a.pool}{a.tag}"
    out.mkdir(parents=True, exist_ok=True)
    L = [f"# Aspect-based judge selection and weighting — condition `{a.cond}`, pool `{a.pool}`", "",
         f"{len(y)} unanimous-label BFF responses (question 18 excluded), {len(convs)} conversations, {len(judges)} judges. "
         f"Competences fitted on training conversations only; {a.repeats}× {a.folds}-fold CV grouped by conversation.", "",
         "| Method | Accuracy (mean ± sd) | Cohen's κ | Δ vs best single | 95% CI of Δ | Repeats beating best single |",
         "|---|---|---|---|---|---|"]
    for k in methods:
        lo, hi = np.percentile(boot[k], [2.5, 97.5])
        L.append(f"| {k} | {acc[k].mean():.3f} ± {acc[k].std():.3f} | {kap[k].mean():.3f} | {delta[k].mean():+.3f} | "
                 f"[{lo:+.3f}, {hi:+.3f}] | {(delta[k] > 0).mean():.0%} |")
    L += ["", "## Which judge the selectors pick (share of test questions, all repeats)", "",
          pd.DataFrame({k: v / v.sum() for k, v in share.items()}, index=judges).round(3).to_markdown(), "",
          "## Demand-weighted competence c_ja (all data, descriptive)", "",
          "Agreement with humans, weighting each question by how much it demands of that aspect.", "",
          prof.to_markdown()]
    (out / "summary.md").write_text("\n".join(L))
    json.dump(dict(acc=acc.mean().to_dict(), kappa=kap.mean().to_dict(), delta=delta.mean().to_dict(),
                   ci={k: list(np.percentile(boot[k], [2.5, 97.5])) for k in methods}),
              (out / "metrics.json").open("w"), indent=2)
    print("\n".join(L))


if __name__ == "__main__":
    main()
