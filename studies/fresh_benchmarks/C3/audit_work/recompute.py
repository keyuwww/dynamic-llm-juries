"""C3A independent recompute of CONF.md's deciding numbers from raw reads. Own code; does not import analyze.py.
Run from ROOT: ../.venv/bin/python -W ignore overturn/gutpaper/promote/C3/audit_work/recompute.py"""
import json, hashlib
import numpy as np, pandas as pd
from scipy.stats import rankdata
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import roc_auc_score
C3 = "overturn/gutpaper/promote/C3"; J = ["oss20", "oss120", "q36"]
L = lambda p: [json.loads(l) for l in open(p)]
it = pd.DataFrame(L(f"{C3}/data/items.jsonl")); it["gold"] = it.label.astype(int)
CHECK = {("verifybench", None), ("summedits", None), ("felm", "math"), ("felm", "reasoning"), ("rmbench", "math"), ("rmbench", "code")}
HOL = {("sciarena", None), ("felm", "writing_rec"), ("rmbench", "chat")}
def cls(r):
    for S, n in ((CHECK, "CHECK"), (HOL, "HOL")):
        if (r.bench, None) in S or (r.bench, r.raw_subset) in S: return n
    return "OTHER"
it["klass"] = it.apply(cls, axis=1)
# open guts: g = -margin (positive favours CORRECT / A); check sign on cal
for j in J:
    o = pd.DataFrame(L(f"{C3}/raw/{j}__gut.jsonl")).drop_duplicates("item_id", keep="last").set_index("item_id")
    it[f"g_{j}"] = -it.id.map(o.margin).astype(float)
cal = it[it.role == "cal"]
print("sign check, cal AUROC of open g vs gold:", {j: round(roc_auc_score(cal.gold, cal[f"g_{j}"]), 3) for j in J})
# CONF-CAL per judge x bench
nonpos = 0
for j in J:
    it[f"c_{j}"] = np.nan
    for b, cb in cal.groupby("bench"):
        f = LogisticRegression().fit(cb[[f"g_{j}"]].values, cb.gold.values); a, s = f.intercept_[0], f.coef_[0, 0]
        m = it.bench == b
        if s <= 0: nonpos += 1; it.loc[m, f"c_{j}"] = 0.0
        else: it.loc[m, f"c_{j}"] = np.abs(a + s * it.loc[m, f"g_{j}"])
print("CONF-CAL slopes <= 0:", nonpos)
it["open"] = it[[f"c_{j}" for j in J]].mean(1); it["oss"] = it[["c_oss20", "c_oss120"]].mean(1); it["qw"] = it.c_q36
# frontier
def last_ok(p):
    d = pd.DataFrame(L(p)); d = d[d.cls.notna()] if "cls" in d else d
    return d.drop_duplicates("item_id", keep="last").set_index("item_id")
fg, fr = last_ok(f"{C3}/raw/gut.jsonl"), last_ok(f"{C3}/raw/rsn.jsonl")
it["fg"] = it.id.map(fg.g).astype(float); it["fa"] = it.fg.abs()
V = {"CORRECT": 1, "INCORRECT": 0, "A": 1, "B": 0}
it["f_gut"] = (it.fg > 0).astype(int); it["f_rsn"] = it.id.map(fr.cls).map(V)
it["f_rsn"] = it.f_rsn.fillna(it.f_gut).astype(int)
it["f_rtok"] = it.id.map(fr.usage.map(lambda u: u["completion_tokens"]))
it["openmaj"] = (sum((it[f"g_{j}"] > 0).astype(int) for j in J) >= 2).astype(int)
S = it[it.role == "scored"].reset_index(drop=True)
print("scored", len(S), "with all open g and frontier g:", int(S[[f"g_{j}" for j in J] + ["fg"]].notna().all(1).sum()))
S["tie"] = S.id.map(lambda i: int(hashlib.sha256(f"BRIEF35:C3:tie:{i}".encode()).hexdigest(), 16))
def hrank(x, t):
    o = np.lexsort((t, x)); r = np.empty(len(x)); r[o] = np.arange(len(x)); return r
def rho1(x, y, t, avg=False):
    if avg: return np.corrcoef(rankdata(x), rankdata(y))[0, 1]
    return np.corrcoef(hrank(x, t), hrank(y, t))[0, 1]
def pooled(D, a, b, avg=False, nmin=20):
    z = []; w = []
    for _, d in D.groupby("bench"):
        if len(d) < nmin: continue
        r = rho1(d[a].values, d[b].values, d.tie.values, avg); z.append(np.arctanh(np.clip(r, -.99, .99))); w.append(len(d) - 3)
    return float(np.tanh(np.average(z, weights=w)))
rng = np.random.default_rng(12345)
groups = {b: d for b, d in S.groupby("bench")}
def boot_idx():
    out = []
    for b, d in groups.items():
        qs = d.qid.unique(); pick = rng.choice(qs, len(qs))
        for q in pick: out.extend(d.index[d.qid == q])
    return np.array(out)
IDX = [boot_idx() for _ in range(2000)]
def ci(fn, D=S):
    v = np.array([fn(D.loc[ix].reset_index(drop=True)) for ix in IDX] if D is S else []); return np.percentile(v, [2.5, 97.5])
def ci_sub(fn, mask):
    v = []
    for ix in IDX:
        d = S.loc[ix]; d = d[mask.loc[ix].values].reset_index(drop=True); v.append(fn(d))
    return np.nanpercentile(v, [2.5, 97.5])
out = {}
def rep(name, fn, mask=None):
    val = fn(S if mask is None else S[mask].reset_index(drop=True)); lo, hi = ci(fn) if mask is None else ci_sub(fn, mask)
    out[name] = (val, lo, hi); print(f"{name:48s} {val:+.3f} [{lo:+.3f}, {hi:+.3f}]")
rep("primary rho open vs frontier |g|", lambda d: pooled(d, "open", "fa"))
rep("gpt-oss mean", lambda d: pooled(d, "oss", "fa"))
rep("q36", lambda d: pooled(d, "qw", "fa"))
for j in ("oss20", "oss120"): rep(j, lambda d, j=j: pooled(d, f"c_{j}", "fa"))
rep("open to open (oss mean vs q36)", lambda d: pooled(d, "oss", "qw"))
print("average ranks primary", round(pooled(S, "open", "fa", avg=True), 3))
print("equal benchmark weights: n per bench", S.bench.value_counts().to_dict())
print("by bench", {b: round(rho1(d.open.values, d.fa.values, d.tie.values), 2) for b, d in S.groupby("bench")})
print("oss120 by bench", {b: round(rho1(d.c_oss120.values, d.fa.values, d.tie.values), 2) for b, d in S.groupby("bench")})
print("leave one bench out", {b: round(pooled(S[S.bench != b], "open", "fa"), 3) for b in groups})
cap = S.fa.max(); print("frontier |g| cap", round(cap, 2), "share at cap", round((S.fa >= cap - 1e-9).mean(), 3),
      "share tied", round(S.fa.duplicated(keep=False).mean(), 3), "rho dropping capped", round(pooled(S[S.fa < cap - 1e-9], "open", "fa"), 3))
# benchmark-resampled interval
bs = list(groups); v = []
r2 = np.random.default_rng(7)
for _ in range(2000):
    pick = r2.choice(bs, len(bs)); parts = []
    for k, b in enumerate(pick):
        d = groups[b]; qs = d.qid.unique(); q = r2.choice(qs, len(qs))
        parts.append(pd.concat([d[d.qid == x] for x in q]).assign(bench=f"{b}#{k}"))
    v.append(pooled(pd.concat(parts), "open", "fa"))
print("benchmark-resampled interval", np.round(np.percentile(v, [2.5, 97.5]), 3))
# permutation null
r3 = np.random.default_rng(3); null = []
for _ in range(2000):
    P = S.copy(); P["fa"] = P.groupby("bench").fa.transform(lambda x: r3.permutation(x.values)); null.append(pooled(P, "open", "fa"))
null = np.array(null); print("perm null mean %.3f 95%% [%.3f, %.3f], p=%.4f" % (null.mean(), *np.percentile(null, [2.5, 97.5]), (1 + (null >= out["primary rho open vs frontier |g|"][0]).sum()) / 2001))
# agreement split
S["agree"] = S.f_gut == S.openmaj; print("disagree items", int((~S.agree).sum()), "of", len(S))
rep("agree: rho", lambda d: pooled(d, "open", "fa", nmin=0), S.agree)
rep("agree: open to open", lambda d: pooled(d, "oss", "qw", nmin=0), S.agree)
rep("disagree: rho", lambda d: pooled(d, "open", "fa", nmin=0), ~S.agree)
rep("disagree: open to open", lambda d: pooled(d, "oss", "qw", nmin=0), ~S.agree)
D = S[~S.agree]; print("disagree pooled (one rank, no bench split) rho", round(rho1(D.open.values, D.fa.values, D.tie.values), 3),
      "mean open conf agree/disagree", round(S[S.agree].open.mean(), 2), round(D.open.mean(), 2), "mean |g|", round(S[S.agree].fa.mean(), 1), round(D.fa.mean(), 1),
      "unanimous open among disagree", int(((sum((D[f'g_{j}'] > 0).astype(int) for j in J)) % 3 == 0).sum()), "per bench", D.bench.value_counts().to_dict())
# correctness partialled: within bench, residualise hash ranks on [frontier gut correct, open majority correct]
S["f_ok"] = (S.f_gut == S.gold).astype(int); S["o_ok"] = (S.openmaj == S.gold).astype(int)
def partial(d):
    z = []; w = []
    for _, x in d.groupby("bench"):
        X = np.c_[np.ones(len(x)), x.f_ok, x.o_ok]
        ra, rb = hrank(x.open.values, x.tie.values), hrank(x.fa.values, x.tie.values)
        ea = ra - X @ np.linalg.lstsq(X, ra, rcond=None)[0]; eb = rb - X @ np.linalg.lstsq(X, rb, rcond=None)[0]
        r = np.corrcoef(ea, eb)[0, 1]; z.append(np.arctanh(np.clip(r, -.99, .99))); w.append(len(x) - 3)
    return float(np.tanh(np.average(z, weights=w)))
rep("correctness partialled (frontier gut + open maj)", partial)
rep("both guts right", lambda d: pooled(d, "open", "fa", nmin=0), (S.f_ok == 1) & (S.o_ok == 1))
# frontier gain by class
S["g_acc"] = (S.f_gut == S.gold).astype(float); S["r_acc"] = (S.f_rsn == S.gold).astype(float); S["gain"] = S.r_acc - S.g_acc
for k in ("CHECK", "HOL", "OTHER"):
    m = S.klass == k; x = S[m]
    rep(f"gain {k} n={m.sum()} gut {100*x.g_acc.mean():.1f} rsn {100*x.r_acc.mean():.1f}", lambda d: 100 * d.gain.mean(), m)
rep(f"gain all gut {100*S.g_acc.mean():.1f} rsn {100*S.r_acc.mean():.1f}", lambda d: 100 * d.gain.mean())
rep("CHECK - HOL", lambda d: 100 * (d[d.klass == "CHECK"].gain.mean() - d[d.klass == "HOL"].gain.mean()))
# verdict-change AUROC
S["chg"] = (S.f_rsn != S.f_gut).astype(int); print("frontier verdict changes", int(S.chg.sum()), "of", len(S))
rep("AUROC low open conf", lambda d: roc_auc_score(d.chg, -d.open))
rep("AUROC low frontier |g|", lambda d: roc_auc_score(d.chg, -d.fa + 1e-9 * hrank(d.fa.values, d.tie.values) * 0))
rep("AUROC open - frontier", lambda d: roc_auc_score(d.chg, -d.open) - roc_auc_score(d.chg, -d.fa))
# routing within bench
def route(d, col, share):
    acc = []
    for _, x in d.groupby("bench"):
        k = int(round(share * len(x))); o = np.lexsort((x.tie.values, x[col].values)); use = np.zeros(len(x), bool); use[o[:k]] = True
        acc.append(np.where(use, x.r_acc, x.g_acc))
    return 100 * np.concatenate(acc).mean()
for sh in (.25, .5):
    rnd = 100 * (S.g_acc.mean() + sh * S.gain.mean())
    print(f"route {sh:.0%}: open {route(S,'open',sh):.1f} frontier {route(S,'fa',sh):.1f} random(expected) {rnd:.1f}")
    rep(f"  open - frontier at {sh:.0%}", lambda d, sh=sh: route(d, "open", sh) - route(d, "fa", sh))
# open tuned gut accuracy (cal threshold) and noise floor
for j in J:
    acc = []
    for b, x in S.groupby("bench"):
        cb = cal[cal.bench == b]; f = LogisticRegression().fit(cb[[f"g_{j}"]].values, cb.gold.values); a, s = f.intercept_[0], f.coef_[0, 0]
        thr = -a / s if s > 0 else 0.0; acc.append(((x[f"g_{j}"] > thr).astype(int) == x.gold).values)
    print(j, "tuned gut acc", round(100 * np.concatenate(acc).mean(), 1))
n1, n2 = last_ok(f"{C3}/raw/gut_s1.jsonl"), last_ok(f"{C3}/raw/gut_s2.jsonl"); ids = n1.index
print("noise: items", len(ids), "text equal s1/s2 vs s0", int((n1.text == fg.loc[ids].text).sum()), int((n2.text == fg.loc[ids].text).sum()),
      "g equal", int((n1.g == fg.loc[ids].g).sum()), int((n2.g == fg.loc[ids].g).sum()),
      "flips", int(((n1.g > 0) != (fg.loc[ids].g > 0)).sum() + ((n2.g > 0) != (fg.loc[ids].g > 0)).sum()),
      "median |d|g||", float(np.median(np.r_[(n1.g.abs() - fg.loc[ids].g.abs()).abs(), (n2.g.abs() - fg.loc[ids].g.abs()).abs()])),
      "noise ids scored?", bool(set(ids) <= set(S.id)))
print("frontier gut verdict-token p<0.5:", int((np.exp(fg.loc[S.id].lp) < 0.5).sum()))
S.to_csv(f"{C3}/audit_work/frame_audit.csv", index=False)
