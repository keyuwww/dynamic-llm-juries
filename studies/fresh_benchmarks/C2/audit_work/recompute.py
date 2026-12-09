"""C2 audit (agent C2A): recompute CONF.md's deciding numbers from the raw run/*.jsonl reads and data/items.jsonl with independent
code (no kit, no analyze.py). Own margin parse, own L2 logistic threshold (Newton, matches sklearn default C=1, intercept unpenalized),
own draws, own cluster bootstrap (multinomial over question clusters, B 2000, seed 7: a different RNG stream from the frozen run).
Run from ROOT: ../.venv/bin/python overturn/gutpaper/promote/C2/audit_work/recompute.py"""
import hashlib, json, math, os, sys
import numpy as np, pandas as pd
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "../../../../..")); os.chdir(ROOT)
W = "overturn/gutpaper/promote/C2"; A = f"{W}/audit_work"
H = lambda s: int(hashlib.sha256(s.encode()).hexdigest(), 16)  # noqa: E731
OUT = []
def say(s=""): print(s); OUT.append(str(s))

# ---------------------------------------------------------------- raw reads
items = {}
for l in open(f"{W}/data/items.jsonl"):
    x = json.loads(l); items[x["id"]] = x
say(f"items {len(items)}")
raw = {}
for j in ("oss20", "q36"):
    for o in ("orig", "swap"):
        rs = [json.loads(l) for l in open(f"{W}/run/{j}/{j}__{o}.jsonl") if l.strip()]
        ids = [r["item_id"] for r in rs]
        bad_par = sum(r["params"] != {"max_tokens": 1, "temperature": 0.0, "topk_logprobs": 1, "seed": 351} for r in rs)
        say(f"{j} {o}: rows {len(rs)}, unique ids {len(set(ids))}, ids not in items {len(set(ids) - set(items))}, "
            f"items missing {len(set(items) - set(ids))}, bad params {bad_par}, juror field ok {all(r['juror'] == j for r in rs)}, "
            f"order field ok {all(r['order'] == o for r in rs)}")
        raw[(j, o)] = {r["item_id"]: r for r in rs}


def lean_a(r):
    """Own parse: log P(A) - log P(B) with the rest of the mass on the other letter. None if the token is neither."""
    t = (r.get("text") or "").strip().strip("*").strip().upper(); lp = float(r["logprobs"][0]); p = min(math.exp(lp), 1 - 1e-12)
    if t.startswith("A"): return lp - math.log1p(-p)
    if t.startswith("B"): return -(lp - math.log1p(-p))
    return None


rows = []; mism = 0; gold_bad = 0; tok = {}
for j in ("oss20", "q36"):
    for i, x in items.items():
        a, b = raw[(j, "orig")][i], raw[(j, "swap")][i]
        m, msw = lean_a(a), lean_a(b)               # m leans shown A (original A); msw leans shown A of the swapped prompt = original B
        mism += (abs(m + a["margin"]) > 1e-9) + (abs(msw + b["margin"]) > 1e-9)
        gold_bad += (a["gold"] != x["label"]) + (b["gold"] != 1 - x["label"])
        tok.setdefault(j, []).extend([(a.get("text") or "").strip(), (b.get("text") or "").strip()])
        mt = x["meta"]
        rows.append(dict(j=j, id=i, q=x["qid"], bench=mt["bench"], cell=mt["cell"], klass=mt["klass"], split=x["split"],
                         pilot=mt["pilot"], gold=x["label"], m=m, msw_a=-msw, n_in=a["n_in"], n_in_sw=b["n_in"],
                         finish=a.get("finish"), cost=a.get("paid", 0) + b.get("paid", 0)))
D = pd.DataFrame(rows)
say(f"margin parse mismatches vs stored (sign-flipped) margin: {mism}; gold field mismatches vs item label: {gold_bad}")
for j in tok: say(f"{j} token set: {pd.Series(tok[j]).value_counts().to_dict()}")
say(f"unparsed orig {D.m.isna().sum()}, swap {D.msw_a.isna().sum()}")

# ---------------------------------------------------------------- own split check from item table ranks
T = pd.read_parquet(f"{W}/data/item_table.parquet"); fc = json.load(open(f"{W}/data/filter_counts.json"))
bad = 0
for c, g in T.groupby("cell"):
    n = fc["cells"][c]["n_kept"]; ncal = min(60, int(math.floor(0.4 * n)))
    b_, s_ = c.split("|", 1)
    hs = sorted(g.id, key=lambda i: H(f"BRIEF35:C2:{b_}|{s_}|{i}"))
    exp = {i: ("cal" if k < ncal else "test") for k, i in enumerate(hs)}
    bad += sum(exp[i] != sp for i, sp in zip(g.id, g.split))
    bad += (g.split == "cal").sum() != ncal or (g.split == "test").sum() != min(80, n - ncal)
pil = sum((H(f"BRIEF35:C2:pilot:{i}") % 10 == 0) != items[i]["meta"]["pilot"] for i in items)
order_bad = sum(int(H(f"BRIEF35:C2:order:{items[i]['meta']['bench']}|{i}") % 2 == 0) != items[i]["label"] for i in items)
say(f"split mismatches (within the table, rank order) {bad}; pilot-flag mismatches {pil}; shown-order/label mismatches {order_bad}")

# ---------------------------------------------------------------- own logistic threshold
def fit_thr(x, y, C=1.0):
    x = np.asarray(x, float); y = np.asarray(y, float); ok = np.isfinite(x); x, y = x[ok], y[ok]
    if len(np.unique(y)) < 2: return 0.0
    a, b = 0.0, 0.0
    for _ in range(100):
        z = a + b * x; p = 1 / (1 + np.exp(-z)); w = p * (1 - p)
        g = np.array([np.sum(p - y), np.sum((p - y) * x) + b / C])
        Hm = np.array([[w.sum(), (w * x).sum()], [(w * x).sum(), (w * x * x).sum() + 1 / C]])
        st = np.linalg.solve(Hm, g); a -= st[0]; b -= st[1]
        if np.abs(st).max() < 1e-10: break
    return -a / b if b > 0 else 0.0


cal = D[D.split == "cal"]; test = D[(D.split == "test") & (~D.pilot)].reset_index(drop=True)
say(f"cal rows {len(cal)}, scored test rows {len(test)}, items {test.id.nunique()}, clusters {test.q.nunique()}")
K = 200; thr30 = {}; thrb = {}; thr_m2 = {}
draws = {}
for c, g in cal[cal.j == "oss20"].groupby("cell"):
    ids = list(g.id); gold = dict(zip(g.id, g.gold))
    for k in range(1, K + 1):
        o = sorted(ids, key=lambda i: H(f"BRIEF35:C2:draw:{k}|{i}"))
        draws[(c, k)] = (set(o[:30]), set([i for i in o if gold[i] == 1][:15] + [i for i in o if gold[i] == 0][:15]))
for (j, c), g in cal.groupby(["j", "cell"]):
    for k in range(1, K + 1):
        s30, sb = draws[(c, k)]
        s = g[g.id.isin(s30)]; thr30[(j, c, k)] = fit_thr(s.m, s.gold)
        thr_m2[(j, c, k)] = fit_thr((s.m + s.msw_a) / 2, s.gold)
        s = g[g.id.isin(sb)]; thrb[(j, c, k)] = fit_thr(s.m, s.gold)

# compare to frozen run's sklearn thresholds through ok matrices
def okmat(thr, col="m"):
    X = np.zeros((len(test), K)); x = test[col].values
    for k in range(1, K + 1):
        t = np.array([thr[(j, c, k)] for j, c in zip(test.j, test.cell)])
        X[:, k - 1] = (np.where(np.isfinite(x), (x > t).astype(int), 0) == test.gold.values)
    return X
test["m2"] = (test.m + test.msw_a) / 2
O30, OB, OM2 = okmat(thr30), okmat(thrb), okmat(thr_m2, "m2")
ref30 = np.load(f"{W}/out/ok_t30.npy"); refb = np.load(f"{W}/out/ok_bal.npy"); ts = pd.read_parquet(f"{W}/out/test_scored.parquet")
same_order = (ts.item_id.values == test.id.values).all() and (ts.juror.values == test.j.values).all()
say(f"frozen test row order matches mine: {same_order}; T30 ok-matrix cell disagreements {int((O30 != ref30).sum())} of {O30.size}; "
    f"BAL {int((OB != refb).sum())}")

sw = np.where(test.m2 > 0, 1, np.where(test.m2 < 0, 0, (test.m > 0).astype(int)))
test["ok_SW"] = (sw == test.gold).astype(float); test["ok_RAW"] = ((test.m > 0).astype(int) == test.gold).astype(float)
test["ok_T30"] = O30.mean(1); test["ok_BAL"] = OB.mean(1); test["ok_T30_1"] = O30[:, 0]; test["ok_M2T30"] = OM2.mean(1)
test["ok_SWONLY"] = ((test.msw_a > 0).astype(int) == test.gold).astype(float)

# ---------------------------------------------------------------- own bootstrap
rng = np.random.default_rng(7)
def boot(x, q, w=None, B=2000):
    x = np.asarray(x, float); w = np.ones_like(x) if w is None else np.asarray(w, float)
    u, inv = np.unique(q, return_inverse=True); n = len(u)
    sx = np.bincount(inv, w * x, n); sw_ = np.bincount(inv, w, n)
    cnt = rng.multinomial(n, np.ones(n) / n, size=B)
    v = (cnt @ sx) / (cnt @ sw_)
    return 100 * (w * x).sum() / w.sum(), 100 * np.percentile(v, 2.5), 100 * np.percentile(v, 97.5)
f = lambda t: "%+.2f [%+.2f, %+.2f]" % t  # noqa: E731
res = {}

say("\n## Primary D = SWAVG - mean_k T30_k")
dx = (test.ok_SW - test.ok_T30).values
res["pooled"] = boot(dx, test.q.values); say(f"pooled {f(res['pooled'])}; acc SWAVG {100*test.ok_SW.mean():.2f}, T30 {100*test.ok_T30.mean():.2f}, RAW {100*test.ok_RAW.mean():.2f}")
for j, d in test.groupby("j"):
    res[j] = boot((d.ok_SW - d.ok_T30).values, d.q.values)
    say(f"  {j}: {f(res[j])}; acc SWAVG {100*d.ok_SW.mean():.2f}, T30 {100*d.ok_T30.mean():.2f}, RAW {100*d.ok_RAW.mean():.2f}, swapped alone {100*d.ok_SWONLY.mean():.2f}")
wb = 1.0 / test.groupby("bench").id.transform("size").values
res["eq"] = boot(dx, test.q.values, wb); say(f"  benchmarks equal: {f(res['eq'])}")
for b, d in test.groupby("bench"): say(f"  {b}: {f(boot((d.ok_SW - d.ok_T30).values, d.q.values))} n {len(d)}")
Dk = 100 * (test.ok_SW.values[:, None] - O30).mean(0)
say(f"  per-draw D_k: 2.5% {np.percentile(Dk, 2.5):+.2f}, 97.5% {np.percentile(Dk, 97.5):+.2f}, share >= +1 {np.mean(Dk >= 1):.3f}")
for j in ("oss20", "q36"):
    mj = (test.j == j).values; Dj = 100 * (test.ok_SW.values[mj, None] - O30[mj]).mean(0)
    say(f"    {j}: share > 0 {np.mean(Dj > 0):.3f}, range [{Dj.min():+.2f}, {Dj.max():+.2f}]")
p = res["pooled"]
hold = p[0] >= 1.0 and p[1] > 0 and res["oss20"][0] > 0 and res["q36"][0] > 0 and res["eq"][0] > 0
say(f"verdict by frozen rule: {'CONFIRMED' if hold else ('NOT_CONFIRMED' if p[2] < 0 else 'UNRESOLVED')}")

say("\n## Secondaries")
for a, b in (("ok_SW", "ok_BAL"), ("ok_SW", "ok_RAW"), ("ok_RAW", "ok_T30"), ("ok_SW", "ok_T30_1"), ("ok_RAW", "ok_BAL")):
    say(f"{a} - {b}: {f(boot((test[a] - test[b]).values, test.q.values))}; " +
        "; ".join(f"{j} {f(boot((d[a] - d[b]).values, d.q.values))}" for j, d in test.groupby("j")))
for j, d in test.groupby("j"):
    say(f"  {j}: accept-A orig {100*(d.m > 0).mean():.1f}%, swapped {100*(d.msw_a < 0).mean():.1f}% (shown A of the swapped prompt), "
        f"gold A {100*d.gold.mean():.1f}%, swap consistency {100*(np.sign(d.m) == np.sign(d.msw_a)).mean():.1f}%, "
        f"corr(m, m_sw) {np.corrcoef(d.m, d.msw_a)[0, 1]:+.2f}")
    inc = d[np.sign(d.m) != np.sign(d.msw_a)]
    say(f"     inconsistent rows {len(inc)}: SWAVG {100*inc.ok_SW.mean():.1f}, RAW {100*inc.ok_RAW.mean():.1f}, T30 {100*inc.ok_T30.mean():.1f}")

say("\n## Audit extras (exploratory, mine)")
say(f"SWAVG - mean T30 fit on the swap-averaged margin m2 (do labels help once both orders are read?): "
    f"{f(boot((test.ok_SW - test.ok_M2T30).values, test.q.values))}; " +
    "; ".join(f"{j} {f(boot((d.ok_SW - d.ok_M2T30).values, d.q.values))}" for j, d in test.groupby("j")))
say(f"  acc T30 on m2 {100*test.ok_M2T30.mean():.2f}")
# leave-one-benchmark-out of the primary
for b in sorted(test.bench.unique()):
    d = test[test.bench != b]; say(f"  without {b}: {f(boot((d.ok_SW - d.ok_T30).values, d.q.values))}")
test.to_parquet(f"{A}/test_mine.parquet"); np.save(f"{A}/O30_mine.npy", O30)
json.dump({k: list(v) for k, v in res.items()}, open(f"{A}/results_mine.json", "w"), indent=1)
open(f"{A}/recompute.txt", "w").write("\n".join(OUT) + "\n")
