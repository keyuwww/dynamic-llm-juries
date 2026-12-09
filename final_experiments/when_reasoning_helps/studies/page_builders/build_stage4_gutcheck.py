"""Build the three new page tables for the Gut Check update (PAGE_PLAN.md section 7). Saved files only, $0, no model calls.
Run from interp_oct17:
    ../.venv/bin/python -W ignore overturn/wrhpage/tools/build_stage4_gutcheck.py
Writes overturn/wrhpage/stage4/results/{split_by_group,new_flips,routing,routing_jev,gutcheck_inventory}.csv and rewrites
difficulty_accuracy.csv at full precision (HA3FIX). Run ../paper/v2/recompute/ha3fix_exact.py first. Exits non-zero on any mismatch with the sources.
"""
import ast, json, re, sys
from pathlib import Path
import pandas as pd

IP = Path(__file__).resolve().parents[3]          # interp_oct17
PV = IP.parent / "paper" / "v2"
OUT = IP / "overturn/wrhpage/stage4/results"
R_OUT = IP / "overturn/freshroute/R/out"
bad = []


def eq(name, got, want, tol=0.006):
    if abs(float(got) - float(want)) > tol: bad.append(f"{name}: got {got}, want {want}")


def trip(s):
    return [float(v) for v in ast.literal_eval(s)]


# ---------------------------------------------------------------- sources
fig = pd.read_csv(PV / "recompute/fig_gut.csv")
rep = pd.read_csv(PV / "recompute/fig_replications.csv")
pooled = pd.read_csv(R_OUT / "ana_pooled.csv").set_index("klass")
juror = pd.read_csv(R_OUT / "ana_by_juror.csv").set_index(["group", "klass"])
routing = pd.read_csv(R_OUT / "ana_routing.csv").set_index("group").loc["pooled"]
fb = pd.read_csv(PV / "recompute/steer_fixbreak.csv")
ns = pd.read_csv(PV / "recompute/page_fixbreak_nosci.csv")
cr = (IP / "overturn/checkroute/RESULTS.md").read_text().splitlines()
ar5 = (PV / "review/audit_work/ar5_recompute.txt").read_text()

# ---------------------------------------------------------------- split_by_group.csv (card A forest)
a = fig[fig.panel == "a"].copy()
assert len(a) == 16 and set(a.series) == {"checkable", "holistic"}
# HA2FIX: SR3FIX (10:09) relabelled the paper's Qwen row "Qwen3.6"; both labels map to q36, values unchanged
JKEY = {"14 we built on": "all", "gpt-oss-20b": "oss20", "gpt-oss-120b": "oss120", "Qwen3.6-35B": "q36", "Qwen3.6": "q36",
        "6 new": "all", "gpt-oss-20b (4)": "oss20", "gpt-oss-120b (4)": "oss120", "gpt-5.4-mini (6)": "gpt-5.4-mini"}
LABEL = {"all": "All judges", "oss20": "gpt-oss-20b", "oss120": "gpt-oss-120b", "q36": "Qwen3.6-35B", "gpt-5.4-mini": "gpt-5.4-mini, untuned gut"}
a["judge"] = a.label.map(JKEY)
a["row_label"] = a.judge.map(LABEL)
a["n_bench"] = a.label.str.extract(r"\((\d)\)")[0].fillna(a.group.map({"built": "14", "new": "6"})).astype(int)
a["gut"] = [("tuned on 30 labels for gpt-oss, untuned for gpt-5.4-mini" if (g == "new" and j == "all") else
             "untuned" if j == "gpt-5.4-mini" else "tuned on 30 labels") for g, j in zip(a.group, a.judge)]
a["status"] = a.status.map({"pre-registered": "pre-registered", "exploratory": "post hoc"})
split = a.rename(columns={"group": "set", "series": "klass", "x": "gain", "x_lo": "lo", "x_hi": "hi", "n": "n_calls"})[
    ["set", "row", "judge", "row_label", "n_bench", "klass", "gain", "lo", "hi", "n_calls", "gut", "status"]]
split["n_calls"] = split.n_calls.astype(int)
split["source"] = "paper/v2/recompute/fig_gut.csv panel a"
# cross-checks: new set against Track R's frozen outputs
P = {"checkable": trip(pooled.loc["REASONING", "gain"]), "holistic": trip(pooled.loc["HOLISTIC", "gain"])}
s = split.set_index(["set", "judge", "klass"])
for k in ("checkable", "holistic"):
    for i, c in enumerate(("gain", "lo", "hi")):
        eq(f"new pooled {k} {c}", s.loc[("new", "all", k), c], P[k][i])
for j in ("oss20", "oss120", "gpt-5.4-mini"):
    for k, kk in (("checkable", "REASONING"), ("holistic", "HOLISTIC")):
        t = trip(juror.loc[(j, kk), "gain"])
        for i, c in enumerate(("gain", "lo", "hi")):
            eq(f"new {j} {k} {c}", s.loc[("new", j, k), c], t[i])
    gap = trip(juror.loc[(j, "REASONING-minus-HOLISTIC gain"), "gain"])
    if not gap[1] > 0: bad.append(f"new {j}: checkable minus holistic lower bound {gap[1]} not above 0")
# development pooled against checkroute/RESULTS.md l.13 and l.14
if "+1.8 [0.5, 3.2]" not in cr[12] or "+10.5 [9.4, 11.7]" not in cr[13]: bad.append("checkroute RESULTS.md l.13 to l.14 moved")
eq("dev checkable", s.loc[("built", "all", "checkable"), "gain"], 10.5, 0.051)
eq("dev holistic", s.loc[("built", "all", "holistic"), "gain"], 1.8, 0.051)
# development per judge against fig_replications.csv
rr = rep[rep.panel == "saved 14 benchmarks"].set_index(["judge", "klass"])
for j in ("all", "oss20", "oss120", "q36"):
    for k, kk in (("checkable", "REASONING+MIXED"), ("holistic", "HOLISTIC")):
        for c in ("gain", "lo", "hi"):
            eq(f"dev {j} {k} {c}", s.loc[("built", j, k), c], rr.loc[(j, kk), c])
    if not s.loc[("built", j, "checkable"), "gain"] > s.loc[("built", j, "holistic"), "gain"]: bad.append(f"dev {j}: checkable not above holistic")
# every interval fits the axis (-10 to 20)
if not (split.lo.min() > -10 and split.hi.max() < 20): bad.append("an interval leaves the -10 to 20 axis")
eq("n new checkable", s.loc[("new", "all", "checkable"), "n_calls"], 1237, 0)
eq("n new holistic", s.loc[("new", "all", "holistic"), "n_calls"], 533, 0)

# ---------------------------------------------------------------- new_flips.csv (card B waterfall)
fl = fb[fb.what.isin(["fixed", "broken"])].copy()
fl["status"] = "post hoc count on pre-registered calls"
fl["slice"] = "all"
acc = []
for k, kk in (("checkable", "REASONING"), ("holistic", "HOLISTIC")):
    for what, col in (("tuned", "tuned"), ("reasoned", "reasoned")):
        t = trip(pooled.loc[kk, col])
        acc.append(dict(set="new", klass=k, what=what, n_calls=int(pooled.loc[kk, "n_rows"]), count="", pct=t[0], lo=t[1], hi=t[2],
                        status="pre-registered", source="overturn/freshroute/R/out/ana_pooled.csv", slice="all"))
    g = trip(pooled.loc[kk, "gain"])
    acc.append(dict(set="new", klass=k, what="net", n_calls=int(pooled.loc[kk, "n_rows"]), count="", pct=g[0], lo=g[1], hi=g[2],
                    status="pre-registered", source="overturn/freshroute/R/out/ana_pooled.csv gain", slice="all"))
ns2 = ns[ns.slice == "holistic, without SciArena"].assign(set="new", klass="holistic", slice="without SciArena")[
    ["set", "klass", "what", "n_calls", "count", "pct", "lo", "hi", "status", "source", "slice"]]
flips = pd.concat([fl[["set", "klass", "what", "n_calls", "count", "pct", "lo", "hi", "status", "source", "slice"]], pd.DataFrame(acc), ns2],
                  ignore_index=True)
f = flips.set_index(["set", "klass", "what", "slice"])
for k in ("checkable", "holistic"):
    close = f.loc[("new", k, "tuned", "all"), "pct"] - f.loc[("new", k, "broken", "all"), "pct"] + f.loc[("new", k, "fixed", "all"), "pct"]
    eq(f"waterfall closes, {k}", close, f.loc[("new", k, "reasoned", "all"), "pct"], 0.05)
for k, w, n in (("checkable", "fixed", 214), ("checkable", "broken", 57), ("holistic", "fixed", 44), ("holistic", "broken", 45)):
    eq(f"count {k} {w}", f.loc[("new", k, w, "all"), "count"], n, 0)
if "holistic             n 533 gut errors 180, fixed 44" not in ar5 or "n 1237 gut errors 354, fixed 214" not in ar5:
    bad.append("ar5_recompute.txt section F counts moved")
for w, n in (("fixed", 424), ("broken", 339)):
    eq(f"dev holistic {w}", f.loc[("development", "holistic", w, "all"), "count"], n, 0)
# Fix and break rates (HA1FIX, post hoc): share of wrong tuned-gut verdicts reasoning fixed and of right ones it broke, from
# paper/v2/recompute/sr1fix_rates.csv (SR1FIX). n_calls is calls, base is gut errors (fix_rate) or gut rights (break_rate).
rates = pd.read_csv(PV / "recompute/sr1fix_rates.csv")
RSET = {"new": "new", "dev": "development"}
RSLICE = {"all": "all", "noSci": "without SciArena"}
rr_rows = []
for _, x in rates[rates.scope.isin(RSLICE)].iterrows():
    for what, cnt, base, p, lo, hi in (("fix_rate", x.fixed, x.gut_wrong, x.fix_pct, x.fix_lo, x.fix_hi),
                                       ("break_rate", x.broken, x.gut_right, x.break_pct, x.break_lo, x.break_hi)):
        rr_rows.append(dict(set=RSET[x["set"]], klass=x.klass, what=what, n_calls=int(x.n), count=int(cnt), base=int(base), pct=p, lo=lo, hi=hi,
                            status="post hoc", source="paper/v2/recompute/sr1fix_rates.csv", slice=RSLICE[x.scope]))
rr_df = pd.DataFrame(rr_rows)
flips = pd.concat([flips, rr_df], ignore_index=True)
f = flips.set_index(["set", "klass", "what", "slice"])
for k, want in (("checkable", 60.45), ("holistic", 24.44)):
    eq(f"new {k} fix rate", f.loc[("new", k, "fix_rate", "all"), "pct"], want, 0.005)
    # counts agree with the waterfall rows, and gut errors with calls x (1 - tuned gut accuracy)
    eq(f"new {k} fixed count", f.loc[("new", k, "fix_rate", "all"), "count"], f.loc[("new", k, "fixed", "all"), "count"], 0)
    eq(f"new {k} broken count", f.loc[("new", k, "break_rate", "all"), "count"], f.loc[("new", k, "broken", "all"), "count"], 0)
    n = f.loc[("new", k, "tuned", "all"), "n_calls"]
    eq(f"new {k} gut errors", f.loc[("new", k, "fix_rate", "all"), "base"], round(n * (1 - f.loc[("new", k, "tuned", "all"), "pct"] / 100)), 0)
    eq(f"new {k} fix rate arithmetic", f.loc[("new", k, "fix_rate", "all"), "pct"],
       100 * f.loc[("new", k, "fix_rate", "all"), "count"] / f.loc[("new", k, "fix_rate", "all"), "base"], 0.01)
for w in ("fixed", "broken"):
    eq(f"noSci holistic {w}", f.loc[("new", "holistic", {"fixed": "fix_rate", "broken": "break_rate"}[w], "without SciArena"), "count"],
       f.loc[("new", "holistic", w, "without SciArena"), "count"], 0)
for w, n in (("fix_rate", 424), ("break_rate", 339)):
    eq(f"dev holistic {w} count", f.loc[("development", "holistic", w, "all"), "count"], n, 0)
nf, nb = f.loc[("new", "holistic", "fixed", "without SciArena"), "count"], f.loc[("new", "holistic", "broken", "without SciArena"), "count"]
if not nb >= 0.8 * nf: bad.append(f"SciArena gate fails: broken {nb} < 0.8 x fixed {nf}")

# ---------------------------------------------------------------- routing.csv (card F table)
rt = []
for rule, key, tok in (("claude", "CLAUDE-ROUTE_minus_ALWAYS", "tokens_saved_CLAUDE"), ("metadata", "METADATA_minus_ALWAYS", "tokens_saved_METADATA"),
                       ("random", "RANDOM_minus_ALWAYS", "tokens_saved_RANDOM")):
    t, sv = trip(routing[key]), trip(routing[tok])
    rt.append(dict(rule=rule, tested_on="new", gain=t[0], lo=t[1], hi=t[2], skipped=sv[0] / 100, unit="tokens", status="pre-registered",
                   source=f"overturn/freshroute/R/out/ana_routing.csv pooled {key}, {tok}"))
rt = pd.DataFrame(rt)
r = rt.set_index("rule")
eq("claude route", r.loc["claude", "gain"], 0.06); eq("claude saved", r.loc["claude", "skipped"], 0.2794, 1e-4)
eq("metadata route", r.loc["metadata", "gain"], -0.45); eq("metadata saved", r.loc["metadata", "skipped"], 0.3106, 1e-4)
eq("random route", r.loc["random", "gain"], -0.84)
if not (r.loc["claude", "skipped"] <= r.loc["metadata", "skipped"]): bad.append("labels skip more than categories")
if not float(pooled.loc["REASONING-minus-HOLISTIC gain", "share_holistic_rows"]) < 0.5: bad.append("new holistic share not below half")
if "only 18% of reads are HOLISTIC" not in cr[4]: bad.append("checkroute RESULTS.md l.5 moved")

# ---------------------------------------------------------------- routing_jev.csv (card F, SLOT JC, HA1FIX)
# Jev (TypeSafe AI's classifier, jev-1.14.0, question only) as the router on the 14 we built on and the six new benchmarks, pre-registered (freshroute/JC/PROTOCOL.md).
# Opens under PAGE_PLAN 6.1 row 4: RESULTS.md, AUDIT.md (grade B) and "BRIEF45 FINAL DONE" (freshroute/driver.log l.85) all exist.
JC = IP / "overturn/freshroute/JC"
if "BRIEF45 FINAL DONE" not in (IP / "overturn/freshroute/driver.log").read_text(): bad.append("JC driver line missing")
if not ((JC / "RESULTS.md").exists() and "**Grade: B.**" in (JC / "AUDIT.md").read_text()): bad.append("JC RESULTS or AUDIT grade moved")
jsum = json.loads((JC / "out/summary.json").read_text())
jrt_all = pd.read_csv(JC / "out/routing.csv").set_index(["set", "group"])
if jsum["mock"] or jsum["checkroute"]["n_test_rows"] != 26197 or jsum["fresh"]["n_test_rows"] != 1770: bad.append("JC summary is a mock or the wrong frame")
jr = []
# HA2FIX: both sets. On the 14 (checkroute) neither rule is "routing works", so PAGE_PLAN 6.1 row 4 applies there. On the six new benchmarks
# (fresh) JEV-ROUTE passes (A holds, B beats random +1.30 [0.47, 2.13]) and NOUL-30 is unresolved on A: the page prints the rows, whatever the
# sign (PAGE_PLAN 6), and no prose change, because 19% of tokens is still below Claude's 28% ("saves little").
WANT = {("checkroute", "JEV-ROUTE"): False, ("checkroute", "NOUL-30"): False, ("fresh", "JEV-ROUTE"): True, ("fresh", "NOUL-30"): False}
for jset, tested in (("checkroute", "built"), ("fresh", "new")):
    jrt = jrt_all.loc[(jset, "pooled")]
    for rule, pol in (("jev", "JEV-ROUTE"), ("jev_noul30", "NOUL-30")):
        t, sv = trip(jrt[f"{pol}_minus_ALWAYS-R"]), trip(jrt[f"tokens_saved_{pol}"])
        b = jsum[jset]["bars"][pol]
        for i in range(3): eq(f"jev {jset} {pol} A {i}", t[i], b["A_ci"][i], 0.005)
        eq(f"jev {jset} {pol} tokens", sv[0], b["tokens_saved"][0], 0.005)
        if b["routing_works"] != WANT[(jset, pol)]: bad.append(f"JC {jset} {pol} routing_works moved to {b['routing_works']}: re-plan card F's prose")
        jr.append(dict(rule=rule, tested_on=tested, gain=t[0], lo=t[1], hi=t[2], skipped=sv[0] / 100, unit="tokens", status="pre-registered",
                       source=f"overturn/freshroute/JC/out/routing.csv {jset} pooled {pol}_minus_ALWAYS-R, tokens_saved_{pol}"))
jr = pd.DataFrame(jr)
eq("jev route", jr.gain[0], -0.31, 0); eq("jev saved", jr.skipped[0], 0.092, 1e-4)
eq("noul route", jr.gain[1], -0.96, 0); eq("noul low", jr.lo[1], -1.49, 0); eq("noul saved", jr.skipped[1], 0.3339, 1e-4)
eq("jev new route", jr.gain[2], 0.34, 0); eq("jev new low", jr.lo[2], -0.62, 0); eq("jev new saved", jr.skipped[2], 0.1898, 1e-4)
eq("noul new route", jr.gain[3], -0.34, 0); eq("noul new low", jr.lo[3], -1.90, 0); eq("noul new saved", jr.skipped[3], 0.4333, 1e-4)
if jsum["fresh"]["bars"]["JEV-ROUTE"]["B_ci"] != [1.3, 0.47, 2.13]: bad.append("JC fresh B moved off +1.30 [0.47, 2.13]")
# positive control: Claude's labels on the same frame reproduce the page's FACTS dev_route row
pc = jsum["checkroute"]["bars"]["CLAUDE-ROUTE (positive control)"]
if pc["minus_ALWAYS"] != [-0.32, -0.58, -0.09]: bad.append("JC positive control moved off -0.32 [-0.58, -0.09]")

# ---------------------------------------------------------------- gutcheck_inventory.csv (context card tiles)
# One row per set, benchmark and judge: test calls and distinct labelled texts (uid). Frames as in steer_checks.py.
def labels(pattern):
    out = {}
    for fn in sorted(IP.glob(pattern)):
        for l in open(fn):
            try: x = json.loads(l)
            except Exception: continue
            lab = str(x.get("label", "")).strip().upper()
            if lab in ("REASONING", "HOLISTIC", "MIXED") and x.get("uid") and x["uid"] not in out: out[x["uid"]] = lab
    return out


D = pd.read_parquet(IP / "overturn/checkroute/data/reads_all.parquet"); D = D[D.in_primary & (D.split == "test")]
Rn = pd.read_parquet(IP / "overturn/freshroute/R/reads.parquet"); Rn = Rn[Rn.in_primary & (Rn.split == "test") & Rn.r.notna()]
Ld, Ln = labels("overturn/checkroute/labels/B*.jsonl"), labels("overturn/freshroute/R/labels/B*.jsonl")
if not (D.uid.isin(Ld).all() and Rn.uid.isin(Ln).all()): bad.append("a test call has no Claude label")
inv = pd.concat([D.groupby(["bench", "juror"]).agg(calls=("uid", "size"), units=("uid", "nunique")).reset_index().assign(set="built"),
                 Rn.groupby(["bench", "juror"]).agg(calls=("uid", "size"), units=("uid", "nunique")).reset_index().assign(set="new")])
inv = inv.assign(set_units=inv.set.map({"built": D.uid.nunique(), "new": Rn.uid.nunique()}))[["set", "bench", "juror", "calls", "units", "set_units"]]
if set(D.bench) & set(Rn.bench): bad.append("a benchmark is in both sets")
eq("built benchmarks", D.bench.nunique(), 14, 0); eq("new benchmarks", Rn.bench.nunique(), 6, 0)
eq("built calls", len(D), 26197, 0); eq("new calls", len(Rn), 1770, 0)
eq("built calls, split rows", len(D), s.loc[("built", "all", "checkable"), "n_calls"] + s.loc[("built", "all", "holistic"), "n_calls"], 0)
if "0 of 26,197 test rows unlabelled" not in cr[6]: bad.append("checkroute RESULTS.md l.7 moved")

# Nemotron-3-Super's calls per class (HA3FIX, HA3_HN.md should-fix 4: card A and B tooltips said 893 on rows that hold 881 and 12)
inv = inv.merge(D.assign(hol=D.uid.map(Ld).eq("HOLISTIC")).groupby(["bench", "juror"]).hol.sum().astype(int).rename("calls_holistic").reset_index()
                .assign(set="built"), on=["set", "bench", "juror"], how="left")
inv = inv.merge(Rn.assign(hol=Rn.uid.map(Ln).eq("HOLISTIC")).groupby(["bench", "juror"]).hol.sum().astype(int).rename("calls_holistic_new").reset_index()
                .assign(set="new"), on=["set", "bench", "juror"], how="left")
inv["calls_holistic"] = inv.calls_holistic.fillna(inv.pop("calls_holistic_new")).astype(int)
_nm = inv[inv.juror == "nemoS"]
eq("nemoS holistic calls", _nm.calls_holistic.sum(), 12, 0); eq("nemoS checkable calls", (_nm.calls - _nm.calls_holistic).sum(), 881, 0)
eq("built holistic calls", inv.loc[inv.set == "built", "calls_holistic"].sum(), s.loc[("built", "all", "holistic"), "n_calls"], 0)
eq("new holistic calls", inv.loc[inv.set == "new", "calls_holistic"].sum(), s.loc[("new", "all", "holistic"), "n_calls"], 0)

# ---------------------------------------------------------------- full precision (HA3FIX, HA3_HN.md must-fix 1)
# The page rounds half away from zero. From 2-decimal sources that double-rounds any value stored on a half (-9.545 stored -9.55 printed
# -9.6). Every printed value is swapped for its 6-decimal twin from the frozen code, after a check that the twin rounds to the stored value.
# Sources: paper/v2/recompute/ha3fix_exact.py (Track R, checkroute, JC and gutaxes A frozen code, rounding helper swapped only) and
# HA3HN's 6-decimal copies of the paper's rate scripts (paper/v2/recompute/ha3hn/sr1fix_rates.csv and steer_fixbreak.csv).
EX = pd.read_csv(PV / "recompute/ha3fix_exact.csv", keep_default_na=False)
EX = EX.set_index(["table", "set", "key", "klass", "field"])["value"].astype(float)


def swap(name, stored, exact, half):
    if abs(float(stored) - float(exact)) > half + 1e-9: bad.append(f"exact {name}: stored {stored}, exact {exact}")
    return float(exact)


for i, x in split.iterrows():
    for c, f in (("gain", "gain"), ("lo", "gain_lo"), ("hi", "gain_hi")):
        split.at[i, c] = swap(f"split {x.set} {x.judge} {x.klass} {c}", x[c], EX[("split", x.set, x.judge, x.klass, f)], 0.005)
for tb, df in (("routing", rt), ("routing_jev", jr)):
    for i, x in df.iterrows():
        for c, f in (("gain", "gain"), ("lo", "gain_lo"), ("hi", "gain_hi")):
            df.at[i, c] = swap(f"{tb} {x.tested_on} {x.rule} {c}", x[c], EX[(tb, x.tested_on, x.rule, "", f)], 0.005)
        df.at[i, "skipped"] = round(swap(f"{tb} {x.tested_on} {x.rule} skipped", x.skipped, EX[(tb, x.tested_on, x.rule, "", "skipped_pct")] / 100, 5e-5), 8)
fb6 = pd.read_csv(PV / "recompute/ha3hn/steer_fixbreak.csv").set_index(["set", "klass", "what"])
rt6 = pd.read_csv(PV / "recompute/ha3hn/sr1fix_rates.csv").set_index(["set", "klass", "scope"])
RW = {"fix_rate": ("fix_pct", "fix_lo", "fix_hi"), "break_rate": ("break_pct", "break_lo", "break_hi")}
for i, x in flips.iterrows():
    if x.slice != "all": continue
    if x.what in ("fixed", "broken"):
        e = fb6.loc[(x.set, x.klass, x.what)]
        if int(e["count"]) != int(x["count"]): bad.append(f"exact flips {x.set} {x.klass} {x.what}: count moved")
        for c in ("pct", "lo", "hi"): flips.at[i, c] = swap(f"flips {x.set} {x.klass} {x.what} {c}", x[c], e[c], 0.005)
    elif x.what in RW:
        e = rt6.loc[({"development": "dev"}.get(x.set, x.set), x.klass, "all")]
        for c, f in zip(("pct", "lo", "hi"), RW[x.what]): flips.at[i, c] = swap(f"rates {x.set} {x.klass} {x.what} {c}", x[c], e[f], 0.005)
# Card C: difficulty_accuracy.csv keeps its columns, now with 8-decimal fractions (stored at 4 decimals from 2-decimal points before)
DA = OUT / "difficulty_accuracy.csv"
da = pd.read_csv(DA)
for i, x in da.iterrows():
    for c in ("tuned", "reasoned", "gain"):
        for sfx, f in (("", ""), ("_lo", "_lo"), ("_hi", "_hi")):
            da.at[i, c + sfx] = round(swap(f"difficulty {x.item_class} {x.difficulty} {c}{sfx}", x[c + sfx],
                                           EX[("difficulty", "held", x.difficulty, x.item_class, c + f)] / 100, 5e-5 + 1e-7), 8)
da["source"] = "overturn/gutaxes/A/out/a_shape.csv (held-out half), at full precision from paper/v2/recompute/ha3fix_exact.csv"
# Card C's prose contrast (difficulty -1.05 against checkability) and its controls, same swap (difficulty_contrasts.csv and _routing.csv)
DC, DR = OUT / "difficulty_contrasts.csv", OUT / "difficulty_routing.csv"
dc, dr = pd.read_csv(DC), pd.read_csv(DR)
for i, x in dc.iterrows():
    if ("difficulty_contrast", "held", x.contrast, "", "diff") in EX.index:
        for c in ("diff", "diff_lo", "diff_hi"):
            dc.at[i, c] = round(swap(f"difficulty contrast {x.contrast} {c}", x[c], EX[("difficulty_contrast", "held", x.contrast, "", c)] / 100, 5e-5 + 1e-7), 8)
for i, x in dr.iterrows():
    if ("difficulty_router", "held", x.router, "", "minus_always") in EX.index:
        for c in ("minus_always", "minus_always_lo", "minus_always_hi"):
            dr.at[i, c] = round(swap(f"difficulty router {x.router} {c}", x[c], EX[("difficulty_router", "held", x.router, "", c)] / 100, 5e-5 + 1e-7), 8)
# Card D: reference_acc.csv accuracy and interval columns, same swap (G = tuned gut, R = reasoned read, 0 = no answer, 1 = with answer)
RA_ = OUT / "reference_acc.csv"
ra = pd.read_csv(RA_)
RKEY = {("Tuned gut", "No answer"): "acc_G0", ("Reasoned read", "No answer"): "acc_R0", ("Tuned gut", "With answer"): "acc_G1",
        ("Reasoned read", "With answer"): "acc_R1"}
for i, x in ra.iterrows():
    f = RKEY[(x.read, x.answer)]
    for c, sfx in (("acc", ""), ("acc_lo", "_lo"), ("acc_hi", "_hi")):
        ra.at[i, c] = round(swap(f"reference {x.slice} {x.read} {x.answer} {c}", x[c], EX[("reference", "conf", x.slice, "", f + sfx)] / 100, 5e-5 + 1e-7), 8)
if set(ra.slice) != {"pooled", "financebench", "ppe"} or len(ra) != 12: bad.append("reference_acc rows moved")
if sum(dc.contrast.isin(["CD@30 - C@30", "D@30 - C@30", "C@30 - RANDOM@30"])) != 3 or sum(dr.router == "C@30") != 1: bad.append("difficulty rows moved")

if bad:
    print("FAIL\n" + "\n".join(bad)); sys.exit(1)
da.to_csv(DA, index=False); dc.to_csv(DC, index=False); dr.to_csv(DR, index=False); ra.to_csv(RA_, index=False)
inv.to_csv(OUT / "gutcheck_inventory.csv", index=False)
split.to_csv(OUT / "split_by_group.csv", index=False)
flips.to_csv(OUT / "new_flips.csv", index=False)
rt.to_csv(OUT / "routing.csv", index=False)
jr.to_csv(OUT / "routing_jev.csv", index=False)
print(f"OK: {len(split)} split rows, {len(flips)} flip rows, {len(rt)} routing rows, {len(jr)} Jev routing rows. Every value matches its source. Wrote {OUT}")
