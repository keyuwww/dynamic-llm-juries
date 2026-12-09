"""SAUD v2: recompute the exploratory rows that CONF.md and DISC.md lean on, from my own wide frames (b_main.py). Writes b_explore.json."""
import json, sys, os, glob, re
import numpy as np, pandas as pd
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from b_core import *  # noqa

IT = {x["id"]: x for x in items()}
L = {}
for p in sorted(glob.glob(f"{GX}/labels/D[0-9]*.jsonl")):
    for l in open(p):
        try: r = json.loads(l)
        except Exception: continue
        d_ = r.get("diff") or r.get("difficulty")
        if r.get("uid") and d_ in ("EASY", "MEDIUM", "HARD"): L.setdefault(r["uid"], d_)
out = {}


def ans(x): return " ".join(c["content"] for c in (x.get("conv") or []) if c["role"] == "assistant")


def norm(s): return re.sub(r"\s+", " ", s.strip().lower()).rstrip(".")


def cc(X):
    c = core(X); return {k: c.get(k) for k in ("n", "nq", "G0", "R0", "G1", "R1", "gain0", "gain1", "A", "G1_R1")}


for s in ("dev", "conf"):
    Wd = pd.read_parquet(f"{W}/b_{s}_wide_mine.parquet"); X = Wd[core_mask(Wd)].copy(); o = {}
    X["diff"] = X.uid.map(L); o["diff_missing"] = int(X["diff"].isna().sum()); X["diff"] = X["diff"].fillna("MEDIUM")
    o["by_diff"] = {d: cc(G) for d, G in X.groupby("diff")}
    fb = X[X.bench == "financebench"].copy()
    both = fb.groupby("qid").gold.transform(lambda v: 0 < v.mean() < 1)
    o["fb_both_label"] = dict(of=int(fb.qid.nunique()), **cc(fb[both]))
    fb["verb"] = fb.item_id.map(lambda i: norm(IT[i]["ref"]) in norm(ans(IT[i])))
    o["fb_verbatim_items"] = int(fb[fb.verb].item_id.nunique()); o["fb_verbatim_gold1"] = round(float(fb[fb.verb].gold.mean()), 3)
    o["fb_verbatim"] = cc(fb[fb.verb]); o["fb_not_verbatim"] = cc(fb[~fb.verb])
    o["fb_not_verbatim_by_gold"] = {int(g): cc(G) for g, G in fb[~fb.verb].groupby("gold")}
    o["fb_by_gold"] = {int(g): cc(G) for g, G in fb.groupby("gold")}
    # gold-balanced FB A: mean of the gold=1 and gold=0 A, same draws
    for nm, Z in (("fb", fb), ("fb_not_verbatim", fb[~fb.verb]), ("pooled", X)):
        Wt = weights(Z.qc.values); a = ((Z.okr_0 - Z.okg_0) - (Z.okr_1 - Z.okg_1)).values
        g1 = (Z.gold == 1).values
        v = 0.5 * ((Wt[:, g1] * a[g1]).sum(1) / Wt[:, g1].sum(1).clip(1e-9) + (Wt[:, ~g1] * a[~g1]).sum(1) / Wt[:, ~g1].sum(1).clip(1e-9))
        v = v[np.isfinite(v)]
        o[f"{nm}_A_gold_balanced"] = [round(100 * v[0], 2), round(100 * np.percentile(v[1:], 2.5), 2), round(100 * np.percentile(v[1:], 97.5), 2)]
    # FB numeric-overlap terciles are the skeptic's; skip. PPE key types
    pp = X[X.bench == "ppe"].copy(); k = pp.item_id.map(lambda i: IT[i]["ref"].strip())
    pp["kt"] = ["number" if s_ == "math" else ("AB" if v in ("A", "B") else "C-J") for s_, v in zip(pp.subset, k)]
    o["ppe_key"] = {t: dict(items=int(G.item_id.nunique()), **cc(G)) for t, G in pp.groupby("kt")}
    o["ppe_letters"] = cc(pp[pp.kt != "number"])
    o["ppe_math_R0"] = round(100 * pp[pp.kt == "number"].okr_0.mean(), 1)
    o["ppe_R1_by_subset"] = {t: round(100 * G.okr_1.mean(), 1) for t, G in pp.groupby("subset")}
    # letter shortcut on A/B keys (DISC): raw gut with the key, by whether the key letter labels the correct response
    ab = pp[pp.kt == "AB"].copy()
    ab["key_is_correct_label"] = [(IT[i]["ref"].strip() == "A") == (g == 1) for i, g in zip(ab.item_id, ab.gold)]
    o["ab_shortcut"] = {str(b): dict(n=len(G), raw_G1=round(100 * G.okraw_1.mean(), 1), raw_G0=round(100 * G.okraw_0.mean(), 1))
                        for b, G in ab.groupby("key_is_correct_label")}
    # leave-one-cluster-out range for FB A (fragility)
    qs = fb.qc.unique(); a = ((fb.okr_0 - fb.okg_0) - (fb.okr_1 - fb.okg_1))
    lo = [100 * a[fb.qc != q].mean() for q in qs]; o["fb_A_loco"] = [round(min(lo), 2), round(max(lo), 2)]
    # FB placebo copy-vs-check and Gpl by set already in b_main
    # verbatim definitions: how many FB items in each split hold the reference verbatim (all items, not only juror rows)
    out[s] = o

# verbatim rate over all FB items by gold (PILOT claim 19.2% of correct, 0.4% of wrong)
fbi = [x for x in IT.values() if x["bench"] == "financebench"]
out["fb_verbatim_all"] = {g: round(float(np.mean([norm(x["ref"]) in norm(ans(x)) for x in fbi if int(x["label"]) == g])), 4) for g in (0, 1)}
out["fb_verbatim_by_split"] = {sp: int(sum(norm(x["ref"]) in norm(ans(x)) for x in fbi if x["bsplit"] == sp)) for sp in ("cal", "dev", "conf")}
json.dump(out, open(f"{W}/b_explore.json", "w"), indent=1, default=lambda o: o.item() if hasattr(o, "item") else str(o))
print(json.dumps(out, indent=1, default=lambda o: o.item() if hasattr(o, "item") else str(o)))
