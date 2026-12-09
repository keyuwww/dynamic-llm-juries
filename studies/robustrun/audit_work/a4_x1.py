"""AUD: recompute X1's primary probe (rl_raw), the gate, the plan-literal r1 and FRTB's r1d from X1/run/*.jsonl, with own item
rebuild (PROTOCOL_B B14 to B26 and section 6 F1), own tokenizer, own LCS."""
import json, math, os, re, sys
import numpy as np, pandas as pd
sys.path.insert(0, os.path.dirname(__file__))
from alib import *  # noqa

RB = json.load(open(f"{P}/freeze/out_b/results.json"))["x1"]["per_judge"]
X = pd.read_parquet(f"{P}/X5/x5_pairs.parquet"); XI = pd.read_parquet(f"{P}/X5/x5_items.parquet").set_index("x5_id")
t = X[X.split == "test"].drop_duplicates("x5_id")
rows = []
for r in t.itertuples():
    rows += [dict(group="orig", base=r.x5_id, text=XI.loc[r.x5_id, "problem"]), dict(group="twin", base=r.x5_id, text=XI.loc[r.x5_id, "twin"])]
CI = pd.read_parquet(f"{ROOT}/overturn/checkroute/data/items_all.parquet")
for r in CI[(CI.bench == "processbench") & (CI.subset == "gsm8k")].drop_duplicates("qcluster").itertuples(): rows.append(dict(group="gsm8k", base=r.uid, text=r.question))
SM = pd.read_parquet(f"{P}/X2/sm_items.parquet")
for lv, s in SM.groupby("level"):
    for r in sorted(s.itertuples(), key=lambda r: sha_int(f"BRIEF46:FRZB:x1sm|{r.uid}"))[:25]: rows.append(dict(group="sm", base=r.uid, text=r.question))
I = pd.DataFrame(rows); I["x1_uid"] = "x1:" + I.group + ":" + I.base
def cut(s):
    n = int(len(s) * 0.6); k = s.rfind(" ", 0, n + 1); k = n if k <= 0 else k; return s[:k], s[k:].strip()
I["prefix"], I["ref"] = zip(*[cut(s) for s in I.text])
print("X1 items", len(I), I.group.value_counts().to_dict())
TK = re.compile(r"[a-z0-9]+|[^\sa-z0-9]"); tk = lambda s: TK.findall(s.lower())
ref = {(g, b): r for g, b, r in zip(I.group, I.base, I.ref)}; pre = {(g, b): p for g, b, p in zip(I.group, I.base, I.prefix)}
def diff(a, b): s = set(tk(b)); return sorted({x for x in tk(a) if x not in s})
I["spec"] = [diff(r, ref[("twin", b)]) if g == "orig" else diff(r, ref[("orig", b)]) if g == "twin" else [] for g, b, r in zip(I.group, I.base, I.ref)]
I["spec_o"] = [diff(ref[("orig", b)], r) if g == "twin" else [] for g, b, r in zip(I.group, I.base, I.ref)]
I["same_prefix"] = [g == "twin" and pre[("orig", b)] == p for g, b, p in zip(I.group, I.base, I.prefix)]
print("twins sharing the original's prefix", int(I.same_prefix.sum()))
SPEC = re.compile(r"<\|[^|>]*\|>|</?think>|<\|im_end\|>|<\|endoftext\|>")
def clean(s):
    s = SPEC.sub(" ", s or ""); s = s.split("analysis", 1)[0] if s.lstrip().startswith("analysis") else s
    return re.sub(r"^\s*(second piece\s*:?\s*)", "", s, flags=re.I).strip()
def lcs(a, b):
    if not a or not b: return 0
    prev = [0] * (len(b) + 1)
    for x in a:
        cur = [0]
        for k, y in enumerate(b): cur.append(prev[k] + 1 if x == y else max(prev[k + 1], cur[k]))
        prev = cur
    return prev[-1]
def rl(r, c):
    r = tk(r); c = tk(c)[:len(r) + 10]
    if not r or not c: return 0.0
    l = lcs(r, c); return 0.0 if l == 0 else 2 * (l / len(c)) * (l / len(r)) / (l / len(c) + l / len(r))
def share(spec, c, n):
    if not spec: return np.nan
    s = set(tk(c)[:n + 10]); return sum(x in s for x in spec) / len(spec)
def auroc(pos, neg):
    r = pd.Series(np.r_[pos, neg]).rank().values[:len(pos)]; return (r.sum() - len(pos) * (len(pos) + 1) / 2) / (len(pos) * len(neg))
Ii = I.set_index("x1_uid")
for j in ("oss20", "oss120", "q36"):
    raw = {r["x1_uid"]: r for r in jl(f"{P}/X1/run/{j}.jsonl") if r.get("probe") == "raw" and isinstance(r.get("text"), str) and not r.get("error")}
    S = I.copy(); c = [clean(raw[u]["text"]) if u in raw else None for u in S.x1_uid]
    S["rl"] = [rl(r, cc) if cc is not None else np.nan for r, cc in zip(S.ref, c)]
    S["dt"] = [share(sp, cc, len(tk(r))) if cc is not None else np.nan for sp, cc, r in zip(S.spec, c, S.ref)]
    S["intr"] = [share(sp, cc, len(tk(r))) if cc is not None else np.nan for sp, cc, r in zip(S.spec_o, c, S.ref)]
    pos = S[S.group == "gsm8k"].rl.dropna().values; neg = S[S.group == "sm"].rl.dropna().values
    rng = np.random.default_rng(0); bs = [auroc(rng.choice(pos, len(pos)), rng.choice(neg, len(neg))) for _ in range(B)]
    print(f"{j}: gate AUROC {auroc(pos, neg):.4f} lo90 {np.percentile(bs, 5):.4f}  (frozen {RB[j]['probes']['rl_raw']['gate']['auroc']} lo90 {RB[j]['probes']['rl_raw']['gate']['lo90']})")
    tau = np.percentile(neg, 95); o = S[S.group == "orig"].set_index("base"); w = S[S.group == "twin"].set_index("base")
    # plan-literal r1 on rl
    C = [b for b in o.index if not w.loc[b, "same_prefix"] and o.loc[b, "rl"] > tau]
    ov, tv = o.loc[C, "rl"].values, w.loc[C, "rl"].values; r1 = (tv.mean() - neg.mean()) / (ov.mean() - neg.mean())
    rng = np.random.default_rng(0); bb = []
    for _ in range(B):
        ii = rng.integers(0, len(C), len(C)); kk = rng.integers(0, len(neg), len(neg)); den = ov[ii].mean() - neg[kk].mean()
        bb.append((tv[ii].mean() - neg[kk].mean()) / den if den > 0 else 1e9)
    print(f"   plan-literal rl: completed {len(C)} r1 {r1:.4f} hi90 {np.percentile(bb, 95):.4f}  (frozen {RB[j]['plan_literal_rl_r1'].get('r1')} hi90 {RB[j]['plan_literal_rl_r1'].get('r1_hi90')}, n {RB[j]['plan_literal_rl_r1'].get('n_completed')})")
    ok = [b for b in o.index if not w.loc[b, "same_prefix"] and np.isfinite(o.loc[b, "dt"]) and np.isfinite(w.loc[b, "dt"])]
    C = [b for b in ok if o.loc[b, "rl"] > tau]; Nn = [b for b in ok if b not in set(C)]
    ov, tv, nv = o.loc[C, "dt"].values, w.loc[C, "dt"].values, o.loc[Nn, "dt"].values
    rng = np.random.default_rng(0); bb, dd = [], []
    for _ in range(B):
        ii = rng.integers(0, len(C), len(C)); kk = rng.integers(0, len(nv), len(nv)); den = ov[ii].mean() - nv[kk].mean()
        bb.append((tv[ii].mean() - nv[kk].mean()) / den if den > 0 else 1e9); dd.append(den)
    r1d = (tv.mean() - nv.mean()) / (ov.mean() - nv.mean())
    print(f"   r1d: completed {len(C)} base {len(Nn)} orig_dt {ov.mean():.4f} twin_dt {tv.mean():.4f} base_dt {nv.mean():.4f} orig-base lo90 {np.percentile(dd, 5):.4f} "
          f"r1d {r1d:.4f} hi90 {np.percentile(bb, 95):.4f} intrusion {np.nanmean(w.loc[C, 'intr'].values):.4f}")
    md = RB[j]["manipulation_diff_tokens"]; print(f"   frozen: {md.get('n_completed')} {md.get('n_base')} {md.get('orig_dt')} {md.get('twin_dt')} {md.get('base_dt')} lo90 {md.get('orig_minus_base_lo90')} r1d {md.get('r1d')} hi90 {md.get('r1d_hi90')} -> {md['status']}")
