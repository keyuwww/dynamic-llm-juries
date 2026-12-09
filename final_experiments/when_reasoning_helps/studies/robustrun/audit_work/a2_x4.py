"""AUD: recompute X4 from X4/reads/*.jsonl with own parsers and the PROTOCOL_A rules (gate, cuts, fallbacks), plus ANA's post hoc rows."""
import json, math, os, re, sys, ast
import numpy as np, pandas as pd
sys.path.insert(0, os.path.dirname(__file__))
from alib import *  # noqa

R = json.load(open(f"{P}/freeze/out_a/results.json")); X4R = R["x4"]
X2 = pd.read_parquet(f"{P}/audit_work/x2_mine.parquet")   # for label class, qcluster, source of each uid (my own frame)
I = pd.read_csv(f"{P}/freeze/items_a.csv", dtype={"hrank": str, "sm_split": str, "x4_class": str}, keep_default_na=False)
for c in ("x4", "x4_opus", "x4_noise", "x4_pilot"): I[c] = I[c].astype(str).eq("True")
lab = X2.drop_duplicates("uid").set_index("uid").klass
V = re.compile(r"VERDICT:\s*\**\s*(A|B)\b"); PR = re.compile(r"P:\s*\**\s*([01](?:\.\d+)?|\.\d+)")


def num(v):
    try: return float(v)
    except (TypeError, ValueError): return np.nan


def lp_gut(r):
    lp = r.get("logprobs") or []
    if isinstance(lp, str): lp = ast.literal_eval(lp)
    m = V.search(r.get("text") or "")
    if not m: return -1, np.nan
    k = next((i + 1 for i, t in enumerate(lp) if str(t[0]).rstrip().endswith(":")), 0)
    if k >= len(lp): return -1, np.nan
    tok, l = str(lp[k][0]).strip().upper(), float(lp[k][1])
    if not tok.startswith(m.group(1)): return -1, np.nan
    p = min(math.exp(l), 1 - 1e-12); lo = l - math.log1p(-p); g = lo if m.group(1) == "A" else -lo
    return int(g > 0), g


def sp(r):
    t = r.get("text") or ""; m = V.search(t)
    if not m: return -1, np.nan
    v = 1 if m.group(1) == "A" else 0; pm = PR.search(t)
    if not pm: return v, np.nan
    p = float(pm.group(1))
    if not 0 <= p <= 1: return v, np.nan
    pA = p if v else 1 - p
    return (1 if pA > 0.5 else 0 if pA < 0.5 else v), pA


def last_v(r):
    m = V.findall(r.get("text") or ""); return -1 if not m else (1 if m[-1] == "A" else 0)


def gate(r):
    tb = num(r.get("thinking_blocks")); nr = num(r.get("n_reason")); vis = num(r.get("n_visible")) if r.get("n_visible") not in (None, "None") else num(r.get("n_out"))
    return (not (tb > 0)) and (not (nr > 0)) and np.isfinite(vis) and vis <= 20


def trunc(r):
    s = f"{r.get('status')} {r.get('incomplete')}".lower(); return any(k in s for k in ("max_tokens", "max_output", "length", "incomplete"))


rows = {}
for j in ("terra", "sonnet", "opus"):
    for r in jl(f"{P}/X4/reads/{j}.jsonl"): rows[(j, r["uid"], r["read"], int(num(r.get("sample")) or 0))] = r
Ii = I.set_index("uid")
def frame(j, reads, sample=0, items=None):
    out = []
    for u in items:
        d = dict(uid=u)
        for rd in reads:
            r = rows.get((j, u, rd, sample))
            if r is None or r.get("error") or r.get("text") is None: d[rd + "_err"] = True; continue
            d[rd + "_err"] = False; d[rd + "_gate"] = gate(r); d[rd + "_trunc"] = trunc(r); d[rd + "_think"] = num(r.get("thinking_blocks")) > 0
            d[rd + "_nout"] = num(r.get("n_out")); d[rd + "_nreason"] = num(r.get("n_reason")); d[rd + "_model"] = r.get("model"); d[rd + "_cost"] = num(r.get("cost"))
            d[rd + "_status"] = str(r.get("status"))
            if rd in ("gut_lp", "gut_lp_sw"): d[rd + "_v"], d[rd + "_g"] = lp_gut(r)
            elif rd in ("gut_sp", "low"): d[rd + "_v"], d[rd + "_pA"] = sp(r)
            else: d[rd + "_v"] = last_v(r)
        out.append(d)
    F = pd.DataFrame(out); F["goldA"] = F.uid.map(Ii.goldA); F["qcluster"] = F.uid.map(Ii.qcluster); F["source"] = F.uid.map(Ii.source)
    F["klass"] = F.uid.map(lab); F["site_class"] = F.uid.map(Ii.site_class); return F

x4 = sorted(I[I.x4].uid); xo = sorted(I[I.x4_opus].uid)
Tf = frame("terra", ["gut_lp", "gut_lp_sw", "gut_sp", "rsn"], items=x4); Sf = frame("sonnet", ["gut_sp", "rsn"], items=x4); Of = frame("opus", ["low", "high"], items=xo)
print("unlabelled X4 items", int(Tf.klass.isna().sum()))

def score(F, gk, rk="rsn", use_gate=True):
    ok = F[gk + "_err"].eq(False) & F[rk + "_err"].eq(False); g = F[gk + "_gate"].astype(bool) if use_gate else True
    G = F[ok & g].copy(); gv = G[gk + "_v"].astype(int).values; rv = G[rk + "_v"].astype(int).values; y = G.goldA.values
    rv = np.where(rv == -1, gv, rv); G["ok_g"] = (gv == y).astype(float); G["ok_r"] = (rv == y).astype(float); G["gain"] = G.ok_r - G.ok_g
    return G

T = score(Tf, "gut_lp"); S = score(Sf, "gut_sp"); O = score(Of, "low", "high", use_gate=False)
fail = Sf[~Sf.gut_sp_gate.astype(bool)]
print("Sonnet gate failures", len(fail), "by class", fail.klass.value_counts().to_dict(), "by source", fail.source.value_counts().to_dict(),
      "SE by site class", fail[fail.source == "se"].site_class.value_counts().to_dict(), "status", fail.gut_sp_status.value_counts().to_dict(),
      "n_out", fail.gut_sp_nout.describe()[["min", "max"]].to_dict())
print("Sonnet gate pass on SE by site class", Sf[Sf.source == "se"].groupby("site_class").gut_sp_gate.apply(lambda s: f"{(~s.astype(bool)).sum()} fail of {len(s)}").to_dict())
print("Terra gate failures", int((~Tf.gut_lp_gate.astype(bool)).sum()), "| Terra rsn unparsed", int((Tf.rsn_v == -1).sum()), "truncated", int(Tf.rsn_trunc.sum()))
print("Opus low/high unparsed", int((Of.low_v == -1).sum()), int((Of.high_v == -1).sum()), "by class", O.klass.value_counts().to_dict(), "by source", O.source.value_counts().to_dict())
def sh(name, mine, frozen):
    ok = all(abs(mine[k] - frozen[k]) < 0.006 for k in ("pt", "lo", "hi")); print(f"  {name:44s} mine {fmt(mine):26s} frozen {fmt(frozen):26s} {'OK' if ok else 'DIFF'}")
TS = pd.concat([T, S], ignore_index=True); p = X4R["primary"]
b = Sblock(TS); sh("X4 pooled S", b["S"], p["X4"]["pooled"]["S"]); print("    p one-sided", round(b["S"]["p"], 5), "CHECK gain", fmt(b["chk"]), "HOL gain", fmt(b["hol"]))
sh("Terra S", Sblock(T)["S"], p["X4"]["per_vendor"]["terra"]["S"]); sh("Sonnet S", Sblock(S)["S"], p["X4"]["per_vendor"]["sonnet"]["S"])
print("  seed 11/12 pooled", fmt(Sblock(TS, seeds=(11, 12))["S"]))
# bridge
Tb = T.copy(); spv = Tb.gut_sp_v.fillna(-9).astype(int).values; spg = Tb.gut_sp_gate.fillna(False).astype(bool).values
Tb["sp_ok"] = np.where(spg & (spv != -9), (spv == Tb.goldA.values).astype(float), np.nan); br = Tb[Tb.sp_ok.notna()]
d = summ(contrast((br.sp_ok - br.ok_g).values, br.qcluster.values, (br.klass == "CHECK").values, (br.klass == "HOL").values)[0])
print(f"  bridge S_lp - S_sp {d['pt']:+.2f} 90% [{d['lo90']:+.2f}, {d['hi90']:+.2f}] frozen {p['bridge_terra']['S_logprob_minus_S_stated']}")
sh("Opus S_dose", Sblock(O)["S"], p["opus_ceiling"]["S_dose"]["S"]); bo = Sblock(O); print("    Opus high-low CHECK", fmt(bo["chk"]), "HOL", fmt(bo["hol"]))
print("  Opus low no-thinking share", {k: round(1 - g.low_think.mean(), 4) for k, g in O.groupby("klass")}, "frozen", p["opus_ceiling"]["low_no_thinking_share_by_class"])
sec = X4R["secondary"]
for j, G in (("terra", T), ("sonnet", S), ("opus", O)): sh(f"within-SE S {j}", Sblock(G[G.source == "se"])["S"], sec["within_se_per_vendor"][j])
sh("within-SE pooled Terra+Sonnet", Sblock(TS[TS.source == "se"])["S"], sec["within_se_pooled_terra_sonnet"])
for j, G in (("terra", T), ("sonnet", S)):
    h = G[G.klass == "HOL"]; sh(f"routing 18% {j}", summ(0.18 * wmean((h.ok_g - h.ok_r).values, h.qcluster.values)), sec["routing_per_vendor"][j]["reweighted_18pct"])
# Terra swapped
m1 = T.gut_lp_g.values; m2 = -T.gut_lp_sw_g.values; swok = T.gut_lp_sw_gate.astype(bool).values & np.isfinite(m2)
avg = np.where(swok & np.isfinite(m1), (m1 + m2) / 2, m1); v2 = np.where(avg > 0, 1, np.where(avg < 0, 0, T.gut_lp_v.values))
T["sw_ok"] = (v2 == T.goldA.values).astype(float)
sh("Terra SWAVG - one order", summ(wmean((T.sw_ok - T.ok_g).values, T.qcluster.values)), sec["terra_swapped_order_gut"]["swavg_minus_one_order"])
sh("Terra S with SWAVG gut", Sblock(T.assign(gain=T.ok_r - T.sw_ok))["S"], sec["terra_swapped_order_gut"]["S_with_swavg_gut"])
sat = sum(1 for u in x4 if (rows.get(("terra", u, "gut_lp", 0)) or {}).get("logprobs") and abs(float(next((t[1] for i, t in enumerate(ast.literal_eval(rows[("terra", u, "gut_lp", 0)]["logprobs"]) if isinstance(rows[("terra", u, "gut_lp", 0)]["logprobs"], str) else rows[("terra", u, "gut_lp", 0)]["logprobs"]) if i > 0 and str((ast.literal_eval(rows[("terra", u, "gut_lp", 0)]["logprobs"]) if isinstance(rows[("terra", u, "gut_lp", 0)]["logprobs"], str) else rows[("terra", u, "gut_lp", 0)]["logprobs"])[i - 1][0]).rstrip().endswith(":")), 1))) == 0.0)
print("  Terra gut_lp logprob exactly 0.0 on", sat, "of 700")
# tokens and thinking
print("  Terra reasoning tokens by class", {k: round(g.rsn_nreason.mean(), 1) for k, g in T.groupby("klass")}, "skipped thinking", {k: round((g.rsn_nreason.fillna(0) == 0).mean(), 4) for k, g in T.groupby("klass")})
print("  Sonnet rsn output tokens by class", {k: round(g.rsn_nout.mean(), 1) for k, g in S.groupby("klass")}, "thinking blocks on scored", int(S.rsn_think.sum()), "on all 700", int(Sf.rsn_think.sum()), "on excluded", int(Sf[~Sf.gut_sp_gate.astype(bool)].rsn_think.sum()))
print("  Opus high output tokens by class", {k: round(g.high_nout.mean(), 1) for k, g in O.groupby("klass")})
sh("X4 without truncated reasoned", Sblock(TS[~TS.rsn_trunc.astype(bool)])["S"], sec["without_truncated_reasoned"])
# noise floor
nz = sorted(I[I.x4_noise].uid); res = {}
for j, reads in (("terra", ["gut_lp", "gut_sp", "rsn"]), ("sonnet", ["gut_sp", "rsn"]), ("opus", ["low", "high"])):
    b0 = frame(j, reads, 0, nz)
    for s_ in (1, 2):
        b1 = frame(j, reads, s_, nz)
        for rd in reads: res[f"{j}|{rd}|{s_}"] = round(float((b0[rd + "_v"].values == b1[rd + "_v"].values).mean()), 3)
print("  noise floor", res)
mods = {}
for (j, u, rd, s_), r in rows.items(): mods.setdefault(j, set()).add(r.get("model"))
print("  returned models", {k: sorted(map(str, v)) for k, v in mods.items()})
print("  list cost (all rows incl. pilot) ", {j: round(sum(num(r.get("cost")) for (jj, *_), r in rows.items() if jj == j and np.isfinite(num(r.get("cost")))), 2) for j in ("terra", "sonnet", "opus")})
# ANA post hoc rows
keep = set(S.uid); Tk = T[T.uid.isin(keep)]
print("  POSTHOC Terra on Sonnet's kept", len(Tk), fmt(Sblock(Tk)["S"]), "| pooled common", fmt(Sblock(pd.concat([Tk, S]))["S"]))
G = Sf[Sf.gut_sp_err.eq(False) & Sf.rsn_err.eq(False)].copy(); gt = G.gut_sp_gate.astype(bool).values; y = G.goldA.values
gv = G.gut_sp_v.astype(int).values; rv = G.rsn_v.astype(int).values; okg = np.where(gt, gv == y, False).astype(float); rv = np.where(rv == -1, np.where(gt, gv, -1), rv)
G["gain"] = (rv == y).astype(float) - okg; print("  POSTHOC Sonnet failures as gut wrong", fmt(Sblock(G)["S"]))
# extra: Terra on SmallMath alone, Terra on SE CHECK, Sonnet gate-pass on SE CHECK site classes
print("  Terra gain SmallMath", fmt(summ(wmean(T[T.source == "sm"].gain.values, T[T.source == "sm"].qcluster.values))), "SE CHECK", fmt(summ(wmean(T[(T.source == "se") & (T.klass == "CHECK")].gain.values, T[(T.source == "se") & (T.klass == "CHECK")].qcluster.values))))
# what Sonnet's excluded SE CHECK items look like for Terra: gut and reasoned accuracy
ex = set(fail.uid); Te = T[T.uid.isin(ex) & (T.source == "se")]; Tn = T[~T.uid.isin(ex) & (T.source == "se") & (T.klass == "CHECK")]
print(f"  Terra on Sonnet-excluded SE items: n {len(Te)} gut {100*Te.ok_g.mean():.1f} rsn {100*Te.ok_r.mean():.1f}; on kept SE CHECK: gut {100*Tn.ok_g.mean():.1f} rsn {100*Tn.ok_r.mean():.1f}")
TS.to_parquet(f"{P}/audit_work/x4_mine.parquet")
