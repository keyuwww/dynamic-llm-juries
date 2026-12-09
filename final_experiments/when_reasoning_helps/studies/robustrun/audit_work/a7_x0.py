"""AUD: recompute X0's judge x era DiD and gpt-oss on WPB from the saved checkroute frame (the saved analysis's own frame, which
predates BRIEF46), with own era flags (from X0/date_tags.parquet, checked against C2's dates by eye) and own cluster bootstrap."""
import os, sys, numpy as np, pandas as pd
ROOT = "/Users/isaac.chang/Downloads/llm-juries-research/interp_oct17"; os.chdir(ROOT)
sys.path.insert(0, "overturn/checkroute/analysis"); import frozen as F
T = F.frame(F.read_labels()); T["gain"] = T["ok_ALWAYS-R"] - T["ok_TUNED-GUT"]; T["H"] = T.klass == "HOLISTIC"
tags = pd.read_parquet("overturn/robustrun/X0/date_tags.parquet").drop_duplicates("uid")
T = T.merge(tags[["uid", "bench_public", "q_public"]], on="uid", how="left")
J = T[T.juror.isin(["oss20", "oss120", "q36"])].copy(); J["o"] = J.juror != "q36"
print("rows", len(J), "missing dates", int(J.bench_public.isna().sum()))
def did_draws(D, col, B=2000, seed=0):
    qs, inv = np.unique(D.qcluster.values, return_inverse=True); rng = np.random.default_rng(seed)
    cells = [((D.o == o) & (D[col] == p)).values for o in (True, False) for p in (True, False)]; g = D.gain.values
    def st(w): m = [np.sum(w * c * g) / np.sum(w * c) for c in cells]; return (m[0] - m[1]) - (m[2] - m[3])
    out = [st(np.ones(len(D)))]
    for _ in range(B): wq = np.bincount(rng.choice(len(qs), len(qs)), minlength=len(qs)); out.append(st(wq[inv]))
    o = np.array(out); return 100 * o[0], 100 * np.percentile(o[1:], 2.5), 100 * np.percentile(o[1:], 97.5)
J["post_bench"] = J.bench_public > "2024-06"; J["post_q"] = J.q_public > "2024-06"
for col in ("post_bench", "post_q"):
    for h in (False, True):
        D = J[J.H == h]; print(col, "HOL" if h else "CHECK", "DiD %+.1f [%+.1f, %+.1f]" % did_draws(D, col))
D = J[(J.bench == "writingprefbench") & J.H & J.o]
qs, inv = np.unique(D.qcluster.values, return_inverse=True); rng = np.random.default_rng(0); g = D.gain.values
bs = [np.sum(np.bincount(rng.choice(len(qs), len(qs)), minlength=len(qs))[inv] * g) / np.sum(np.bincount(rng.choice(len(qs), len(qs)), minlength=len(qs))[inv]) for _ in range(1)]
W = np.array([np.bincount(rng.choice(len(qs), len(qs)), minlength=len(qs))[inv] for _ in range(2000)])
print("gpt-oss WPB HOL gain rows %d clusters %d: %+.1f [%+.1f, %+.1f]" % (len(D), len(qs), 100 * g.mean(), *np.percentile(100 * (W * g).sum(1) / W.sum(1), [2.5, 97.5])))
