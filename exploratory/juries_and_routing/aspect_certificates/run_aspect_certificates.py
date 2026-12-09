#!/usr/bin/env python3
"""
Aspect certificates: route each BFF question to one of the six VERDICTS answer models using ONLY the labelled
qualitative aspects, and measure how much of the oracle gap that closes.

Certificate = (aspect region R, model m) such that, on training questions in R, m beats the default model
(best single on train, GPT-4o in practice) with one-sided paired evidence: among questions where exactly one of
the two is correct, m wins b times and the default c times, and the exact binomial P(>= b | b+c, 1/2) < delta.
Regions: every level of every aspect, plus ordinal thresholds (score <= k, score >= k). A question in several
certified regions goes to the certificate with the smallest p. Everything else stays with the default.

Compared with:
  best_single          the default for every question
  lookup_<aspect>      best model per level of one aspect, no confidence requirement (min n per level)
  lr_router            per-model L2 logistic P(correct | aspect vector) -> argmax
  cell_ceiling_<...>   IN-SAMPLE best model per aspect cell: the most any router that sees only those aspects
                       could get on this data (an optimistic upper bound, not a router)
  oracle               any model correct

Evaluation: 20x repeated 5-fold CV grouped by conversation, and the release's train+calibration -> test split.
  primary:   the 69 questions where all six models have a known human label (exact accuracy)
  secondary: all 154 questions, unknown labels scored softly as (correct + 0.5*not_sure votes) / 3

  uv run --no-project --with pandas --with scikit-learn --with pyarrow --with tabulate --with scipy \
      python experiments/aspect_certificates/run_aspect_certificates.py
"""
import argparse, json, sys
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.stats import binomtest
from sklearn.linear_model import LogisticRegression
from sklearn.preprocessing import StandardScaler

HERE = Path(__file__).resolve().parent
EXP = HERE.parent
sys.path.insert(0, str(EXP / "aspect_strengths"))
from run_aspect_strengths import ORDINAL, TABLES, aspects  # noqa: E402

MODELS = ["gemma-2-2b", "gpt-4o", "llama-3.3-70b", "phi-4", "qwen2.5-7b", "yi1.5-34b-16k"]


# ----------------------------------------------------------------------------- data
def load():
    r = pd.read_parquet(TABLES / "responses_with_human_outcomes.parquet")
    r = r[r.comparable_to_question_annotation]
    q = pd.read_parquet(TABLES / "questions_annotated.parquet")
    q = q[q.question_key.isin(r.question_key)].reset_index(drop=True)
    hard = r.pivot(index="question_key", columns="model", values="human_correct_binary").reindex(q.question_key)
    Y = hard[MODELS].astype(float).values  # NaN = unknown label
    soft = ((r.human_votes_correct + 0.5 * r.human_votes_not_sure) / 3).values
    S = r.assign(s=soft).pivot(index="question_key", columns="model", values="s").reindex(q.question_key)[MODELS].values
    S = np.where(np.isnan(Y), S, Y)  # known labels stay exact
    return q, Y, S


def region_masks(q):
    """name -> boolean mask over questions. Levels of every aspect + ordinal thresholds."""
    out = {}
    for name, (s, kind) in aspects(q).items():
        v = s.reindex(q.question_key).values
        for lv in pd.unique(v):
            out[f"{name} = {lv}"] = v == lv
        if kind == "ordinal":
            for k in sorted(pd.unique(v))[1:-1]:
                out[f"{name} <= {k}"] = v <= k
                out[f"{name} >= {k}"] = v >= k
    return out


def features(q):
    X = q[ORDINAL[:-1] + ["turn"]].astype(float)
    tags = sorted({t for ts in q.task_tags for t in ts})
    X = pd.concat([X, pd.get_dummies(q.primary_domain, prefix="dom", dtype=float),
                   pd.DataFrame({f"task_{t}": q.task_tags.apply(lambda ts, t=t: float(t in ts)) for t in tags})], axis=1)
    return X.values


# ----------------------------------------------------------------------------- routers (fit on train idx)
def best_model(Y, idx):
    return int(np.nanargmax(np.nanmean(Y[idx], 0)))


def fit_certificates(Y, regions, tr, delta, min_disc):
    d = best_model(Y, tr)
    certs = []
    for name, mask in regions.items():
        m_idx = tr[mask[tr]]
        for k in range(len(MODELS)):
            if k == d:
                continue
            a, b = Y[m_idx, k], Y[m_idx, d]
            ok = ~np.isnan(a) & ~np.isnan(b)
            win = int(((a == 1) & (b == 0) & ok).sum())
            loss = int(((a == 0) & (b == 1) & ok).sum())
            if win + loss < min_disc or win <= loss:
                continue
            p = binomtest(win, win + loss, 0.5, alternative="greater").pvalue
            if p < delta:
                certs.append(dict(region=name, model=MODELS[k], default=MODELS[d], wins=win, losses=loss,
                                  n_region=int(len(m_idx)), p=p))
    return d, sorted(certs, key=lambda c: c["p"])


def apply_certificates(d, certs, regions, idx):
    pick = np.full(len(idx), d)
    best_p = np.full(len(idx), np.inf)
    for c in certs:
        hit = regions[c["region"]][idx] & (c["p"] < best_p)
        pick[hit] = MODELS.index(c["model"])
        best_p[hit] = c["p"]
    return pick


def lookup(Y, v, tr, te, min_n=8):
    d = best_model(Y, tr)
    pick = np.full(len(te), d)
    for lv in np.unique(v[te]):
        m = tr[v[tr] == lv]
        if len(m) >= min_n:
            pick[v[te] == lv] = best_model(Y, m)
    return pick


def lr_router(X, Y, tr, te, C=0.3):
    sc = StandardScaler().fit(X[tr])
    P = np.zeros((len(te), len(MODELS)))
    for k in range(len(MODELS)):
        ok = tr[~np.isnan(Y[tr, k])]
        P[:, k] = LogisticRegression(C=C, max_iter=2000).fit(sc.transform(X[ok]), Y[ok, k]).predict_proba(sc.transform(X[te]))[:, 1]
    return P.argmax(1)


def cell_ceiling(Y, keycols, idx):
    """In-sample: best model per aspect cell, scored on the same questions (optimistic upper bound)."""
    key = pd.Series(list(map(tuple, keycols[idx])))
    pick = np.zeros(len(idx), int)
    for _, g in key.groupby(key).groups.items():
        g = np.asarray(g)
        pick[g] = best_model(Y, idx[g])
    return pick


def score(M, idx, pick):
    return float(M[idx, pick].mean())


# ----------------------------------------------------------------------------- main
def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--deltas", default="0.05,0.1,0.2")
    ap.add_argument("--min-disc", type=int, default=4, help="min discordant pairs to consider a certificate")
    ap.add_argument("--folds", type=int, default=5)
    ap.add_argument("--repeats", type=int, default=20)
    a = ap.parse_args()
    deltas = [float(x) for x in a.deltas.split(",")]
    out = HERE / "results"
    out.mkdir(exist_ok=True)

    q, Y, S = load()
    regions = region_masks(q)
    X = features(q)
    complete = ~np.isnan(Y).any(1)
    conv = q.uid.values
    lookups = {"lookup_domain": q.primary_domain.values, "lookup_band": q.overall_difficulty_1_5.values,
               "lookup_numerical": q.numerical_execution_0_3.values}

    def routers(tr, te):
        d, _ = fit_certificates(Y, regions, tr, 1.0, 10 ** 9)
        p = {"best_single": np.full(len(te), d)}
        for dl in deltas:
            _, certs = fit_certificates(Y, regions, tr, dl, a.min_disc)
            p[f"certificate_delta_{dl}"] = apply_certificates(d, certs, regions, te)
        for k, v in lookups.items():
            p[k] = lookup(Y, v, tr, te)
        p["lr_router"] = lr_router(X, Y, tr, te)
        return p

    # ---- repeated grouped CV
    res = []
    convs = np.unique(conv)
    for rep in range(a.repeats):
        rng = np.random.default_rng(rep)
        fold = dict(zip(rng.permutation(convs), np.arange(len(convs)) % a.folds))
        f = np.array([fold[c] for c in conv])
        picks = {}
        for i in range(a.folds):
            tr, te = np.where(f != i)[0], np.where(f == i)[0]
            for k, v in routers(tr, te).items():
                picks.setdefault(k, np.zeros(len(q), int))[te] = v
        allq = np.arange(len(q))
        cc = np.where(complete)[0]
        for k, v in picks.items():
            res.append(dict(rep=rep, method=k, acc_complete=score(Y, cc, v[cc]), acc_soft=score(S, allq, v),
                            share_off_default=float((v != picks["best_single"]).mean())))
    cv = pd.DataFrame(res)
    base = cv[cv.method == "best_single"].set_index("rep")
    cv["d_complete"] = cv.acc_complete - cv.rep.map(base.acc_complete)
    cv["d_soft"] = cv.acc_soft - cv.rep.map(base.acc_soft)
    tab = cv.groupby("method", sort=False).agg(acc_complete=("acc_complete", "mean"), sd=("acc_complete", "std"),
                                               d_complete=("d_complete", "mean"),
                                               beats=("d_complete", lambda x: (x > 0).mean()),
                                               acc_soft=("acc_soft", "mean"), d_soft=("d_soft", "mean"),
                                               off_default=("share_off_default", "mean"))

    # ---- reference points on the full data (not cross-validated)
    cc = np.where(complete)[0]
    allq = np.arange(len(q))
    ref = {"best_single (in-sample)": (Y[cc].mean(0).max(), S.mean(0).max()),
           "oracle": (Y[cc].max(1).mean(), S.max(1).mean())}
    for label, cols in {"domain": ["primary_domain"], "difficulty band": ["overall_difficulty_1_5"],
                        "numerical score": ["numerical_execution_0_3"],
                        "domain × band": ["primary_domain", "overall_difficulty_1_5"],
                        "all 5 demand scores": ORDINAL[:-1]}.items():
        kc = q[cols].astype(str).values
        ref[f"cell ceiling: {label}"] = (score(Y, cc, cell_ceiling(Y, kc, cc)), score(S, allq, cell_ceiling(S, kc, allq)))
    n_cells = {lab: len(q[cols].drop_duplicates()) for lab, cols in
               {"all 5 demand scores": ORDINAL[:-1], "domain × band": ["primary_domain", "overall_difficulty_1_5"]}.items()}

    # ---- fixed split + the certificates actually issued on train+calibration
    tr = np.where(q.proposed_split.isin(["train", "calibration"]))[0]
    te = np.where(q.proposed_split == "test")[0]
    fx = routers(tr, te)
    te_c = te[complete[te]]
    fixed = {k: (score(Y, te_c, v[complete[te]]), score(S, te, v)) for k, v in fx.items()}
    issued = {}
    for dl in deltas:
        _, certs = fit_certificates(Y, regions, tr, dl, a.min_disc)
        issued[dl] = certs
    _, certs_all = fit_certificates(Y, regions, allq, 0.1, a.min_disc)
    _, cand = fit_certificates(Y, regions, allq, 1.01, 1)
    # discordant pairs needed for a clean sweep (all wins) to reach p < 0.05: 5 (0.5^5 = 0.031)

    # ---- report
    o_c, o_s = ref["oracle"]
    b_c = tab.loc["best_single", "acc_complete"]
    L = ["# Aspect certificates for routing the six BFF answer models", "",
         f"{len(q)} questions ({q.uid.nunique()} conversations, q18 excluded). Primary metric: accuracy on the "
         f"{complete.sum()} questions where all six models have a known human label. Secondary: all questions, unknown "
         "labels scored softly ((correct + ½·not-sure votes)/3).", "",
         f"Default model = best single on the training fold. A certificate moves a region of questions to another model "
         f"only if, on training questions in that region, it beats the default on paired discordant questions with a "
         f"one-sided binomial p < δ (≥ {a.min_disc} discordant pairs).", "",
         "## Reference points (full data, not cross-validated)", "",
         "| | Accuracy, complete cases | Soft accuracy, all questions |", "|---|---|---|"]
    for k, (c, s) in ref.items():
        L.append(f"| {k} | {c:.3f} | {s:.3f} |")
    L += ["", f"Cell ceilings are in-sample: the best model per aspect cell, scored on the same questions. "
              f"They bound what any router that sees only those aspects could reach here. The 5-score vector has "
              f"{n_cells['all 5 demand scores']} cells for {len(q)} questions, so its ceiling is mostly memorisation.", "",
          f"## Routers, {a.repeats}× repeated {a.folds}-fold CV grouped by conversation", "",
          f"Gap closed = (router − best single) / (oracle − best single), oracle = {o_c:.3f} on complete cases.", "",
          "| Method | Acc. complete (± sd) | Δ vs best single | Gap closed | Repeats beating best single | Soft acc. all | Δ soft | Share routed off default |",
          "|---|---|---|---|---|---|---|---|"]
    for k, r in tab.iterrows():
        gap = r.d_complete / (o_c - b_c) if o_c > b_c else np.nan
        L.append(f"| {k} | {r.acc_complete:.3f} ± {r.sd:.3f} | {r.d_complete:+.3f} | {gap:+.0%} | {r.beats:.0%} | "
                 f"{r.acc_soft:.3f} | {r.d_soft:+.3f} | {r.off_default:.1%} |")
    L += ["", f"## Fixed split (train+calibration → test: {len(te)} questions, {len(te_c)} complete)", "",
          "| Method | Acc. complete | Soft acc. |", "|---|---|---|"]
    for k, (c, s) in fixed.items():
        L.append(f"| {k} | {c:.3f} | {s:.3f} |")
    L += ["", "## Certificates issued on train+calibration", ""]
    for dl, certs in issued.items():
        L.append(f"**δ = {dl}: {len(certs)} certificate(s)**")
        L.append("")
        if certs:
            L += [pd.DataFrame(certs).to_markdown(index=False, floatfmt=".3f"), ""]
    L += ["## Certificates on all data, δ = 0.1 (descriptive; what the current labels support)", "",
          pd.DataFrame(certs_all).to_markdown(index=False, floatfmt=".3f") if certs_all else "None.", ""]
    L += ["## Strongest candidate certificates (all data, no δ cut)", "",
          "Every (region, model) where the model beats the default on more discordant questions than it loses.", "",
          pd.DataFrame(cand[:12]).to_markdown(index=False, floatfmt=".3f") if cand else "None.", "",
          f"Total oracle headroom on complete cases: {int(round((o_c - b_c) * complete.sum()))} of {complete.sum()} "
          "questions are wrong for the default but right for some other model.", ""]
    (out / "summary.md").write_text("\n".join(L))
    tab.to_csv(out / "cv_results.csv")
    json.dump(dict(reference=ref, cv=tab.to_dict("index"), fixed=fixed,
                   certificates_all_delta_0_1=certs_all), (out / "metrics.json").open("w"), indent=2, default=float)
    print("\n".join(L))


if __name__ == "__main__":
    main()
