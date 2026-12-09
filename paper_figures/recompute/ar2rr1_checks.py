"""AR2RR1 review checks (post hoc, $0, saved data only). Question-cluster bootstrap, B = 2,000, seed 0.
Run from interp_oct17: ../.venv/bin/python -W ignore ../paper/v2/recompute/ar2rr1_checks.py > ../paper/v2/recompute/ar2rr1_checks.txt
A. New set: Claude label vs metadata class. Gain in each cell, and on disagreements which one predicts the gain.
B. New set: holistic arm alone by release era and without SciArena-Eval, all judges and gpt-oss.
C. Development: within-subset split (subset fixed effects), the per-item test of the labels.
D. Development: instruction-following subsets (RB2 Precise IF, PPE IFEval, HealthBench IF), each and pooled.
E. Development: holistic arm on RB2 Safety, Focus, Factuality (where Sec 7.2 shows probe headroom).
F. Development: three-way share of reads (REASONING, MIXED, HOLISTIC)."""
import importlib.util, os, sys
import numpy as np, pandas as pd
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "../../../interp_oct17")); os.chdir(ROOT)
sys.path.insert(0, "overturn/sweep/kit"); import kit as K  # noqa: E402
B, SEED = 2000, 0
M = K.M
def load(name, path):
    s = importlib.util.spec_from_file_location(name, path); m = importlib.util.module_from_spec(s); s.loader.exec_module(m); os.chdir(ROOT); return m
D = load("dev", "overturn/checkroute/analysis/frozen.py"); N = load("new", "overturn/freshroute/R/analysis/frozen.py")
T = D.frame(D.read_labels()); T["x"] = T["ok_ALWAYS-R"] - T["ok_TUNED-GUT"]
U = N.frame(N.read_labels()); U["x"] = U["ok_ALWAYS-R"] - U["ok_TUNED-GUT"]
f = lambda t: f"{100*t[0]:+.2f} [{100*t[1]:+.2f}, {100*t[2]:+.2f}]"  # noqa: E731
bt = lambda S: K.boot(S.x.values.astype(float), S.qcluster.values, SEED, B)  # noqa: E731
def split(S):
    h = (S.klass == "HOLISTIC").values
    return K.contrast(S.x.values.astype(float), S.qcluster.values, ~h, h, B)

print("A. new set, label x metadata cells (checkable = reasoning + mixed)")
U["lab"] = np.where(U.klass == "HOLISTIC", "HOL", "CHECK"); U["meta"] = U.meta_class.astype(str)
for (m, l), S in U[U.meta.isin(["CHECK", "HOL"])].groupby(["meta", "lab"]):
    print(f"  meta {m:5s} label {l:5s} rows {len(S):4d} items {S.qcluster.nunique():4d} benches {sorted(S.bench.unique())}  gain {f(bt(S))}")
dis = U[U.meta.isin(["CHECK", "HOL"]) & (U.meta != U.lab)]
a = (dis.lab == "CHECK").values
con, va, vb = K.contrast(dis.x.values.astype(float), dis.qcluster.values, a, ~a, B)
print(f"  disagreements only, label CHECK minus label HOL (meta says the reverse): {f(con)}  rows {len(dis)}")
S = U[U.meta == "OTHER"]; print(f"  metadata OTHER rows {len(S)} benches {sorted(S.bench.unique())}: split {f(split(S)[0])}")

print("\nB. new set, holistic arm alone")
post = ["verifybench", "sciarena", "rmbench", "mmeval"]
H = U[U.klass == "HOLISTIC"]
print("  holistic rows by bench:", H.bench.value_counts().to_dict())
for nm, S in (("all, all benches", H), ("all, without sciarena", H[H.bench != "sciarena"]),
              ("all, post-Jun-2024 without sciarena", H[H.bench.isin(post) & (H.bench != "sciarena")]),
              ("all, felm + summedits", H[~H.bench.isin(post)]),
              ("gpt-oss, post without sciarena", H[H.bench.isin(post) & (H.bench != "sciarena") & H.juror.isin(["oss20", "oss120"])]),
              ("gpt-oss, felm + summedits", H[~H.bench.isin(post) & H.juror.isin(["oss20", "oss120"])])):
    print(f"  {nm:38s} rows {len(S):4d} items {S.qcluster.nunique():4d}  gain {f(bt(S))}  tuned gut {100*S['ok_TUNED-GUT'].mean():.1f}")
for b, S in H.groupby("bench"):
    print(f"    {b:12s} rows {len(S):4d} items {S.qcluster.nunique():4d}  gain {f(bt(S))}  tuned gut {100*S['ok_TUNED-GUT'].mean():.1f}")

print("\nC. development, within-subset split (subsets with >= 20 rows in each class, rows weighted by min class count)")
num, den, rows = [], [], []
draws = []
for (b, s), S in T.groupby(["bench", "subset"]):
    h = (S.klass == "HOLISTIC").values
    if h.sum() >= 20 and (~h).sum() >= 20:
        con, va, vb = split(S); w = min(h.sum(), (~h).sum()); rows.append((b, s, len(S), h.sum(), con[0], w))
for r in rows: print(f"  {r[0]:16s} {r[1]:18s} rows {r[2]:5d} hol {r[3]:4d}  diff {100*r[4]:+.1f}")
rng = np.random.default_rng(0)
sub = [g for (k, g) in T.groupby(["bench", "subset"]) if ((g.klass == "HOLISTIC").sum() >= 20 and (g.klass != "HOLISTIC").sum() >= 20)]
def wdiff(groups):
    n = d = 0.0
    for g in groups:
        h = (g.klass == "HOLISTIC").values; w = min(h.sum(), (~h).sum())
        n += w * (g.x.values[~h].mean() - g.x.values[h].mean()); d += w
    return n / d
pt = wdiff(sub); bs = []
for _ in range(B // 4):
    gs = []
    for g in sub:
        qs = g.qcluster.unique(); pick = rng.choice(qs, len(qs)); gi = g.set_index("qcluster")
        gs.append(gi.loc[pick].reset_index())
    try: bs.append(wdiff(gs))
    except Exception: pass
print(f"  within-subset weighted difference {100*pt:+.2f} [{100*np.percentile(bs,2.5):+.2f}, {100*np.percentile(bs,97.5):+.2f}] over {len(sub)} subsets ({len(bs)} draws)")

print("\nD. development, instruction-following subsets, thinking minus tuned gut")
ifs = [("rewardbench2", "rb2_PreciseIF"), ("ppe", "ifeval"), ("healthbench", "hb_if")]
for b, s in ifs:
    S = T[(T.bench == b) & (T.subset == s)]; print(f"  {b:13s} {s:15s} rows {len(S):4d} items {S.qcluster.nunique():4d}  gain {f(bt(S))}  labels {S.klass.value_counts().to_dict()}")
S = pd.concat([T[(T.bench == b) & (T.subset == s)] for b, s in ifs]); print(f"  pooled three IF subsets rows {len(S)}  gain {f(bt(S))}")
S = T[T.klass == "MIXED"]; print(f"  all development MIXED rows {len(S)}  gain {f(bt(S))}")

print("\nE. development RB2 Safety, Focus, Factuality: holistic arm and all reads")
for s in ("rb2_Safety", "rb2_Focus", "rb2_Factuality"):
    S = T[(T.bench == "rewardbench2") & (T.subset == s)]; Hh = S[S.klass == "HOLISTIC"]
    print(f"  {s:15s} all rows {len(S)} gain {f(bt(S))}  holistic rows {len(Hh)} gain {f(bt(Hh))}  tuned gut {100*S['ok_TUNED-GUT'].mean():.1f}")
S = T[(T.bench == "rewardbench2") & T.subset.isin(["rb2_Safety", "rb2_Focus", "rb2_Factuality"]) & (T.klass == "HOLISTIC")]
print(f"  pooled holistic rows {len(S)} gain {f(bt(S))}")

print("\nF. development three-way read shares")
print(" ", (T.klass.value_counts(normalize=True) * 100).round(1).to_dict(), " new:", (U.klass.value_counts(normalize=True) * 100).round(1).to_dict())

print("\nC2. development, within-subset split, question-cluster bootstrap inside each subset (cluster weights)")
num = {"min-class weight": 0, "row weight": 0}; den = {"min-class weight": 0, "row weight": 0}
dn = {k: 0 for k in num}; dd = {k: 0 for k in num}
for i, g in enumerate(sub):
    h = (g.klass == "HOLISTIC").values; x = g.x.values.astype(float); W = M.cluster_weights(g.qcluster.values, B, i)
    dr = (W * x * ~h).sum(1) / np.maximum((W * ~h).sum(1), 1e-9) - (W * x * h).sum(1) / np.maximum((W * h).sum(1), 1e-9)
    p = x[~h].mean() - x[h].mean()
    for k, w in (("min-class weight", min(h.sum(), (~h).sum())), ("row weight", len(h))):
        num[k] += w * p; den[k] += w; dn[k] += w * dr; dd[k] += w
for k in num:
    v = dn[k] / dd[k]; print(f"  {k:16s} {100*num[k]/den[k]:+.2f} [{100*np.percentile(v,2.5):+.2f}, {100*np.percentile(v,97.5):+.2f}] over {len(sub)} subsets")

print("\nG. gain as a share of the tuned gut's errors, by class (headroom-adjusted), pooled")
def share(S):
    W = M.cluster_weights(S.qcluster.values, B, SEED); o = {}
    for k, m in (("checkable", (S.klass != "HOLISTIC").values), ("holistic", (S.klass == "HOLISTIC").values)):
        x = S.x.values.astype(float) * m; e = (1 - S["ok_TUNED-GUT"].values.astype(float)) * m
        o[k] = (x.sum() / e.sum(), (W * x).sum(1) / np.maximum((W * e).sum(1), 1e-9), 100 * e.sum() / m.sum())
    d = o["checkable"][1] - o["holistic"][1]
    p = lambda v: f"[{100*np.percentile(v,2.5):+.1f}, {100*np.percentile(v,97.5):+.1f}]"  # noqa: E731
    return (f"gut error rate chk {o['checkable'][2]:.1f}% hol {o['holistic'][2]:.1f}%  share fixed chk {100*o['checkable'][0]:+.1f} {p(o['checkable'][1])}"
            f"  hol {100*o['holistic'][0]:+.1f} {p(o['holistic'][1])}  diff {100*(o['checkable'][0]-o['holistic'][0]):+.1f} {p(d)}")
print("  development:", share(T)); print("  new:        ", share(U)); print("  new w/o sciarena:", share(U[U.bench != "sciarena"]))
print("\nA2. within metadata HOL, label CHECK minus label HOL")
S = U[U.meta == "HOL"]; a = (S.lab == "CHECK").values
print(f"  {f(K.contrast(S.x.values.astype(float), S.qcluster.values, a, ~a, B)[0])}  rows {len(S)}")

print("\nH. format confound: holistic share and split within format (absolute = single answer, pairwise)")
for nm, X in (("development", T), ("new", U)):
    for fm, S in X.groupby("format"):
        con, va, vb = split(S); h = (S.klass == "HOLISTIC")
        print(f"  {nm:11s} {fm:9s} rows {len(S):5d} holistic {h.sum():4d} ({100*h.mean():.1f}%)  checkable {f(va)}  holistic {f(vb)}  diff {f(con)}")
print("\nI. label vs gold (single-answer reads): holistic share among gold-correct and gold-incorrect answers")
for nm, X in (("development", T), ("new", U)):
    S = X[X.format == "absolute"]; print(f"  {nm:11s}", (S.groupby("gold").klass.apply(lambda k: 100 * (k == 'HOLISTIC').mean())).round(1).to_dict())

print("\nJ. single-answer reads, split within gold class (gold 1 = answer correct)")
for nm, X in (("development", T), ("new", U), ("new FELM", U[U.bench == "felm"])):
    S0 = X[X.format == "absolute"]
    for gv, S in S0.groupby("gold"):
        h = (S.klass == "HOLISTIC")
        if h.sum() < 5: print(f"  {nm:11s} gold {gv} rows {len(S)} holistic {h.sum()} (too few)"); continue
        con, va, vb = split(S); print(f"  {nm:11s} gold {gv} rows {len(S):5d} holistic {h.sum():4d}  checkable {f(va)}  holistic {f(vb)}  diff {f(con)}")
    print(f"  {nm:11s} FELM-style counts", pd.crosstab(S0.gold, S0.klass).to_dict() if nm == "new FELM" else "")
