# BR2FIX copy (Nov 30, 2026), post hoc, saved data only, $0. Run from interp_oct17 with ../.venv/bin/python -W ignore. Output: same name .txt, identical to the reviewer original in review/audit_work/.
"""BR2RN extra: interval on gpt-5.4-mini escalation minus random at matched CALLS (App B prints 'about 2 points per call', no interval),
and C1 within-cell escalation accuracy at C1's per-judge budgets vs the frozen gate (70.7). Own code, seed 9091, B = 2,000."""
import runpy, numpy as np, pandas as pd, io, contextlib
with contextlib.redirect_stdout(io.StringIO()):
    g = runpy.run_path("../paper/v2/recompute/br2fix_rn_recompute.py")
T, boot_mean, esc_policy = g["T"], g["boot_mean"], g["esc_policy"]
S = T[(T.source == "C3") & np.isfinite(T.g)].copy().reset_index(drop=True)
for share in (0.20, 0.50):
    d = np.zeros(len(S))
    for _, Z in S.groupby("cellk"):
        Z = Z.sort_values(["m", "uid"]); k = int(round(share * len(Z))); th = np.r_[np.ones(k), np.zeros(len(Z) - k)]
        d[Z.index.values] = np.where(th == 1, Z.okR, Z.okG) - (k / len(Z) * Z.okR.values + (1 - k / len(Z)) * Z.okG.values)
    print(f"gpt-5.4-mini matched calls {share:.2f}: %+.2f [%+.2f, %+.2f]" % boot_mean(d, S.qcluster.values))
C1 = T[(T.source == "C1") & np.isfinite(T.g) & T.r_low.notna()].copy()
acc = []
for j, G in C1.groupby("juror"):
    share = G.low_tokens.sum() / G.tk.sum()
    for _, Z in G.groupby("cellk"):
        ix, th, s = esc_policy(Z, share); acc.append(np.where(th == 1, G.loc[ix, "okR"], G.loc[ix, "okG"]))
print(f"C1 within-cell escalation accuracy at per-judge low-effort budgets: {100*np.concatenate(acc).mean():.1f} (frozen gate 70.7, low 77.9)")
