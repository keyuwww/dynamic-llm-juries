"""JAUD3 a05: are the near-boundary verdicts seed artefacts? Seeds 0 to 5, B = 2,000, same point estimates."""
import sys, os; sys.path.insert(0, os.path.dirname(__file__))
import numpy as np, common as c
S_all, D, *_ = c.frames(); t30 = c.thr(D, .30)
checks = {"checkroute": [("pooled", "JEV-ROUTE", "RANDOM@JEV", "B: lower > 0?"), ("pooled", "JEV-ROUTE", "CLAUDE-ROUTE", "E: lower >= -0.15?"),
                         ("D-cr", "JEV-ROUTE", "META-MATCHED@JEV", "D-cr: inside [-0.5, 0.5]?"), ("pooled", "NOUL-30", "LENGTH@NOUL", "lower > 0?"),
                         ("pooled", "NOUL-30", "ALWAYS-R", "A: lower >= -1?"), ("no bff", "NOUL-30", "ALWAYS-R", "A no bff: upper < -1 (fails)?"),
                         ("no bff", "JEV-ROUTE", "RANDOM@JEV", "B no bff: lower > 0?")],
          "fresh": [("pooled", "JEV-ROUTE", "ALWAYS-R", "A: lower >= -1?"), ("pooled", "JEV-ROUTE", "RANDOM@JEV", "B: lower > 0?"),
                    ("mixed", "JEV-ROUTE", "META-MATCHED@JEV", "D: lower > 0?"), ("mixed", "NOUL-30", "META-MATCHED@NOUL", "D NOUL: lower > 0?")]}
for k, L in checks.items():
    S = S_all[k]; P = c.policies(S, t30)
    ms = {"pooled": np.ones(len(S), bool), "D-cr": S.bench.isin(c.DCR).values, "no bff": (S.bench != "bff").values, "mixed": S.bench.isin(c.MIXED).values}
    for g, a, b, q in L:
        m = ms[g]; out = []
        for seed in range(6):
            bt = c.CB(S.q.values[m], seed); v = c.ci(bt.mean(P[a][0][m] - P[b][0][m])); out.append(f"[{v[1]:+.2f}, {v[2]:+.2f}]")
        print(f"{k} {g} {a} - {b} ({q}) point {v[0]:+.2f}; seeds 0-5: {' '.join(out)}", flush=True)
