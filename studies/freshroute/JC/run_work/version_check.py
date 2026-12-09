"""BRIEF45 JRUN3 version check (exploratory, DEVIATIONS.md section 4): jev-1.13 partial answers (JC/jev_v113/, OpenRouter,
typesafe/jev-1.13-20260917) vs jev-1.14.0 answers (JC/jev/, Shopify) on the overlapping questions. Reads Jev caches and qmap (for the
set split only). No reads, gold, verdicts or Claude labels. Intervals: 95% bootstrap over questions, B = 2,000, seed 0.
Run from interp_oct17: ../.venv/bin/python overturn/freshroute/JC/run_work/version_check.py > .../version_check.json"""
import json, sys
import numpy as np, pandas as pd
JC = "overturn/freshroute/JC"; B, SEED = 2000, 0
CL = ["REASONING", "HOLISTIC", "MIXED"]


def rd(p):
    return pd.DataFrame([json.loads(l) for l in open(p) if l.strip()]).drop_duplicates("qkey", keep="first")


def kappa(a, b, cats):
    a, b = np.asarray(a), np.asarray(b); po = (a == b).mean()
    pe = sum((a == c).mean() * (b == c).mean() for c in cats)
    return (po - pe) / (1 - pe) if pe < 1 else np.nan


def stats(a, b, cats):
    rng = np.random.default_rng(SEED); n = len(a); ag, ka = [], []
    for _ in range(B):
        i = rng.integers(0, n, n); ag.append((a[i] == b[i]).mean()); ka.append(kappa(a[i], b[i], cats))
    q = lambda v: [round(float(x), 4) for x in np.nanpercentile(v, [2.5, 97.5])]  # noqa: E731
    return dict(n=int(n), agree=round(float((a == b).mean()), 4), agree_ci=q(ag), kappa=round(float(kappa(a, b, cats)), 4), kappa_ci=q(ka))


def main():
    old_c, new_c = rd(f"{JC}/jev_v113/choice.jsonl"), rd(f"{JC}/jev/choice.jsonl")
    old_n, new_n = rd(f"{JC}/jev_v113/noul.jsonl"), rd(f"{JC}/jev/noul.jsonl")
    sets = pd.read_parquet(f"{JC}/data/qmap.parquet", columns=["qkey", "set"]).drop_duplicates("qkey").set_index("qkey")["set"]
    M = old_c.merge(new_c, on="qkey", suffixes=("_113", "_114"))
    out = dict(models_113=sorted(set(old_c.jev_model)), models_114=sorted(set(new_c.jev_model)), n_113=len(old_c), n_114=len(new_c))
    M["set"] = M.qkey.map(sets)
    for name, D in [("all", M)] + [(s, M[M.set == s]) for s in ("checkroute", "fresh")]:
        a3, b3 = D.label_113.values, D.label_114.values
        two = lambda s: np.where(s == "HOLISTIC", "HOLISTIC", "REASONING")  # noqa: E731
        r = dict(three_way=stats(a3, b3, CL), two_way=stats(two(a3), two(b3), ["REASONING", "HOLISTIC"]))
        p113 = np.array([p["HOLISTIC"] for p in D.probs_113]); p114 = np.array([p["HOLISTIC"] for p in D.probs_114])
        r["p_holistic_pearson"] = round(float(np.corrcoef(p113, p114)[0, 1]), 4)
        r["p_holistic_mean_abs_diff"] = round(float(np.abs(p113 - p114).mean()), 4)
        r["identical_probs_share"] = round(float(np.mean([all(abs(x[k] - y[k]) < 1e-9 for k in CL) for x, y in zip(D.probs_113, D.probs_114)])), 4)
        r["labels_113"] = {c: int((a3 == c).sum()) for c in CL}; r["labels_114"] = {c: int((b3 == c).sum()) for c in CL}
        r["confusion_113_rows_114_cols"] = pd.crosstab(pd.Series(a3, name="v113"), pd.Series(b3, name="v114")).to_dict()
        out[f"choice_{name}"] = r
    N = old_n.merge(new_n, on="qkey", suffixes=("_113", "_114"))
    out["noul"] = dict(n=len(N), pearson=round(float(np.corrcoef(N.p_check_113, N.p_check_114)[0, 1]), 4),
                       mean_abs_diff=round(float((N.p_check_113 - N.p_check_114).abs().mean()), 4),
                       max_abs_diff=round(float((N.p_check_113 - N.p_check_114).abs().max()), 4))
    print(json.dumps(out, indent=1))


if __name__ == "__main__":
    main()
