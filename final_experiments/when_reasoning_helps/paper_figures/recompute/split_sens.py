"""Post hoc sensitivity of the BRIEF33 checkability split (CTX2, Nov 30, 2026). $0, saved data only.
Not covered by a frozen protocol: every number here is POST HOC and exploratory.
Uses checkroute's frozen frame() and kit bootstrap unchanged (imported, not edited).
Run from interp_oct17:  ../.venv/bin/python -W ignore ../paper/v2/recompute/split_sens.py
Output: ../paper/v2/recompute/split_sens.txt"""
import os, sys, json
import numpy as np, pandas as pd
HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "split_sens.txt")
sys.path.insert(0, os.path.abspath(os.path.join(HERE, "../../../interp_oct17/overturn/checkroute/analysis")))
import frozen as F  # chdirs to interp_oct17; frozen code is not modified  # noqa: E402
K = F.K; B = F.B

T = F.frame(F.read_labels())
T["x"] = T["ok_ALWAYS-R"] - T["ok_TUNED-GUT"]
lines = []
def p(s): lines.append(s); print(s)

def split(S, name, a_mask=None):
    h = (S.klass == "HOLISTIC").values
    a = (~h) if a_mask is None else a_mask(S)
    x = S.x.values; q = S.qcluster.values
    con, va, vb = K.contrast(x, q, a, h, B)
    f = lambda t: "%+.1f [%+.1f, %+.1f]" % tuple(100 * v for v in t)
    p(f"{name}: rows HOL {h.sum():,}, other {a.sum():,}; gain other {f(va)}; gain HOL {f(vb)}; other - HOL {f(con)}")

p("# Post hoc split sensitivity (gain = reasoned - tuned gut, points, 95% question-cluster bootstrap, B 2000, kit seeds)")
split(T, "check: all 14 benchmarks (should equal RESULTS +10.5 / +1.8 / +8.7)")
split(T, "REASONING only (MIXED dropped from the checkable side)", lambda S: (S.label == "REASONING").values)
split(T[T.bench != "legalbench"], "without LegalBench")
split(T[~T.bench.isin(["legalbench", "processbench", "judgebench", "financebench"])],
      "without the 4 benchmarks that have no HOLISTIC item")
for j, G in T.groupby("juror"):
    if (G.klass == "HOLISTIC").any(): split(G, f"juror {j}")
    else: p(f"juror {j}: no HOLISTIC rows ({len(G):,} rows)")

# benchmarks weighted equally, per class: mean over benchmarks that have the class of the per-benchmark mean gain
def eqw(S, nmin=20):
    pts, draws = [], []
    for _, G in S.groupby("bench"):
        if len(G) < nmin: continue
        W = K.M.cluster_weights(G.qcluster.values, B, 0); x = G.x.values
        pts.append(x.mean()); draws.append((W * x).sum(1) / np.maximum(W.sum(1), 1e-12))
    v = np.mean(draws, 0); return len(pts), 100 * np.mean(pts), 100 * np.percentile(v, 2.5), 100 * np.percentile(v, 97.5)
for nmin in (20, 100):
    for k in ("HOLISTIC", "REASONING"):
        n, a, lo, hi = eqw(T[T.klass == k], nmin); p(f"equal benchmark weights, {k} (+MIXED if REASONING): {n} benchmarks with >= {nmin} rows, {a:+.1f} [{lo:+.1f}, {hi:+.1f}]")
open(OUT, "w").write("\n".join(lines) + "\n")
