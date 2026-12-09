"""EXPLORATORY (seen data, Isaac's request Nov 25): expert reference on BFF-Bench by BFF's own conceptual / mixed / computational split.
Reuses frozen_b.py's ox02 frame, tuned gut (cut-off fit on calibration rows per juror x subset x arm) and bootstrap. Test rows only."""
import sys, json
sys.path.insert(0, "overturn/gutaxes/B/code"); import frozen_b as FB
D = FB.score(FB.ox02_frame()); W = FB.wide(D); W = W[W.split == "test"]
rows = []
for name, sub in [("BFF conceptual", W[W.subset == "fin_conc"]), ("BFF mixed", W[W.subset == "fin_mixed"]), ("BFF computational", W[W.subset == "fin_comp"]),
                  ("BFF all", W[W.bench == "bff"]), ("MT-Bench math", W[W.subset == "cmt"])]:
    r = FB.core(sub); r["slice"] = name; rows.append(r)
def f(x): return f"{x[0]:+.1f} [{x[1]:+.1f}, {x[2]:+.1f}]" if isinstance(x, (list, tuple)) else str(x)
def a(x): return f"{x[0]:.1f}" if isinstance(x, (list, tuple)) else str(x)
print("| slice | items | gut, no ref | reasoned, no ref | gut, with ref | reasoned, with ref | reasoning gain, no ref | reasoning gain, with ref | gut − reasoned, with ref |")
for r in rows:
    if r.get("n", 0) == 0: print("|", r["slice"], "| 0 |"); continue
    print(f"| {r['slice']} | {r['n']} ({r['n_q']} q) | {a(r['acc_G0'])} | {a(r['acc_R0'])} | {a(r['acc_G1'])} | {a(r['acc_R1'])} | {f(r['gain0'])} | {f(r['gain1'])} | {f(r['G1_R1'])} |")
json.dump(rows, open("overturn/gutaxes/B/out/exploratory_bff.json", "w"), default=str, indent=1)
