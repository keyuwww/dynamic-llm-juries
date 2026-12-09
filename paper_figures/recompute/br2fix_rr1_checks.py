# BR2FIX copy (Nov 30, 2026), post hoc, saved data only, $0. Run from interp_oct17 with ../.venv/bin/python -W ignore. Output: same name .txt, identical to the reviewer original in review/audit_work/.
"""BR2RR1 post hoc checks, $0, saved data only. Run from interp_oct17/.
1. G06: Claude 1 vs Claude 2 kappa inside the same bench x subset strata where q36 scored 0.381 (comparator the paper lacks).
2. G06: genre floor on all 881 QA units (JC's agreement() scores 881, not 812).
3. JC mock (regex cues + noise, question text only, no Jev): M1, M2, kappa, bars, read from JC/out_mock (design check only).
"""
import os, sys, json
import numpy as np, pandas as pd
sys.argv = ["x"]
sys.path.insert(0, os.path.abspath("overturn/gutpaper/tests/G06"))
import analysis as A   # chdirs to interp_oct17
Q, meta = A.base()
Qs = Q[~Q.dev].reset_index(drop=True)
lab = A.model_labels(Q, "q36"); X = lab[~Q.dev.values].reset_index(drop=True); ok = X.lab.notna().values
h36 = (X.lab == "HOLISTIC").astype(int).values
st = []
for (bn, sb), G in Qs[ok].groupby(["bench", "subset"]):
    if G.h1.nunique() == 2:
        k36 = A.kappa(h36[G.index], G.h1.values); kc = A.kappa(G.h2.values, G.h1.values)
        st.append((len(G), 0.0 if not np.isfinite(k36) else k36, 0.0 if not np.isfinite(kc) else kc, bn, sb))
w = [s[0] for s in st]
print("strata", len(st), "units", sum(w))
print("within strata n-weighted kappa: q36 vs C1 %.3f, C2 vs C1 %.3f" % (np.average([s[1] for s in st], weights=w), np.average([s[2] for s in st], weights=w)))
# bootstrap the difference over strata units
rng = np.random.default_rng(0); diffs = []
idx_by = [Qs[ok].groupby(["bench", "subset"]).get_group((s[3], s[4])).index.values for s in st]
for b in range(1000):
    ks36, ksc, ws = [], [], []
    for ix in idx_by:
        j = rng.choice(ix, len(ix)); y1 = Qs.h1.values[j]
        a = A.kappa(h36[j], y1); c = A.kappa(Qs.h2.values[j], y1)
        ks36.append(0 if not np.isfinite(a) else a); ksc.append(0 if not np.isfinite(c) else c); ws.append(len(ix))
    diffs.append(np.average(ksc, weights=ws) - np.average(ks36, weights=ws))
print("C2 minus q36 within strata: %.3f [%.3f, %.3f] (unit bootstrap within strata, B=1000)" % (np.mean(diffs), *np.percentile(diffs, [2.5, 97.5])))
y1 = Qs.h1.values; y2 = Qs.h2.values
print("812 scored: C1 vs C2 %.3f, genre %.3f, C2 minus genre %.3f" % (A.kappa(y1, y2), A.kappa(Qs.genre, y1), A.kappa(y2, y1) - A.kappa(Qs.genre, y1)))
print("881 all QA: genre (out of sample) %.3f, C1 vs C2 %.3f" % (A.kappa(Q.genre, Q.h1), A.kappa(Q.h2, Q.h1)))
M = pd.read_csv("overturn/freshroute/JC/out_mock/mechanism.csv"); print(M[M.test != "M3"][["set", "test", "who", "klass", "gain", "benches"]].to_string())
G = pd.read_csv("overturn/freshroute/JC/out_mock/agreement.csv"); print(G[G.way == "two-way"][["set", "pair", "units", "n", "kappa", "auroc"]].to_string())
S = json.load(open("overturn/freshroute/JC/out_mock/summary.json"))
for s in ("checkroute", "fresh"):
    for p in ("JEV-ROUTE", "NOUL-30"):
        b = S[s]["bars"][p]; print(s, p, "A", b["A"], b["A_ci"], "B", b["B"], b["B_ci"], "saved", b["tokens_saved"], "D_cr" if s == "checkroute" else "D", b.get("D_cr", b.get("D")), b.get("D_cr_ci", b.get("D_ci")))

# 4. Surface floor for kappa: the paper's "= or a digit" rule (HOLISTIC iff neither), on G06's 812 scored units, vs Claude 1.
import glob, re
qt = {}
for f in sorted(glob.glob("overturn/checkroute/data/batches/B*.jsonl")) + ["overturn/checkroute/data/qa_sample.jsonl"]:
    for l in open(f):
        x = json.loads(l); qt.setdefault(x["uid"], x["question"])
rule = np.array([0 if re.search(r"=|\d", qt.get(u, "")) else 1 for u in Qs.uid])
print("'= or a digit' rule vs Claude 1 on 812: kappa %.3f, holistic share rule %.3f, Claude %.3f" % (A.kappa(rule, Qs.h1.values), rule.mean(), Qs.h1.mean()))
bt = A.boot_units(len(Qs), lambda i: A.kappa(rule[i], Qs.h1.values[i])); print("  95%% [%.3f, %.3f]" % tuple(A.ci(bt)))
