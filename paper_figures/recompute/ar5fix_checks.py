"""AR5FIX copy of AR5RR1 post hoc checks (review/audit_work/ar5rr1_checks.py, unchanged logic) on saved Track R data ($0, no model calls). Run from interp_oct17:
    ../.venv/bin/python -W ignore ../paper/v2/recompute/ar5fix_checks.py
A: does the split shrink with judge size? oss20 vs oss120 on the same C1 items (paired, question-cluster bootstrap).
B: benchmark-level uncertainty: resample source x judge x benchmark cells instead of questions.
C: headroom and difficulty matched by the gut's own confidence: split within quintiles of |g - thr| (per cell), averaged.
D: holistic null composition outside SciArena-Eval, by benchmark, and RM-Bench holistic alone.
E: length stops by class (thinking calls scored by the forced margin).
B = 2,000, seed 0. All post hoc."""
import sys, importlib.util
import numpy as np, pandas as pd
spec = importlib.util.spec_from_file_location("fz", "overturn/freshroute/R/analysis/frozen.py"); fz = importlib.util.module_from_spec(spec)
sys.argv = [sys.argv[0]]; spec.loader.exec_module(fz)
T = fz.frame(fz.read_labels())
T["d"] = T["ok_ALWAYS-R"] - T["ok_TUNED-GUT"]; T["ch"] = (T.klass != "HOLISTIC")
rng = np.random.default_rng(0); B = 2000
def split(S): return 100 * (S.loc[S.ch, "d"].mean() - S.loc[~S.ch, "d"].mean())
def boot(S, stat, unit="qcluster", B=B, seed=0):
    r = np.random.default_rng(seed); g = {k: v.index.values for k, v in S.groupby(unit)}; keys = np.array(list(g)); out = []
    for _ in range(B):
        idx = np.concatenate([g[k] for k in r.choice(keys, len(keys))]); out.append(stat(S.loc[idx]))
    out = np.array(out); out = out[~np.isnan(out)]
    return round(stat(S), 2), round(np.percentile(out, 2.5), 2), round(np.percentile(out, 97.5), 2)
T = T.reset_index(drop=True)
print("rows", len(T), T.groupby(["source", "juror"]).size().to_dict())
print("A. split by judge, and paired oss120 - oss20 on C1")
C1 = T[T.source == "C1"]
for j, S in C1.groupby("juror"):
    hol = 100 * S.loc[~S.ch, "d"].mean(); chk = 100 * S.loc[S.ch, "d"].mean()
    print(f"  {j}: checkable {chk:.1f} holistic {hol:.1f} split {boot(S, split)}")
def size_gap(S):
    a = S[S.juror == "oss120"]; b = S[S.juror == "oss20"]; return split(a) - split(b)
def hol_gap(S):
    a = S[(S.juror == "oss120") & ~S.ch]; b = S[(S.juror == "oss20") & ~S.ch]; return 100 * (a.d.mean() - b.d.mean())
print("  split oss120 - oss20 (paired over questions):", boot(C1, size_gap))
print("  holistic gain oss120 - oss20:", boot(C1, hol_gap))
for b, S in C1[~C1.ch].groupby("bench"):
    print(f"   holistic {b:9s} oss20 {100*S[S.juror=='oss20'].d.mean():6.1f}  oss120 {100*S[S.juror=='oss120'].d.mean():6.1f}  n/judge {len(S)//2}")
print("B. cell-resampled split (source x judge x bench cells)", T.rcell.nunique(), "cells")
print("  all:", boot(T, split, unit="rcell"))
print("  bench-resampled:", boot(T, split, unit="bench"))
X = T[T.bench != "sciarena"]; print("  no SciArena, cell-resampled:", boot(X, split, unit="rcell"))
print("C. split within gut-confidence quintiles (per rcell), stratified mean")
T["m"] = (T.g - T.thr).abs(); T["q"] = T.groupby("rcell").m.transform(lambda s: pd.qcut(s.rank(method="first"), 5, labels=False))
def strat(S):
    v = []; w = []
    for q, Z in S.groupby("q"):
        if Z.ch.sum() and (~Z.ch).sum(): v.append(split(Z)); w.append(len(Z))
    return np.average(v, weights=w)
for q, Z in T.groupby("q"):
    print(f"  quintile {q}: gut acc ch {100*Z[Z.ch]['ok_TUNED-GUT'].mean():.1f} hol {100*Z[~Z.ch]['ok_TUNED-GUT'].mean():.1f}  gain ch {100*Z[Z.ch].d.mean():.1f} hol {100*Z[~Z.ch].d.mean():.1f} (n hol {(~Z.ch).sum()})")
print("  stratified split:", boot(T, strat))
print("  stratified split, no SciArena:", boot(X.assign(q=T.loc[X.index, "q"]), strat))
print("  gut-wrong calls only: split", boot(T[T["ok_TUNED-GUT"] == 0], split))
print("  gut-wrong, no SciArena: split", boot(T[(T["ok_TUNED-GUT"] == 0) & (T.bench != "sciarena")], split),
      "n hol", int(((T["ok_TUNED-GUT"] == 0) & (T.bench != "sciarena") & ~T.ch).sum()))
print("D. holistic outside SciArena")
H = T[(~T.ch) & (T.bench != "sciarena")]
for b, S in H.groupby("bench"):
    print(f"  {b:9s} n={len(S):3d} gut {100*S['ok_TUNED-GUT'].mean():5.1f} gain {boot(S, lambda Z: 100*Z.d.mean())}")
print("  gut errors outside SciArena (holistic):", int((H['ok_TUNED-GUT'] == 0).sum()))
print("E. length stops by class (thinking)")
for k, S in T.groupby("ch"):
    print(f"  checkable={k}: length {100*(S.finish=='length').mean():.1f}%  unparsed {100*(S.r_parsed==0).mean():.1f}%")
