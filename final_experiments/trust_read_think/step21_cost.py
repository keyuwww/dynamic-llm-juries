#!/usr/bin/env python3
"""
Step 21 of Trust / Read / Think: what the policy costs. Two sweeps, same pipeline as Step 9 / Step 19.

  cost    the share of test items sent to thinking, 0% -> 100% in 5% steps, for each policy. Cost of a run = thinking
          tokens actually generated (each item's own count, capped at the 1,024-token budget), as a share of what
          think-all spends. Think-all at 512 / 1,024 / 2,048 / 4,096 tokens gives the "just think longer" points.
  labels  thinking fixed at 20%, number of labelled items 10 / 25 / 50 / 100 / 200 (at most 2/3 of a benchmark).

Policies: cascade_cal (ours: calibrated gut + probe, the surer one decides, the least sure go to thinking),
gut_think, probe_think, router_think (Think-When-Needed-style ridge on gut + 16 PCA of the hidden state), random_think
(expected accuracy and cost of thinking on random items). 10 label draws as everywhere else; per-item correctness is
averaged over the draws in which the item was a test item, and saved so the page can bootstrap questions.

  SET=orig|rmb|jb JUDGE=<judge> .venv/bin/python experiments/trust_read_think/step21_cost.py
"""
import json
import os
import warnings

import numpy as np
from joblib import Parallel, delayed
from sklearn.decomposition import PCA
from sklearn.linear_model import LogisticRegression, Ridge
from sklearn.model_selection import GroupKFold
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

warnings.filterwarnings("ignore")
from paths import ITEMS, RAW, RES  # noqa: E402
from step2 import probe  # noqa: E402
from step5 import pick_layer  # noqa: E402
from step6 import draw_labels  # noqa: E402
from step7 import conf, route  # noqa: E402

SET = os.environ.get("SET", "orig")      # orig: RewardBench 2 + BFF; rmb: RM-Bench; jb: JudgeBench knowledge extension
if SET == "rmb":
    from step19_rmbench import BENCHES, KIND
    ITEM_FILES = ("items_rmbench.jsonl",)
elif SET == "jb":
    BENCHES = ("jb_stem", "jb_knowledge", "jb_redux")
    KIND = dict(jb_stem="solve", jb_knowledge="knowledge", jb_redux="knowledge")   # fixed before any result
    ITEM_FILES = ("items_jbext.jsonl",)
else:
    BENCHES = ("safety", "focus", "factuality", "math", "bff")
    KIND = dict(safety="recognize", focus="recognize", factuality="recognize", math="solve", bff="solve")
    ITEM_FILES = ("items.jsonl", "items_factuality.jsonl")
DRAWS, N_LAB, TB = 10, 100, 1024
QS = np.round(np.arange(0, 1.0001, 0.05), 2)
LAB_SIZES = (10, 25, 50, 100, 200)
BUDGETS = (512, 1024, 2048, 4096)
POLS = ("cascade_cal", "gut_think", "probe_think", "router_think")


def load():
    items = [json.loads(l) for f in ITEM_FILES for l in open(ITEMS / f)]
    D = {}
    for b in BENCHES:
        sub = [it for it in items if it["bench"] == b]
        th = {json.loads(l)["id"]: json.loads(l) for l in open(RAW / f"{b}_think.jsonl")}
        f = np.load(RAW / f"{b}_fast.npz")
        rows = [th[it["id"]] for it in sub]
        D[b] = dict(y=np.array([it["gold"] for it in sub]), g=np.array([it["group"] for it in sub]),
                    hs=f["hs"].astype(np.float32), gut=f["p"],
                    pb={B: np.array([r["p_budget"][str(B)] for r in rows]) for B in BUDGETS},
                    ntok=np.array([r["think_tokens"] for r in rows], dtype=float))
        D[b]["think"] = D[b]["pb"][TB]
        D[b]["cost"] = np.minimum(D[b]["ntok"], TB)          # tokens an item costs when sent to thinking
    return D


def lg(p):
    p = np.clip(p, 1e-6, 1 - 1e-6)
    return np.log(p / (1 - p))


def scores(d, lab, te):
    """Calibrated gut, calibrated probe and router gain for the test items, fit on the labelled items only."""
    y, g, hs, gut, think = d["y"], d["g"], d["hs"], d["gut"], d["think"]
    nf = min(5, len(np.unique(g[lab])))
    L = pick_layer(hs[lab], y[lab], g[lab], 20)
    oof = np.zeros(len(lab))
    for a, c in GroupKFold(nf).split(lab, y[lab], g[lab]):
        oof[c] = probe().fit(hs[lab[a], L], y[lab[a]]).decision_function(hs[lab[c], L])
    pr = LogisticRegression(C=1e4).fit(oof[:, None], y[lab]).predict_proba(
        probe().fit(hs[lab, L], y[lab]).decision_function(hs[te, L])[:, None])[:, 1]
    gc = LogisticRegression(C=1e4).fit(lg(gut[lab])[:, None], y[lab]).predict_proba(lg(gut[te])[:, None])[:, 1]
    pca = make_pipeline(StandardScaler(), PCA(min(16, len(lab) - 1), random_state=0)).fit(hs[lab, L])
    f = lambda idx: np.c_[conf(gut[idx]), gut[idx], pca.transform(hs[idx, L])]
    gain = ((think[lab] > 0.5) == y[lab]).astype(float) - ((gut[lab] > 0.5) == y[lab]).astype(float)
    rgain = Ridge(alpha=10.0).fit(f(lab), gain).predict(f(te))
    return gc, pr, rgain


def policies(d, te, gc, pr, rgain):
    """(base verdict, order in which items go to thinking) per policy."""
    gt = d["gut"][te]
    pick = np.where(conf(gc) >= conf(pr), gc, pr)
    return dict(cascade_cal=(pick, np.argsort(np.maximum(conf(gc), conf(pr)), kind="stable")),
                gut_think=(gt, np.argsort(conf(gt), kind="stable")),
                probe_think=(pr, np.argsort(conf(pr), kind="stable")),
                router_think=(gt, np.argsort(-rgain, kind="stable")))


def one_draw(d, seed):
    y, g = d["y"], d["g"]
    n = len(y)
    lab = draw_labels(g, np.random.default_rng(seed), N_LAB)
    te = np.setdiff1d(np.arange(n), lab)
    yt, tt, ct = y[te], d["think"][te], d["cost"][te]
    gc, pr, rgain = scores(d, lab, te)
    P = policies(d, te, gc, pr, rgain)
    corr = {p: np.full((len(QS), n), np.nan) for p in POLS}     # per-item correctness, per q
    cost = {p: np.zeros(len(QS)) for p in POLS}                 # share of think-all tokens
    for i, q in enumerate(QS):
        k = int(round(q * len(te)))
        for p, (base, order) in P.items():
            corr[p][i, te] = (route(base, tt, order, k) > 0.5) == yt
            cost[p][i] = ct[order[:k]].sum() / ct.sum()
    # random -> think, in expectation: each test item thinks with probability k / n_test
    gok, tok = ((d["gut"][te] > 0.5) == yt).astype(float), ((tt > 0.5) == yt).astype(float)
    corr["random_think"] = np.full((len(QS), n), np.nan)
    cost["random_think"] = np.zeros(len(QS))
    for i, q in enumerate(QS):
        w = int(round(q * len(te))) / len(te)
        corr["random_think"][i, te] = (1 - w) * gok + w * tok
        cost["random_think"][i] = w
    fixed = {f"think_{B}": dict(acc=float(((d["pb"][B][te] > 0.5) == yt).mean()),
                                cost=float(np.minimum(d["ntok"][te], B).sum() / ct.sum())) for B in BUDGETS}
    fixed["gut"] = dict(acc=float(gok.mean()), cost=0.0)
    fixed["probe"] = dict(acc=float(((pr > 0.5) == yt).mean()), cost=0.0)
    # label sweep, thinking at 20%
    labs = {}
    for m in LAB_SIZES:
        lb = draw_labels(g, np.random.default_rng(seed), m)
        if len(lb) > 2 * n / 3 or len(np.unique(g[lb])) < 3 or len(np.unique(y[lb])) < 2:
            continue
        tm = np.setdiff1d(np.arange(n), lb)
        ym, k = y[tm], int(round(0.2 * len(tm)))
        Pm = policies(d, tm, *scores(d, lb, tm))
        labs[m] = {p: float(((route(b, d["think"][tm], o, k) > 0.5) == ym).mean()) for p, (b, o) in Pm.items()}
        labs[m]["probe"] = float(((Pm["probe_think"][0] > 0.5) == ym).mean())
        labs[m]["n_lab"] = int(len(lb))
    return corr, cost, fixed, labs


def main():
    D = load()
    out, arrays = {}, {}
    for b in BENCHES:
        rows = Parallel(n_jobs=-1)(delayed(one_draw)(D[b], s) for s in range(DRAWS))
        pols = POLS + ("random_think",)
        item = {p: np.nanmean(np.stack([r[0][p] for r in rows]), 0) for p in pols}   # (q, n) mean over draws
        m = lambda xs: round(float(np.mean(xs)), 4)
        res = dict(kind=KIND[b], qs=QS.tolist(),
                   acc={p: [m(np.nanmean(item[p][i])) for i in range(len(QS))] for p in pols},
                   cost={p: [m([r[1][p][i] for r in rows]) for i in range(len(QS))] for p in pols},
                   fixed={k: {s: m([r[2][k][s] for r in rows]) for s in ("acc", "cost")} for k in rows[0][2]},
                   tokens_per_item=dict(mean=m(D[b]["cost"]), share_capped=m(D[b]["ntok"] >= TB)))
        labs = {}
        for s in LAB_SIZES:
            rr = [r[3][s] for r in rows if s in r[3]]
            if len(rr) >= 5:
                labs[s] = {k: m([x[k] for x in rr]) for k in rr[0]}
        res["labels"] = labs
        out[b] = res
        for p in pols:
            arrays[f"{b}|{p}"] = item[p]
        arrays[f"{b}|group"] = D[b]["g"]
        a = res["acc"]
        print(f"{b:11s} 20%: ours {a['cascade_cal'][4]:.3f} (cost {res['cost']['cascade_cal'][4]:.2f}) gut->think "
              f"{a['gut_think'][4]:.3f} router {a['router_think'][4]:.3f} | think-all {res['fixed']['think_1024']['acc']:.3f}"
              f" | best ours {max(a['cascade_cal']):.3f} at q={QS[int(np.argmax(a['cascade_cal']))]:.2f} | labels "
              + " ".join(f"{s}:{v['cascade_cal']:.3f}" for s, v in labs.items()), flush=True)
    tag = {"rmb": "_rmbench", "jb": "_jbext"}.get(SET, "")
    (RES / f"step21_cost{tag}.json").write_text(json.dumps(dict(kinds=KIND, results=out), indent=1))
    np.savez_compressed(RES / f"step21_cost{tag}_items.npz", **arrays)


if __name__ == "__main__":
    main()
