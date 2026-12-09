"""SAUD v2: GXB spend by stage from ledger/log.jsonl and the meter start files; other teams in each window."""
import json, datetime as dt, collections
rows = []
for l in open("ledger/log.jsonl"):
    try: rows.append(json.loads(l))
    except Exception: pass
print("fields", sorted(rows[-1].keys()))
def ts(r):
    t = r.get("t") or r.get("ts") or r.get("time")
    if isinstance(t, (int, float)): return dt.datetime.fromtimestamp(t)
    try: return dt.datetime.fromisoformat(str(t).replace("Z", ""))
    except Exception: return None
win = {"pilot": ("2026-11-25 14:31:39", "2026-11-25 14:52:00"), "dev": ("2026-11-25 14:57:08", "2026-11-25 15:39:46"),
       "conf": ("2026-11-25 15:55:53", "2026-11-25 16:38:30")}
out = {}
for k, (a, b) in win.items():
    a, b = dt.datetime.fromisoformat(a), dt.datetime.fromisoformat(b); c = collections.Counter(); n = collections.Counter()
    for r in rows:
        t = ts(r)
        if t and a <= t <= b:
            tm = r.get("team"); c[tm] += float(r.get("cost") or r.get("usd") or r.get("est") or 0); n[tm] += 1
    out[k] = {t: (n[t], round(v, 3)) for t, v in c.items()}
    print(k, out[k])
gx = [r for r in rows if str(r.get("team", "")).startswith("GX")]
print("GX rows", len(gx), "sum", round(sum(float(r.get("cost") or r.get("usd") or r.get("est") or 0) for r in gx), 3),
      "first", ts(gx[0]) if gx else None, "last", ts(gx[-1]) if gx else None)
json.dump(out, open("overturn/gutaxes/audit_work/v2/spend.json", "w"), indent=1)
