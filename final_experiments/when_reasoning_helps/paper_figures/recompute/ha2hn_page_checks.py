"""HA2HN page review, round 2 (Nov 30, 2026): independent recompute of the numbers that are new on
overturn/wrhpage/stage4/page/findings.py since round 1 (HA1FIX). $0, saved data only, post hoc.
Own code: sklearn logistic cut-off per calibration cell, own question-cluster bootstrap (B = 2,000, seed 4848).
Does not import steer_checks.py, sr1fix_checks.py, build_stage4_gutcheck.py, ha1hn_page_checks.py or JC/code/analyze.py.
One exception, marked EXACT: the card C point is recomputed with gutaxes/A's own frozen router (points only, nothing written),
because the question there is only whether a 2-decimal source double-rounds.
Run from interp_oct17:  ../.venv/bin/python -W ignore ../paper/v2/recompute/ha2hn_page_checks.py > ../paper/v2/recompute/ha2hn_page_checks.txt
"""
import glob, json, os, sys
import numpy as np, pandas as pd
from sklearn.linear_model import LogisticRegression

B, SEED = 2000, 4848
rng = np.random.default_rng(SEED)


def cut_of(g, y):
    g = np.asarray(g, float); y = np.asarray(y, int); ok = np.isfinite(g); g, y = g[ok], y[ok]
    if len(set(y)) < 2: return 0.0
    m = LogisticRegression(C=1.0, tol=1e-10, max_iter=1000).fit(g[:, None], y); b, a = m.coef_[0, 0], m.intercept_[0]
    return -a / b if b > 0 else 0.0


def first_labels(pattern):
    out = {}
    for f in sorted(glob.glob(pattern)):
        for line in open(f):
            try: x = json.loads(line)
            except Exception: continue
            lab = str(x.get("label", "")).strip().upper()
            if lab in ("REASONING", "HOLISTIC", "MIXED") and x.get("uid") and x["uid"] not in out: out[x["uid"]] = lab
    return out


def W_of(q):
    u, inv = np.unique(np.asarray(q).astype(str), return_inverse=True)
    return rng.multinomial(len(u), np.full(len(u), 1 / len(u)), size=B)[:, inv].astype(float)


def ratio_ci(num, den, q):
    """sum(num)/sum(den) with a question-cluster bootstrap, in %."""
    num = np.asarray(num, float); den = np.asarray(den, float); W = W_of(q)
    d = (W @ num) / (W @ den)
    return 100 * num.sum() / den.sum(), 100 * np.percentile(d, 2.5), 100 * np.percentile(d, 97.5)


def mean_ci(x, q):
    x = np.asarray(x, float); W = W_of(q); d = (W @ x) / W.sum(1)
    return 100 * x.mean(), 100 * np.percentile(d, 2.5), 100 * np.percentile(d, 97.5)


def diff2_ci(num_a, den_a, num_b, den_b, q):
    """ratio a minus ratio b, same bootstrap draws, in points."""
    W = W_of(q); f = lambda w: (w @ num_a) / (w @ den_a) - (w @ num_b) / (w @ den_b)  # noqa: E731
    d = f(W); return 100 * f(np.ones(len(num_a))), 100 * np.percentile(d, 2.5), 100 * np.percentile(d, 97.5)


f3 = lambda t: f"{t[0]:+.2f} [{t[1]:+.2f}, {t[2]:+.2f}]"  # noqa: E731


def frame(R, keys, labs):
    cal = R[R.split == "cal"]; cuts = {k: cut_of(s.g, s.gold) for k, s in cal.groupby(keys)}
    T = R[(R.split == "test") & R.r.notna()].copy().reset_index(drop=True)
    T["cut"] = [cuts.get(k, 0.0) for k in zip(*[T[c] for c in keys])]
    T["tg"] = np.where(np.isfinite(T.g), (T.g > T.cut).astype(int), 0)
    T["okT"] = (T.tg == T.gold).astype(int); T["okR"] = (T.r.astype(int) == T.gold).astype(int)
    T["lab"] = T.uid.map(labs); T["hol"] = T.lab.eq("HOLISTIC")
    T["tok"] = T.rsn_tokens.fillna(0).astype(float)
    return T


def rates(T, tag):
    print(f"\n{tag}: fix rate = fixed / wrong tuned-gut verdicts, break rate = broken / right ones (question-cluster 95%)")
    out = {}
    for k, m in (("checkable", ~T.hol), ("holistic", T.hol)):
        S = T[m]; q = S.qcluster.values
        wrong = (S.okT == 0).astype(int).values; right = 1 - wrong
        fix = ((S.okT == 0) & (S.okR == 1)).astype(int).values; brk = ((S.okT == 1) & (S.okR == 0)).astype(int).values
        out[k] = (fix, wrong, brk, right)
        print(f"  {k:9s} calls {len(S):5d}  fix {fix.sum():4d} of {wrong.sum():4d} {f3(ratio_ci(fix, wrong, q))}"
              f"  break {brk.sum():4d} of {right.sum():5d} {f3(ratio_ci(brk, right, q))}  net {f3(mean_ci(S.okR - S.okT, q))}")
    # checkable fix rate minus holistic fix rate, one bootstrap over all calls
    a = np.where(~T.hol, 1, 0); fx_ = ((T.okT == 0) & (T.okR == 1)).astype(int).values; wr = (T.okT == 0).astype(int).values
    print(f"  fix-rate gap checkable minus holistic {f3(diff2_ci(fx_ * a, wr * a, fx_ * (1 - a), wr * (1 - a), T.qcluster.values))}")
    return out


print("HA2HN independent recompute of the round 2 page numbers (post hoc)")

# ------------------------------------------------------------------ new calls (Track R)
R = pd.read_parquet("overturn/freshroute/R/reads.parquet"); R = R[R.in_primary].copy()
labN = first_labels("overturn/freshroute/R/labels/B*.jsonl")
T = frame(R, ["source", "juror", "bench"], labN)
print(f"\nNEW: {len(T)} test calls, jurors {T.juror.value_counts().to_dict()}")
rates(T, "NEW, all six")
rates(T[T.bench != "sciarena"], "NEW, without SciArena")
H = T[T.hol & (T.okT == 0)]
print(f"  holistic gut errors on SciArena: {int((H.bench == 'sciarena').sum())} of {len(H)} ({100 * (H.bench == 'sciarena').mean():.1f}%)")
print(f"  holistic gut errors by benchmark: {H.bench.value_counts().to_dict()}")
print(f"  gpt-5.4-mini calls (untuned): {int((T.juror == 'gpt-5.4-mini').sum())}")

# ------------------------------------------------------------------ the 14 (checkroute)
D = pd.read_parquet("overturn/checkroute/data/reads_all.parquet"); D = D[D.in_primary].copy(); D["cell"] = D.source + ":" + D.subset
labD = first_labels("overturn/checkroute/labels/B*.jsonl")
E = frame(D, ["juror", "cell"], labD)
print(f"\nDEV: {len(E)} test calls")
rates(E, "THE 14")
for j, S in E.groupby("juror"):
    S = S.copy(); w = (S.okT == 0).astype(int)
    fc = ((S.okT == 0) & (S.okR == 1)).astype(int)
    print(f"  {j:7s} fix rate checkable {100 * fc[~S.hol].sum() / w[~S.hol].sum():.1f}%  holistic {100 * fc[S.hol].sum() / w[S.hol].sum():.1f}%")


# ------------------------------------------------------------------ routing: Claude and Jev labels, own router
def route(S, skip, tag):
    """ok = tuned gut where skip else reasoned; minus always reasoning, and the share of reasoning tokens skipped."""
    skip = np.asarray(skip, bool); ok = np.where(skip, S.okT, S.okR)
    g = mean_ci(ok - S.okR.values, S.qcluster.values); sv = ratio_ci(S.tok.values * skip, S.tok.values, S.qcluster.values)
    print(f"  {tag:34s} minus always {f3(g)}   tokens skipped {sv[0]:.2f}% [{sv[1]:.1f}, {sv[2]:.1f}]   rows {len(S)}")
    return g, sv


Q = pd.read_parquet("overturn/freshroute/JC/data/qmap.parquet")
def jev_tables(set_):
    C = pd.DataFrame([json.loads(l) for l in open("overturn/freshroute/JC/jev/choice.jsonl") if l.strip()]).drop_duplicates("qkey")
    N = pd.DataFrame([json.loads(l) for l in open("overturn/freshroute/JC/jev/noul.jsonl") if l.strip()]).drop_duplicates("qkey")
    assert set(C.jev_model) == {"jev-1.14.0"} and set(N.jev_model) == {"jev-1.14.0"}
    U = Q[Q.set == set_].drop_duplicates("uid")[["uid", "qkey"]]
    return U.merge(C[["qkey", "label"]], on="qkey").set_index("uid").label, U.merge(N[["qkey", "p_check"]], on="qkey").set_index("uid").p_check


print("\nROUTING (own router: holistic-labelled questions to the tuned gut; NOUL-30 sends p_check <= t30 to the gut)")
for set_, S, Rall in (("checkroute", E, D), ("fresh", T, R)):
    jl, jp = jev_tables(set_)
    S = S.copy(); S["jl"] = S.uid.map(jl); S["jp"] = S.uid.map(jp)
    print(f" {set_}: Jev label coverage {S.jl.notna().mean():.4f}, p_check coverage {S.jp.notna().mean():.4f}")
    route(S, S.hol, "Claude labels holistic")
    route(S, S.jl.eq("HOLISTIC"), "Jev labels holistic")
    # t30 from the 14's calibration rows only (JC PROTOCOL l.82): first p_check where the cumulative token share reaches 30%
    Dc = D[D.split == "cal"].copy(); Dc["jp"] = Dc.uid.map(jev_tables("checkroute")[1]); Dc["tok"] = Dc.rsn_tokens.fillna(0).astype(float)
    Dq = Dc.uid.map(Q[Q.set == "checkroute"].drop_duplicates("uid").set_index("uid").qkey); Dc["qkey"] = Dq
    o = Dc[Dc.jp.notna()].sort_values(["jp", "qkey"], kind="mergesort"); cs = o.tok.cumsum().values / Dc.tok.sum()
    t30 = float(o.jp.values[np.nonzero(cs >= 0.30 - 1e-12)[0][0]])
    route(S, S.jp.le(t30).fillna(False), f"Jev least checkable (t30 = {t30:.2f})")

# ------------------------------------------------------------------ card F and takeaway 03 numbers quoted from files
rt = pd.read_csv("overturn/freshroute/R/out/ana_routing.csv").set_index("group").loc["pooled"]
jr = pd.read_csv("overturn/freshroute/JC/out/routing.csv").set_index(["set", "group"])
print("\nFILES: R ana_routing pooled", {k: rt[k] for k in ("CLAUDE-ROUTE_minus_ALWAYS", "tokens_saved_CLAUDE", "METADATA_minus_ALWAYS", "tokens_saved_METADATA",
                                                           "RANDOM_minus_ALWAYS", "tokens_saved_RANDOM")})
for s in ("checkroute", "fresh"):
    r = jr.loc[(s, "pooled")]
    print(f"FILES: JC routing {s} pooled", {k: r[k] for k in ("JEV-ROUTE_minus_ALWAYS-R", "tokens_saved_JEV-ROUTE", "JEV-ROUTE_minus_RANDOM@JEV",
                                                             "NOUL-30_minus_ALWAYS-R", "tokens_saved_NOUL-30", "CLAUDE-ROUTE_minus_ALWAYS-R", "tokens_saved_CLAUDE-ROUTE")})

# ------------------------------------------------------------------ EXACT: card C point, does 1.05 round to 1.0 or 1.1?
sys.argv = ["x"]; cwd = os.getcwd()
sys.path.insert(0, "overturn/gutaxes/A/code"); import frozen_a as FA  # noqa: E402  (chdir to interp_oct17 on import, writes nothing)
import labels_io  # noqa: E402
Ld, _ = labels_io.read_diff("primary"); TA = FA.with_diff(FA.base(), Ld)
Dv = TA[TA.half == "dev"].reset_index(drop=True); Hh = TA[TA.half == "held"].reset_index(drop=True)
RR = FA.all_routers(Dv, Hh, parts=("C", "D"))
k = int((RR["D"]["ok"] - RR["C"]["ok"]).sum())
print(f"\nEXACT card C: D@30 minus C@30 = {k} of {len(Hh)} rows = {100 * k / len(Hh):.4f} points; saved C {RR['C']['saved']:.4f}, D {RR['D']['saved']:.4f}")
os.chdir(cwd)

# ------------------------------------------------------------------ EXACT: new holistic lower bound -4.05 (bootstrap percentile, 2 decimals)
print("NOTE: card B's holistic lower bound is a bootstrap percentile stored at 2 decimals (-4.05); its Monte Carlo error is larger than"
      " 0.05, so -4.0 vs -4.1 is cosmetic. The page matches the paper (-4.1).")
