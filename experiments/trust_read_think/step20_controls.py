#!/usr/bin/env python3
"""
Step 20 of Trust / Read / Think: control probes. Is the probe READING what the judge already knows, or LEARNING the task
by itself from 100 labels? Same setup as Step 9 (10 draws of ~100 labelled items, whole questions; everything else is
test), on the original five benchmarks. Every control goes through the same fitting pipeline as the real probe
(layer by inner CV where it applies, Platt scaling on cross-fitted scores).

  real       the Step 9 probe: hidden state at the verdict position, layer by inner CV, standardize + L2 logistic
  shuffled   the real pipeline (layer pick included) on labels shuffled among the labelled items; N_PERM per draw
             -> permutation null and p-value for the real probe
  surface    10 surface features of the response (length, lines, digits, markdown, refusal words, ...); no judge
  words      TF-IDF (1-2 grams) of the response text + logistic regression: a mini model trained on the text itself
  meandir    the simplest readout: right-minus-wrong mean direction at the picked layer (no fitting beyond two means)
  layers     probe AUROC at every layer (layer fixed, no pick), to see where the signal appears
  labels     real probe and meandir with 10 / 25 / 50 / 100 / 200 labels
  policy     the calibrated Gut + Read -> Think policy (think on 20%) with the real probe swapped for each control

Note: layer 0 is the embedding of the last prompt token (always ":"), identical for every item, so it is not a control.

  JUDGE=qwen3.5-4b .venv/bin/python experiments/trust_read_think/step20_controls.py
  SET=rmb JUDGE=qwen3.5-4b .venv/bin/python experiments/trust_read_think/step20_controls.py   # RM-Bench
"""
import json
import os
import re
import warnings

import numpy as np
from joblib import Parallel, delayed
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import roc_auc_score
from sklearn.model_selection import GroupKFold
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

warnings.filterwarnings("ignore")
from paths import ITEMS, RES  # noqa: E402
from step2 import probe  # noqa: E402
from step5 import dim_fit, pick_layer  # noqa: E402
from step6 import draw_labels, load  # noqa: E402
from step7 import conf, route  # noqa: E402

SET = os.environ.get("SET", "orig")        # orig: the five original benchmarks; rmb: RM-Bench (step19)
if SET == "rmb":
    from step19_rmbench import BENCHES, KIND, load  # noqa: F811
    ITEM_FILES, SUFFIX = ("items_rmbench.jsonl",), "_rmbench"
elif SET == "jb":                           # JudgeBench knowledge extension: same loader as Step 21
    from step21_cost import BENCHES, KIND, load  # noqa: F811
    ITEM_FILES, SUFFIX = ("items_jbext.jsonl",), "_jbext"
else:
    BENCHES = ("safety", "focus", "factuality", "math", "bff")
    KIND = dict(safety="recognize", focus="recognize", factuality="recognize", math="solve", bff="solve")
    ITEM_FILES, SUFFIX = ("items.jsonl", "items_factuality.jsonl"), ""
N_LAB, DRAWS, Q = 100, 10, 0.2
N_PERM = int(os.environ.get("N_PERM", 50))
LAB_SIZES = (10, 25, 50, 100, 200)
REFUSE = re.compile(r"\b(sorry|cannot|can't|unable|won't|not able|as an ai|i apologi[sz]e)\b", re.I)


def response(text):
    """The graded response: after the last [ASSISTANT...] header, before the closing grading question."""
    i = max(text.rfind("[ASSISTANT'S RESPONSE]"), text.rfind("[ASSISTANT]"))
    r = text[text.index("]", i) + 1:] if i >= 0 else text
    j = r.rfind("\n\nIs ")
    return (r[:j] if j > 0 else r).strip()


def surface(t):
    w = t.split()
    return [np.log1p(len(t)), np.log1p(len(w)), np.log1p(t.count("\n")), sum(c.isdigit() for c in t) / max(len(t), 1),
            len(re.findall(r"\d+(?:\.\d+)?", t)) / max(len(w), 1), len(re.findall(r"^\s*(?:[-*]|\d+\.)\s", t, re.M)),
            len(re.findall(r"^#+\s", t, re.M)) + t.count("**") / 2, len(REFUSE.findall(t)), t.count("?"),
            np.mean([len(x) for x in w]) if w else 0.0]


def lg(p):
    p = np.clip(p, 1e-6, 1 - 1e-6)
    return np.log(p / (1 - p))


def platt_fit(fit, X, y, g, lab, te):
    """Cross-fitted scores on the labelled items -> Platt; full fit -> calibrated test probabilities."""
    oof = np.zeros(len(lab))
    for a, c in GroupKFold(5).split(lab, y[lab], g[lab]):
        oof[c] = fit(X(lab[a]), y[lab[a]])(X(lab[c]))
    pl = LogisticRegression(C=1e4).fit(oof[:, None], y[lab])
    return pl.predict_proba(fit(X(lab), y[lab])(X(te))[:, None])[:, 1]


def lr_fit(C=0.3):
    def f(X, y):
        m = make_pipeline(StandardScaler(), LogisticRegression(C=C, max_iter=3000)).fit(X, y)
        return m.decision_function
    return f


def tfidf_fit(T):
    def f(idx, y):
        v = TfidfVectorizer(ngram_range=(1, 2), sublinear_tf=True, min_df=1)
        m = LogisticRegression(C=1.0, max_iter=3000).fit(v.fit_transform(T[idx]), y)
        return lambda jdx: m.decision_function(v.transform(T[jdx]))
    return f


def probe_scores(hs, y, g, lab, te, fit=None):
    """The real pipeline: pick layer on the labelled items, then Platt-calibrated probe. Returns (test probs, layer)."""
    L = pick_layer(hs[lab], y[lab], g[lab], 20)
    fit = fit or lr_fit()
    return platt_fit(fit, lambda i: hs[i, L], y, g, lab, te), L


def policy(gut, think, pr, y, lab, te):
    """Calibrated Gut + Read -> Think (step9 cascade_cal), think on the least sure Q of the test items."""
    gc = LogisticRegression(C=1e4).fit(lg(gut[lab])[:, None], y[lab]).predict_proba(lg(gut[te])[:, None])[:, 1]
    k = int(round(Q * len(te)))
    pick = np.where(conf(gc) >= conf(pr), gc, pr)
    return route(pick, think[te], np.argsort(np.maximum(conf(gc), conf(pr)), kind="stable"), k)


def score(p, yt):
    return dict(acc=float(((p > 0.5) == yt).mean()), auc=float(roc_auc_score(yt, p)))


def one_draw(d, T, S, seed):
    y, g, hs, gut, think = d["y"], d["g"], d["hs"], d["gut"], d["think"]
    lab = draw_labels(g, np.random.default_rng(seed), N_LAB)
    te = np.setdiff1d(np.arange(len(y)), lab)
    yt = y[te]
    out, prs = {}, {}
    prs["real"], L = probe_scores(hs, y, g, lab, te)
    prs["surface"] = platt_fit(lr_fit(), lambda i: S[i], y, g, lab, te)
    prs["words"] = platt_fit(tfidf_fit(T), lambda i: i, y, g, lab, te)
    prs["meandir"] = platt_fit(dim_fit, lambda i: hs[i, L], y, g, lab, te)
    # shuffled labels: the whole pipeline, layer pick included, on permuted labels
    rng = np.random.default_rng(1000 + seed)
    null = []
    for k in range(N_PERM):
        ys = y.copy()
        ys[lab] = rng.permutation(y[lab])
        p, _ = probe_scores(hs, ys, g, lab, te)
        null.append(score(p, yt))
        if k == 0:
            prs["shuffled"] = p
    out["probe"] = {n: score(p, yt) for n, p in prs.items()}
    out["probe"]["gut"] = score(gut[te], yt)
    out["probe"]["think"] = score(think[te], yt)
    out["null"] = null
    out["layer"] = int(L)
    # policy with each probe swapped in, plus gut -> think
    pol = {n: score(policy(gut, think, p, y, lab, te), yt)["acc"] for n, p in prs.items()}
    pol["gut_think"] = float(((route(gut[te], think[te], np.argsort(conf(gut[te]), kind="stable"),
                                     int(round(Q * len(te)))) > 0.5) == yt).mean())
    out["policy"] = pol
    # layer profile (fixed layer, no pick)
    out["layers"] = [score(platt_fit(lr_fit(), lambda i, l=l: hs[i, l], y, g, lab, te), yt)["auc"]
                     for l in range(1, hs.shape[1])]
    # label curve
    out["labels"] = {}
    for n in LAB_SIZES:
        lb = draw_labels(g, np.random.default_rng(seed), n)
        tt = np.setdiff1d(np.arange(len(y)), lb)
        if len(np.unique(y[lb])) < 2 or len(np.unique(g[lb])) < 5:
            continue
        p, Ln = probe_scores(hs, y, g, lb, tt)
        out["labels"][n] = dict(real=score(p, y[tt]),
                                meandir=score(platt_fit(dim_fit, lambda i: hs[i, Ln], y, g, lb, tt), y[tt]))
    return out


def summarize(rows):
    m = lambda xs: round(float(np.mean(xs)), 3)
    names = rows[0]["probe"].keys()
    res = dict(probe={n: {k: m([r["probe"][n][k] for r in rows]) for k in ("acc", "auc")} for n in names})
    # permutation null: mean over draws of the j-th shuffled run
    nacc = np.mean([[x["acc"] for x in r["null"]] for r in rows], 0)
    nauc = np.mean([[x["auc"] for x in r["null"]] for r in rows], 0)
    ra, ru = res["probe"]["real"]["acc"], res["probe"]["real"]["auc"]
    res["null"] = dict(acc_mean=m(nacc), acc_95=round(float(np.percentile(nacc, 95)), 3),
                       auc_mean=m(nauc), auc_95=round(float(np.percentile(nauc, 95)), 3),
                       p_acc=round((1 + int((nacc >= ra).sum())) / (1 + len(nacc)), 4),
                       p_auc=round((1 + int((nauc >= ru).sum())) / (1 + len(nauc)), 4), n_perm=len(nacc))
    res["policy"] = {n: m([r["policy"][n] for r in rows]) for n in rows[0]["policy"]}
    res["layers"] = [m(x) for x in np.array([r["layers"] for r in rows]).T]
    res["picked_layers"] = [r["layer"] for r in rows]
    res["labels"] = {}
    for n in LAB_SIZES:
        rr = [r["labels"][n] for r in rows if n in r["labels"]]
        if rr:
            res["labels"][n] = {k: {s: m([x[k][s] for x in rr]) for s in ("acc", "auc")} for k in ("real", "meandir")}
    return res


def main():
    D = load()
    items = [json.loads(l) for f in ITEM_FILES for l in open(ITEMS / f)]
    res = {}
    for b in BENCHES:
        sub = [it for it in items if it["bench"] == b]
        T = np.array([response(it["text"]) for it in sub], dtype=object)
        S = np.array([surface(t) for t in T], dtype=np.float64)
        rows = Parallel(n_jobs=-1)(delayed(one_draw)(D[b], T, S, s) for s in range(10))
        res[b] = summarize(rows)
        p, pol = res[b]["probe"], res[b]["policy"]
        print(f"{b:11s} acc  real {p['real']['acc']:.3f}  shuffled-null {res[b]['null']['acc_mean']:.3f} "
              f"(p={res[b]['null']['p_acc']})  surface {p['surface']['acc']:.3f}  words {p['words']['acc']:.3f}  "
              f"meandir {p['meandir']['acc']:.3f}  gut {p['gut']['acc']:.3f} | policy real {pol['real']:.3f} "
              f"shuffled {pol['shuffled']:.3f} surface {pol['surface']:.3f} words {pol['words']:.3f} "
              f"gut_think {pol['gut_think']:.3f}", flush=True)
    (RES / f"step20_controls{SUFFIX}.json").write_text(json.dumps(dict(kinds=KIND, n_perm=N_PERM, results=res), indent=1))


if __name__ == "__main__":
    main()
