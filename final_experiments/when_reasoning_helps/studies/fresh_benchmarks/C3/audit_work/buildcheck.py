"""C3A: check hash order, round-robin, role split, pair order, frontier g formula, and a length partial."""
import json, hashlib, numpy as np, pandas as pd
C3 = "overturn/gutpaper/promote/C3"
T = pd.read_parquet(f"{C3}/data/item_table.parquet"); it = pd.DataFrame([json.loads(l) for l in open(f"{C3}/data/items.jsonl")])
sha = lambda s: hashlib.sha256(s.encode()).hexdigest()
bad_h = (T.h != T.apply(lambda r: sha(f"BRIEF35:C3:{r.bench}|{r.id}"), axis=1)).sum(); print("hash mismatches", bad_h, "of", len(T))
K = T[T.keep]
# my own round-robin: within bench, subsets each sorted by hash, interleave subsets (subset order by first hash) and take first 90
viol = 0
for b, d in K.groupby("bench"):
    chosen = T[(T.bench == b) & T.role.notna() & (T.role != "")].sort_values("rank")
    # every chosen item must be among the lowest-hash items of its subset (prefix property)
    for s, ds in d.groupby("subset"):
        cs = set(chosen.id[chosen.subset == s]); srt = list(ds.sort_values("h").id)
        if srt[:len(cs)] != [i for i in srt if i in cs][:len(cs)] or set(srt[:len(cs)]) != cs: viol += 1
    cnt = chosen.subset.value_counts(); print(b, "subset counts", cnt.to_dict(), "roles by rank:", chosen.groupby("role")["rank"].agg(["min", "max"]).to_dict("index"))
print("prefix-property violations", viol)
# pair order
pw = it[it.format == "pairwise"]
print("pairwise label mean", round(pw.label.astype(int).mean(), 3), "n", len(pw))
# frontier g formula: g = sign * (lp - log(1 - exp(lp)))
g = pd.DataFrame([json.loads(l) for l in open(f"{C3}/raw/gut.jsonl")]).drop_duplicates("item_id", keep="last")
sign = g.cls.map({"CORRECT": 1, "A": 1, "INCORRECT": -1, "B": -1})
lp = g.lp.clip(upper=-1e-12)
rec = sign * np.clip(lp - np.log(-np.expm1(lp)), -27.6311, 27.6311)
print("frontier g recomputed from lp: max abs diff", float((rec - g.g).abs().max()), "items > 0.01 off", int(((rec - g.g).abs() > 0.01).sum()))
# length partial within bench
S = pd.read_csv(f"{C3}/audit_work/frame_audit.csv"); S["len"] = S.q36_tokens.astype(float)
def hr(x, t): o = np.lexsort((t, x)); r = np.empty(len(x)); r[o] = np.arange(len(x)); return r
z = []; zl = []
for b, x in S.groupby("bench"):
    X = np.c_[np.ones(len(x)), hr(x.len.values, x.tie.values)]
    ra, rb = hr(x.open.values, x.tie.values), hr(x.fa.values, x.tie.values)
    ea = ra - X @ np.linalg.lstsq(X, ra, rcond=None)[0]; eb = rb - X @ np.linalg.lstsq(X, rb, rcond=None)[0]
    z.append(np.arctanh(np.corrcoef(ea, eb)[0, 1])); zl.append((b, round(np.corrcoef(X[:, 1], ra)[0, 1], 2), round(np.corrcoef(X[:, 1], rb)[0, 1], 2)))
print("rho partialling prompt length", round(float(np.tanh(np.mean(z))), 3), "length-rank corr with (open, frontier) by bench", zl)
# pairwise: position confound. within pairwise benches, partial the gold position (label)
z = []
for b, x in S[S.format == "pairwise"].groupby("bench"):
    X = np.c_[np.ones(len(x)), x.gold, (x.fg > 0), (x.openmaj)]
    ra, rb = hr(x.open.values, x.tie.values), hr(x.fa.values, x.tie.values)
    ea = ra - X @ np.linalg.lstsq(X, ra, rcond=None)[0]; eb = rb - X @ np.linalg.lstsq(X, rb, rcond=None)[0]
    z.append(np.arctanh(np.corrcoef(ea, eb)[0, 1]))
print("pairwise benches, partialling gold position and both verdict sides", round(float(np.tanh(np.mean(z))), 3))
