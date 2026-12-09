"""RUNP pilot check: parse, gut gate, tokens, truncation, thinking, cost, returned model and backend per judge x read x source.
No gold, no accuracy."""
import json, collections, sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import run_x4 as R
A = R.A; import numpy as np
I = A.item_table().set_index("uid"); P = set(I[I.x4_pilot].index)
out = {}
for j in (sys.argv[1:] or A.X4J):
    rows = [r for r in R.rows(j) if r.get("phase") == "pilot" and r.get("uid") in P and int(r.get("sample") or 0) == 0]
    last = {}
    for r in rows: last[(r["uid"], r["read"])] = r
    for rd in A.X4_READS[j]:
        for s in ("sm", "se"):
            X = [r for (u, q), r in last.items() if q == rd and I.at[u, "source"] == s]
            ok = [r for r in X if not r.get("error")]
            if not X: continue
            if rd in ("gut_lp", "gut_lp_sw"): pv = [A.gut_lp_parse(r)[0] != -1 for r in ok]
            elif rd in ("gut_sp", "low"): pv = [A.sp_parse(r)[0] != -1 for r in ok]
            else: pv = [A.rsn_parse(r) != -1 for r in ok]
            no = [int(r.get("n_out") or 0) for r in ok]
            d = dict(n=len(X), errors=len(X) - len(ok), parse=int(sum(pv)), gate_pass=int(sum(A.gate_ok(r) for r in ok)),
                     trunc=int(sum(A.truncated(r) for r in ok)), thinking=int(sum(bool(r.get("thinking_blocks")) for r in ok)),
                     n_out_mean=round(float(np.mean(no)), 1) if no else None, n_out_max=max(no) if no else None,
                     n_in_mean=round(float(np.mean([r.get("n_in") or 0 for r in ok])), 1) if ok else None,
                     cost=round(float(sum(r.get("cost") or 0 for r in ok)), 4),
                     models=dict(collections.Counter(str(r.get("model")) for r in ok)),
                     backends=dict(collections.Counter(str((r.get("backend") or {}).get("x-shopify-proxy-provider")) for r in ok)))
            out[f"{j}|{rd}|{s}"] = d; print(j, rd, s, json.dumps(d))
    by = collections.defaultdict(float)
    for r in last.values(): by[r["uid"]] += r.get("cost") or 0
    if by: print(j, "per item cost: mean", round(np.mean(list(by.values())), 4), "max", round(max(by.values()), 4), "total", round(sum(by.values()), 4))
    out[f"{j}|item_cost"] = dict(mean=float(np.mean(list(by.values()))) if by else None, max=max(by.values()) if by else None, total=sum(by.values()))
json.dump(out, open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "pilot_check.json"), "w"), indent=1)
