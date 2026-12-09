#!/usr/bin/env python3
"""Per-site user_id threshold for accounts created on or after 2023-01-01 (site user ids rise with creation date).
One anonymous request per site that has pairs. Checkpoints after every site to se_raw/user_thresholds.json."""
import json, os, sys, time
import pandas as pd
D = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, D)
from se_pull import get
from se_build import Y2023
P = f"{D}/se_raw/user_thresholds.json"; RAWP = f"{D}/se_raw/users_raw.json"
thr = json.load(open(P)) if os.path.exists(P) else {}
raw = json.load(open(RAWP)) if os.path.exists(RAWP) else {}
sites = pd.read_parquet(f"{D}/se_items.parquet").subset.value_counts().index.tolist()
for s in sites:
    if s in thr: continue
    r = get("users", {"site": s, "sort": "creation", "order": "asc", "fromdate": Y2023, "pagesize": 1, "filter": "default"})
    raw[s] = r
    if r.get("items"):
        u = r["items"][0]; thr[s] = u["user_id"]
        print(s, u["user_id"], u["creation_date"], "quota", r.get("quota_remaining"), flush=True)
    else:
        print(s, "no item", r.get("error_name"), r.get("quota_remaining"), flush=True)
    json.dump(thr, open(P, "w"), indent=1); json.dump(raw, open(RAWP, "w"))
    if r.get("quota_remaining", 999) < 10: break
    time.sleep(max(1.0, float(r.get("backoff", 0)) + 0.5))
print("done", len(thr), "of", len(sites))
