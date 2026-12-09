"""BRIEF34 Stage A reliability and validity (PROTOCOL.md 2.7). Run from interp_oct17/ before any gain is read:
    ../.venv/bin/python -W ignore overturn/gutaxes/A/code/validity.py
Validity: Spearman of the difficulty score (EASY 0, MEDIUM 1, HARD 2) with each objective solve measure (higher = harder), within
benchmark (ProcessBench within source), within gold class for pointwise items (simple mean of the two classes), mean over benchmarks
weighted by items, question-cluster bootstrap within benchmark (B = 2,000, seed 0). Bar rho >= 0.20 with lower bound > 0.
Agreement: QA labeller vs first labeller on the 881 shared units: quadratic-weighted kappa, plain kappa, agreement, confusion.
Cramer's V of difficulty vs BRIEF33 checkability on all 8,808 units. Hand-check sample: per benchmark the 20 uids with the smallest
sha256('BRIEF34:HC:<uid>'). Outputs A/out/validity.json, A/out/hand_check.csv. Reads gold only to split the validity gate by class."""
import glob, hashlib, json, os, sys
import numpy as np, pandas as pd
from scipy.stats import spearmanr
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "../../../..")); os.chdir(ROOT)
sys.path.insert(0, "overturn/gutaxes/A/code"); import labels_io  # noqa: E402
sys.path.insert(0, "overturn/checkroute/analysis"); import frozen as F  # noqa: E402
A = "overturn/gutaxes/A"; B = 2000; SEED = 0
DEV_M = ["mtbench_math_verdicts", "bbeh", "bff", "processbench"]; HELD_M = ["ppe", "financebench"]

def rho(x, y):
    if len(x) < 5 or np.std(x) == 0 or np.std(y) == 0: return np.nan
    return spearmanr(x, y).correlation

def bench_rho(G, col, idx=None):
    """rho for one benchmark: within stratum, within gold class for pointwise items; strata averaged by items."""
    G = G if idx is None else G.iloc[idx]
    vals, ws = [], []
    for _, S in G.groupby("solve_stratum"):
        if (S.format == "absolute").all():
            r = [rho(Sg.score.values, Sg[col].values) for _, Sg in S.groupby("gold")]; r = [v for v in r if np.isfinite(v)]
            v = np.mean(r) if r else np.nan
        else: v = rho(S.score.values, S[col].values)
        if np.isfinite(v): vals.append(v); ws.append(len(S))
    return (np.average(vals, weights=ws), len(G)) if vals else (np.nan, 0)

def gate(O, benches, col="solve_diff", alt=None):
    rng = np.random.default_rng(SEED); per = {}; groups = {}
    for b in benches:
        G = O[(O.bench == b) & O[alt.get(b, col) if alt else col].notna()].copy()
        if alt and b in alt: G = G.assign(**{col: G[alt[b]]})
        G = G.reset_index(drop=True); groups[b] = G; per[b] = bench_rho(G, col)
    w = np.array([per[b][1] for b in benches], float); pt_ = np.average([per[b][0] for b in benches], weights=w)
    draws = []
    cl = {b: (G.qid.values, np.unique(G.qid.values)) for b, G in groups.items()}
    idx_by = {b: {q: np.where(G.qid.values == q)[0] for q in cl[b][1]} for b, G in groups.items()}
    for _ in range(B):
        vs = []
        for b in benches:
            qs = cl[b][1]; pick = rng.choice(len(qs), len(qs)); idx = np.concatenate([idx_by[b][qs[i]] for i in pick])
            vs.append(bench_rho(groups[b], col, idx)[0])
        vs = np.array(vs); ok = np.isfinite(vs); draws.append(np.average(vs[ok], weights=w[ok]) if ok.any() else np.nan)
    d = np.array(draws); d = d[np.isfinite(d)]
    lo, hi = np.percentile(d, [2.5, 97.5])
    return dict(rho=round(float(pt_), 4), lo=round(float(lo), 4), hi=round(float(hi), 4), passes=bool(pt_ >= 0.20 and lo > 0),
                per_bench={b: dict(rho=round(float(per[b][0]), 4), items=int(per[b][1])) for b in benches})

def qwk(a, b, k=3):
    a, b = np.asarray(a), np.asarray(b); O_ = np.zeros((k, k))
    for i, j in zip(a, b): O_[i, j] += 1
    W = np.array([[(i - j) ** 2 / (k - 1) ** 2 for j in range(k)] for i in range(k)])
    E = np.outer(O_.sum(1), O_.sum(0)) / O_.sum()
    return 1 - (W * O_).sum() / (W * E).sum()

def cramers_v(x, y):
    ct = pd.crosstab(x, y).values; n = ct.sum(); E = np.outer(ct.sum(1), ct.sum(0)) / n
    chi2 = ((ct - E) ** 2 / E).sum(); return float(np.sqrt(chi2 / (n * (min(ct.shape) - 1))))

def raw_why():
    rows = {}
    for p in sorted(glob.glob("overturn/gutaxes/labels/D*.jsonl")):
        for l in open(p):
            if l.strip():
                o = json.loads(l); rows.setdefault(o["uid"], o.get("why", ""))
    return rows

if __name__ == "__main__":
    Ld, info = labels_io.read_diff("primary"); Lq, infoq = labels_io.read_diff("qa")
    O = pd.read_parquet(f"{A}/data/objective.parquet").merge(Ld[["uid", "diff", "score"]], on="uid", how="left")
    miss = int(O.score.isna().sum()); O["score"] = O.score.fillna(1)
    res = dict(labels=info, qa_labels=infoq, objective_items_without_label=miss)
    res["validity"] = dict(dev=gate(O, DEV_M), held=gate(O, HELD_M), both=gate(O, DEV_M + HELD_M),
                           dev_bbeh_loo=gate(O, DEV_M, alt={"bbeh": "bbeh_loo"}))
    # agreement
    J = Lq.merge(Ld, on="uid", suffixes=("_qa", "_first")); a, b = J.score_first.values.astype(int), J.score_qa.values.astype(int)
    po = float((a == b).mean()); pe = sum(float((a == c).mean()) * float((b == c).mean()) for c in range(3)); k3 = (po - pe) / (1 - pe)
    rng = np.random.default_rng(SEED); bs = []
    for _ in range(B):
        i = rng.choice(len(a), len(a)); bs.append(qwk(a[i], b[i]))
    res["agreement"] = dict(n=len(J), agree=round(po, 4), kappa=round(k3, 4), qwk=round(float(qwk(a, b)), 4),
                            qwk_ci=[round(float(v), 4) for v in np.percentile(bs, [2.5, 97.5])], qwk_below_0_4=bool(qwk(a, b) < 0.4),
                            within_one=round(float((abs(a - b) <= 1).mean()), 4),
                            confusion=pd.crosstab(J.diff_first, J.diff_qa).to_dict(),
                            first_dist=J.diff_first.value_counts().to_dict(), qa_dist=J.diff_qa.value_counts().to_dict())
    # Cramer's V against BRIEF33 checkability
    C = F.read_labels(); X = Ld.merge(C[["uid", "label"]], on="uid")
    res["cramers_v_vs_checkability"] = dict(n=len(X), v=round(cramers_v(X["diff"], X.label), 4), above_0_6=bool(cramers_v(X["diff"], X.label) > 0.6),
                                            table=pd.crosstab(X.label, X["diff"]).to_dict())
    json.dump(res, open(f"{A}/out/validity.json", "w"), indent=1, default=str)
    # hand-check sample (no gold)
    I = pd.read_parquet("overturn/checkroute/data/items_all.parquet")[["uid", "bench", "question", "answer", "format"]].drop_duplicates(["uid", "bench"])
    I = I.merge(Ld[["uid", "diff"]], on="uid"); why = raw_why(); I["why"] = I.uid.map(why)
    I["h"] = I.uid.map(lambda u: hashlib.sha256(f"BRIEF34:HC:{u}".encode()).hexdigest())
    HC = I.sort_values("h").groupby("bench").head(20).sort_values(["bench", "h"])
    HC["excerpt"] = [(q or "")[:600].replace("\n", " ") + (" || ANSWER: " + a[:300].replace("\n", " ") if isinstance(a, str) and a else "") for q, a in zip(HC.question, HC.answer)]
    HC[["bench", "uid", "diff", "why", "format", "excerpt"]].assign(fits="").to_csv(f"{A}/out/hand_check.csv", index=False)
    print(json.dumps({k: v for k, v in res.items() if k != "cramers_v_vs_checkability"} | {"cramers_v": res["cramers_v_vs_checkability"]["v"]}, indent=1, default=str))
