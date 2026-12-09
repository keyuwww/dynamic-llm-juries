"""BR3RR2 design check, post hoc, $0. Uses JC's frozen analyze.py in mock mode (12-cue regex plus noise on the question, never a Jev
result) on the real calls and Claude labels. Asks: is 'Jev clears zero where the regex does not' a test? Computes, on development:
M2 for mock and Claude on (a) each one's own benchmark set, (b) Claude's 7 benchmarks, and (c) the paired difference mock minus
Claude within benchmark on Claude's 7, same bootstrap draws."""
import sys, importlib.util, numpy as np
sys.argv = ["x"]
spec = importlib.util.spec_from_file_location("an", "overturn/freshroute/JC/code/analyze.py"); an = importlib.util.module_from_spec(spec); spec.loader.exec_module(an)
res, sets = an.run(mock=True, write=False)
S, P = sets["checkroute"]
x = (S.ok_A - S.ok_G).values; q = S.qcluster.values
def m2(lab, benches, other=None):
    h = an.two(lab) == "HOLISTIC"; a = ~h
    pts, draws, used = [], [], []
    for b, idx in S.groupby("bench").indices.items():
        if benches is not None and b not in benches: continue
        if h[idx].sum() >= 50 and a[idx].sum() >= 50:
            d = an.contrast_draws(x[idx], q[idx], a[idx], h[idx]); pts.append(d[0]); draws.append(d[1:]); used.append(b)
    return np.array(pts), np.array(draws), used
def show(name, pts, draws):
    v = draws.mean(0); print(f"{name}: {pts.mean()*100:+.2f} [{np.percentile(v,2.5)*100:+.2f}, {np.percentile(v,97.5)*100:+.2f}]")
pc, dc, uc = m2(S.claude_label.values, None); show(f"Claude own set {uc}", pc, dc)
pj, dj, uj = m2(S.jev_label.values, None); show(f"mock own set ({len(uj)})", pj, dj)
pj7, dj7, uj7 = m2(S.jev_label.values, set(uc)); show(f"mock on Claude's set {uj7}", pj7, dj7)
common = [b for b in uc if b in uj7]
ic = [uc.index(b) for b in common]; ij = [uj7.index(b) for b in common]
show(f"Claude on common {common}", pc[ic], dc[ic]); show("mock on common", pj7[ij], dj7[ij])
show("PAIRED mock minus Claude, common set", pj7[ij]-pc[ic], dj7[ij]-dc[ic])
