"""JAUD3 a04: retest, paraphrase, version check (1.13 vs 1.14), hand-check selection and score, cost and latency, ledger."""
import hashlib, json, os, sys, time
import numpy as np, pandas as pd
sys.path.insert(0, os.path.dirname(__file__))
from common import *  # noqa
from scipy.stats import pearsonr

C, N = jev(); Cr, Nr = jev("_retest"); Cp, Np = jev("_para")
Qq = pd.read_parquet(f"{JC}/data/questions.parquet")
rk, pk = Qq[Qq.retest].qkey.tolist(), Qq[Qq.para].qkey.tolist()
one = np.ones((1, 1))
def cmp(a, b, pa, pb, keys, name):
    a = a.reindex(keys); b = b.reindex(keys); ok = a.notna() & b.notna()
    for way, x, y in (("three", a[ok].values, b[ok].values), ("two", two(a[ok]), two(b[ok]))):
        po, k = kappa(x, y, np.ones((1, int(ok.sum())))); print(f"  {name} {way}-way n {int(ok.sum())} agree {100 * po[0]:.1f} kappa {k[0]:.3f}")
    pa = pa.reindex(keys); pb = pb.reindex(keys); print(f"  {name} p_check r {pearsonr(pa, pb)[0]:.4f} identical p_check {(pa == pb).mean():.3f}")
    return a[ok] != b[ok]
L, P = C.set_index("qkey").mylabel, N.set_index("qkey").p_check
cmp(L, Cr.set_index("qkey").mylabel, P, Nr.set_index("qkey").p_check, rk, "retest")
print("  retest byte-identical probs:", bool((C.set_index("qkey").probs.reindex(rk).map(json.dumps) == Cr.set_index("qkey").probs.reindex(rk).map(json.dumps)).all()))
print(f"  latency p50 main choice {C.latency.median():.3f} retest choice {Cr.latency.median():.3f}; main noul {N.latency.median():.3f} retest noul {Nr.latency.median():.3f}")
fl = cmp(L, Cp.set_index("qkey").mylabel, P, Np.set_index("qkey").p_check, pk, "paraphrase")
cmp(L, Cr.set_index("qkey").mylabel, P, Nr.set_index("qkey").p_check, pk, "retest on the 100")
flips = fl[fl].index.tolist(); print("  paraphrase flips", len(flips), [(L[k], Cp.set_index('qkey').mylabel[k]) for k in flips])
PF = pd.read_csv(f"{JC}/out/para_flips.csv"); print("  para_flips.csv rows", len(PF), "same set:", set(PF.qkey) == set(flips))

# version check: 1.13 partial cache vs 1.14
V = pd.DataFrame(jsonl(f"{JC}/jev_v113/choice.jsonl")); VN = pd.DataFrame(jsonl(f"{JC}/jev_v113/noul.jsonl"))
VP = pd.DataFrame(list(V.probs))[CLS]; V["lab"] = [CLS[int(np.argmax(r))] for r in VP.values]; V = V.set_index("qkey")
ks = [k for k in V.index if k in L.index]
a, b = V.lab.reindex(ks).values, L.reindex(ks).values; q = np.array(ks); W = CB(q).roww()
for way, x, y in (("three", a, b), ("two", two(a), two(b))):
    po, k = kappa(np.asarray(x), np.asarray(y), W); print(f"  v113 vs v114 {way}-way n {len(ks)} agree {f(ci(po), 1, False)} kappa {f(ci(k, 1), 2, False)}")
ph13 = VP.set_index(V.index).HOLISTIC.reindex(ks); ph14 = C.set_index("qkey").p_HOLISTIC.reindex(ks)
print(f"  P(HOLISTIC) r {pearsonr(ph13, ph14)[0]:.3f}; identical probs share {np.mean([V.probs[k] == C.set_index('qkey').probs[k] for k in ks]):.3f}"
      f"; HOLISTIC count 1.13 {int((a == 'HOLISTIC').sum())} 1.14 {int((b == 'HOLISTIC').sum())}")
vn = VN.set_index("qkey").p_check; kk = [k for k in vn.index if k in P.index]
print(f"  noul 1.13 vs 1.14 n {len(kk)} r {pearsonr(vn[kk], P[kk])[0]:.3f} mean abs diff {np.mean(np.abs(vn[kk] - P[kk])):.3f}")

# hand check: own selection from labels
S_all, D, C2, N2, CL, UQ = frames()
rows = []
for k in ("checkroute", "fresh"):
    S = S_all[k]; U = S.drop_duplicates(["bench", "uid"]); U = U[two(U.jev) != two(U.claude)].copy()
    U["h"] = [hashlib.sha256(f"BRIEF45:HC:{u}".encode()).hexdigest() for u in U.uid]
    rows.append(U.sort_values("h").groupby("bench").head(5).assign(set=k)[["set", "bench", "uid", "jev", "claude", "h"]])
H = pd.concat(rows); KEY = pd.read_csv(f"{JC}/out/handcheck_key.csv")
print("hand check: own selection", len(H), "per set", H.groupby("set").size().to_dict(), "equals handcheck_key uids:",
      set(zip(H.bench, H.uid)) == set(zip(KEY.bench, KEY.uid)))
RD = pd.read_csv(f"{JC}/out/handcheck_reader.csv"); print("reader file rows", len(RD), "columns", list(RD.columns))
H["hc_id"] = "hc" + H.h.str[:10]; H = H.merge(RD[["hc_id", "label"]], on="hc_id", how="left")
H["r2"] = two(H.label.fillna("").str.upper()); H["mj"] = H.r2 == two(H.jev); H["mc"] = H.r2 == two(H.claude)
print(f"  read {H.label.notna().sum()} sides with Jev {int(H.mj.sum())} Claude {int(H.mc.sum())}; by set",
      H.groupby("set")[["mj", "mc"]].sum().astype(int).to_dict())
H["dir"] = np.where(two(H.jev) == "HOLISTIC", "jev HOL, claude not", "jev not, claude HOL")
print("  by direction", H.groupby("dir").agg(n=("mj", "size"), jev=("mj", "sum")).to_dict())
blind = pd.read_csv(f"{JC}/out/handcheck_blind.csv"); print("  blind packet columns", list(blind.columns))

# cost and latency
print("cost")
for nm, D_ in (("choice main", C), ("noul main", N), ("choice retest", Cr), ("noul retest", Nr), ("choice para", Cp), ("noul para", Np)):
    lat = D_.latency.astype(float)
    print(f"  {nm:14s} calls {len(D_)} tokens {int(D_.in_tok.sum())} usd@0.042 {D_.in_tok.sum() * PJEV:.4f} per1k q {1000 * D_.in_tok.mean() * PJEV:.4f}"
          f" p50 {lat.quantile(.5):.3f} p95 {lat.quantile(.95):.3f} models {sorted(set(D_.jev_model))}")
tot = sum(int(d.in_tok.sum()) for d in (C, N, Cr, Nr, Cp, Np)); print(f"  all main+retest+para tokens {tot} @0.042 {tot * PJEV:.4f} @0.05 {tot * 0.05e-6:.4f}")
Pi = pd.DataFrame(jsonl(f"{JC}/jev/choice.jsonl")); pil = Qq[Qq.pilot].qkey
print("  pilot labels (1.14):", C.set_index("qkey").mylabel.reindex(pil).value_counts().to_dict())
LG = [json.loads(l) for l in open("ledger/log.jsonl") if l.strip()]; px = [x for x in LG if x.get("provider") == "proxy" and x.get("team") == "JCRUN"]
print(f"  ledger proxy/JCRUN entries {len(px)} sum {sum(x['cost'] for x in px):.6f} first {time.strftime('%H:%M:%S', time.localtime(min(x['t'] for x in px)))}"
      f" last {time.strftime('%H:%M:%S', time.localtime(max(x['t'] for x in px)))}")
print("  expected calls: pilot 80 + full 2*7868 + retest 400 + para 200 =", 80 + 2 * 7868 + 400 + 200)
