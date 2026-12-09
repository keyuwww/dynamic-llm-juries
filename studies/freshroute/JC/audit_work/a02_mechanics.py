"""JAUD: recompute every mechanics number in RESULTS.md from the raw caches, the question tables and the ledger log.
Reads no reads, gold, verdicts or Claude labels: no Jev label is joined to any outcome."""
import hashlib, json, os
import numpy as np, pandas as pd
os.chdir(os.path.expanduser("~/Downloads/llm-juries-research/interp_oct17"))
JC = "overturn/freshroute/JC"
def raw(p): return [json.loads(l) for l in open(p) if l.strip()]
C0, N0 = raw(f"{JC}/jev/choice.jsonl"), raw(f"{JC}/jev/noul.jsonl")
C, N = pd.DataFrame(C0), pd.DataFrame(N0)
print("choice lines", len(C), "distinct qkeys", C.qkey.nunique(), "| noul lines", len(N), "distinct", N.qkey.nunique())
print("served", sorted(set(C.jev_model)), sorted(set(N.jev_model)), "via", sorted(set(C.via)), sorted(set(N.via)))
print("t range choice", C.t.min(), C.t.max(), "| noul", N.t.min(), N.t.max())
Q = pd.read_parquet(f"{JC}/data/questions.parquet"); M = pd.read_parquet(f"{JC}/data/qmap.parquet")
qset = M.drop_duplicates("qkey").set_index("qkey")["set"]
print("questions", len(Q), Q.qkey.map(qset).value_counts().to_dict())
print("choice by set", C.qkey.map(qset).value_counts().to_dict(), "unknown qkeys", int(~C.qkey.isin(Q.qkey).sum() if False else (~C.qkey.isin(Q.qkey)).sum()))
# labels and probabilities
P = pd.DataFrame(list(C.probs)); s = P.sum(1)
am = P[["REASONING", "HOLISTIC", "MIXED"]].idxmax(1)
print("label == argmax", bool((am == C.label).all()), "| probs sum within 0.01:", bool(((s - 1).abs() <= 0.01).all()), "sum range", s.min(), s.max())
vc = C.label.value_counts(); print("labels", vc.to_dict(), (vc / len(C)).round(4).to_dict())
print("choice latency p50 p95", np.percentile(C.latency, [50, 95]).round(4).tolist(), "in_tok mean", round(C.in_tok.mean(), 1), "total", int(C.in_tok.sum()))
print("noul latency p50 p95", np.percentile(N.latency, [50, 95]).round(4).tolist(), "in_tok mean", round(N.in_tok.mean(), 1), "total", int(N.in_tok.sum()))
print("p_check range", N.p_check.min(), N.p_check.max())
# pilot
pil = set(Q[Q.pilot].qkey); Cp, Np = C[C.qkey.isin(pil)], N[N.qkey.isin(pil)]
print("pilot n", len(pil), "choice answered", len(Cp), "noul answered", len(Np), "noul qkeys == pilot", set(N.qkey) == pil)
print("pilot labels", Cp.label.value_counts().to_dict())
print("pilot choice lat p50 p95", np.percentile(Cp.latency, [50, 95]).round(4).tolist(), "tok mean", round(Cp.in_tok.mean(), 1),
      "| noul lat", np.percentile(Np.latency, [50, 95]).round(4).tolist(), "tok mean", round(Np.in_tok.mean(), 1))
proj = 7908 * (Cp.in_tok.mean() + Np.in_tok.mean()); print("projected full", round(proj * 0.05e-6, 4), "at $0.05;", round(proj * 0.042e-6, 4), "at $0.042")
# pilot selection rule: checkroute dev only, round-robin over 14 benches by smallest sha256("BRIEF45:pilot:"+qkey)
h = lambda tag, k: hashlib.sha256(f"BRIEF45:{tag}:{k}".encode()).hexdigest()
Mc = M[M.set == "checkroute"]
print("roles values", M.roles.astype(str).value_counts().head(6).to_dict())
# position coverage in file order
pos = Q.reset_index(drop=True).qkey.reset_index().set_index("qkey")["index"]
ans = np.sort(pos[C.qkey].values); print("answered max position", int(ans.max()) + 1, "gaps inside prefix", int(ans.max() + 1 - len(ans)))
first_gap = int(np.nonzero(np.arange(len(ans)) != ans)[0][0]) if (np.arange(len(ans)) != ans).any() else None
print("contiguous prefix answered up to position", first_gap)
# coverage by bench (question level) for answered vs all
qb = M.drop_duplicates("qkey").set_index("qkey")["bench"]; cov = (C.qkey.map(qb).value_counts() / Q.qkey.map(qb).value_counts()).round(3)
print("share answered by bench", cov.sort_values().to_dict())
# ledger
L = pd.DataFrame(raw("ledger/log.jsonl")); L = L[(L.provider == "openrouter") & (L.team == "JCRUN")]
print("ledger JCRUN entries", len(L), "sum", round(L.cost.sum(), 5), "notes", L.note.str[:30].value_counts().to_dict())
tot = json.load(open("ledger/totals.json")); print("totals openrouter", tot.get("openrouter"))
lt = L.cost.sum() / 0.05e-6; print("ledger-implied tokens", int(lt))
print("cached tokens (choice+noul)", int(C.in_tok.sum() + N.in_tok.sum()), "| uncached charged tokens", int(lt - C.in_tok.sum() - N.in_tok.sum()))
for tokens, lab in ((C.in_tok.sum(), "choice cache only"), (lt, "all ledger-charged")):
    print(f"implied price from $0.1158 over {lab}: {0.1158 / tokens * 1e6:.4f} per 1M")
# remaining work: tokens of unanswered questions predicted from a per-character fit on answered Choice calls
qc = Q.set_index("qkey").text.str.len(); C["nc"] = C.qkey.map(qc)
b, a0 = np.polyfit(C.nc, C.in_tok, 1); r2 = np.corrcoef(C.nc, C.in_tok)[0, 1] ** 2
pq = Np.merge(Cp[["qkey", "in_tok"]], on="qkey", suffixes=("_n", "_c")); off = (pq.in_tok_c - pq.in_tok_n).median()
print(f"choice tok = {a0:.1f} + {b:.4f} x chars (r2 {r2:.3f}); choice minus noul offset median {off}, range {(pq.in_tok_c - pq.in_tok_n).min()} to {(pq.in_tok_c - pq.in_tok_n).max()}")
pred = lambda nc: a0 + b * nc
unC = Q[~Q.qkey.isin(C.qkey)]; unN = Q[~Q.qkey.isin(N.qkey)]; ret = Q[Q.retest]
Ppara = pd.read_parquet(f"{JC}/data/paraphrase.parquet")
tc = pred(unC.text.str.len()).sum(); tn = (pred(unN.text.str.len()) - off).sum()
tr = (2 * pred(ret.text.str.len()) - off).sum(); tp = (2 * pred(Ppara.text.str.len()) - off).sum()
print("remaining calls: choice", len(unC), "noul", len(unN), "retest", 2 * len(ret), "para", 2 * len(Ppara))
tt = tc + tn + tr + tp
print(f"remaining tokens M: choice {tc/1e6:.2f} noul {tn/1e6:.2f} retest {tr/1e6:.2f} para {tp/1e6:.2f} total {tt/1e6:.2f}; usd at 0.042 {tt*0.042e-6:.3f}, at 0.05 {tt*0.05e-6:.3f}")
print("lost pilot calls cost at 733 tok x 16 x $0.05/1M", round(16 * 733 * 0.05e-6, 5))
print("ledger after finishing at 0.05", round(L.cost.sum() + tt * 0.05e-6, 3), "of $2 cap")
