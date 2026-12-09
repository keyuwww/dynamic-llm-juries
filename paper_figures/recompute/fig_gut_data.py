#!/usr/bin/env python3
"""Data for figures/fig_gut.pdf, STEER version (Nov 30, 2026). Saved data only, $0.
Panel (a): thinking minus gut, checkable vs holistic, pooled and per judge, on the 14 benchmarks we built the method on and on the six
new benchmarks. Read from recompute/fig_replications.csv. "Without LegalBench" is dropped (STEER 4).
Panel (b), SR2FIX: on the 14 benchmarks, the share of all gut verdicts thinking fixes and breaks, by class (4 bars), so each row
nets to panel (a) row 1. Read from recompute/steer_fixbreak.csv. SR1FIX's new-call rates are in review/sr2fix_work/*_pre_sr2fix.*.
Asserts every plotted value to 2 decimals against the values printed in the paper or its ledger, then writes recompute/fig_gut.csv.
Run from ../paper/v2:  ../../.venv/bin/python recompute/fig_gut_data.py   (exits non-zero on any mismatch).
The pre-STEER version (forest plus cost plane) is kept in plan/steer_work/fig_gut_data_pre_steer.py."""
import csv, os, sys

V2 = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RC = os.path.join(V2, "recompute")
bad, rows = [], []


def chk(name, got, want):
    if round(float(got), 2) != round(float(want), 2):
        bad.append(f"{name}: got {got}, want {want}")


def add(**k):
    base = dict(panel="", row="", group="", label="", series="", x="", x_lo="", x_hi="", count="", n="", net="", status="", source="")
    base.update(k); rows.append(base)


# ---------- panel (a) ----------
rep = list(csv.DictReader(open(os.path.join(RC, "fig_replications.csv"))))
DEV, NEW = "saved 14 benchmarks", "fresh 6 benchmarks, Claude labels (Track R)"
A = [  # row, group, label, panel key, judge, expected checkable (g, lo, hi), expected holistic, status
    (1, "built", "14 we built on", DEV, "all", (10.51, 9.40, 11.70), (1.80, 0.51, 3.15), "pre-registered"),
    (2, "built", "gpt-oss-20b", DEV, "oss20", (11.24, 9.88, 12.62), (0.96, -1.13, 3.19), "exploratory"),
    (3, "built", "gpt-oss-120b", DEV, "oss120", (12.68, 11.27, 14.14), (0.70, -1.39, 2.81), "exploratory"),
    (4, "built", "Qwen3.6", DEV, "q36", (8.87, 7.66, 10.11), (3.77, 2.07, 5.65), "exploratory"),
    (5, "new", "6 new", NEW, "all", (12.69, 9.90, 15.69), (-0.19, -4.05, 3.75), "pre-registered"),
    (6, "new", "gpt-oss-20b (4)", NEW, "oss20", (14.23, 10.04, 18.40), (-4.07, -9.55, 1.36), "pre-registered"),
    (7, "new", "gpt-oss-120b (4)", NEW, "oss120", (13.03, 9.26, 16.63), (4.07, -1.36, 9.46), "pre-registered"),
    (8, "new", "gpt-5.4-mini (6)", NEW, "gpt-5.4-mini", (8.79, 3.75, 13.64), (-1.10, -8.79, 6.62), "pre-registered"),
]
for r, grp, label, pk, judge, ec, eh, status in A:
    for klass, series, exp in (("REASONING+MIXED", "checkable", ec), ("HOLISTIC", "holistic", eh)):
        m = [d for d in rep if d["panel"] == pk and d["judge"] == judge and d["klass"] == klass]
        if len(m) != 1:
            bad.append(f"a row {r} {series}: {len(m)} matches"); continue
        d = m[0]
        for nm, g, w in zip(("gain", "lo", "hi"), (d["gain"], d["lo"], d["hi"]), exp):
            chk(f"a{r} {series} {nm}", g, w)
        # the ledger status must agree with the status printed in the caption
        frozen = d["status"].startswith("frozen")
        if frozen != (status == "pre-registered"):
            bad.append(f"a{r} {series}: ledger status {d['status']!r} vs caption status {status!r}")
        add(panel="a", row=r, group=grp, label=label, series=series, x=d["gain"], x_lo=d["lo"], x_hi=d["hi"], n=d["n_rows"],
            status=status, source=f"recompute/fig_replications.csv [{pk} | {judge} | {klass}]")

# ---------- panel (b) ----------
# SR2FIX (after SR2RR2 1, SR2RI 2, SR2RF 1): the 14 benchmarks, share of ALL gut verdicts in the class that thinking fixes and breaks.
# One base per row, so the two halves compare and each row nets to panel (a) row 1 (+10.5, +1.8). The 14 replace the new calls
# because SciArena-Eval holds 69% of new holistic calls (84% of the holistic gut errors) and drives their break gap (SR2RR2 1).
# Read from recompute/steer_fixbreak.csv (recompute/steer_checks.py). Per-opportunity rates (R4 text) are in sr1fix_rates.csv.
fb = list(csv.DictReader(open(os.path.join(RC, "steer_fixbreak.csv"))))
EXP = {  # (klass, what): (count, n_calls, pct, lo, hi), from steer_fixbreak.csv as printed in review/SR2_FIX.md
    ("checkable", "fixed"): (3905, 21484, 18.18, 17.35, 19.07), ("checkable", "broken"): (1647, 21484, 7.67, 7.06, 8.34),
    ("holistic", "fixed"): (424, 4713, 9.00, 7.99, 10.01), ("holistic", "broken"): (339, 4713, 7.19, 6.31, 8.12),
}
for (klass, what), (cnt, n, pct, lo, hi) in EXP.items():
    m = [d for d in fb if d["set"] == "development" and d["klass"] == klass and d["what"] == what]
    if len(m) != 1:
        bad.append(f"b {klass} {what}: {len(m)} rows"); continue
    d = m[0]
    if (int(d["count"]), int(d["n_calls"])) != (cnt, n): bad.append(f"b {klass} {what} count {d['count']}/{d['n_calls']} != {cnt}/{n}")
    for nm, g, w in zip(("pct", "lo", "hi"), (d["pct"], d["lo"], d["hi"]), (pct, lo, hi)):
        chk(f"b {klass} {what} {nm}", g, w)
    add(panel="b", group=klass, label=what, series=what, x=d["pct"], x_lo=d["lo"], x_hi=d["hi"], count=f"{cnt:,}", n=n,
        status="exploratory", source="recompute/steer_fixbreak.csv [development | %s | %s]" % (klass, what))
# the per-opportunity rates printed in R4 (61% and 34% fixed, 10.9% and 9.7% broken) must come from the same counts
rt = {(d["set"], d["klass"]): d for d in csv.DictReader(open(os.path.join(RC, "sr1fix_rates.csv")))}
for k_, f_, b_ in (("checkable", 3905, 1647), ("holistic", 424, 339)):
    d = rt[("dev", k_)]
    if (int(d["fixed"]), int(d["broken"])) != (f_, b_): bad.append(f"b {k_}: sr1fix_rates.csv counts differ")
chk("R4 61%", 100 * 3905 / 6370, 61.30); chk("R4 34%", 100 * 424 / 1231, 34.44)
chk("R4 break chk", 100 * 1647 / 15114, 10.90); chk("R4 break hol", 100 * 339 / 3482, 9.74)
# each row's fixed minus broken over all calls must equal panel (a) row 1 (the identity the net labels print)
cn = {(r_["group"], r_["series"]): int(r_["count"].replace(",", "")) for r_ in rows if r_["panel"] == "b"}
nn = {r_["group"]: int(r_["n"]) for r_ in rows if r_["panel"] == "b"}
a1 = {r_["series"]: float(r_["x"]) for r_ in rows if r_["panel"] == "a" and r_["row"] == 1}
for k_ in ("checkable", "holistic"):
    net = 100 * (cn[(k_, "fixed")] - cn[(k_, "broken")]) / nn[k_]
    if abs(net - a1[k_]) > 0.02: bad.append(f"b {k_}: fixed - broken {net:.2f} != panel (a) row 1 {a1[k_]}")
    for r_ in rows:
        if r_["panel"] == "b" and r_["group"] == k_: r_["net"] = f"{net:+.1f}"

if bad:
    print("FAIL\n" + "\n".join(bad)); sys.exit(1)
out = os.path.join(RC, "fig_gut.csv")
with open(out, "w", newline="") as f:
    w = csv.DictWriter(f, fieldnames=list(rows[0])); w.writeheader(); w.writerows(rows)
print(f"OK: {len(rows)} rows, every asserted value matches. Wrote {out}")
