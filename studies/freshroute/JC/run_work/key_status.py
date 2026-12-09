"""Free GET /api/v1/key: usage and limit of the OpenRouter key. Prints only usage numbers, never the key."""
import json, sys, requests; sys.path.insert(0, "overturn/freshroute/JC/code"); import run_jev_classify as R
k = R.load_or_key(); r = requests.get("https://openrouter.ai/api/v1/key", headers={"Authorization": f"Bearer {k}"}, timeout=30)
d = r.json().get("data", {}); keep = {x: d.get(x) for x in ("usage", "limit", "limit_remaining", "limit_reset", "usage_daily", "usage_weekly", "usage_monthly", "is_free_tier")}
print(r.status_code, json.dumps(keep))
