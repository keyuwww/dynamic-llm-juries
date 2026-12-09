"""CHAIR2 checks of OC1's must-fix claims (post hoc, $0, saved data only). Intervals are question-cluster bootstrap, B = 2,000.
Run from interp_oct17: ../.venv/bin/python -W ignore ../paper/v2/recompute/chair2_checks.py > ../paper/v2/recompute/chair2_checks.txt
1. Development: gut-confidence gate vs labels at matched tokens (13.23% and 31.3%), with intervals and paired differences.
2. Development: savings-max subset oracle at the label router's cost, in sample and cross-fitted by question halves.
3. Both sets: split with the untuned gut (cut-off 0), with intervals.
4. New set: holistic without SciArena, leave-one-benchmark-out, benchmark-resampled interval for the lead difference.
5. New set: gut-confidence gate vs labels at the labels' token saving.
6. Development: checkable gain by era (old vs first public after Jun 2024), with and without LegalBench, benchmark-resampled."""
import importlib.util, os, sys
import numpy as np, pandas as pd
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "../../../interp_oct17")); os.chdir(ROOT)
sys.path.insert(0, "overturn/sweep/kit"); import kit as K  # noqa: E402
B, SEED = 2000, 0

def load(name, path):
    s = importlib.util.spec_from_file_location(name, path); m = importlib.util.module_from_spec(s); s.loader.exec_module(m); os.chdir(ROOT); return m

D = load("dev", "overturn/checkroute/analysis/frozen.py"); N = load("new", "overturn/freshroute/R/analysis/frozen.py")
T = D.frame(D.read_labels()); T["tok"] = T.rsn_tokens.fillna(0).astype(float)
U = N.frame(N.read_labels())
f = lambda t: f"{100*t[0]:+.2f} [{100*t[1]:+.2f}, {100*t[2]:+.2f}]"  # noqa: E731
bt = lambda x, q: K.boot(np.asarray(x, float), q, SEED, B)  # noqa: E731
def tok_saved(S, skip): return 100 * (S.tok.values * skip).sum() / S.tok.sum()
def tok_ci(S, skip): return K.ratio(S.tok.values * skip, S.tok.values, S.qcluster.values, SEED, B)

def conf_skip(S, target, grp):
    """Skip the most confident rows (|g - thr| ranked within grp) until `target` % of reasoning tokens are saved."""
    c = (S.g - S.thr).abs().fillna(0); rk = c.groupby([S[g] for g in grp]).rank(pct=True).values
    lo, hi = 0.0, 1.0
    for _ in range(40):
        m = (lo + hi) / 2; s = tok_saved(S, (rk >= m).astype(float))
        lo, hi = (m, hi) if s > target else (lo, m)
    return (rk >= lo).astype(float)

def route_ok(S, skip): return np.where(skip > 0, S["ok_TUNED-GUT"], S["ok_ALWAYS-R"])

# ---------------------------------------------------------------- 1
print("1. development, gut-confidence gate vs labels at matched tokens (accuracy minus always reasoning, points)")
q = T.qcluster.values; base = T["ok_ALWAYS-R"].values
sk_lab = T.skip_claude.values; sk_mix = T.label.isin(["HOLISTIC", "MIXED"]).values.astype(float)
for name, sk in (("labels, holistic to gut", sk_lab), ("labels, mixed also to gut", sk_mix)):
    s = tok_saved(T, sk); sc = conf_skip(T, s, ["juror", "cell"])
    a_l, a_c = route_ok(T, sk), route_ok(T, sc)
    print(f"  {name:28s} saves {s:5.2f}%  labels {f(bt(a_l - base, q))}  confidence {f(bt(a_c - base, q))}"
          f"  (conf saves {tok_saved(T, sc):.2f}%)  labels minus confidence {f(bt(a_l - a_c, q))}")
for tgt in (20.0, 40.0, 50.0):
    sc = conf_skip(T, tgt, ["juror", "cell"]); print(f"  confidence alone at {tgt:.0f}% saved: {f(bt(route_ok(T, sc) - base, q))}")

# ---------------------------------------------------------------- 2
print("\n2. development, savings-max subset oracle held to the label router's cost (0.32 points)")
def choose(S, cost=0.0032):
    """Greedy by gut-minus-reasoning per token. cost > 0 allows that much loss in fold; cost < 0 demands an in-fold gain."""
    g = S.assign(d=S["ok_TUNED-GUT"] - S["ok_ALWAYS-R"]).groupby("cell").agg(d=("d", "sum"), t=("tok", "sum"))
    g = g.assign(ratio=g.d / g.t.clip(lower=1)).sort_values("ratio", ascending=False)
    budget, cum, out = -cost * len(S), 0.0, []
    for c, r in g.iterrows():
        if cum + r.d >= budget: cum += r.d; out.append(c)
    return set(out)
ch = choose(T); sk = T.cell.isin(ch).values.astype(float)
print(f"  in sample: {len(ch)} of {T.cell.nunique()} subsets, tokens saved {tok_saved(T, sk):.2f}%, accuracy {f(bt(route_ok(T, sk) - base, q))}")
res = []
for rep in range(20):
    rng = np.random.default_rng(rep); qs = T.qcluster.unique(); half = dict(zip(qs, rng.integers(0, 2, len(qs))))
    h = T.qcluster.map(half).values; sk = np.zeros(len(T))
    for k in (0, 1):
        c = choose(T[h == k]); m = (h == 1 - k) & T.cell.isin(c).values; sk[m] = 1
    res.append((tok_saved(T, sk), 100 * (route_ok(T, sk) - base).mean()))
    if rep == 0: print(f"  cross-fitted, split 0: tokens saved {tok_saved(T, sk):.2f}% {np.round(100*np.array(tok_ci(T, sk)),2)}, accuracy {f(bt(route_ok(T, sk) - base, q))}")
r = np.array(res); print(f"  cross-fitted at 0.32 in fold, 20 splits: tokens saved mean {r[:,0].mean():.2f} (min {r[:,0].min():.2f}, max {r[:,0].max():.2f}),"
                       f" accuracy mean {r[:,1].mean():+.2f} (min {r[:,1].min():+.2f}, max {r[:,1].max():+.2f})")

print("  cross-fitted cost sweep (choose on one question half, score on the other, both ways, 20 random halvings):")
for cost in (0.001, 0.0, -0.002, -0.004, -0.006):
    res = []
    for rep in range(20):
        rng = np.random.default_rng(rep); qs = T.qcluster.unique(); half = dict(zip(qs, rng.integers(0, 2, len(qs))))
        h = T.qcluster.map(half).values; sk = np.zeros(len(T))
        for k in (0, 1):
            c = choose(T[h == k], cost); sk[(h == 1 - k) & T.cell.isin(c).values] = 1
        res.append((tok_saved(T, sk), 100 * (route_ok(T, sk) - base).mean()))
    r = np.array(res)
    print(f"    in-fold allowance {100*cost:+.2f} pt: out-of-fold tokens saved mean {r[:,0].mean():.1f} (range {r[:,0].min():.1f} to {r[:,0].max():.1f}),"
          f" accuracy mean {r[:,1].mean():+.2f} (range {r[:,1].min():+.2f} to {r[:,1].max():+.2f})")

# ---------------------------------------------------------------- 3
print("\n3. split with the untuned gut (gain of thinking over the raw gut, cut-off 0)")
for nm, S, rk in (("development", T, "ok_ALWAYS-R"), ("new", U, "ok_ALWAYS-R")):
    x = (S[rk] - S["ok_RAW-GUT"]).values; h = (S.klass == "HOLISTIC").values
    con, va, vb = K.contrast(x, S.qcluster.values, ~h, h, B)
    print(f"  {nm:12s} checkable {f(va)}  holistic {f(vb)}  difference {f(con)}")

# ---------------------------------------------------------------- 4
print("\n4. new set, holistic side and benchmark dependence (thinking minus tuned gut)")
U["x"] = U["ok_ALWAYS-R"] - U["ok_TUNED-GUT"]; H = (U.klass == "HOLISTIC").values
def split(S):
    h = (S.klass == "HOLISTIC").values
    return K.contrast(S.x.values, S.qcluster.values, ~h, h, B)
con, va, vb = split(U); print(f"  all six:          checkable {f(va)}  holistic {f(vb)}  difference {f(con)}  holistic rows {H.sum()}")
print(f"  holistic rows by benchmark: {U[H].bench.value_counts().to_dict()}")
for b in sorted(U.bench.unique()):
    S = U[U.bench != b]; con, va, vb = split(S); print(f"  without {b:12s} checkable {f(va)}  holistic {f(vb)}  difference {f(con)}")
benches = np.array(sorted(U.bench.unique())); rng = np.random.default_rng(0); g = U.groupby("bench"); bs = []
for _ in range(B):
    pick = rng.choice(benches, len(benches)); S = pd.concat([g.get_group(b) for b in pick]); h = S.klass == "HOLISTIC"
    if h.any() and (~h).any(): bs.append(S.x[~h].mean() - S.x[h].mean())
bs = np.array(bs); pt = U.x[~H].mean() - U.x[H].mean()
print(f"  benchmark-resampled difference: {100*pt:+.2f} [{100*np.percentile(bs,2.5):+.2f}, {100*np.percentile(bs,97.5):+.2f}] ({len(bs)} usable draws of {B})")

# ---------------------------------------------------------------- 5
print("\n5. new set, gut-confidence gate vs labels at the labels' token saving")
qn = U.qcluster.values; bn = U["ok_ALWAYS-R"].values; skl = U.skip_claude.values
s = tok_saved(U, skl); sc = conf_skip(U, s, ["source", "juror", "bench"])
a_l, a_c = route_ok(U, skl), route_ok(U, sc)
print(f"  labels save {s:.2f}%: labels {f(bt(a_l - bn, qn))}  confidence {f(bt(a_c - bn, qn))}  labels minus confidence {f(bt(a_l - a_c, qn))}")

# ---------------------------------------------------------------- 6
print("\n6. development, checkable gain by era (first public after Jun 2024 = post), 3 open judges, benchmark-resampled")
post = {"judgebench", "ppe", "processbench", "bbeh", "bff", "helpsteer3", "healthbench", "rewardbench2", "writingprefbench"}
J = T[T.juror.isin(["oss20", "oss120", "q36"]) & (T.klass != "HOLISTIC")].copy(); J["x"] = J["ok_ALWAYS-R"] - J["ok_TUNED-GUT"]
J["post"] = J.bench.isin(post); J["fam"] = np.where(J.juror == "q36", "q36", "gpt-oss")
for drop in (None, "legalbench"):
    S = J if drop is None else J[J.bench != drop]
    for fam in ("gpt-oss", "q36"):
        F = S[S.fam == fam]; ob = F[~F.post].bench.unique(); pb = F[F.post].bench.unique(); gg = F.groupby("bench"); rng = np.random.default_rng(0); bs = []
        for _ in range(B):
            o = pd.concat([gg.get_group(b) for b in rng.choice(ob, len(ob))]); p = pd.concat([gg.get_group(b) for b in rng.choice(pb, len(pb))])
            bs.append(p.x.mean() - o.x.mean())
        d = F[F.post].x.mean() - F[~F.post].x.mean()
        print(f"  {'all' if drop is None else 'no ' + drop:14s} {fam:8s} old {100*F[~F.post].x.mean():+5.1f} ({len(ob)} benchmarks)  post {100*F[F.post].x.mean():+5.1f} ({len(pb)})"
              f"  post minus old {100*d:+.1f} [{100*np.percentile(bs,2.5):+.1f}, {100*np.percentile(bs,97.5):+.1f}]")

# ---------------------------------------------------------------- 7 (figure inputs, written to CSV)
print("\n7. figure inputs: gut-confidence curve and one cross-fitted subset rule (development, intervals over questions)")
rows = []
for tgt in (5, 10, 13.23, 15, 20, 25, 30, 31.28, 35, 40, 45):
    sc = conf_skip(T, tgt, ["juror", "cell"]); y = bt(route_ok(T, sc) - base, q); x = tok_ci(T, sc)
    rows.append(dict(series="gut_confidence", tokens_saved=round(100 * x[0], 2), ts_lo=round(100 * x[1], 2), ts_hi=round(100 * x[2], 2),
                     y=round(100 * y[0], 2), y_lo=round(100 * y[1], 2), y_hi=round(100 * y[2], 2), status="post hoc"))
rng = np.random.default_rng(0); qs = T.qcluster.unique(); half = dict(zip(qs, rng.integers(0, 2, len(qs)))); h = T.qcluster.map(half).values
sk = np.zeros(len(T))
for k in (0, 1):
    c = choose(T[h == k], -0.004); sk[(h == 1 - k) & T.cell.isin(c).values] = 1
y = bt(route_ok(T, sk) - base, q); x = tok_ci(T, sk)
rows.append(dict(series="subset_rule_crossfit_seed0_allow-0.40", tokens_saved=round(100 * x[0], 2), ts_lo=round(100 * x[1], 2), ts_hi=round(100 * x[2], 2),
                 y=round(100 * y[0], 2), y_lo=round(100 * y[1], 2), y_hi=round(100 * y[2], 2), status="post hoc, cross-fitted"))
C = pd.DataFrame(rows); C.to_csv("../paper/v2/recompute/chair2_fig_inputs.csv", index=False); print(C.to_string(index=False))
