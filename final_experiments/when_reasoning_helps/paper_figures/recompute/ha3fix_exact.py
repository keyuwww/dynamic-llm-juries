"""HA3FIX (post hoc, $0, saved data only): full-precision copies of every page value that the frozen code stores at 2 decimals.
Run from interp_oct17:  ../.venv/bin/python -W ignore ../paper/v2/recompute/ha3fix_exact.py
Writes ../paper/v2/recompute/ha3fix_exact.csv (long form: table, set, key, klass, field, value). Nothing else is written.

Why: the page rounds half away from zero, as the paper does. From 2-decimal CSVs that double-rounds any value stored on a half
(HA3_HN.md must-fix 1: -9.545 is stored -9.55 and printed -9.6). Each frozen module is imported unchanged and only its rounding
helper is swapped for 6 decimals, as HA3HN's checks do (recompute/ha3hn/). The page build (wrhpage/tools/build_stage4_gutcheck.py)
asserts every value here against the stored 2-decimal value before it uses it.
Sources and estimators:
  split, new set:   overturn/freshroute/R/analysis/frozen.py split_table (pooled and by juror), as R/out/ana_pooled.csv and ana_by_juror.csv
  split, the 14:    overturn/checkroute/analysis/frozen.py frame, K.boot over qcluster, B = 2,000, seed 0, as recompute.py builds
                    fig_replications.csv (checkable = REASONING + MIXED)
  routing, new set: R frozen.py routing(T, "pooled"), as R/out/ana_routing.csv
  routing, Jev:     overturn/freshroute/JC/code/analyze.py run(write=False), as JC/out/routing.csv
  difficulty:       overturn/gutaxes/A/code/frozen_a.py shape() and the router contrasts on the held-out half, as gutaxes/A/out/a_*.csv
  expert answer:    overturn/gutaxes/B/code/frozen_b.py core() on B/out/b_conf_wide.csv, as B/out/b_conf_summary.json
"""
import importlib.util, os, sys
import numpy as np
import pandas as pd

ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "../../../interp_oct17"))
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "ha3fix_exact.csv")
os.chdir(ROOT)
P6 = lambda t, k=100: [round(k * float(v), 6) if np.isfinite(v) else None for v in t]  # noqa: E731


def load(name, path, extra=None):
    if extra: sys.path.insert(0, os.path.join(ROOT, extra))
    spec = importlib.util.spec_from_file_location(name, os.path.join(ROOT, path)); m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m); os.chdir(ROOT); return m


rows = []


def add(table, st, key, klass, field, trip):
    for f, v in zip(("", "_lo", "_hi"), trip):
        rows.append(dict(table=table, set=st, key=key, klass=klass, field=field + f, value=v))


def lit(s): return [float(v) for v in str(s).strip("[]").split(",")]


# ---- new set (Track R)
TR = load("tr_frozen", "overturn/freshroute/R/analysis/frozen.py")
TR.pt = P6
T = TR.frame(TR.read_labels())
KL = {"REASONING": "checkable", "HOLISTIC": "holistic"}
for _, r in TR.split_table(T).iterrows():
    if r.klass in KL: add("split", "new", "all", KL[r.klass], "gain", lit(r.gain))
for _, r in TR.split_table(T, "juror").iterrows():
    if r.klass in KL: add("split", "new", r.group, KL[r.klass], "gain", lit(r.gain))
rt = TR.routing(T, "pooled")
for rule, key, tok in (("claude", "CLAUDE-ROUTE_minus_ALWAYS", "tokens_saved_CLAUDE"), ("metadata", "METADATA_minus_ALWAYS", "tokens_saved_METADATA"),
                       ("random", "RANDOM_minus_ALWAYS", "tokens_saved_RANDOM")):
    add("routing", "new", rule, "", "gain", lit(rt[key])); add("routing", "new", rule, "", "skipped_pct", lit(rt[tok]))

# ---- the 14 (checkroute), as recompute.py: K.boot, B = 2,000, seed 0
CR = load("cr_frozen", "overturn/checkroute/analysis/frozen.py")
K = CR.K
D = CR.frame(CR.read_labels()); D["gain"] = D["ok_ALWAYS-R"] - D["ok_TUNED-GUT"]
boot = lambda S: P6(K.boot(S.gain.values.astype(float), S.qcluster.values, 0, 2000))  # noqa: E731
for k, S in (("holistic", D[D.label == "HOLISTIC"]), ("checkable", D[D.label != "HOLISTIC"])):
    add("split", "built", "all", k, "gain", boot(S))
    for j, G in S.groupby("juror"):
        if j in ("oss20", "oss120", "q36"): add("split", "built", j, k, "gain", boot(G))
    # Nemotron-3-Super's calls per class (card A and B tooltips, HA3_HN.md should-fix 4)
    rows.append(dict(table="calls", set="built", key="nemoS", klass=k, field="n", value=int((S.juror == "nemoS").sum())))

# ---- Jev routing (JC), frozen analysis with write=False
A = load("jc_an", "overturn/freshroute/JC/code/analyze.py")
A.MODEL = "jev-1.14.0"  # JC DEVIATIONS 4: the run's pin
A.pt = P6
res, _ = A.run(write=False)
jr = res["routing"]
for jset, st in (("checkroute", "built"), ("fresh", "new")):
    r = jr[(jr.set == jset) & (jr.group == "pooled")].iloc[0]
    for rule, pol in (("jev", "JEV-ROUTE"), ("jev_noul30", "NOUL-30")):
        add("routing_jev", st, rule, "", "gain", list(r[f"{pol}_minus_ALWAYS-R"])); add("routing_jev", st, rule, "", "skipped_pct", list(r[f"tokens_saved_{pol}"]))

# ---- difficulty cells (gutaxes A, held-out half)
FA = load("fa", "overturn/gutaxes/A/code/frozen_a.py", extra="overturn/gutaxes/A/code")
FA.pt = lambda t: [round(100 * float(v), 6) for v in t]
Ld, _info = FA.labels_io.read_diff("primary"); TA = FA.with_diff(FA.base(), Ld)
HA = TA[TA.half == "held"].reset_index(drop=True)
sh = FA.shape(HA)
for _, r in sh[sh.klass.isin(["HOLISTIC", "CHECKABLE"])].iterrows():
    for c in ("tuned", "reasoned", "gain"):
        add("difficulty", "held", str(r["diff"]).lower(), str(r.klass).lower(), c, lit(r[c]))
# router contrasts on the held-out half, as run_half -> routers_table (order learned on the dev half), card C's prose and tooltips
DvA = TA[TA.half == "dev"].reset_index(drop=True)
RA = FA.all_routers(DvA, HA)
qa = HA.qcluster.values
for a, b in (("CD", "C"), ("D", "C"), ("C", "RANDOM")):
    add("difficulty_contrast", "held", f"{a}@30 - {b}@30", "", "diff", FA.pt(FA.boot(RA[a]["ok"] - RA[b]["ok"], qa)))
add("difficulty_router", "held", "C@30", "", "minus_always", FA.pt(FA.boot(RA["C"]["ok"] - HA["ok_ALWAYS-R"].values, qa)))

# ---- expert-answer cells (gutaxes B, confirmatory set): frozen_b.core on the saved wide table, as b_conf_summary.json by_bench and pooled
FB = load("fb", "overturn/gutaxes/B/code/frozen_b.py", extra="overturn/gutaxes/B/code")
FB.pt = lambda t: [round(100 * float(v), 6) for v in t]
WB = pd.read_csv(os.path.join(ROOT, "overturn/gutaxes/B/out/b_conf_wide.csv"))
for key, G in [("pooled", WB)] + list(WB.groupby("bench")):
    c = FB.core(G)
    for f in ("acc_G0", "acc_R0", "acc_G1", "acc_R1"): add("reference", "conf", key, "", f, c[f])

out = pd.DataFrame(rows)
out.to_csv(OUT, index=False)
print(f"wrote {OUT}: {len(out)} values")
