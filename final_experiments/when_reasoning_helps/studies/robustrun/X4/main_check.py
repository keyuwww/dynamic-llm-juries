"""RUNP main-run check: completeness, errors, parse, gut gate, truncation, thinking, tokens, cost, returned model and backend, per
judge x read x source, sample 0; plus noise draws. No gold, no accuracy, no class labels."""
import json, collections, sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import run_x4 as R
A = R.A; import numpy as np
I = A.item_table().set_index("uid"); out = {}
for j in A.X4J:
    want = set(I[I.x4_opus if j == "opus" else I.x4].index); noise = set(I[I.x4_noise].index)
    last = {}
    for r in R.rows(j):
        if r.get("phase") == "main": last[(r["uid"], r["read"], int(r.get("sample") or 0))] = r
    for rd in A.X4_READS[j]:
        for s in ("sm", "se"):
            U = [u for u in want if I.at[u, "source"] == s]
            X = [last.get((u, rd, 0)) for u in U]; ok = [r for r in X if r and not r.get("error")]
            if rd in ("gut_lp", "gut_lp_sw"): pv = [A.gut_lp_parse(r)[0] != -1 for r in ok]
            elif rd in ("gut_sp", "low"): pv = [A.sp_parse(r)[0] != -1 for r in ok]
            else: pv = [A.rsn_parse(r) != -1 for r in ok]
            no = [int(r.get("n_out") or 0) for r in ok]
            d = dict(items=len(U), missing=sum(r is None for r in X), errors=sum(bool(r and r.get("error")) for r in X), parse=int(sum(pv)),
                     gate_pass=int(sum(A.gate_ok(r) for r in ok)), trunc=int(sum(A.truncated(r) for r in ok)),
                     thinking=int(sum(bool(r.get("thinking_blocks")) for r in ok)), n_out_mean=round(float(np.mean(no)), 1) if no else None,
                     n_out_max=max(no) if no else None, cost=round(float(sum(r.get("cost") or 0 for r in ok)), 4),
                     models=dict(collections.Counter(str(r.get("model")) for r in ok)),
                     backends=dict(collections.Counter(str((r.get("backend") or {}).get("x-shopify-proxy-provider")) for r in ok)))
            out[f"{j}|{rd}|{s}"] = d; print(j, rd, s, json.dumps(d))
        nz = [last.get((u, rd, k)) for u in noise for k in (1, 2)]
        out[f"{j}|{rd}|noise"] = dict(draws=len(nz), ok=sum(bool(r and not r.get("error")) for r in nz))
        print(j, rd, "noise draws", out[f"{j}|{rd}|noise"])
    out[f"{j}|cost_main"] = round(float(sum(r.get("cost") or 0 for r in last.values() if not r.get("error"))), 4)
    print(j, "main cost", out[f"{j}|cost_main"])
json.dump(out, open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "main_check.json"), "w"), indent=1)
