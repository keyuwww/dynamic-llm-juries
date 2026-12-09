#!/usr/bin/env python3
"""
Exp: can the BFF qualitative annotations route each judged item to the judge most likely to agree with humans?

Inputs (all already on disk, no API calls):
  - per-item judge probabilities from Exp 1: experiments/jev_bff/{jev,clm,jeff,laya}_bff_results/items.csv
  - optional 8-judge Tinker pool: experiments/tinker_pool/bff_results/judgments.jsonl (git-ignored; added
    automatically when present)
  - question annotations + response features: experiments/bff_annotation/final/tables/*.parquet

Target per (item, judge): agree = 1 if the judge's verdict equals the unanimous human label.
A judge's verdict is p >= t_j, with t_j tuned on the training fold (so CLM's low-scale probabilities are
not penalised by a fixed 0.5 cut).

Routers are chosen BEFORE any judge is called (features = question annotation + candidate response
surface features + examinee model). Post-call references (majority vote, stacking) need every judge.

Evaluation: grouped K-fold by BFF conversation (both turns stay together), repeated with different
seeds, plus the release's fixed train+calibration -> test split.

  uv run --no-project --with pandas --with scikit-learn --with pyarrow \
      python experiments/judge_router/run_judge_router.py [--cond noref|ref] [--judges jev,clm,...]
"""
import argparse, json
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import cohen_kappa_score, roc_auc_score
from sklearn.preprocessing import StandardScaler

EXP = Path(__file__).resolve().parents[1]
TABLES = EXP / "bff_annotation/final/tables"
LOCAL_JUDGES = ["jev", "clm", "jeff", "laya"]
DEMAND = ["knowledge_0_3", "numerical_execution_0_3", "rule_application_0_3",
          "information_integration_0_3", "conversation_dependence_0_3"]
TINKER_COND = {"noref": "none", "ref": "human"}


# ----------------------------------------------------------------------------- data
def load_judges(cond, wanted):
    """Wide table: one row per item id, column p_<judge> per judge, plus human/examinee."""
    frames = {}
    for j in LOCAL_JUDGES:
        f = EXP / f"jev_bff/{j}_bff_results/items.csv"
        if f.exists():
            d = pd.read_csv(f)
            frames[j] = d[d.cond == cond][["id", "examinee", "human", "p"]]
    # prefer the full rerun with a 4096-token output limit; the original 1024-token run cut many judges off mid-reasoning
    tk = next((p for p in [EXP / "tinker_pool/bff_results_max4096/judgments.jsonl", EXP / "tinker_pool/bff_results/judgments.jsonl"]
               if p.exists()), EXP / "tinker_pool/bff_results/judgments.jsonl")
    if tk.exists():
        rows = [json.loads(l) for l in tk.open()]
        d = pd.DataFrame([r for r in rows if r["condition"] == TINKER_COND[cond]])
        d["p"] = d.vote_share.fillna(0.0)  # unparseable -> INCORRECT, as in judges_summary.md
        for j, g in d.groupby("judge"):
            frames[j] = g.rename(columns={"item_id": "id", "gold": "human"})[["id", "examinee", "human", "p"]]
    if wanted:
        frames = {j: frames[j] for j in wanted}
    judges = sorted(frames)
    wide = None
    for j in judges:
        f = frames[j].drop_duplicates("id").rename(columns={"p": f"p_{j}"})
        wide = f if wide is None else wide.merge(f[["id", f"p_{j}"]], on="id")
    return wide, judges


def load_features(wide):
    resp = pd.read_parquet(TABLES / "responses_with_human_outcomes.parquet")
    q = pd.read_parquet(TABLES / "questions_annotated.parquet")
    resp["id"] = resp.cid + "-t" + resp.turn.astype(str)
    r = resp[["id", "model", "uid", "turn", "proposed_split", "primary_domain", "task_tags", "question_key",
              "response_word_count", "response_newline_count", "response_pipe_character_present",
              "response_dollar_or_math_delimiter_present", "comparable_to_question_annotation"] + DEMAND
             + ["overall_difficulty_1_5"]]
    r = r.merge(q[["question_key", "quality_flags", "annotation_confidence"]], on="question_key", how="left")
    d = wide.merge(r, left_on=["id", "examinee"], right_on=["id", "model"], how="inner")
    d = d[d.comparable_to_question_annotation].reset_index(drop=True)  # drop the q18 source mismatch
    return d


def design(d):
    """Pre-call features: question annotation + response surface + examinee identity."""
    X = d[DEMAND + ["turn"]].astype(float).copy()
    X["log_words"] = np.log1p(d.response_word_count)
    X["log_newlines"] = np.log1p(d.response_newline_count)
    X["has_table"] = d.response_pipe_character_present.astype(float)
    X["has_math"] = d.response_dollar_or_math_delimiter_present.astype(float)
    X["n_flags"] = d.quality_flags.apply(len).astype(float)
    X["low_conf_annot"] = (d.annotation_confidence != "high").astype(float)
    for tag in sorted({t for ts in d.task_tags for t in ts}):
        X[f"task_{tag}"] = d.task_tags.apply(lambda ts, t=tag: float(t in ts))
    X = pd.concat([X, pd.get_dummies(d.primary_domain, prefix="dom", dtype=float),
                   pd.get_dummies(d.examinee, prefix="ex", dtype=float)], axis=1)
    return X


# ----------------------------------------------------------------------------- per-fold machinery
def tune_thresholds(d, judges, idx):
    t = {}
    y = d.human.values[idx]
    for j in judges:
        p = d[f"p_{j}"].values[idx]
        cands = np.unique(np.r_[0.5, p])
        t[j] = max(cands, key=lambda c: ((p >= c) == y).mean())
    return t


def agree_matrix(d, judges, t):
    return np.column_stack([((d[f"p_{j}"].values >= t[j]).astype(int) == d.human.values) for j in judges]).astype(int)


def lookup_router(key, A, tr, te, min_n=12):
    """Per-group best judge on train; fall back to the global best judge for thin groups."""
    best = A[tr].mean(0).argmax()
    pick = np.full(len(te), best)
    ktr = key[tr]
    for g in np.unique(key[te]):
        m = ktr == g
        if m.sum() >= min_n:
            pick[key[te] == g] = A[tr][m].mean(0).argmax()
    return pick


def lr_router(X, A, tr, te, C):
    """One regularised logistic model per judge for P(agree | features); route to the argmax."""
    sc = StandardScaler().fit(X[tr])
    Xtr, Xte = sc.transform(X[tr]), sc.transform(X[te])
    P = np.zeros((len(te), A.shape[1]))
    for k in range(A.shape[1]):
        y = A[tr, k]
        if y.min() == y.max():
            P[:, k] = y[0]
            continue
        P[:, k] = LogisticRegression(C=C, max_iter=2000).fit(Xtr, y).predict_proba(Xte)[:, 1]
    return P.argmax(1), P


def run_fold(d, X, Xdem, judges, tr, te, C):
    t = tune_thresholds(d, judges, tr)
    A = agree_matrix(d, judges, t)
    V = np.column_stack([(d[f"p_{j}"].values >= t[j]).astype(int) for j in judges])  # verdicts
    best = A[tr].mean(0).argmax()
    picks = {
        "best_single": np.full(len(te), best),
        "lookup_band": lookup_router(d.overall_difficulty_1_5.values, A, tr, te),
        "lookup_domain": lookup_router(d.primary_domain.values, A, tr, te),
        "lookup_examinee": lookup_router(d.examinee.values, A, tr, te),
    }
    picks["lr_demand_only"], _ = lr_router(Xdem, A, tr, te, C)
    picks["lr_all_features"], P = lr_router(X, A, tr, te, C)
    out = {k: V[te, :][np.arange(len(te)), v] for k, v in picks.items()}
    # post-call references (every judge is called)
    out["post_majority_vote"] = (V[te].mean(1) > 0.5).astype(int)
    sc = StandardScaler().fit(d[[f"p_{j}" for j in judges]].values[tr])
    stack = LogisticRegression(C=1.0, max_iter=2000).fit(sc.transform(d[[f"p_{j}" for j in judges]].values[tr]),
                                                          d.human.values[tr])
    out["post_stacked_probs"] = stack.predict(sc.transform(d[[f"p_{j}" for j in judges]].values[te]))
    out["oracle"] = np.where(A[te].any(1), d.human.values[te], V[te, best])
    auc = {}
    for k, j in enumerate(judges):
        y = A[te, k]
        auc[j] = roc_auc_score(y, P[:, k]) if 0 < y.mean() < 1 else np.nan
    return out, {k: v for k, v in picks.items()}, A[te], auc, best


def group_folds(groups, k, seed):
    rng = np.random.default_rng(seed)
    ug = rng.permutation(np.unique(groups))
    fold_of = {g: i % k for i, g in enumerate(ug)}
    f = np.array([fold_of[g] for g in groups])
    return [(np.where(f != i)[0], np.where(f == i)[0]) for i in range(k)]


def score(y, v):
    return dict(acc=float((y == v).mean()), kappa=float(cohen_kappa_score(y, v)))


# ----------------------------------------------------------------------------- main
def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--cond", default="noref", choices=["noref", "ref"])
    ap.add_argument("--judges", default="", help="comma list; default = every judge found on disk")
    ap.add_argument("--folds", type=int, default=5)
    ap.add_argument("--repeats", type=int, default=20)
    ap.add_argument("--C", type=float, default=0.3, help="inverse L2 strength for the LR routers")
    ap.add_argument("--boot", type=int, default=2000)
    ap.add_argument("--out", default=str(Path(__file__).resolve().parent / "results"))
    a = ap.parse_args()
    out = Path(a.out) / a.cond
    out.mkdir(parents=True, exist_ok=True)

    wide, judges = load_judges(a.cond, [j for j in a.judges.split(",") if j])
    if not a.judges:  # routing pool = 8 Tinker judges: Jev is a router itself; Jeff, Laya, CLM are near-constant
        judges = [j for j in judges if j not in ("jev", "jeff", "laya", "clm")]
        wide = wide.drop(columns=[c for c in wide.columns if c in ("p_jev", "p_jeff", "p_laya", "p_clm")])
    d = load_features(wide)
    X = design(d).values
    Xdem = d[DEMAND + ["turn"]].astype(float).values
    y = d.human.values
    groups = d.uid.values
    n_conv = len(np.unique(groups))

    # ---- repeated grouped CV
    names = None
    rep_scores, share_acc, auc_acc, oof_last = [], [], [], None
    for r in range(a.repeats):
        pred = {}
        share = {}
        aucs = []
        for tr, te in group_folds(groups, a.folds, seed=r):
            o, picks, _, auc, _ = run_fold(d, X, Xdem, judges, tr, te, a.C)
            aucs.append(auc)
            for k, v in o.items():
                pred.setdefault(k, np.zeros(len(d), int))[te] = v
            for k, v in picks.items():
                share.setdefault(k, np.zeros(len(d), int))[te] = v
        names = list(pred)
        rep_scores.append({k: score(y, pred[k]) for k in names})
        share_acc.append(share)
        auc_acc.append(pd.DataFrame(aucs).mean().to_dict())
        oof_last = pred

    acc = pd.DataFrame([{k: s[k]["acc"] for k in names} for s in rep_scores])
    kap = pd.DataFrame([{k: s[k]["kappa"] for k in names} for s in rep_scores])
    diff = acc.sub(acc.best_single, axis=0)

    # ---- conversation bootstrap of (router - best_single) on one repeat's out-of-fold predictions
    rng = np.random.default_rng(0)
    ug = np.unique(groups)
    rows_of = {g: np.where(groups == g)[0] for g in ug}
    boot = {k: [] for k in names}
    corr = {k: (oof_last[k] == y).astype(float) - (oof_last["best_single"] == y) for k in names}
    for _ in range(a.boot):
        idx = np.concatenate([rows_of[g] for g in rng.choice(ug, len(ug))])
        for k in names:
            boot[k].append(corr[k][idx].mean())
    ci = {k: np.percentile(v, [2.5, 97.5]) for k, v in boot.items()}

    # ---- fixed release split: train+calibration -> test
    tr = np.where(d.proposed_split.isin(["train", "calibration"]))[0]
    te = np.where(d.proposed_split == "test")[0]
    o_fix, picks_fix, _, _, best_fix = run_fold(d, X, Xdem, judges, tr, te, a.C)
    fixed = {k: score(y[te], v) for k, v in o_fix.items()}

    # ---- per-judge agreement (full data, thresholds tuned on all items: descriptive only)
    t_all = tune_thresholds(d, judges, np.arange(len(d)))
    A = agree_matrix(d, judges, t_all)
    ag = pd.DataFrame(A, columns=judges)
    oracle_gap = A.any(1).mean() - A.mean(0).max()

    def by(col):
        g = ag.groupby(d[col].values)
        t = g.mean().round(3)
        t.insert(0, "n", g.size())
        return t

    # spearman of each demand dim with each judge's agreement
    rho = pd.DataFrame({j: [pd.Series(d[c].values).corr(ag[j], method="spearman") for c in DEMAND] for j in judges},
                       index=DEMAND).round(3)
    # which judge wins where: complementarity
    wins_alone = {j: int(((A[:, k] == 1) & (A.sum(1) == 1)).sum()) for k, j in enumerate(judges)}
    route_share = pd.DataFrame({k: pd.Series(np.array(judges)[v]).value_counts(normalize=True)
                                for k, v in share_acc[-1].items()}).fillna(0).round(3)

    # ---- report
    L = [f"# Judge router from qualitative annotations — BFF-Bench, condition `{a.cond}`", "",
         f"Items: {len(d)} unanimous-label VERDICTS responses ({n_conv} conversations; q18 source-mismatch rows "
         f"dropped). Judges: {', '.join(judges)}. Human base rate (Correct): {y.mean():.3f}.", "",
         "Verdict threshold per judge is tuned on the training fold. Routers pick one judge per item **before** "
         "any judge is called; `post_*` rows need every judge's output and are references, not routers.", "",
         "## Pool headroom (descriptive, full data)", "",
         "| Judge | Agreement with human | Threshold | Only judge that agrees (# items) |", "|---|---|---|---|"]
    for k, j in enumerate(judges):
        L.append(f"| {j} | {A[:, k].mean():.3f} | {t_all[j]:.3f} | {wins_alone[j]} |")
    L += ["", f"Oracle (any judge agrees): {A.any(1).mean():.3f}; best single: {A.mean(0).max():.3f}; "
              f"**oracle − best single = {oracle_gap:.3f}** (the most a perfect router could add).", "",
          f"## Routers: {a.repeats}× repeated {a.folds}-fold CV grouped by conversation", "",
          "| Method | Accuracy (mean ± sd) | Cohen's κ | Δ vs best single | 95% CI of Δ (conv. bootstrap) | Repeats beating best single |",
          "|---|---|---|---|---|---|"]
    for k in names:
        lo, hi = ci[k]
        L.append(f"| {k} | {acc[k].mean():.3f} ± {acc[k].std():.3f} | {kap[k].mean():.3f} | {diff[k].mean():+.3f} | "
                 f"[{lo:+.3f}, {hi:+.3f}] | {(diff[k] > 0).mean():.0%} |")
    L += ["", f"## Fixed split (train+calibration → test, {len(te)} items, best single on train = "
              f"{judges[best_fix]})", "", "| Method | Accuracy | Cohen's κ |", "|---|---|---|"]
    for k, s in fixed.items():
        L.append(f"| {k} | {s['acc']:.3f} | {s['kappa']:.3f} |")
    auc_mean = pd.DataFrame(auc_acc).mean()
    L += ["", "## Can the annotations predict *each judge's* agreement? (out-of-fold AUROC of the LR, all features)", "",
          "0.5 = no signal. This is the prerequisite for any annotation-based router.", "",
          "| Judge | AUROC |", "|---|---|"] + [f"| {j} | {auc_mean[j]:.3f} |" for j in judges]
    L += ["", "## Routing share (last CV repeat)", "", route_share.to_markdown(), "",
          "## Qualitative signals: judge agreement by annotation (full data, descriptive)", "",
          "Spearman ρ between each demand score and agreement (negative = judge degrades on harder items):", "",
          rho.to_markdown(), ""]
    for col in ["overall_difficulty_1_5", "numerical_execution_0_3", "primary_domain", "examinee", "turn"]:
        L += [f"### By `{col}`", "", by(col).to_markdown(), ""]
    (out / "summary.md").write_text("\n".join(L))
    json.dump(dict(cond=a.cond, judges=judges, n=len(d), oracle_gap=oracle_gap,
                   cv_acc=acc.mean().to_dict(), cv_kappa=kap.mean().to_dict(), cv_delta=diff.mean().to_dict(),
                   cv_delta_ci={k: list(v) for k, v in ci.items()}, fixed=fixed,
                   lr_auroc=auc_mean.to_dict()), (out / "metrics.json").open("w"), indent=2, default=float)
    oof = d[["id", "uid", "examinee", "human"]].copy()
    for k in names:
        oof[k] = oof_last[k]
    oof.to_csv(out / "oof_predictions.csv", index=False)
    print((out / "summary.md").read_text())


if __name__ == "__main__":
    main()
