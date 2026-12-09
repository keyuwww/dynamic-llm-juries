"""JAUD3 a06: every interval triple in my a02_recompute.json against JC/out/routing.csv at display precision (0.01 points)."""
import json, ast, os, sys
import pandas as pd
JC = "overturn/freshroute/JC"
mine = json.load(open(f"{JC}/audit_work3/a02_recompute{sys.argv[1] if len(sys.argv) > 1 else ''}.json")); R = pd.read_csv(f"{JC}/out/routing.csv")
gmap = {"D-cr": "D-cr (9 metadata-split benchmarks)", "D-cr no bff": "D-cr without bff", "no bff": "without bff (seen by Jev's maker)",
        "mixed": "mixed_type (felm, rmbench)", "bench:bff": "bench:bff (seen by Jev's maker)", "fmt:pointwise": "format:pointwise", "fmt:pairwise": "format:pairwise"}
n = bad = miss = 0; worst = []
for s, G in mine.items():
    for g, r in G.items():
        row = R[(R.set == s) & (R.group == gmap.get(g, g))]
        if not len(row): miss += 1; continue
        row = row.iloc[0]
        for k, v in r.items():
            if k == "n": col = "n_rows"; theirs = [row[col]]; v = [v]
            elif k.startswith("acc "): col = "acc_" + k[4:]
            elif k.startswith("tok "): col = "tokens_saved_" + k[4:]
            else: col = k.replace(" - ", "_minus_")
            if col not in row.index or pd.isna(row[col]): miss += 1; continue
            if k != "n": theirs = ast.literal_eval(row[col])
            for a, b in zip(v, theirs):
                n += 1; d = abs(a - b)
                if d > 0.0051: bad += 1; worst.append((s, g, k, round(a, 4), b))
print(f"compared {n} values, {bad} differ by more than 0.005, {miss} keys or groups not in routing.csv (e.g. bff only)")
for w in worst: print("  ", w)
