"""BR1RR1 post hoc checks on saved Track R frames ($0). Run from interp_oct17:
../.venv/bin/python -W ignore ../paper/v2/recompute/br1fix_checks.py"""
import sys, os, numpy as np, pandas as pd
sys.path.insert(0, "overturn/freshroute/R/analysis"); import frozen as F  # chdirs to ROOT
from sklearn.metrics import roc_auc_score
L = F.read_labels(); T = F.frame(L)
T["marg"] = np.abs(T.g - T.thr); T["gut_err"] = (T.tuned != T.gold).astype(int)
T["fix"] = ((T.r_ == T.gold) & (T.tuned != T.gold)).astype(int); T["brk"] = ((T.r_ != T.gold) & (T.tuned == T.gold)).astype(int)
T["net"] = T.fix - T.brk
rng = np.random.default_rng(0)
def boot_auc(y, s, q, B=1000):
    uq = np.unique(q); idx = {u: np.where(q == u)[0] for u in uq}; out = []
    for _ in range(B):
        ii = np.concatenate([idx[u] for u in rng.choice(uq, len(uq))])
        if len(set(y[ii])) > 1: out.append(roc_auc_score(y[ii], s[ii]))
    return np.percentile(out, [2.5, 97.5])
print("rows by source/juror:", T.groupby(["source", "juror"]).size().to_dict())
for name, S in [("C1 gpt-oss (both)", T[T.source == "C1"]), ("C3 gpt-5.4-mini", T[T.juror.str.contains("5.4|mini", regex=True)])]:
    if not len(S): print(name, "no rows"); continue
    S = S[np.isfinite(S.g)]
    y, s, q = S.gut_err.values, -S.marg.values, S.qcluster.values
    a = roc_auc_score(y, s); lo, hi = boot_auc(y, s, q)
    print(f"{name}: n={len(S)} gut err rate {y.mean():.3f}; AUROC(low margin -> gut error) {a:.3f} [{lo:.3f}, {hi:.3f}]")
    # net gain of thinking by margin quintile within cell
    S = S.copy(); S["qn"] = S.groupby("rcell").marg.transform(lambda m: pd.qcut(m.rank(method="first"), 5, labels=False))
    g = S.groupby("qn").agg(n=("net", "size"), gut_err=("gut_err", "mean"), fix=("fix", "mean"), brk=("brk", "mean"), net=("net", "mean"))
    print((g * [1, 100, 100, 100, 100]).round(1).to_string())
    for k in ("REASONING", "HOLISTIC"):
        Z = S[S.klass == k]
        if Z.gut_err.nunique() > 1:
            print(f"  {k}: n={len(Z)} AUROC {roc_auc_score(Z.gut_err, -Z.marg):.3f}; net gain lowest-margin quintile {100*Z[Z.qn==0].net.mean():.1f}, highest {100*Z[Z.qn==4].net.mean():.1f}")

print("\n== tokens per call by margin quintile, and escalation vs random at matched token share (within cell, expected value) ==")
def esc_vs_rand(S, share, B=1000):
    """Within each rcell: think on lowest-margin calls until the cell's token share first reaches `share`. Random: think on each
    call with prob p chosen so expected token share equals the escalation's realised share in that cell. Returns points diff."""
    parts = []
    for c, Z in S.groupby("rcell"):
        Z = Z.sort_values(["marg", "uid"]); cum = Z.tok.cumsum() / max(Z.tok.sum(), 1e-9)
        think = (cum.shift(fill_value=0) < share).astype(float).values
        s_real = (Z.tok.values * think).sum() / max(Z.tok.sum(), 1e-9)
        ok_esc = np.where(think == 1, Z["ok_ALWAYS-R"], Z["ok_TUNED-GUT"])
        ok_rnd = s_real * Z["ok_ALWAYS-R"].values + (1 - s_real) * Z["ok_TUNED-GUT"].values
        parts.append(pd.DataFrame(dict(d=ok_esc - ok_rnd, q=Z.qcluster.values, think=think, tok=Z.tok.values)))
    P = pd.concat(parts); d, q = P.d.values, P.q.values
    uq = np.unique(q); idx = {u: np.where(q == u)[0] for u in uq}
    bs = [d[np.concatenate([idx[u] for u in rng.choice(uq, len(uq))])].mean() for _ in range(B)]
    return 100 * d.mean(), np.percentile(bs, 2.5) * 100, np.percentile(bs, 97.5) * 100, 100 * P.think.mean()
for name, S in [("C1 gpt-oss", T[T.source == "C1"]), ("C3 gpt-5.4-mini", T[T.source == "C3"])]:
    S = S[np.isfinite(S.g)].copy()
    S["qn"] = S.groupby("rcell").marg.transform(lambda m: pd.qcut(m.rank(method="first"), 5, labels=False))
    print(name, "mean reasoning tokens by margin quintile:", S.groupby("qn").tok.mean().round(0).to_dict())
    for sh in (0.2, 0.27, 0.5):
        m, lo, hi, calls = esc_vs_rand(S, sh)
        print(f"  token share {sh:.2f}: escalation minus random {m:+.2f} [{lo:+.2f}, {hi:+.2f}], calls thought on {calls:.1f}%")
    # per-call matched: think on lowest-margin share of CALLS vs random share of calls
    for sh in (0.2, 0.5):
        d = []
        for c, Z in S.groupby("rcell"):
            Z = Z.sort_values(["marg", "uid"]); k = int(round(sh * len(Z))); th = np.zeros(len(Z)); th[:k] = 1
            d.append(np.where(th == 1, Z["ok_ALWAYS-R"], Z["ok_TUNED-GUT"]) - (k/len(Z) * Z["ok_ALWAYS-R"].values + (1-k/len(Z)) * Z["ok_TUNED-GUT"].values))
        print(f"  call share {sh:.2f}: escalation minus random {100*np.concatenate(d).mean():+.2f} (point)")

print("\n== C1: always-low minus a within-cell escalation at C1's per-judge budgets (post hoc) ==")
S = T[(T.source == "C1") & np.isfinite(T.g) & T.r_low.notna()].copy(); S["ok_low"] = (S.r_low.astype(int) == S.gold).astype(float)
for j, G in S.groupby("juror"):
    share = G.low_tokens.sum() / G.tok.sum()
    parts = []
    for c, Z in G.groupby("rcell"):
        Z = Z.sort_values(["marg", "uid"]); cum = Z.tok.cumsum() / max(Z.tok.sum(), 1e-9)
        think = (cum.shift(fill_value=0) < share).values
        parts.append(pd.DataFrame(dict(d=Z.ok_low.values - np.where(think, Z["ok_ALWAYS-R"], Z["ok_TUNED-GUT"]), q=Z.qcluster.values)))
    P = pd.concat(parts); d, q = P.d.values, P.q.values; uq = np.unique(q); idx = {u: np.where(q == u)[0] for u in uq}
    bs = [d[np.concatenate([idx[u] for u in rng.choice(uq, len(uq))])].mean() for _ in range(1000)]
    print(f"  {j}: low token share {share:.3f}; low minus within-cell escalation {100*d.mean():+.2f} [{100*np.percentile(bs,2.5):+.2f}, {100*np.percentile(bs,97.5):+.2f}]")
