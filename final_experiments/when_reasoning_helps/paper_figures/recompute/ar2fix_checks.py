#!/usr/bin/env python3
"""AR2FIX checks (round 2 review fixes). Saved data only, $0. All outputs are post hoc unless a line says frozen.
Run from ../paper/v2:  ../../.venv/bin/python -W ignore recompute/ar2fix_checks.py > recompute/ar2fix_checks.txt
A. Fresh cost plane for Figure 2b (AR2_RR2 fix 3): C1 frozen rows (oss20, oss120, 1,440 test rows), every policy as accuracy
   minus ALWAYS-MED against reasoning tokens as a share of ALWAYS-MED. Unit tests first reproduce the frozen C1 values.
B. Labels routing point on the same rows: Track R frozen output, group source:C1.
C. Development holistic share by benchmark (AR2_RR2 fix 1) and purely checkable shares.
Writes recompute/ar2fix_cost_plane.csv (one row per plotted value)."""
import ast, csv, hashlib, os, sys
import numpy as np, pandas as pd

V2 = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ROOT = os.path.abspath(os.path.join(V2, "..", "..", "interp_oct17"))
sys.path.insert(0, os.path.join(ROOT, "overturn/sweep/kit"))
import kit as K  # noqa: E402

C1 = os.path.join(ROOT, "overturn/gutpaper/promote/C1")
RJ = __import__("json").load(open(f"{C1}/out/results.json"))
bad = []


def chk(name, got, want, tol=0.005):
    ok = abs(float(got) - float(want)) <= tol + 1e-9
    print(f"  [{'ok' if ok else 'MISMATCH'}] {name}: {got} (frozen {want})")
    if not ok: bad.append(name)


pt = lambda t: [round(100 * float(v), 2) for v in t]  # noqa: E731
f3 = lambda t: "[" + ", ".join(f"{v:+.2f}" for v in t) + "]"  # noqa: E731

# ---------------------------------------------------------------- A. C1 rows
S = pd.read_csv(f"{C1}/out/rows.csv")
S["hfill"] = [hashlib.sha256(f"BRIEF35:fill:{i}".encode()).hexdigest() for i in S.id]
for c in ("tuned", "med_v", "low_v"): S[f"ok_{c}"] = (S[c] == S.gold).astype(float)
q = S.q.values
print("A. C1 fresh cost plane (1,440 rows: oss20 + oss120 on VerifyBench, FELM, RM-Bench, SciArena-Eval)")
print(f"  rows {len(S)}  judges {sorted(S.judge.unique())}  benches {sorted(S.bench.unique())}")


def fill(G, s, score="conf"):  # copied from C1/analyze.py fill() (frozen), unchanged logic
    o = G.sort_values([score, "hfill"], ascending=[False, True]); tok = o["med_n_out"].fillna(0).values.astype(float); tot = tok.sum()
    skip = np.zeros(len(o), bool); cum = 0.0
    for i, t in enumerate(tok):
        if cum >= (s - 0.001) * tot: break
        if cum + t <= (s + 0.001) * tot: skip[i] = True; cum += t
    return pd.Series(skip, index=o.index).reindex(G.index).values, cum / tot


def gate(S, s, score="conf"):  # copied from C1/analyze.py gate()
    ok = np.zeros(len(S)); skip = np.zeros(len(S), bool); got = {}
    for j, G in S.groupby("judge"):
        sj = s[j] if isinstance(s, dict) else s
        sk, gs = fill(G, sj, score); idx = S.index.get_indexer(G.index); skip[idx] = sk; got[j] = gs
        ok[idx] = np.where(sk, G.ok_tuned.values, G.ok_med_v.values)
    return ok, skip, got


med, low, gut = S.ok_med_v.values, S.ok_low_v.values, S.ok_tuned.values
tm, tl = S.med_n_out.fillna(0).values.astype(float), S.low_n_out.fillna(0).values.astype(float)
s = {j: float(1 - G.low_n_out.mean() / G.med_n_out.mean()) for j, G in S.groupby("judge")}
okcc, skip, got = gate(S, s)
pr = np.zeros(len(S)); rng = np.random.default_rng(0)
for _ in range(200):
    S2 = S.assign(rnd=rng.random(len(S))); _, sk2, _ = gate(S2, s, score="rnd"); pr += sk2
pr /= 200; okr = pr * gut + (1 - pr) * med
lad = np.where(S.klass.values == "HOL", gut, low)

print(" unit tests against C1/out/results.json (frozen):")
chk("s oss20", round(s["oss20"], 4), RJ["P2"]["s"]["oss20"], 1e-4)
chk("s oss120", round(s["oss120"], 4), RJ["P2"]["s"]["oss120"], 1e-4)
chk("ALWAYS-MED acc", round(100 * med.mean(), 2), RJ["P2"]["always_med"][0])
chk("ALWAYS-LOW acc", round(100 * low.mean(), 2), RJ["P2"]["always_low"][0])
chk("tuned gut acc", round(100 * gut.mean(), 2), RJ["P2"]["tuned_gut"][0])
chk("CONF-CAL@s acc", round(100 * okcc.mean(), 2), RJ["P2"]["conf_cal"][0])
chk("P2 ALWAYS-LOW - CONF-CAL", pt(K.boot(low - okcc, q))[0], RJ["P2"]["diff"][0])
chk("P2 lower", pt(K.boot(low - okcc, q))[1], RJ["P2"]["diff"][1])
chk("RANDOM@s acc", round(100 * okr.mean(), 2), RJ["P2"]["RANDOM"]["acc"][0])
chk("ALWAYS-LOW - RANDOM", pt(K.boot(low - okr, q))[0], RJ["P2"]["RANDOM"]["always_low_minus"][0])
chk("ALWAYS-LOW - ALWAYS-MED", pt(K.boot(low - med, q))[0], RJ["secondary"]["low_minus_med"]["all"][0])
chk("ALWAYS-LOW - ALWAYS-MED lower", pt(K.boot(low - med, q))[1], RJ["secondary"]["low_minus_med"]["all"][1])
chk("LADDER - ALWAYS-MED", pt(K.boot(lad - med, q))[0], RJ["secondary"]["LADDER"]["minus_always_med"][0])
chk("LADDER - ALWAYS-LOW", pt(K.boot(lad - low, q))[0], RJ["secondary"]["LADDER"]["minus_always_low"][0])
curve_frozen = RJ["secondary"]["conf_cal_tie"]["curve_conf_minus_low_pts"]
for sg in (0.05, 0.3, 0.6, 0.95):
    okg, _, _ = gate(S, sg); chk(f"CONF-CAL@{sg} - ALWAYS-LOW", round(100 * (okg.mean() - low.mean()), 2), curve_frozen[str(sg)])

rows = []


def add(series, x, xlo, xhi, y, status, source):
    rows.append(dict(panel="b2", series=series, x=round(x, 2), x_lo=round(xlo, 2), x_hi=round(xhi, 2), y=y[0], y_lo=y[1], y_hi=y[2],
                     status=status, source=source))
    print(f"  {series:<28} tokens {x:6.2f}% [{xlo:.2f}, {xhi:.2f}]  acc - medium {f3(y)}  ({status})")


print(" plane: x = reasoning tokens as % of medium on every item (pooled sums), y = accuracy minus medium on every item")
add("medium", 100, 100, 100, [0.0, 0.0, 0.0], "definition", "definition")
add("gut_alone", 0, 0, 0, pt(K.boot(gut - med, q)), "frozen output", "C1 rows.csv; = Track R source:C1 TUNED-GUT_minus_ALWAYS")
r_low = pt(K.ratio(tl, tm, q))
add("always_low", r_low[0], r_low[1], r_low[2], pt(K.boot(low - med, q)), "frozen secondary (y); x post hoc pooled", "C1 CONF Secondaries l.57")
for j in ("oss20", "oss120"):
    m = S.judge.values == j
    print(f"    low/medium tokens {j}: {100 * tl[m].sum() / tm[m].sum():.1f}%")
used_cc = 100 * (1 - (tm * skip).sum() / tm.sum())
add("escalation_at_low_budget", used_cc, used_cc, used_cc, pt(K.boot(okcc - med, q)), "frozen point (P2 70.69 - 78.26); interval post hoc", "C1 P2")
used_r = 100 * (1 - (tm * pr).sum() / tm.sum())
add("random_at_low_budget", used_r, used_r, used_r, pt(K.boot(okr - med, q)), "frozen point (control 71.09 - 78.26); interval post hoc", "C1 Controls")
used_l = 100 * (np.where(S.klass.values == "HOL", 0, tl).sum() / tm.sum())
add("ladder", used_l, used_l, used_l, pt(K.boot(lad - med, q)), "frozen secondary", "C1 CONF Secondaries l.66 to l.68")
for sg in np.round(np.arange(0.0, 0.96, 0.05), 2):
    okg, skg, _ = gate(S, float(sg)); used = 100 * (1 - (tm * skg).sum() / tm.sum())
    add("escalation_curve", used, used, used, pt(K.boot(okg - med, q)), "points from frozen curve; intervals post hoc", "C1 secondary conf_cal_tie curve")
add("escalation_curve", 0.0, 0.0, 0.0, pt(K.boot(gut - med, q)), "definition (skip all = gut)", "definition")
# random skips on the same grid: expected value over 200 fills per level (C1's RANDOM@s rule), post hoc
for sg in np.round(np.arange(0.05, 0.96, 0.05), 2):
    p_ = np.zeros(len(S)); rg = np.random.default_rng(0)
    for _ in range(200):
        _, sk2, _ = gate(S.assign(rnd=rg.random(len(S))), float(sg), score="rnd"); p_ += sk2
    p_ /= 200; used = 100 * (1 - (tm * p_).sum() / tm.sum())
    add("random_curve", used, used, used, pt(K.boot(p_ * gut + (1 - p_) * med - med, q)), "post hoc (C1 RANDOM@s rule on a grid)", "C1 rows.csv")

# ---------------------------------------------------------------- B. labels point (Track R, frozen)
print("\nB. Track R labels routing on the same 1,440 rows (frozen output, R/out/ana_routing.csv group source:C1)")
tr = {d["group"]: d for d in csv.DictReader(open(os.path.join(ROOT, "overturn/freshroute/R/out/ana_routing.csv")))}["source:C1"]
T = lambda k: ast.literal_eval(tr[k])  # noqa: E731
chk("Track R ALWAYS-R = C1 ALWAYS-MED", T("acc_ALWAYS-R")[0], round(100 * med.mean(), 2))
chk("Track R TUNED-GUT = C1 tuned gut", T("acc_TUNED-GUT")[0], round(100 * gut.mean(), 2))
ts = T("tokens_saved_CLAUDE")
add("labels", 100 - ts[0], 100 - ts[2], 100 - ts[1], T("CLAUDE-ROUTE_minus_ALWAYS"), "frozen output", "freshroute/R/out/ana_routing.csv source:C1")
tsm = T("tokens_saved_METADATA")
add("metadata", 100 - tsm[0], 100 - tsm[2], 100 - tsm[1], T("METADATA_minus_ALWAYS"), "frozen output (not drawn)", "freshroute/R/out/ana_routing.csv source:C1")
print(f"  labels vs always-low at each one's tokens: labels {T('CLAUDE-ROUTE_minus_ALWAYS')[0]:+.2f} at {100 - ts[0]:.1f}%, low "
      f"{pt(K.boot(low - med, q))[0]:+.2f} at {r_low[0]:.1f}%")

# ---------------------------------------------------------------- C. development holistic share by benchmark
print("\nC. development holistic share of calls by benchmark (checkroute/data/ana_by_bench.csv, frozen output; REASONING includes MIXED)")
bb = list(csv.DictReader(open(os.path.join(ROOT, "overturn/checkroute/data/ana_by_bench.csv"))))
tot = hol = 0
for d in bb:
    if d["klass"] == "HOLISTIC": hol += float(d["n_rows"])
    if d["klass"] in ("HOLISTIC", "REASONING"): tot += float(d["n_rows"])
for d in bb:
    if d["share_holistic_rows"]:
        print(f"  {d['group']:<22} {100 * float(d['share_holistic_rows']):5.1f}%")
print(f"  pooled holistic {hol:.0f} of {tot:.0f} = {100 * hol / tot:.1f}%")
under1 = [d["group"] for d in bb if d["share_holistic_rows"] and float(d["share_holistic_rows"]) < 0.01]
n_under = sum(float(d["n_rows"]) for d in bb if d["group"] in under1 and d["klass"] in ("HOLISTIC", "REASONING"))
print(f"  benchmarks under 1% holistic: {under1}, {n_under:.0f} calls = {100 * n_under / tot:.1f}%")
print("  purely checkable (REASONING alone): development 16,252 of 26,197 = "
      f"{100 * 16252 / 26197:.1f}%, new 973 of 1,770 = {100 * 973 / 1770:.1f}% (EVIDENCE E1f)")

out = os.path.join(V2, "recompute", "ar2fix_cost_plane.csv")
with open(out, "w", newline="") as fh:
    w = csv.DictWriter(fh, fieldnames=list(rows[0])); w.writeheader(); w.writerows(rows)
print(f"\nwrote {out} ({len(rows)} rows)")
print("FAIL: " + ", ".join(bad) if bad else "ALL UNIT TESTS PASS")
sys.exit(1 if bad else 0)
