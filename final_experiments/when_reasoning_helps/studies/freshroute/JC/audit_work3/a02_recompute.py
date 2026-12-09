"""JAUD3 a02: every routing, bar, dollar, curve and sensitivity number in RESULTS.md, from raw caches with own code."""
import json, os, sys
import numpy as np, pandas as pd
sys.path.insert(0, __import__("os").path.dirname(__file__))
from common import *  # noqa

S_all, D, C, N, CL, UQ = frames()
o = []
def say(*a): s = " ".join(str(x) for x in a); print(s, flush=True); o.append(s)

# ---------------------------------------------------------------- inputs
say("choice answers", len(C), "unique", C.qkey.nunique(), "stored label == own argmax:", bool((C.label == C.mylabel).all()),
    "prob sums within 0.01:", bool((abs(C[[f'p_{c}' for c in CLS]].sum(1) - 1) <= 0.01).all()))
say("labels", C.mylabel.value_counts().to_dict(), "noul", len(N), "p_check range", N.p_check.min(), N.p_check.max())
Q = pd.read_parquet(f"{JC}/data/qmap.parquet")
for s0 in ("checkroute", "fresh"):
    q = Q[Q.set == s0].drop_duplicates("uid").set_index("uid")
    say(s0, "own uid->qkey rebuild equals qmap:", bool((UQ[s0].qkey.reindex(q.index) == q.qkey).all()), "n uids", len(q))
th = {s: thr(D, s / 100) for s in range(10, 100, 10)}; t30 = th[30]
say("dev rows", len(D), "dev rows without p_check", int(D.p_check.isna().sum()), "thresholds", th)
for k, S in S_all.items():
    say(k, "rows", len(S), "clusters", S.q.nunique(), "jev missing rows", int(S.jev_missing.sum()), "no p_check", int(S.p_check.isna().sum()),
        "claude missing", int(S.claude_missing.sum()))

res = {}
def block(S, P, m, name):
    Sm = S[m]; bt = CB(Sm.q.values); r = {}
    acc = {k: bt.mean(P[k][0][m]) for k in P}
    for k in P: r["acc " + k] = ci(acc[k])
    for k in P: r["tok " + k] = ci(bt.ratio(Sm.tok.values * P[k][1][m], Sm.tok.values))
    for a, b in [("JEV-ROUTE", "ALWAYS-R"), ("JEV-ROUTE", "RANDOM@JEV"), ("JEV-ROUTE", "CLAUDE-ROUTE"), ("JEV-ROUTE", "METADATA"),
                 ("JEV-ROUTE", "META-MATCHED@JEV"), ("JEV-ROUTE", "LENGTH@JEV"), ("NOUL-30", "ALWAYS-R"), ("NOUL-30", "RANDOM@NOUL"),
                 ("NOUL-30", "CLAUDE-ROUTE"), ("NOUL-30", "META-MATCHED@NOUL"), ("NOUL-30", "LENGTH@NOUL"), ("NOUL-30", "METADATA"),
                 ("CLAUDE-ROUTE", "ALWAYS-R"), ("CLAUDE-ROUTE", "RANDOM@CLAUDE"), ("METADATA", "ALWAYS-R")]:
        r[f"{a} - {b}"] = ci(acc[a] - acc[b])
    r["n"] = int(m.sum()); return r

for k in ("checkroute", "fresh"):
    S = S_all[k]; P = policies(S, t30); res[k] = {}
    groups = [("pooled", np.ones(len(S), bool))]
    if k == "checkroute":
        groups += [("D-cr", S.bench.isin(DCR).values), ("D-cr no bff", S.bench.isin([b for b in DCR if b != "bff"]).values), ("no bff", (S.bench != "bff").values),
                   ("bff only", (S.bench == "bff").values)]
    else:
        groups += [("mixed", S.bench.isin(MIXED).values)]
    groups += [(f"bench:{b}", (S.bench == b).values) for b in sorted(S.bench.unique())]
    groups += [(f"juror:{j}", (S.juror == j).values) for j in sorted(S.juror.unique())]
    groups += [(f"fmt:{x}", (S.pw == x).values) for x in ("pointwise", "pairwise")]
    for g, m in groups: res[k][g] = block(S, P, m, g)
    p = res[k]["pooled"]
    say(f"\n=== {k} pooled")
    for pol in ["ALWAYS-R", "TUNED-GUT", "JEV-ROUTE", "NOUL-30", "CLAUDE-ROUTE", "METADATA", "RANDOM@JEV", "META-MATCHED@JEV", "LENGTH@JEV",
                "RANDOM@NOUL", "META-MATCHED@NOUL", "LENGTH@NOUL"]:
        say(f"  {pol:18s} acc {f(p['acc ' + pol], sign=False)}  tok {p['tok ' + pol][0]:.1f}")
    for c in [x for x in p if " - " in x]: say(f"  {c:32s} {f(p[c])}")
    say(f"  tok JEV {f(p['tok JEV-ROUTE'], 1, False)}  tok NOUL {f(p['tok NOUL-30'], 1, False)}  tok CLAUDE {p['tok CLAUDE-ROUTE'][0]:.2f}"
        f"  gap JEV {abs(p['tok JEV-ROUTE'][0] - p['tok CLAUDE-ROUTE'][0]):.2f} gap NOUL {abs(p['tok NOUL-30'][0] - p['tok CLAUDE-ROUTE'][0]):.2f}")
    for g in [x for x in res[k] if x != "pooled"]:
        r = res[k][g]
        say(f"  {g:28s} n {r['n']:5d}  J-A {f(r['JEV-ROUTE - ALWAYS-R'])}  J-R {f(r['JEV-ROUTE - RANDOM@JEV'])}  Jtok {r['tok JEV-ROUTE'][0]:.1f}"
            f"  Ctok {r['tok CLAUDE-ROUTE'][0]:.1f}  N-A {f(r['NOUL-30 - ALWAYS-R'])}  Ntok {r['tok NOUL-30'][0]:.1f}  J-MM {f(r['JEV-ROUTE - META-MATCHED@JEV'])}"
            f"  N-MM {f(r['NOUL-30 - META-MATCHED@NOUL'])}  J-META {f(r['JEV-ROUTE - METADATA'])}  N-R {f(r['NOUL-30 - RANDOM@NOUL'])}")
    # matching self-check: expected tokens equal per cell
    worst = 0
    for X, t in (("JEV-ROUTE", "JEV"), ("NOUL-30", "NOUL")):
        for _, ix in S.groupby("cell").indices.items():
            tk = S.tok.values[ix]; sx = (tk * P[X][1][ix]).sum()
            for kk in ("RANDOM", "META-MATCHED"): worst = max(worst, abs((tk * P[f"{kk}@{t}"][1][ix]).sum() - sx) / max(tk.sum(), 1))
    say("  matching: largest per-cell token gap RANDOM/META-MATCHED vs X, share of cell tokens:", f"{worst:.2e}")

    # dollars
    price = S.juror.map(PRICE).values / 1e6; always = price * S.tok.values; bt = CB(S.q.values); n = len(S)
    cin = {"choice": S.qkey.map(C.set_index("qkey").in_tok).values * PJEV, "noul": S.qkey.map(N.set_index("qkey").in_tok).values * PJEV}
    say(f"  dollars: always {always.sum():.3f}")
    for pol, clf in (("JEV-ROUTE", "choice"), ("NOUL-30", "noul"), ("CLAUDE-ROUTE", None), ("METADATA", None)):
        gross = always * P[pol][1]; cost = cin[clf] if clf else 0 * gross; net = gross - cost
        G_ = bt.mean(gross) * n; N_ = bt.mean(net) * n; A_ = bt.mean(always) * n
        say(f"   {pol:13s} gross {f(ci(G_, 1), 3, False)} cost {cost.sum():.3f} net {f(ci(N_, 1), 3, False)} net% {f(ci(N_ / A_), 1, False)}"
            f" gross% {100 * gross.sum() / always.sum():.1f} gross/1k {1000 * gross.sum() / n:.3f} net/1k {1000 * net.sum() / n:.3f} cost/gross {100 * cost.sum() / gross.sum():.0f}%")

    # curve
    say("  curve")
    bt = CB(S.q.values); A = S.A.values; G = S.G.values; ev = lambda pp: (1 - pp) * A + pp * G
    for s in (10, 20, 30, 40, 50):
        x = np.where(S.p_check.notna(), (S.p_check.fillna(9) <= th[s]).astype(float), 0.0); pr, _, pl = matched(S, x)
        say(f"   t{s} thr {th[s]:.2f} tok {ci(bt.ratio(S.tok.values * x, S.tok.values))[0]:.1f}  N-A {f(ci(bt.mean(ev(x) - A)))}"
            f"  R-A {f(ci(bt.mean(ev(pr) - A)))}  L-A {f(ci(bt.mean(ev(pl) - A)))}")
    say(f"   METADATA tok {p['tok METADATA'][0]:.1f} META-A {f(p['METADATA - ALWAYS-R'])}")
    if k == "checkroute":
        r = res[k]["no bff"]; say(f"  no bff: J-R {f(r['JEV-ROUTE - RANDOM@JEV'])}  N-A {f(r['NOUL-30 - ALWAYS-R'])} Ntok {r['tok NOUL-30'][0]:.1f}")
        r = res[k]["bff only"]; say(f"  bff only: Jtok {r['tok JEV-ROUTE'][0]:.1f}")

# bars summary, own verdicts
say("\n=== bars")
V = lambda c, lo=None: ("holds" if c[1] >= lo else "fails" if c[2] < lo else "unresolved") if lo is not None else ("beats" if c[1] > 0 else "worse" if c[2] < 0 else "unresolved")
for k in ("checkroute", "fresh"):
    p = res[k]["pooled"]
    for X, t in (("JEV-ROUTE", "JEV"), ("NOUL-30", "NOUL")):
        A_ = V(p[f"{X} - ALWAYS-R"], -1.0); B_ = V(p[f"{X} - RANDOM@{t}"]); dc = p[f"{X} - CLAUDE-ROUTE"]; gap = abs(p[f"tok {X}"][0] - p["tok CLAUDE-ROUTE"][0])
        E = B_ == "beats" and dc[1] >= -0.15 and gap <= 3; E5 = B_ == "beats" and dc[1] >= -0.5 and gap <= 3
        g = res[k]["mixed"] if k == "fresh" else res[k]["D-cr"]; dd = g[f"{X} - META-MATCHED@{t}"]; Dv = V(dd)
        if k == "checkroute" and Dv == "unresolved" and dd[1] >= -0.5 and dd[2] <= 0.5: Dv = "bounded null"
        say(f"  {k} {X}: A {A_}  B {B_}  works {A_ == 'holds' and B_ == 'beats'}  C {p[f'tok {X}'][0] >= 30}  D {Dv} {f(dd)} (n {g['n']})  LENGTH {V(p[f'{X} - LENGTH@{t}'])}"
            f"  E {E} (B {B_}, -CLAUDE lower {dc[1]:.2f}, gap {gap:.1f})  E0.5 {E5}")
        if k == "checkroute":
            g2 = res[k]["D-cr no bff"]; d2 = g2[f"{X} - META-MATCHED@{t}"]; v2 = V(d2)
            if v2 == "unresolved" and d2[1] >= -0.5 and d2[2] <= 0.5: v2 = "bounded null"
            say(f"     D-cr no bff {v2} {f(d2)} (n {g2['n']})")

# sensitivity (sens.csv rows)
say("\n=== sens")
for k in ("checkroute", "fresh", "fresh_low"):
    S = S_all[k]; P = policies(S, t30)
    ms = [("all", np.ones(len(S), bool)), ("without truncated", ~S.trunc.astype(bool).values)]
    if k == "checkroute": ms += [("without legalbench", (S.bench != "legalbench").values)]
    for nm, m in ms:
        bt = CB(S.q.values[m]); g = lambda a, b: f(ci(bt.mean(P[a][0][m] - P[b][0][m])))
        say(f"  {k} {nm} n {m.sum()}: J-A {g('JEV-ROUTE', 'ALWAYS-R')} J-R {g('JEV-ROUTE', 'RANDOM@JEV')} N-A {g('NOUL-30', 'ALWAYS-R')} N-R {g('NOUL-30', 'RANDOM@NOUL')}")
json.dump({k: {g: {kk: (list(v) if isinstance(v, tuple) else v) for kk, v in r.items()} for g, r in d.items()} for k, d in res.items()},
          open(f"{JC}/audit_work3/a02_recompute{os.environ.get('JAUD3_SUFFIX', '')}.json", "w"), indent=0)
open(f"{JC}/audit_work3/a02_recompute{os.environ.get('JAUD3_SUFFIX', '')}.out", "w").write("\n".join(o) + "\n")
