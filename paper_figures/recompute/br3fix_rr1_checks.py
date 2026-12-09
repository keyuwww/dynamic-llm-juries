"""BR3RR1 checks (post hoc, $0, saved data only, no model calls, partial Jev cache NOT opened).
Run from interp_oct17: ../.venv/bin/python -W ignore ../paper/v2/review/audit_work/br3rr1/br3rr1_checks.py
Uses JC's frozen analyze.py frames (mock mode: real reads, real Claude labels, mock regex labels).
A. Development M2 (within benchmark, equal weights, >= 50 rows per class): Claude vs mock regex vs a noise-free regex,
   PAIRED on the same cluster weights, on Claude's 7 benchmarks. Is Claude itself distinguishable from a regex on M2?
B. Same contrast within subset (>= 20 rows per class, row weights), the estimator of Table B1's +3.1 row.
C. Power of the R4 M2 trigger for a Jev that keeps half of Claude's M2."""
import importlib.util, re
import numpy as np, pandas as pd
from scipy.stats import norm
ROOT = "/Users/isaac.chang/Downloads/llm-juries-research/interp_oct17"
spec = importlib.util.spec_from_file_location("an", ROOT + "/overturn/freshroute/JC/code/analyze.py"); an = importlib.util.module_from_spec(spec); spec.loader.exec_module(an)
res, sets = an.run(mock=True, write=False)
S = sets["checkroute"][0].copy()
Q = pd.read_parquet(f"{an.JC}/data/questions.parquet", columns=["qkey", "text"]).set_index("qkey").text
CUE = re.compile(r"\d|calculat|comput|code|python|function|how many|solve|equation|exactly|format|json|true or false|which of", re.I)
def det(t):
    z = 0.6 * min(len(CUE.findall(t[:2000])), 5) - (0.8 if len(t) < 400 else 0.0); return "REASONING" if z > 0 else "HOLISTIC"
S["det_label"] = S.qkey.map(lambda k: det(Q[k]))
S["x"] = (S.ok_A - S.ok_G).astype(float)
B = an.B
labs = {"claude": an.two(S.claude_label.values), "mock": an.two(S.jev_label.values), "det": an.two(S.det_label.values)}
f = lambda v, p: f"{100*p:+.2f} [{100*np.percentile(v,2.5):+.2f}, {100*np.percentile(v,97.5):+.2f}]"  # noqa: E731

def cell_draws(G, seed):
    """Paired: one cluster bootstrap per cell, all labellers on the same weights. Returns dict lab -> (point, draws)."""
    W = an.M.cluster_weights(G.qcluster.values.astype(str), B, seed)  # (B+1, n) row weights
    out = {}
    x = G.x.values
    for k in labs:
        h = labs[k][G.index] == "HOLISTIC"
        if h.sum() == 0 or (~h).sum() == 0: out[k] = None; continue
        d = (W * x * ~h).sum(1) / np.maximum((W * ~h).sum(1), 1e-9) - (W * x * h).sum(1) / np.maximum((W * h).sum(1), 1e-9)
        out[k] = (x[~h].mean() - x[h].mean(), d[1:] if len(d) == B + 1 else d)
    return out

S = S.reset_index(drop=True)
for k in labs: labs[k] = np.asarray(labs[k])
print("A. development M2, within benchmark, equal weights, paired bootstrap")
for name, keep in (("Claude's 7 benchmarks", lambda h: h["claude"]), ("benchmarks qualifying for both Claude and det", lambda h: h["claude"] and h["det"])):
    pts = {k: [] for k in labs}; drs = {k: [] for k in labs}; used = []
    for i, (b, G) in enumerate(S.groupby("bench")):
        ok = {k: ((labs[k][G.index] == "HOLISTIC").sum() >= 50 and (labs[k][G.index] != "HOLISTIC").sum() >= 50) for k in labs}
        if not keep(ok): continue
        cd = cell_draws(G, i); used.append(b)
        for k in labs:
            if cd[k] is None: pts[k].append(np.nan); drs[k].append(np.full(B, np.nan)); continue
            pts[k].append(cd[k][0]); drs[k].append(cd[k][1])
    print(f"  {name}: {used}")
    P = {k: np.nanmean(pts[k]) for k in labs}; V = {k: np.nanmean(np.array(drs[k]), 0) for k in labs}
    for k in labs: print(f"    {k:7s} {f(V[k], P[k])}")
    for a, b2 in (("claude", "mock"), ("claude", "det")): print(f"    {a} minus {b2} (paired) {f(V[a]-V[b2], P[a]-P[b2])}")
    se = (np.percentile(V["claude"], 97.5) - np.percentile(V["claude"], 2.5)) / 3.92
    print(f"    Claude M2 SE about {100*se:.2f}; power for lower bound > 0 at half of Claude's point ({100*P['claude']/2:.2f}): {norm.sf(1.96 - P['claude']/2/se):.2f}")
    sed = (np.percentile(V["claude"]-V["det"], 97.5) - np.percentile(V["claude"]-V["det"], 2.5)) / 3.92
    print(f"    paired SE of a labeller-minus-regex contrast about {100*sed:.2f}")

print("\nB. development, within subset (>= 20 rows per class under Claude's labels, row weights), paired")
num = {k: 0.0 for k in labs}; den = 0.0; dn = {k: 0.0 for k in labs}; n_sub = 0
for i, (sb, G) in enumerate(S.groupby(["bench", "sub"])):
    h = labs["claude"][G.index] == "HOLISTIC"
    if h.sum() < 20 or (~h).sum() < 20: continue
    cd = cell_draws(G, 100 + i); n_sub += 1; w = len(G)
    for k in labs:
        if cd[k] is None: p, d = 0.0, np.zeros(B)   # a labeller with one class in the subset contributes no split
        else: p, d = cd[k]
        num[k] += w * p; dn[k] += w * d
    den += w
for k in labs: print(f"  {k:7s} {f(dn[k]/den, num[k]/den)}  over {n_sub} subsets")
for a, b2 in (("claude", "mock"), ("claude", "det")): print(f"  {a} minus {b2} (paired) {f((dn[a]-dn[b2])/den, (num[a]-num[b2])/den)}")
print("\n  label shares (two-way HOLISTIC):", {k: round(float((labs[k] == 'HOLISTIC').mean()), 3) for k in labs})
