"""AR1FIX checks for the round 1 review fixes (post hoc, $0, saved data only). Question-cluster bootstrap, B = 2,000, seed 0.
Run from interp_oct17: ../.venv/bin/python -W ignore ../paper/v2/recompute/ar1fix_checks.py > ../paper/v2/recompute/ar1fix_checks.txt
A. RB2 Precise IF: thinking minus tuned gut, with interval (RR1 fix 3).
B. Random routing matched per benchmark x judge at the two label operating points, expected value (RR1 fix 2, RF fix 12).
C. Easy and medium items: checkable minus holistic, with intervals (Stage A held-out half, RF fix 5c).
D. Development: benchmark-resampled interval for the difference (RR1 fix 10).
E. New set: split on the benchmarks first public after Jun 2024 (VerifyBench, SciArena-Eval, RM-Bench, MM-Eval) (RR1 fix 7).
   (AR2FIX, AR2_RN fix 1) gpt-oss never read MM-Eval or SummEdits, so its rows cover three benchmarks, and the 'felm + summedits'
   row is FELM alone for gpt-oss. Labels only. No number changes.
F. FELM and RM-Bench: gain as a share of the tuned gut's errors, by class (RR1 fix 8).
G. SciArena-Eval split with intervals, MT-Bench Human holistic tuned gut (RR1 fix 4).
H. Development per-judge differences (re-check of EVIDENCE E2, RS fix 8).
I. New set: share of Claude labels that match the benchmark's metadata class (RR1 question 4)."""
import importlib.util, os, sys
import numpy as np, pandas as pd
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "../../../interp_oct17")); os.chdir(ROOT)
sys.path.insert(0, "overturn/sweep/kit"); import kit as K  # noqa: E402
B, SEED = 2000, 0
M = K.M

def load(name, path):
    s = importlib.util.spec_from_file_location(name, path); m = importlib.util.module_from_spec(s); s.loader.exec_module(m); os.chdir(ROOT); return m

D = load("dev", "overturn/checkroute/analysis/frozen.py"); N = load("new", "overturn/freshroute/R/analysis/frozen.py")
T = D.frame(D.read_labels()); T["tok"] = T.rsn_tokens.fillna(0).astype(float); T["x"] = T["ok_ALWAYS-R"] - T["ok_TUNED-GUT"]
U = N.frame(N.read_labels()); U["x"] = U["ok_ALWAYS-R"] - U["ok_TUNED-GUT"]
f = lambda t: f"{100*t[0]:+.2f} [{100*t[1]:+.2f}, {100*t[2]:+.2f}]"  # noqa: E731
bt = lambda x, q: K.boot(np.asarray(x, float), np.asarray(q), SEED, B)  # noqa: E731
def split(S):
    h = (S.klass == "HOLISTIC").values
    return K.contrast(S.x.values.astype(float), S.qcluster.values, ~h, h, B)
print(f"rows: development {len(T)}, new {len(U)}")

# ---------------------------------------------------------------- A
print("\nA. RB2 Precise IF (development), thinking minus tuned gut")
S = T[T.cell == "WRH:rb2_PreciseIF"]
print(f"  rows {len(S)}, questions {S.qcluster.nunique()}, tuned gut {100*S['ok_TUNED-GUT'].mean():.1f}, thinking {100*S['ok_ALWAYS-R'].mean():.1f},"
      f" gain {f(bt(S.x, S.qcluster))}, labels {S.label.value_counts().to_dict()}")

# ---------------------------------------------------------------- B
print("\nB. random routing matched per benchmark x judge (expected value), accuracy minus thinking on every item")
q = T.qcluster.values; base = T["ok_ALWAYS-R"].values.astype(float); gut = T["ok_TUNED-GUT"].values.astype(float); fig_rows = []
for name, sk in (("labels, holistic to gut", T.skip_claude.values.astype(float)),
                 ("labels, mixed also to gut", T.label.isin(["HOLISTIC", "MIXED"]).values.astype(float))):
  for lvl, key in (("judge x benchmark (Track R RANDOM)", T.juror + "|" + T.bench), ("judge x subset (stricter)", T.juror + "|" + T.cell)):
    g = pd.DataFrame(dict(c=key.values, ts=T.tok.values * sk, t=T.tok.values))
    agg = g.groupby("c").agg(ts=("ts", "sum"), t=("t", "sum")); p = (agg.ts / agg.t.clip(lower=1e-9)).reindex(g.c).fillna(0).values
    ev = p * gut + (1 - p) * base                                     # expected accuracy of a random skip at the cell's token share
    lab = np.where(sk > 0, gut, base); saved = 100 * (T.tok.values * p).sum() / T.tok.sum()
    print(f"  {name:26s} {lvl:36s} labels save {100*(T.tok.values*sk).sum()/T.tok.sum():5.2f}%  random saves {saved:5.2f}%"
          f"  labels {f(bt(lab - base, q))}  random {f(bt(ev - base, q))}  labels minus random {f(bt(lab - ev, q))}")
    if lvl.startswith("judge x benchmark"):
        y = bt(ev - base, q); d = bt(lab - ev, q)
        fig_rows.append(dict(series="random_matched", router=name, tokens_saved=round(saved, 2), y=round(100 * y[0], 2), y_lo=round(100 * y[1], 2),
                             y_hi=round(100 * y[2], 2), labels_minus=round(100 * d[0], 2), lm_lo=round(100 * d[1], 2), lm_hi=round(100 * d[2], 2),
                             status="post hoc (Track R RANDOM definition, expected value)"))
pd.DataFrame(fig_rows).to_csv("../paper/v2/recompute/ar1fix_random_matched.csv", index=False)

# ---------------------------------------------------------------- C
print("\nC. Stage A held-out half: checkable minus holistic by Claude-rated difficulty")
A = load("fa", "overturn/gutaxes/A/code/frozen_a.py"); sys.path.insert(0, "overturn/gutaxes/A/code"); import labels_io  # noqa: E402
os.chdir(ROOT); TA = A.with_diff(A.base(), labels_io.read_diff("primary")[0]); H = TA[TA.half == "held"]
for lev in ("EASY", "MEDIUM", "HARD"):
    S = H[H.D == lev]; hh = (S.C == "HOLISTIC").values; cc = S.chk.values
    con, va, vb = K.contrast(S.d.values.astype(float), S.qcluster.values, cc, hh, B)
    print(f"  {lev:6s} checkable rows {cc.sum():5d} holistic rows {hh.sum():4d} (items {S[hh].item_key.nunique()})  checkable {f(va)}  holistic {f(vb)}  difference {f(con)}")

# ---------------------------------------------------------------- D
print("\nD. development, benchmark-resampled difference (checkable minus holistic, row-weighted)")
hD = (T.klass == "HOLISTIC"); pt = T.x[~hD].mean() - T.x[hD].mean(); benches = np.array(sorted(T.bench.unique())); gg = T.groupby("bench")
rng = np.random.default_rng(0); bs = []
for _ in range(B):
    S = pd.concat([gg.get_group(b) for b in rng.choice(benches, len(benches))]); h = S.klass == "HOLISTIC"
    if h.any() and (~h).any(): bs.append(S.x[~h].mean() - S.x[h].mean())
bs = np.array(bs); print(f"  {100*pt:+.2f} [{100*np.percentile(bs,2.5):+.2f}, {100*np.percentile(bs,97.5):+.2f}] ({len(bs)} usable draws of {B}), benchmarks with holistic rows: {T[hD].bench.nunique()} of {len(benches)}")

# ---------------------------------------------------------------- E
print("\nE. new set, four benchmarks first public after Jun 2024 (gpt-oss pretraining cutoff): verifybench, sciarena, rmbench, mmeval")
post = ["verifybench", "sciarena", "rmbench", "mmeval"]
for nm, S in (("gpt-oss (oss20 + oss120)", U[U.bench.isin(post) & U.juror.isin(["oss20", "oss120"])]),
              ("gpt-oss, without sciarena", U[U.bench.isin(["verifybench", "rmbench", "mmeval"]) & U.juror.isin(["oss20", "oss120"])]),
              ("all three judges", U[U.bench.isin(post)]),
              ("gpt-oss, felm + summedits only (2023)", U[~U.bench.isin(post) & U.juror.isin(["oss20", "oss120"])])):
    con, va, vb = split(S); h = (S.klass == "HOLISTIC").sum()
    print(f"  {nm:38s} rows {len(S):5d} (holistic {h:4d})  checkable {f(va)}  holistic {f(vb)}  difference {f(con)}")

# ---------------------------------------------------------------- F
print("\nF. FELM and RM-Bench, gain as a share of the tuned gut's errors (checkable = reasoning + mixed)")
def share_ci(S):
    q = S.qcluster.values; W = M.cluster_weights(q, B, SEED)
    out = {}
    for k, m in (("checkable", (S.klass != "HOLISTIC").values), ("holistic", (S.klass == "HOLISTIC").values)):
        x = S.x.values.astype(float) * m; e = (1 - S["ok_TUNED-GUT"].values.astype(float)) * m
        draws = (W * x).sum(1) / np.maximum((W * e).sum(1), 1e-9); pnt = x.sum() / max(e.sum(), 1e-9); out[k] = (pnt, draws)
    d = out["checkable"][1] - out["holistic"][1]
    ci = lambda v: (np.percentile(v, 2.5), np.percentile(v, 97.5))  # noqa: E731
    return out, (out["checkable"][0] - out["holistic"][0], *ci(d)), {k: (v[0], *ci(v[1])) for k, v in out.items()}
for b in ("felm", "rmbench"):
    S = U[U.bench == b]; _, d, per = share_ci(S)
    err = {k: 100 * (1 - S[(S.klass == "HOLISTIC") == (k == "holistic")]["ok_TUNED-GUT"].mean()) for k in ("checkable", "holistic")}
    print(f"  {b:8s} gut errors checkable {err['checkable']:.1f}% holistic {err['holistic']:.1f}%  share of errors fixed: checkable {f(per['checkable'])}"
          f"  holistic {f(per['holistic'])}  difference {f(d)}")

# ---------------------------------------------------------------- G
print("\nG. SciArena-Eval split and gold ceiling, MT-Bench Human holistic tuned gut")
S = U[U.bench == "sciarena"]; con, va, vb = split(S)
print(f"  sciarena rows {len(S)} (holistic {(S.klass=='HOLISTIC').sum()})  checkable {f(va)}  holistic {f(vb)}  difference {f(con)}")
for k, G in S.groupby("klass"):
    print(f"    {k:9s} rows {len(G):4d} tuned gut {100*G['ok_TUNED-GUT'].mean():.1f}  thinking {100*G['ok_ALWAYS-R'].mean():.1f}")
S = T[(T.bench == "mtbench") & (T.klass == "HOLISTIC")]
print(f"  mtbench (human votes) holistic rows {len(S)}: tuned gut {f(bt(S['ok_TUNED-GUT'], S.qcluster))}, thinking {f(bt(S['ok_ALWAYS-R'], S.qcluster))}")
S = T[T.bench == "mtbench"]; con, va, vb = split(S)
print(f"  mtbench split: checkable {f(va)}  holistic {f(vb)}  difference {f(con)}")

# ---------------------------------------------------------------- H
print("\nH. development, per judge (difference = checkable minus holistic)")
for j in ("oss20", "oss120", "q36"):
    con, va, vb = split(T[T.juror == j]); print(f"  {j:7s} checkable {f(va)}  holistic {f(vb)}  difference {f(con)}")

# ---------------------------------------------------------------- I
print("\nI. new set, Claude label (checkable = reasoning + mixed) vs metadata class, per row")
m = U.meta_class.astype(str); c = np.where(U.klass == "HOLISTIC", "HOL", "CHECK")
print(f"  metadata classes: {m.value_counts().to_dict()}")
mm = m.isin(["CHECK", "HOL"]); print(f"  rows with a CHECK or HOL metadata class: {mm.sum()}, agreement {100*(m[mm].values == c[mm.values]).mean():.1f}%")
