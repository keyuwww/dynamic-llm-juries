"""CR2FIX (Nov 30, 2026), post hoc unless noted, $0: saved frozen rows only (robustrun freeze/out_a/x2_test.parquet, results.json).
1. Reproduce the frozen secondary smallmath_only_S gain_check (13.553 [9.906, 17.217]) point from rows.
2. gpt-oss (20b + 120b) contest-math gain, question-cluster bootstrap (post hoc; CR2RR1 and CR2RR2 got 13.47 with other seeds).
3. Fresh fix and break rates by source under the averaged (bagged) gut (CR2RR2 fix 2; same as recompute/cr1fix_fixbreak_fresh.txt).
4. Frozen values printed in R4 and App B, read straight from results.json (P1b, untuned gut, X4 pooled and within SE)."""
import json
import numpy as np
import pandas as pd

R = "/Users/isaac.chang/Downloads/llm-juries-research/interp_oct17/overturn/robustrun/freeze/out_a/"
X = pd.read_parquet(R + "x2_test.parquet")
assert len(X) == 5180 and (X.role == "test").all()
J = json.load(open(R + "results.json"))


def gain(d):
    return 100 * (d.ok_r.astype(float) - d.ok_t.astype(float)).mean()


def cboot(d, B=2000, seed=2611):
    rng = np.random.default_rng(seed)
    g = (d.ok_r.astype(float) - d.ok_t.astype(float)).groupby(d.qcluster).agg(["sum", "count"])
    s, c = g["sum"].values, g["count"].values
    n = len(s)
    bs = []
    for _ in range(B):
        i = rng.integers(0, n, n)
        bs.append(s[i].sum() / c[i].sum())
    return 100 * s.sum() / c.sum(), 100 * np.percentile(bs, 2.5), 100 * np.percentile(bs, 97.5), n


sm = X[X.source == "sm"]
fz = J["x2"]["secondary"]["smallmath_only_S"]["gain_check"]
pt = gain(sm)
print(f"1. contest math checkable gain, rows: {pt:.3f} (frozen {fz['pt']} [{fz['lo']}, {fz['hi']}])")
assert abs(pt - fz["pt"]) < 0.01

oss = sm[sm.judge.isin(["oss20", "oss120"])]
p, lo, hi, n = cboot(oss)
print(f"2. gpt-oss contest math gain {p:+.2f} [{lo:.2f}, {hi:.2f}], {len(oss)} rows, {n} problems (post hoc, seed 2611, B 2000)")
for j in ("oss20", "oss120", "q36"):
    print(f"   {j}: {gain(sm[sm.judge == j]):+.2f} on {len(sm[sm.judge == j])} rows")

print("3. fix and break rates, averaged gut (expected values)")
for (src, k), d in X.groupby(["source", "klass"]):
    t, r = d.ok_t.astype(float), d.ok_r.astype(float)
    fix = 100 * ((1 - t) * r).sum() / (1 - t).sum()
    brk = 100 * (t * (1 - r)).sum() / t.sum()
    print(f"   {src} {k}: fixes {fix:.1f}% of wrong gut verdicts, breaks {brk:.1f}% of right ones, net {gain(d):+.1f}")

p1b = J["x2"]["primary"]["P1b"]
print("4. P1b", p1b["block"]["S"], p1b["verdict"])
print("   untuned gut P1a", J["x2"]["secondary"]["label_free_gut_S"]["cut0_one_order"]["P1a"])
x4 = J["x4"]
print("   X4 pooled S", x4["primary"]["X4"]["pooled"]["S"])
print("   X4 within SE pooled", x4["secondary"]["within_se_pooled_terra_sonnet"])
print("   X4 Sonnet gate", x4["counts"]["sonnet"]["gate_fail"], x4["counts"]["sonnet"]["gate_fail_by_class"])
