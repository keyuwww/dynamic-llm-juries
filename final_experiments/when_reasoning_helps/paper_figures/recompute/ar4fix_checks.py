"""AR4FIX post hoc checks ($0, saved Track R data only). Reproduces AR4RR1's checks (review/audit_work/ar4rr1_checks.py) from
recompute/, as BRIEF47 requires for any number printed. Run from interp_oct17:
    ../.venv/bin/python -W ignore ../paper/v2/recompute/ar4fix_checks.py > ../paper/v2/recompute/ar4fix_checks.txt
A: headroom by class. B: surface rules as classifiers (three tried, all reported). C: routing by rule. D: rule vs matched random.
E: Track R frozen within-benchmark random on C1 calls (for Figure 2b). All post hoc except E (frozen output, read only)."""
import os, re, sys, importlib.util
import numpy as np, pandas as pd
spec = importlib.util.spec_from_file_location("fz", "overturn/freshroute/R/analysis/frozen.py"); fz = importlib.util.module_from_spec(spec)
sys.argv = [sys.argv[0]]; spec.loader.exec_module(fz)
K = fz.K; L = fz.read_labels(); T = fz.frame(L)
I = pd.read_parquet("overturn/freshroute/R/items.parquet")[["item_key", "question"]].drop_duplicates("item_key")
T = T.merge(I, on="item_key", how="left")
pt = fz.pt; B = 2000
def gain(S): return pt(K.boot((S["ok_ALWAYS-R"] - S["ok_TUNED-GUT"]).values, S.qcluster.values, 0, B))
def acc(S, c): return pt(K.boot(S["ok_" + c].values, S.qcluster.values, 0, B))
print("A. headroom by class and benchmark (tuned gut, reasoned, gain), n rows")
for (b, k), S in T.groupby(["bench", "klass"]):
    print(f"  {b:10s} {k:9s} n={len(S):4d} gut={acc(S,'TUNED-GUT')[0]:5.1f} r={acc(S,'ALWAYS-R')[0]:5.1f} gain={gain(S)}")
for k, S in T.groupby("klass"):
    print(f"  ALL {k:9s} n={len(S)} gut={acc(S,'TUNED-GUT')} gain={gain(S)}")
X = T[T.bench != "sciarena"]
for k, S in X.groupby("klass"):
    print(f"  no SciArena {k:9s} n={len(S)} gut={acc(S,'TUNED-GUT')} gain={gain(S)}")
def contrast(T, mask):
    x = (T["ok_ALWAYS-R"] - T["ok_TUNED-GUT"]).values
    return pt(K.contrast(x, T.qcluster.values, mask, ~mask, B)[0])
print("B. surface rules (checkable if rule fires)")
rules = {
  "eq_or_digit": lambda q: bool(re.search(r"[=0-9]", q or "")),
  "eq_only (Sprague)": lambda q: "=" in (q or ""),
  "digit_or_code": lambda q: bool(re.search(r"[0-9=]|```|def |return ", q or "")),
}
ch = (T.klass != "HOLISTIC").values
print(f"  Claude labels: checkable share {ch.mean():.3f}, split {contrast(T, ch)}")
for name, f in rules.items():
    m = T.question.map(f).values.astype(bool)
    agree = (m == ch).mean()
    po = agree; pe = m.mean()*ch.mean() + (1-m.mean())*(1-ch.mean()); kap = (po-pe)/(1-pe)
    print(f"  {name:18s} checkable share {m.mean():.3f}, agree {agree:.3f}, kappa {kap:.2f}, split {contrast(T, m)}")
    for b, S in T.groupby("bench"):
        mm = S.question.map(f).values.astype(bool)
        if mm.any() and (~mm).any(): print(f"     within {b:10s} n={len(S)} share={mm.mean():.2f} split {contrast(S, mm)}")
    mx = X.question.map(f).values.astype(bool); print(f"     no SciArena: split {contrast(X, mx)}  (Claude: {contrast(X, (X.klass!='HOLISTIC').values)})")

print("C. routing: rule-holistic to the tuned gut, rest to reasoning (pooled)")
def route(T, skip, name):
    ok = np.where(skip, T["ok_TUNED-GUT"], T["ok_ALWAYS-R"]); q = T.qcluster.values
    d = pt(K.boot(ok - T["ok_ALWAYS-R"].values, q, 0, B)); tok = T.tok.values
    sv = pt(K.ratio(tok * skip.astype(float), tok, q, 0, B))
    print(f"  {name:18s} acc - always-R {d}, tokens saved {sv}, calls saved {100*skip.mean():.1f}%")
route(T, (T.klass == "HOLISTIC").values, "Claude labels")
route(T, (T.meta_class == "HOL").values, "metadata")
for name, f in rules.items():
    route(T, ~T.question.map(f).values.astype(bool), name)
print("D. eq_or_digit router vs random at matched savings (random skips with p = rule's token share per source x judge x bench cell)")
f = rules["eq_or_digit"]
for name, S in [("pooled", T), ("C1 only", T[T.source.str.upper().str.contains("C1")]), ("C3 only", T[T.source.str.upper().str.contains("C3")])]:
    if not len(S): print("  no rows for", name, sorted(T.source.unique())); continue
    skip = ~S.question.map(f).values.astype(bool)
    S = S.assign(sk=skip.astype(float))
    sv = S.assign(s=S.tok * S.sk).groupby("rcell")[["s", "tok"]].sum(); p = (sv.s / sv.tok.where(sv.tok > 0)).fillna(0.0)
    pr = S.rcell.map(p).astype(float).values
    ok_rule = np.where(skip, S["ok_TUNED-GUT"], S["ok_ALWAYS-R"]); ok_rand = (1 - pr) * S["ok_ALWAYS-R"].values + pr * S["ok_TUNED-GUT"].values
    q = S.qcluster.values
    print(f"  {name:8s} n={len(S)} rule-always {pt(K.boot(ok_rule - S['ok_ALWAYS-R'].values, q, 0, B))} "
          f"saved {pt(K.ratio(S.tok.values * S.sk.values, S.tok.values, q, 0, B))} rule-random {pt(K.boot(ok_rule - ok_rand, q, 0, B))}")
print("sources:", sorted(T.source.unique()))
print("E. Track R frozen RANDOM (matched within source x judge x benchmark cell) on C1 calls, from ana_routing.csv")
import csv as _csv
for r in _csv.DictReader(open("overturn/freshroute/R/out/ana_routing.csv")):
    if r["group"] in ("source:C1", "pooled"):
        print(f"  {r['group']:10s} RANDOM-ALWAYS {r['RANDOM_minus_ALWAYS']} CLAUDE-ALWAYS {r['CLAUDE-ROUTE_minus_ALWAYS']} "
              f"CLAUDE-RANDOM {r['CLAUDE_minus_RANDOM']} saved CLAUDE {r['tokens_saved_CLAUDE']} RANDOM {r['tokens_saved_RANDOM']}")
