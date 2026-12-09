"""AUD independent recomputation of RESULTS.md (BRIEF33). Own code: does not import frozen.py or kit.py.
Reads data/reads_all.parquet, data/units.parquet, labels/B*.jsonl, labels/QA.jsonl. Bootstrap: own multinomial cluster bootstrap,
B = 2000, seed 20261123 (different draws from the kit, so intervals should agree to about +-0.2 points, point estimates exactly).
Run from overturn/checkroute: ../../../.venv/bin/python -W ignore audit_work/recompute.py"""
import glob, json, os
import numpy as np, pandas as pd
from sklearn.linear_model import LogisticRegression

os.chdir(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
OUT = "audit_work"; NB = 2000; RNG_SEED = 20261123
FAILED = ["financebench", "healthbench", "helpsteer3", "judgebench", "legalbench", "mtbench", "ppe", "xstest"]

# ---------------------------------------------------------------- labels
def load_labels(pattern):
    rows, bad, dup = [], 0, 0
    seen = set()
    for f in sorted(glob.glob(pattern)):
        for l in open(f):
            if not l.strip(): continue
            try: x = json.loads(l)
            except Exception: bad += 1; continue
            lab = str(x.get("label", "")).strip().upper()
            if lab not in ("REASONING", "HOLISTIC", "MIXED"): bad += 1; continue
            if x["uid"] in seen: dup += 1; continue
            seen.add(x["uid"]); rows.append((x["uid"], lab, os.path.basename(f)))
    return pd.DataFrame(rows, columns=["uid", "label", "file"]), bad, dup

L, badL, dupL = load_labels("labels/B*.jsonl")
U = pd.read_parquet("data/units.parquet")
chk = dict(label_rows=len(L), bad_lines=badL, dup_uids=dupL, units=len(U), units_missing_label=int((~U.uid.isin(L.uid)).sum()),
           labels_not_in_units=int((~L.uid.isin(U.uid)).sum()))
# uid batch consistency: label file should be the unit's batch
m = U.merge(L, on="uid", how="left"); chk["label_in_wrong_batch_file"] = int((m.file.str[:4] != m.batch).sum())

# ---------------------------------------------------------------- frame
R = pd.read_parquet("data/reads_all.parquet")
P = R[R.in_primary].copy(); P["cell"] = P.source + ":" + P.subset
chk["primary_reads"] = len(P)

def cutoff(g, y):
    ok = np.isfinite(g); g, y = g[ok], y[ok]
    if len(np.unique(y)) < 2: return 0.0, "one_class"
    f = LogisticRegression().fit(g[:, None], y); a, b = f.intercept_[0], f.coef_[0, 0]
    return (float(-a / b), "ok") if b > 0 else (0.0, "nonpos_slope")

cal = P[P.split == "cal"]; thr = {}; status = []
for (j, c), s in cal.groupby(["juror", "cell"]):
    t, st = cutoff(s.g.values.astype(float), s.gold.values.astype(int)); thr[(j, c)] = t; status.append((j, c, len(s), st))
S_ = pd.DataFrame(status, columns=["juror", "cell", "n_cal", "status"])
chk["cal_cells"] = len(S_); chk["cal_n_min_max"] = [int(S_.n_cal.min()), int(S_.n_cal.max())]; chk["cal_status"] = S_.status.value_counts().to_dict()

T = P[P.split == "test"].copy().reset_index(drop=True)
chk["test_rows"] = len(T)
chk["test_cells_without_cal"] = int(sum((j, c) not in thr for j, c in zip(T.juror, T.cell)))
T["thr"] = [thr.get((j, c), 0.0) for j, c in zip(T.juror, T.cell)]
T["tg"] = np.where(np.isfinite(T.g), (T.g > T.thr).astype(int), 0)
T = T.merge(L[["uid", "label"]], on="uid", how="left")
chk["unlabelled_test_rows"] = int(T.label.isna().sum())
T["label"] = T.label.fillna("REASONING")
T["hol"] = T.label == "HOLISTIC"
T["ok_r"] = (T.r == T.gold).astype(float); T["ok_tg"] = (T.tg == T.gold).astype(float); T["ok_raw"] = (T.gut01 == T.gold).astype(float)
T["ok_topic"] = np.where(T.topic_route, T.ok_tg, T.ok_r)
T["ok_claude"] = np.where(T.hol, T.ok_tg, T.ok_r)
T["ok_mx"] = np.where(T.label != "REASONING", T.ok_tg, T.ok_r)
cb = T.groupby("cell")[["ok_r", "ok_tg"]].mean(); gutcells = set(cb.index[cb.ok_tg > cb.ok_r])
T["oracle_skip"] = T.cell.isin(gutcells); T["ok_oracle"] = np.where(T.oracle_skip, T.ok_tg, T.ok_r)
T["tok"] = T.rsn_tokens.fillna(0.0)
chk["rsn_tokens_nan_test"] = int(T.rsn_tokens.isna().sum()); chk["g_nan_test"] = int((~np.isfinite(T.g)).sum())
T.to_parquet(f"{OUT}/T_audit.parquet")

# ---------------------------------------------------------------- bootstrap (own)
_cache = {}
def counts(nc, key):
    if key not in _cache:
        rng = np.random.default_rng(RNG_SEED + nc)
        _cache[key] = rng.multinomial(nc, np.full(nc, 1.0 / nc), size=NB).astype(np.float32)
    return _cache[key]

def boot_ratio(num, den, q, key=None):
    codes, uq = pd.factorize(q); nc = len(uq)
    sn = np.bincount(codes, weights=num, minlength=nc); sd = np.bincount(codes, weights=den, minlength=nc)
    C = counts(nc, key or ("n", nc, tuple(uq[:3])))
    v = (C @ sn) / np.maximum(C @ sd, 1e-12)
    return [round(100 * float(num.sum() / den.sum()), 2), round(100 * float(np.percentile(v, 2.5)), 2), round(100 * float(np.percentile(v, 97.5)), 2)]

def mean_ci(x, q): return boot_ratio(np.asarray(x, float), np.ones(len(x)), q)

def contrast(x, q, a, h):
    out = []
    for msk, tag in ((a, "A"), (h, "H")):
        codes, uq = pd.factorize(q[msk]); nc = len(uq)
        sn = np.bincount(codes, weights=x[msk], minlength=nc); sd = np.bincount(codes, minlength=nc).astype(float)
        rng = np.random.default_rng(RNG_SEED + (1 if tag == "H" else 0))
        C = rng.multinomial(nc, np.full(nc, 1.0 / nc), size=NB).astype(np.float32)
        out.append(((C @ sn) / (C @ sd), x[msk].mean()))
    v = out[0][0] - out[1][0]; p = out[0][1] - out[1][1]
    return [round(100 * p, 2), round(100 * float(np.percentile(v, 2.5)), 2), round(100 * float(np.percentile(v, 97.5)), 2)]

def acc_block(S):
    q = S.qcluster.values
    return dict(n_rows=len(S), n_items=S.item_key.nunique(), gut=mean_ci(S.ok_raw.values, q), tuned=mean_ci(S.ok_tg.values, q),
                reasoned=mean_ci(S.ok_r.values, q), gain=mean_ci((S.ok_r - S.ok_tg).values, q))

def split_rows(G, name):
    rows = []
    for k in ("HOLISTIC", "REASONING", "MIXED"):
        S = G[G.label == "MIXED"] if k == "MIXED" else (G[G.hol] if k == "HOLISTIC" else G[~G.hol])
        rows.append(dict(group=name, klass=k, **(acc_block(S) if len(S) else dict(n_rows=0))))
    h = G.hol.values; a = ~h
    con = contrast((G.ok_r - G.ok_tg).values, G.qcluster.values, a, h) if h.any() and a.any() else None
    it = G.drop_duplicates("item_key")
    rows.append(dict(group=name, klass="R-minus-H gain", gain=con, share_hol_items=round(100 * float(it.hol.mean()), 1),
                     share_hol_rows=round(100 * float(G.hol.mean()), 1), share_mixed_items=round(100 * float((it.label == "MIXED").mean()), 1)))
    return rows

pooled = pd.DataFrame(split_rows(T, "all"))
bybench = pd.DataFrame([r for b, G in T.groupby("bench") for r in split_rows(G, b)])

def routing(S, name):
    q = S.qcluster.values; t = S.tok.values
    d = lambda a, b: mean_ci((S[a] - S[b]).values, q)  # noqa: E731
    return dict(group=name, n_rows=len(S), acc_always=mean_ci(S.ok_r.values, q), acc_tuned=mean_ci(S.ok_tg.values, q),
                acc_topic=mean_ci(S.ok_topic.values, q), acc_claude=mean_ci(S.ok_claude.values, q), acc_oracle=mean_ci(S.ok_oracle.values, q),
                claude_m_always=d("ok_claude", "ok_r"), topic_m_always=d("ok_topic", "ok_r"), oracle_m_always=d("ok_oracle", "ok_r"),
                claude_m_topic=d("ok_claude", "ok_topic"), mx_m_always=d("ok_mx", "ok_r"),
                tok_claude=boot_ratio(t * S.hol.values, t, q), tok_topic=boot_ratio(t * S.topic_route.values, t, q),
                tok_oracle=boot_ratio(t * S.oracle_skip.values, t, q), tok_mx=boot_ratio(t * (S.label != "REASONING").values, t, q),
                calls_claude=round(100 * float(S.hol.mean()), 1), calls_topic=round(100 * float(S.topic_route.mean()), 1),
                calls_oracle=round(100 * float(S.oracle_skip.mean()), 1), calls_mx=round(100 * float((S.label != "REASONING").mean()), 1))

rout = pd.DataFrame([routing(T, "pooled"), routing(T[T.bench.isin(FAILED)], "topic_failed")] + [routing(G, b) for b, G in T.groupby("bench")])

# TOPIC-failed set from verdicts only (no labels): TOPIC - ALWAYS upper bound < 0
failed_recomputed = sorted(r.group for r in rout.itertuples() if r.group not in ("pooled", "topic_failed") and r.topic_m_always[2] < 0)
chk["topic_failed_recomputed"] = failed_recomputed; chk["topic_failed_matches_frozen"] = failed_recomputed == sorted(FAILED)

# sensitivity
Utr = set(U[U.q_trunc | U.a_trunc].uid)
sens = [dict(check="no legalbench", **routing(T[T.bench != "legalbench"], "x")), dict(check="no truncated", **routing(T[~T.uid.isin(Utr)], "x"))]
# equal weight: mean over benchmarks of per-benchmark mean difference, independent draws per benchmark
def eqw(a, b):
    pts, dr = [], []
    for i, (bn, G) in enumerate(T.groupby("bench")):
        x = (G[a] - G[b]).values; codes, uq = pd.factorize(G.qcluster.values); nc = len(uq)
        sn = np.bincount(codes, weights=x, minlength=nc); sd = np.bincount(codes, minlength=nc).astype(float)
        C = np.random.default_rng(RNG_SEED + 100 + i).multinomial(nc, np.full(nc, 1.0 / nc), size=NB)
        pts.append(x.mean()); dr.append((C @ sn) / np.maximum(C @ sd, 1e-12))
    v = np.mean(dr, 0); return [round(100 * float(np.mean(pts)), 2), round(100 * float(np.percentile(v, 2.5)), 2), round(100 * float(np.percentile(v, 97.5)), 2)]
sens.append(dict(check="equal weight", claude_m_always=eqw("ok_claude", "ok_r"), claude_m_topic=eqw("ok_claude", "ok_topic")))
sens = pd.DataFrame(sens)

# tokens by label, mean over test rows with tokens
tok_by_label = T.groupby("label").rsn_tokens.mean().round(0).to_dict()

# ---------------------------------------------------------------- reliability
Q, badQ, dupQ = load_labels("labels/QA.jsonl")
J = Q.merge(L, on="uid", suffixes=("_qa", "_first"))
def kap(a, b):
    a, b = np.asarray(a), np.asarray(b); cats = sorted(set(a) | set(b)); po = (a == b).mean()
    pe = sum((a == c).mean() * (b == c).mean() for c in cats); return po, (po - pe) / (1 - pe)
two = lambda s: np.where(s == "HOLISTIC", "H", "R")  # noqa: E731
a2, k2 = kap(two(J.label_first), two(J.label_qa)); a3, k3 = kap(J.label_first, J.label_qa)
# bootstrap kappa over units (uid) for interval
rng = np.random.default_rng(RNG_SEED); kb = []
f2, q2 = two(J.label_first.values), two(J.label_qa.values)
for _ in range(NB):
    ix = rng.integers(0, len(J), len(J)); kb.append(kap(f2[ix], q2[ix])[1])
qa_sample = [json.loads(l)["uid"] for l in open("data/qa_sample.jsonl")]
# is the QA sample a random draw across units? share by batch and by bench
Ub = U.set_index("uid")
rel = dict(n_qa_lines=len(Q), bad=badQ, dup=dupQ, n_joined=len(J), qa_sample_n=len(qa_sample), qa_sample_share_of_units=round(len(qa_sample) / len(U), 4),
           agree2=round(a2, 4), kappa2=round(k2, 4), kappa2_ci=[round(float(np.percentile(kb, 2.5)), 3), round(float(np.percentile(kb, 97.5)), 3)],
           agree3=round(a3, 4), kappa3=round(k3, 4), routing_flips=int((f2 != q2).sum()),
           confusion=pd.crosstab(J.label_first, J.label_qa).to_dict())

# ---------------------------------------------------------------- write
pooled.to_csv(f"{OUT}/aud_pooled.csv", index=False); bybench.to_csv(f"{OUT}/aud_by_bench.csv", index=False)
rout.to_csv(f"{OUT}/aud_routing.csv", index=False); sens.to_csv(f"{OUT}/aud_sens.csv", index=False)
json.dump(dict(checks=chk, reliability=rel, tok_by_label=tok_by_label), open(f"{OUT}/aud_summary.json", "w"), indent=1, default=str)
pd.set_option("display.width", 250); pd.set_option("display.max_columns", 40); pd.set_option("display.max_colwidth", 30)
print(json.dumps(chk, indent=1, default=str)); print(json.dumps(rel, indent=1, default=str)); print(tok_by_label)
print(pooled.to_string())
