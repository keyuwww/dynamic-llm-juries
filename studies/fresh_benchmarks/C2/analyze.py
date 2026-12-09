"""C2 frozen analysis (EVAL.md C2). From ROOT: ../.venv/bin/python -W ignore overturn/gutpaper/promote/C2/analyze.py [--fake]
--fake: synthetic margins on the real item table (no reads needed), output to out_fake/, to show the verdict is computed.
Rows are looked up by prompt cache key (S.key), so duplicate prompts map correctly. kit (fit_thr, finish_pairs) and v2 metrics
(cluster_weights, ci) are imported unchanged.

Definitions (frozen):
  m      = -margin of the original-order read (leans shown A).   m_sw = margin of the swapped read (leans original A).
  RAW    = gut01 (m > 0; unparsed original counts wrong).          SWAVG = kit finish_pairs gut2_01 (m2 = (m + m_sw) / 2 > 0; ties
         and an unparsed swap take the original verdict), cut 0, zero labels.
  T30_k  = K.fit_thr(m, gold) on draw k of the cell's cal pool (30 smallest sha256("BRIEF35:C2:draw:<k>|<id>"), all if fewer), per
         juror x cell, k = 1..200; test verdict m > thr (unparsed -> 0, B). T30-BAL_k: in the same hash order, the first 15 cal items
         with gold A and the first 15 with gold B (all of a class if fewer; no fill).
  Test   = split 'test' and not pilot. Primary D = mean(ok_SWAVG - mean_k ok_T30_k), jurors pooled, question-cluster bootstrap
         (B 2000, seed 0) with the draw fits fixed. Holds: D >= +1.0, lo > 0, D > 0 in oss20 and in q36, D > 0 with benchmarks weighted
         equally. Fails: hi < 0. Else UNRESOLVED.
  T30-BAL key secondary: SWAVG - mean_k acc(T30-BAL_k); SWAVG non-inferior if lo >= -1.0. Also reported the other way round
         (T30-BAL - SWAVG, lo >= -1.0 means balanced labels are non-inferior to SWAVG), because EVAL.md's pass sentence uses it."""
import hashlib, json, os, sys
import numpy as np, pandas as pd
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "../../../..")); os.chdir(ROOT)
sys.path.insert(0, "overturn/sweep/kit"); import kit as K  # noqa: E402
M = K.M; S = K.S
W = "overturn/gutpaper/promote/C2"; JUR = ("oss20", "q36"); KDRAW = 200; NCAL = 30; SEED = 351
FAKE = "--fake" in sys.argv; OUTD = f"{W}/out_fake" if FAKE else f"{W}/out"; os.makedirs(OUTD, exist_ok=True)
PARAMS = dict(max_tokens=1, temperature=0.0, topk_logprobs=1, seed=SEED)
sha = lambda s: int(hashlib.sha256(s.encode()).hexdigest(), 16)  # noqa: E731
OUT = []
def say(s=""): print(s); OUT.append(s)
def fmt(p): return "%+.2f [%+.2f, %+.2f]" % tuple(100 * v for v in p)


def wboot(x, q, w=None, seed=0):
    """(point, lo, hi) of the (weighted) mean of x, question-cluster bootstrap, v2 metrics draws (same as K.boot when w is None)."""
    x = np.asarray(x, float); w = np.ones_like(x) if w is None else np.asarray(w, float); Wc = M.cluster_weights(q, M.B_DEFAULT, seed)
    return M.ci((Wc * w * x).sum(1) / np.maximum((Wc * w).sum(1), 1e-12))


def bench_boot(x, b, B=2000, seed=0):
    """Benchmark-resampled interval: resample benchmarks with replacement, pooled row mean."""
    x = np.asarray(x, float); bs = np.unique(b); idx = {v: np.where(b == v)[0] for v in bs}; rng = np.random.default_rng(seed); v = []
    for _ in range(B):
        pick = rng.choice(len(bs), len(bs)); ii = np.concatenate([idx[bs[k]] for k in pick]); v.append(x[ii].mean())
    return float(x.mean()), float(np.percentile(v, 2.5)), float(np.percentile(v, 97.5))


# ------------------------------------------------------------------ frame
items = [json.loads(l) for l in open(f"{W}/data/items.jsonl") if l.strip()]
rows = []
for j in JUR:
    m = S.model_of(j); fam = K.P.family(m); tk = None if fam == "oss" else S.tok(j)
    have = {}
    if not FAKE:
        for o in ("orig", "swap"):
            for r in K._rows(f"{W}/run/{j}/{j}__{o}.jsonl"): have[r["key"]] = r
    for x in items:
        ko = S.key("sample", m, K.prompt(j, x, "gut", tokenizer=tk), PARAMS); ks = S.key("sample", m, K.prompt(j, K.swap(x), "gut", tokenizer=tk), PARAMS)
        a, b = have.get(ko), have.get(ks)
        if not FAKE and (a is None or b is None): continue
        mt = x["meta"]
        d = dict(juror=j, item_id=x["id"], qcluster=x["qid"], bench=mt["bench"], cell=mt["cell"], sub=mt["sub"], klass=mt["klass"],
                 split=x["split"], pilot=bool(mt["pilot"]), gold=int(x["label"]), key_o=ko, key_s=ks)
        if FAKE:
            rg = np.random.default_rng(sha(f"fake|{j}|{x['id']}") % 2**32); s = 1.2 * (2 * d["gold"] - 1)
            lean = 0.6 if j == "oss20" else 0.3; mo = s + lean + rg.normal(0, 1.6); ms = s - lean + rg.normal(0, 1.6)
            d.update(margin=-mo, margin_sw=ms, n_in=700, n_in_sw=700, tok="A", tok_sw="B", unp_o=False, unp_s=False)
        else:
            d.update(margin=a.get("margin"), margin_sw=b.get("margin"), n_in=a.get("n_in"), n_in_sw=b.get("n_in"),
                     tok=(a.get("text") or "").strip(), tok_sw=(b.get("text") or "").strip(), gold_sw=int(b["gold"]),
                     paid=(a.get("paid") or 0) + (b.get("paid") or 0))
        rows.append(d)
D = pd.DataFrame(rows)
for c in ("margin", "margin_sw"): D[c] = pd.to_numeric(D[c], errors="coerce").astype(float)
if not FAKE: assert (D.gold_sw == 1 - D.gold).all(), "swap gold must flip"
D["m"] = -D.margin; D["m_sw"] = D.margin_sw
D = K.finish_pairs(D)
say(f"{'FAKE DATA' if FAKE else 'REAL DATA'}: rows {len(D)} ({D.item_id.nunique()} items x jurors {sorted(D.juror.unique())}); "
    f"expected {len(items) * len(JUR)}")

# ------------------------------------------------------------------ pilot gate numbers (all rows, including pilot)
say("\n## Parse rate per juror x benchmark x order (all read rows)")
for (j, b), d in D.groupby(["juror", "bench"]):
    say(f"  {j} {b}: orig {100 * np.isfinite(d.m).mean():.1f}%, swap {100 * np.isfinite(d.m_sw).mean():.1f}% (n {len(d)})")

# ------------------------------------------------------------------ draws
cal = D[D.split == "cal"]; test = D[(D.split == "test") & ~D.pilot].reset_index(drop=True)
order = {}
for c, g in cal.drop_duplicates("item_id").groupby("cell"):
    ids = list(g.item_id); gold = dict(zip(g.item_id, g.gold))
    for k in range(1, KDRAW + 1):
        o = sorted(ids, key=lambda i: sha(f"BRIEF35:C2:draw:{k}|{i}"))
        order[(c, k, "T30")] = set(o[:NCAL])
        order[(c, k, "BAL")] = set([i for i in o if gold[i] == 1][:NCAL // 2] + [i for i in o if gold[i] == 0][:NCAL // 2])
thr = {}
for (j, c), g in cal.groupby(["juror", "cell"]):
    for k in range(1, KDRAW + 1):
        for kind in ("T30", "BAL"):
            s = g[g.item_id.isin(order[(c, k, kind)])]; thr[(j, c, k, kind)] = K.fit_thr(s.m, s.gold)[2]
def okmat(kind):
    X = np.zeros((len(test), KDRAW))
    for k in range(1, KDRAW + 1):
        t = np.array([thr[(j, c, k, kind)] for j, c in zip(test.juror, test.cell)])
        v = np.where(np.isfinite(test.m), (test.m.values > t).astype(int), 0); X[:, k - 1] = (v == test.gold.values)
    return X
OK30, OKB = okmat("T30"), okmat("BAL")
test["ok_SWAVG"] = (test.gut2_01 == test.gold).astype(float); test["ok_RAW"] = (test.gut01 == test.gold).astype(float)
test["ok_T30"] = OK30.mean(1); test["ok_BAL"] = OKB.mean(1); test["ok_T30_1"] = OK30[:, 0]
test["ok_SW"] = np.where(np.isfinite(test.m_sw), (test.m_sw > 0).astype(int), -1) == test.gold
q = test.qcluster.values
say(f"\ncal rows {len(cal)}, scored test rows {len(test)} ({test.item_id.nunique()} items, {test.qcluster.nunique()} clusters); "
    f"pilot test rows dropped {int(((D.split == 'test') & D.pilot).sum())}")

# ------------------------------------------------------------------ primary
say("\n## Primary: D = acc(SWAVG, cut 0) - mean_k acc(T30_k), k = 1..200, test rows, jurors pooled")
res = {}
dx = (test.ok_SWAVG - test.ok_T30).values
p = wboot(dx, q); res["primary"] = p
acc = lambda d, c: 100 * d[c].mean()  # noqa: E731
say(f"pooled: {fmt(p)} (n {len(test)}); acc SWAVG {acc(test, 'ok_SWAVG'):.2f}, mean T30 {acc(test, 'ok_T30'):.2f}, "
    f"RAW {acc(test, 'ok_RAW'):.2f}, mean T30-BAL {acc(test, 'ok_BAL'):.2f}, swapped order alone {acc(test, 'ok_SW'):.2f}")
bb = bench_boot(dx, test.bench.values); res["bench_resampled"] = bb
say(f"  benchmark-resampled interval (3 benchmarks, coarse, not a gate): {fmt(bb)}")
for j, d in test.groupby("juror"):
    r_ = wboot((d.ok_SWAVG - d.ok_T30).values, d.qcluster.values); res[j] = r_
    say(f"  {j}: {fmt(r_)}; acc SWAVG {acc(d, 'ok_SWAVG'):.2f}, T30 {acc(d, 'ok_T30'):.2f}, RAW {acc(d, 'ok_RAW'):.2f}, BAL {acc(d, 'ok_BAL'):.2f}, "
        f"swapped alone {acc(d, 'ok_SW'):.2f}")
wb = 1.0 / test.groupby("bench").item_id.transform("size").values
r_ = wboot(dx, q, wb); res["eqbench"] = r_; say(f"  benchmarks weighted equally: {fmt(r_)}")
for b, d in test.groupby("bench"):
    r_ = wboot((d.ok_SWAVG - d.ok_T30).values, d.qcluster.values); res[f"bench:{b}"] = r_
    say(f"  {b}: {fmt(r_)} (n {len(d)}); " + "; ".join(f"{j} {fmt(wboot((e.ok_SWAVG - e.ok_T30).values, e.qcluster.values))}" for j, e in d.groupby("juror")))
Dk = 100 * (test.ok_SWAVG.values[:, None] - OK30).mean(0)
say(f"  draw distribution of D_k: mean {Dk.mean():+.2f}, 2.5% {np.percentile(Dk, 2.5):+.2f}, 97.5% {np.percentile(Dk, 97.5):+.2f}, "
    f"share >= +1.0 {np.mean(Dk >= 1.0):.3f}, share > 0 {np.mean(Dk > 0):.3f}")
for j in JUR:
    mj = (test.juror == j).values; Dj = 100 * (test.ok_SWAVG.values[mj, None] - OK30[mj]).mean(0)
    say(f"    {j}: per-draw mean {Dj.mean():+.2f}, 2.5% {np.percentile(Dj, 2.5):+.2f}, 97.5% {np.percentile(Dj, 97.5):+.2f}, share > 0 {np.mean(Dj > 0):.3f}")
hold = p[0] >= 0.01 and p[1] > 0 and res["oss20"][0] > 0 and res["q36"][0] > 0 and res["eqbench"][0] > 0
fail = p[2] < 0
verdict = "CONFIRMED" if hold else ("NOT_CONFIRMED" if fail else "UNRESOLVED")
say(f"VERDICT RULE: holds={hold} (D >= +1.0, lo > 0, D > 0 in oss20 and q36, D > 0 benchmarks weighted equally); fails={fail} (hi < 0) "
    f"-> {verdict}")

# ------------------------------------------------------------------ key secondary
say("\n## Key secondary: SWAVG - mean_k acc(T30-BAL_k)")
r_ = wboot((test.ok_SWAVG - test.ok_BAL).values, q); res["swavg_minus_bal"] = r_
say(f"pooled: {fmt(r_)}; SWAVG non-inferior to T30-BAL (lo >= -1.0): {r_[1] >= -0.01}")
r2 = wboot((test.ok_BAL - test.ok_SWAVG).values, q); res["bal_minus_swavg"] = r2
say(f"reverse reading T30-BAL - SWAVG: {fmt(r2)}; T30-BAL non-inferior to SWAVG (lo >= -1.0): {r2[1] >= -0.01}")
for j, d in test.groupby("juror"): say(f"  {j}: SWAVG - BAL {fmt(wboot((d.ok_SWAVG - d.ok_BAL).values, d.qcluster.values))}")
DB = 100 * (test.ok_SWAVG.values[:, None] - OKB).mean(0)
say(f"  per-draw: mean {DB.mean():+.2f}, 2.5% {np.percentile(DB, 2.5):+.2f}, 97.5% {np.percentile(DB, 97.5):+.2f}")

# ------------------------------------------------------------------ other secondaries
say("\n## Other secondaries")
def contr(d, a, b): return wboot((d[a] - d[b]).values, d.qcluster.values)
for a, b, name in (("ok_SWAVG", "ok_RAW", "SWAVG - RAW (does the second read pay?)"), ("ok_RAW", "ok_T30", "RAW - mean T30_k (labels vs cut 0)"),
                   ("ok_SWAVG", "ok_T30_1", "SWAVG - T30_1 (frozen k = 1 draw, G09's form)"), ("ok_RAW", "ok_BAL", "RAW - mean T30-BAL_k")):
    r_ = contr(test, a, b); res[name.split(" (")[0]] = r_
    say(f"{name}: pooled {fmt(r_)}; " + "; ".join(f"{j} {fmt(contr(d, a, b))}" for j, d in test.groupby("juror")))
    say("   by benchmark: " + "; ".join(f"{bn} {fmt(contr(d, a, b))}" for bn, d in test.groupby("bench")))
say("SWAVG - mean T30_k by cell (jurors pooled):")
for c, d in test.groupby("cell"):
    say(f"  {c:38s} n {len(d):4d}: {fmt(contr(d, 'ok_SWAVG', 'ok_T30'))}; SWAVG - RAW {fmt(contr(d, 'ok_SWAVG', 'ok_RAW'))}; "
        f"acc SWAVG {acc(d, 'ok_SWAVG'):.1f}, T30 {acc(d, 'ok_T30'):.1f}, RAW {acc(d, 'ok_RAW'):.1f}")
say("SWAVG - mean T30_k by metadata class (jurors pooled): " + "; ".join(f"{k} {fmt(contr(d, 'ok_SWAVG', 'ok_T30'))} (n {len(d)})" for k, d in test.groupby("klass")))
say("Position and consistency (test rows):")
for j, d in test.groupby("juror"):
    say(f"  {j}: picks shown A, original order {100 * (d.m > 0).mean():.1f}%, swapped order {100 * (d.m_sw < 0).mean():.1f}%; gold A {100 * d.gold.mean():.1f}%; "
        f"swap self-consistency {100 * (np.sign(d.m) == np.sign(d.m_sw)).mean():.1f}%; mean m {d.m.mean():+.2f}, mean m_sw {d.m_sw.mean():+.2f}; "
        f"corr(m, m_sw) {np.corrcoef(d.m.fillna(0), d.m_sw.fillna(0))[0, 1]:+.2f}")
for j, d in D.groupby("juror"):
    say(f"  prefill {j}: one gut read {d.n_in.mean():.0f} tokens per item, SWAVG {(d.n_in + d.n_in_sw).mean():.0f} (x{(d.n_in + d.n_in_sw).sum() / d.n_in.sum():.2f})")

# ------------------------------------------------------------------ controls
say("\n## Controls")
for j, d in test.groupby("juror"):
    say(f"  swapped order alone {j}: {acc(d, 'ok_SW'):.2f}% (must be > 50, else sign bug): {d.ok_SW.mean() > 0.5}")
chk = []
for x in sorted(items, key=lambda x: sha(f"BRIEF35:C2:check:{x['id']}"))[:20]:
    s = K.swap(x); chk.append(s["response_a"] == x["response_b"] and s["response_b"] == x["response_a"] and s["label"] == 1 - x["label"]
                              and x["response_a"] != x["response_b"])
say(f"  swapped item check on 20 items by hash (responses exchanged, gold flipped): {sum(chk)}/20")
say(f"  rows with unparsed original read: {int((~np.isfinite(D.m)).sum())}, unparsed swap read: {int((~np.isfinite(D.m_sw)).sum())}")

D.to_parquet(f"{OUTD}/frame.parquet"); test.drop(columns=[]).to_parquet(f"{OUTD}/test_scored.parquet")
np.save(f"{OUTD}/ok_t30.npy", OK30); np.save(f"{OUTD}/ok_bal.npy", OKB)
json.dump(dict(verdict=verdict, **{k: [round(100 * v, 3) for v in t] for k, t in res.items()}), open(f"{OUTD}/results.json", "w"), indent=1)
open(f"{OUTD}/analysis.txt", "w").write("\n".join(OUT) + "\n")
