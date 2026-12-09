"""AUD: recompute X5 from X5/run/raw with own parsers, own bagged gut with problem-level leave-out, paired problem bootstrap."""
import json, os, sys
import numpy as np, pandas as pd
sys.path.insert(0, os.path.dirname(__file__))
from alib import *  # noqa

JUR = ["oss20", "oss120", "q36"]; FAM = dict(oss20="oss", oss120="oss", q36="qwen")
RB = json.load(open(f"{P}/freeze/out_b/results.json")); X5R = RB["x5"]
X = pd.read_parquet(f"{P}/X5/x5_pairs.parquet")
probs = sorted(X[X.split == "test"].x5_id.unique())
nz = set(sorted(probs, key=lambda u: sha_int(f"BRIEF46:FRZB:x5noise|{u}"))[:int(round(0.10 * len(probs)))])
pil = set(sorted(probs, key=lambda u: sha_int(f"BRIEF46:FRZB:x5pilot|{u}"))[:28])
X["noise"] = (X.split == "test") & X.x5_id.isin(nz); X["pilot"] = (X.split == "cal") | X.x5_id.isin(pil)
alias = X.groupby(["question", "response_a", "response_b"]).item_id.apply(list); al = {u: ids for ids in alias for u in ids}
rows = []; chk = dict(n=0, rsn_mismatch=0, gut_mismatch=0, alias=0)
for j in JUR:
    G = {r["item_id"]: r for r in jl(f"{P}/X5/run/raw/{j}__gut.jsonl")}; Rr = {r["item_id"]: r for r in jl(f"{P}/X5/run/raw/{j}__rsn.jsonl")}
    R2 = {r["item_id"]: r for r in jl(f"{P}/X5/run/raw/{j}__rsn2.jsonl")}
    FR = {r["src_key"]: r["margin"] for r in jl(f"{P}/X5/run/raw/{j}__forced.jsonl") if r.get("src_key")}
    def get(d, u, s=""):
        if u + s in d: return d[u + s]
        for v in al.get(u, []):
            if v + s in d: chk["alias"] += 1; return d[v + s]
        return None
    for r in X.itertuples():
        g = get(G, r.item_id); rr = get(Rr, r.item_id)
        if g is None or rr is None: continue
        m = gut_margin_m(g); v = rsn_verdict(rr, FAM[j]); chk["n"] += 1; chk["rsn_mismatch"] += int(v != rr["v"])
        if g.get("margin") is not None and np.isfinite(m): chk["gut_mismatch"] += int(abs(-g["margin"] - m) > 1e-6)
        fm = FR.get(rr.get("key"), np.nan); fm = np.nan if fm is None else fm
        r2 = R2.get(r.item_id); v2 = rsn_verdict(r2, FAM[j]) if r2 else np.nan
        gs = get(G, r.item_id, "-sw"); msw = -gut_margin_m(gs) if gs is not None else np.nan
        rows.append(dict(judge=j, pid=r.item_id, m=m, msw=msw, rsn01=v if v in (0, 1) else (int(fm < 0) if np.isfinite(fm) else 0), unp=int(v == -1),
                         len_stop=int("length" in str(rr.get("finish"))), rsn2=(v2 if v2 in (0, 1) else 0) if r2 else np.nan))
print("parse check", chk)
D = pd.DataFrame(rows).merge(X.drop(columns=["question", "response_a", "response_b", "response", "good", "bad"]).rename(columns={"item_id": "pid"}), on="pid")
print("rows", len(D), D.groupby(["judge", "arm", "split"]).size().to_dict())
pl = D[D.pilot]; print("pilot parse min", round(pl.groupby(["judge", "arm"]).apply(lambda g: (g.unp == 0).mean()).min(), 4),
                       "unparsed all cap hits", bool(((pl.unp == 1) <= (pl.len_stop == 1)).all()))
D["gut01"] = np.where(np.isfinite(D.m), (D.m > 0).astype(int), -1)
D["ok_r"] = (D.rsn01 == D.gold).astype(float); D["ok_raw"] = (D.gut01 == D.gold).astype(float)
thr = {j: logit_thr(g.m, g.gold) for j, g in D[D.split == "cal"].groupby("judge")}
print("fixed 52-cal thresholds", {j: round(t, 3) for j, t in thr.items()}, "frozen", RB["x5"]["thresholds_fixed_52cal"])
D["ok_tf"] = (np.where(np.isfinite(D.m), (D.m > D.judge.map(thr)).astype(int), 0) == D.gold).astype(float)
D = D.reset_index(drop=True); D["ok_t"] = np.nan
pids = np.array(sorted(D.pid.unique())); qof = D.drop_duplicates("pid").set_index("pid").qcluster
order = [pids[np.argsort([sha_int(f"BRIEF46:FRZB:bag:{kk}|{u}") for u in pids])[:30]] for kk in range(1, 201)]
for j, g in D.groupby("judge"):
    gi = g.set_index("pid"); te = D.index[(D.judge == j) & (D.split == "test")]
    m = D.loc[te, "m"].values; y = D.loc[te, "gold"].values; tq = D.loc[te, "qcluster"].values; acc = np.zeros(len(te)); cnt = np.zeros(len(te))
    for pick in order:
        pk = [u for u in pick if u in gi.index]; t = logit_thr(gi.loc[pk].m.values, gi.loc[pk].gold.values)
        out = ~np.isin(tq, qof.loc[pick].values); ok = (np.where(np.isfinite(m), (m > t).astype(int), 0) == y); acc[out] += ok[out]; cnt[out] += 1
    D.loc[te, "ok_t"] = np.where(cnt > 0, acc / np.maximum(cnt, 1), np.nan)
D["gain"] = D.ok_r - D.ok_t; D["gain_f"] = D.ok_r - D.ok_tf
T = D[(D.split == "test") & D.ok_t.notna()].copy(); print("test rows", len(T), "problems", T.qcluster.nunique())


def pdelta(T, col="gain", seed=0, rw=None):
    W = cw(T.qcluster.values, seed)
    if rw is not None: W = W * rw[None, :]
    x = T[col].values.astype(float); tw = (T.arm == "twin").values
    vt = (W[:, tw] * x[tw]).sum(1) / W[:, tw].sum(1); vo = (W[:, ~tw] * x[~tw]).sum(1) / W[:, ~tw].sum(1); return vt - vo, vt, vo


def sh(name, mine, frozen):
    ok = all(abs(mine[k] - frozen[k]) < 0.006 for k in ("pt", "lo", "hi", "lo90", "hi90") if k in frozen)
    print(f"  {name:40s} mine {fmt(mine)} 90% [{mine['lo90']:+.2f}, {mine['hi90']:+.2f}]   frozen {fmt(frozen)} 90% [{frozen['lo90']:+.2f}, {frozen['hi90']:+.2f}]  {'OK' if ok else 'DIFF'}")


d, vt, vo = pdelta(T); pr = X5R["primary"]
sh("X5 Delta", summ(d), pr["X5"]["block"]["delta"]); bs = d[1:]; print("    p(H0 Delta <= -4)", round((1 + (bs <= -0.04).sum()) / (len(bs) + 1), 5), "| seed 5:", fmt(summ(pdelta(T, seed=5)[0])))
sh("gain orig", summ(wmean(T[T.arm == "orig"].gain.values, T[T.arm == "orig"].qcluster.values)), pr["X5"]["gain_by_arm"]["orig"])
sh("gain twin", summ(wmean(T[T.arm == "twin"].gain.values, T[T.arm == "twin"].qcluster.values)), pr["X5"]["gain_by_arm"]["twin"])
sh("plan-literal 52-cal Delta", summ(pdelta(T, "gain_f")[0]), pr["X5"]["plan_fixed_cutoffs"]["block"]["delta"])
for j in JUR: sh(f"per judge {j}", summ(pdelta(T[T.judge == j])[0]), pr["per_judge"][j])
sec = X5R["secondary"]
sh("gut drop tuned", summ(pdelta(T, "ok_t")[0]), sec["gut_drop_on_twins_path_a"]["tuned"]); sh("reasoned drop", summ(pdelta(T, "ok_r")[0]), sec["gut_drop_on_twins_path_a"]["reasoned"])
for t_, g in T.groupby("tier"): sh(f"tier {t_}", summ(pdelta(g)[0]), sec["by_tier"][str(t_)])
sh("tiers 1+2", summ(pdelta(T[T.tier.isin([1, 2])])[0]), sec["tiers_1_and_2"])
for lv, g in T.groupby("level"): sh(f"level {lv}", summ(pdelta(g)[0]), sec["by_level"][str(lv)])
un = T.groupby("qcluster").shared.apply(lambda s: (s == "none").all()); Tu = T[T.qcluster.map(un)]
sh("no shared response problems", summ(pdelta(Tu)[0]), sec["no_shared_response_problems"]["delta"]); print("    problems", Tu.qcluster.nunique())
sh("without truncated rows", summ(pdelta(T[T.len_stop == 0])[0]), sec["without_truncated_rows"]["block"])
it = T.drop_duplicates("pid"); gp = it.assign(gpc=it.n_c_arm / (it.n_c_arm + it.n_w_arm)).drop_duplicates(["x5_id", "arm"]).groupby("arm").gpc.mean()
print("  generator pass rate by arm", (100 * gp).round(2).to_dict(), "frozen", sec["frtb_arm_confounds"]["generator_pass_rate_by_arm"])
T["gpc"] = T.n_c_arm / (T.n_c_arm + T.n_w_arm)
W = cw(T.qcluster.values, 0); y = T.gain.values; c = T.gpc.values; Z = np.c_[np.ones(len(T)), (T.arm == "twin").values.astype(float), c - c.mean()]
coef = np.array([np.linalg.lstsq(np.sqrt(w)[:, None] * Z, np.sqrt(w) * y, rcond=None)[0][1] for w in W])
sh("difficulty-adjusted", summ(coef), sec["frtb_arm_confounds"]["difficulty_adjusted_delta"])
tgt = T.longer_is_good.mean(); rw = np.ones(len(T))
for a in ("orig", "twin"):
    for v in (True, False):
        idx = ((T.arm == a) & (T.longer_is_good == v)).values; s_ = idx.sum() / (T.arm == a).sum(); rw[idx] = (tgt if v else 1 - tgt) / s_
sh("length-balanced", summ(pdelta(T, rw=rw)[0]), sec["frtb_arm_confounds"]["length_balanced_delta"])
dj = {j: pdelta(T[T.judge == j])[0] for j in JUR}; sh("q36 minus gpt-oss", summ(dj["q36"] - 0.5 * (dj["oss20"] + dj["oss120"])), sec["frtb_arm_confounds"]["q36_minus_gptoss_delta"])
print("  reasoned accuracy by judge x arm", {f"{j}|{a}": round(100 * g.ok_r.mean(), 1) for (j, a), g in T.groupby(["judge", "arm"])})
print("  tuned gut accuracy by judge x arm", {f"{j}|{a}": round(100 * g.ok_t.mean(), 1) for (j, a), g in T.groupby(["judge", "arm"])})
N = T[T.noise & T.rsn2.notna()]; print("  noise floor", {f"{j}|{a}": round((g.rsn01 == g.rsn2).mean(), 3) for (j, a), g in N.groupby(["judge", "arm"])})
print("  share of problem arms reusing one response (n_c or n_w == 1)", round(((it.drop_duplicates(['x5_id', 'arm']).n_c_arm == 1) | (it.drop_duplicates(['x5_id', 'arm']).n_w_arm == 1)).mean(), 3))
T.to_parquet(f"{P}/audit_work/x5_mine.parquet")
# Holm over four
pA = json.load(open(f"{P}/freeze/out_a/results.json"))["p_one_sided"]; ps = dict(P1a=pA["P1a"], X4=pA["X4"], X5=round((1 + (bs <= -0.04).sum()) / (len(bs) + 1), 5), P1b=1.0)
it_ = sorted(ps.items(), key=lambda kv: kv[1]); run = 0; adj = {}
for i, (k, p_) in enumerate(it_): run = max(run, min(1, (len(it_) - i) * p_)); adj[k] = round(run, 4)
print("  Holm over four", ps, "->", adj)
