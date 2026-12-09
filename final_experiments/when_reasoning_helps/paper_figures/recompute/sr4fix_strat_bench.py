"""SR4FIX (Nov 30, 2026). Post hoc, $0, saved data only, exploratory. SR4RN fix 1: App B's "inside a benchmark" mechanism numbers
(SR3FIX, from sr3fix_rr2_strat.py) were stratified by `source`, which on the 14 is a source run (WRH pools BBEH, BFF-Bench,
JudgeBench, MT-Bench math and RewardBench 2). This reruns the same estimator (same frame, cut-offs, seed 5151, B = 2,000, weights =
the smaller class's opportunities, >= 30 per class) with true benchmark strata (`bench`), and adds SR4RN's weighting sensitivity
(weight = all opportunities in the stratum). Run from interp_oct17:
    ../.venv/bin/python -W ignore ../paper/v2/recompute/sr4fix_strat_bench.py > ../paper/v2/recompute/sr4fix_strat_bench.txt"""
import numpy as np, pandas as pd
src = open("../paper/v2/recompute/sr3fix_rr2_strat.py").read().split('print("The 14, chk minus hol')[0]
exec(src)


def strat_w(S, key, minn=30, wmode="min"):
    W = weights(S.qcluster.values); WW = np.vstack([np.ones((1, len(S))), W])
    h = S.hol.values; fx = ((S.okT == 0) & (S.okR == 1)).values.astype(float); br = ((S.okT == 1) & (S.okR == 0)).values.astype(float)
    err = (S.okT == 0).values.astype(float); rt = (S.okT == 1).values.astype(float); keys = S[key].astype(str).values
    res = {}
    for nm, a, b in (("fix", fx, err), ("break", br, rt)):
        num = 0; den = 0; used = []
        for k in np.unique(keys):
            m = keys == k; nh, nc = (b * m * h).sum(), (b * m * ~h).sum()
            if nh < minn or nc < minn: continue
            r = lambda cls: (WW * a * (m & cls)).sum(-1) / np.maximum((WW * b * (m & cls)).sum(-1), 1e-12)  # noqa: E731
            wt = min(nh, nc) if wmode == "min" else nh + nc
            num = num + wt * (r(~h) - r(h)); den += wt; used.append(k)
        d = 100 * num / den; res[nm] = (d[0], np.percentile(d[1:], 2.5), np.percentile(d[1:], 97.5), used)
    return res


def line(name, o):
    f, b = o["fix"], o["break"]
    print(f"{name:44s} fix gap {f[0]:+5.1f} [{f[1]:+.1f}, {f[2]:+.1f}] ({len(f[3])} strata) | "
          f"break gap {b[0]:+5.1f} [{b[1]:+.1f}, {b[2]:+.1f}] ({len(b[3])} strata)")
    return o


print("Checkable minus holistic, fix rate (fixed / gut wrong) and break rate (broken / gut right), question-cluster bootstrap")
print("The 14:")
o_src = line("inside source run (SR3FIX's printed stratum)", strat_w(E, "source"))
o_b = line("inside benchmark (true benchmark)", strat_w(E, "bench"))
print("   benchmarks used, fix:", o_b["fix"][3]); print("   benchmarks used, break:", o_b["break"][3])
o_bw = line("inside benchmark, weight = all opportunities", strat_w(E, "bench", wmode="all"))
print("New calls (bench is the benchmark there):")
o_n = line("inside benchmark, min 10", strat_w(T, "bench", 10))
# asserts: SR3FIX's printed source-run numbers must reproduce, so the only change is the stratum
assert round(o_src["fix"][0], 1) == 15.5 and round(o_src["break"][0], 1) == 0.2, o_src
assert round(o_n["break"][0], 1) == 0.7, o_n
print("asserts passed (source-run stratum reproduces SR3FIX's 15.5 and +0.2, new-set break +0.7)")
