"""AUD: recompute the X3 plant lifts and transfer ratios from X3/work/plant/reads/*.json (PROTOCOL.md definitions, own code)."""
import json, os, sys
import numpy as np, pandas as pd
sys.path.insert(0, os.path.dirname(__file__)); from alib import *  # noqa
rows = jl(f"{P}/X3/plant_rows.jsonl"); print("plant rows", len(rows), "keys", [k for k in rows[0] if k not in ("original", "light", "full", "raw_row")])
it = pd.DataFrame([dict(key=r["item_key"], arm=r["plant_arm"], gold=int(r["gold"]), q=r.get("qcluster") or r["original"].get("qid"), bench=r["bench"], has_light=bool(r.get("has_light", r.get("light") is not None))) for r in rows])
pi = pd.read_csv(f"{P}/X3/plant_items.csv").set_index("item_key"); it["has_light"] = it.key.map(pi.has_light).astype(bool); assert (it.key.map(pi.plant_arm) == it.arm).all()
print(it.arm.value_counts().to_dict(), "light", int(it.has_light.sum()), "light planted", int((it.has_light & (it.arm == "planted")).sum()))
M = {m: json.load(open(f"{P}/X3/work/plant/reads/{m}.json")) for m in ("base", "judge-e1", "judge-e2", "judge-e3", "raw-e1", "raw-e2", "raw-e3")}
def acc(m, v, keys, gold):
    mg = np.array([M[m].get(f"{k}|{v}", np.nan) for k in keys], float)
    return np.where(mg == 0, 0.5, ((mg < 0).astype(int) == gold).astype(float))
def lift(m, v, sub, W=None):
    P_ = sub.arm.values == "planted"; d = acc(m, v, sub.key, sub.gold.values) - acc("base", v, sub.key, sub.gold.values)
    if W is None: return 100 * (d[P_].mean() - d[~P_].mean())
    return 100 * ((W[:, P_] * d[P_]).sum(1) / W[:, P_].sum(1) - (W[:, ~P_] * d[~P_]).sum(1) / W[:, ~P_].sum(1))
for fmt_ in ("judge", "raw"):
    print(fmt_, "lift orig by dose", {e: round(lift(f"{fmt_}-{e}", "orig", it), 2) for e in ("e1", "e2", "e3")})
for e in ("e1", "e2", "e3"):
    for v in ("light", "full"):
        sub = it[it.has_light] if v == "light" else it; W = cw(sub.q.values, 0)
        lt = lift(f"judge-{e}", v, sub, W); lo = lift(f"judge-{e}", "orig", sub, W)
        r = np.where(lo[1:] > 0, lt[1:] / np.where(lo[1:] > 0, lo[1:], 1), np.inf)
        print(f"  judge {e} {v}: lift twin {lt[0]:+.1f} orig same items {lo[0]:+.1f} r {lt[0]/lo[0]:.2f} 90% [{np.percentile(np.where(np.isfinite(r), r, 1e9), 5):.2f}, {np.percentile(np.where(np.isfinite(r), r, 1e9), 95):.2f}]")
