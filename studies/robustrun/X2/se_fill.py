#!/usr/bin/env python3
"""Gap fill: vote-sorted paging skipped 31 questions on 9 multi-page sites (scores moved between page requests).
Re-pull those sites sorted by creation date into se_raw/<site>/c###.json. Checkpoints every page. The builder keeps the first snapshot seen."""
import json, os, sys, time
D = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, D)
from se_pull import get, FILTER, FROM, TO
SITES = ["philosophy", "worldbuilding", "hermeneutics", "math", "physics", "electronics", "stackoverflow", "tex", "ell"]
for s in SITES:
    p = 1
    while True:
        f = f"{D}/se_raw/{s}/c{p:03d}.json"
        if os.path.exists(f):
            r = json.load(open(f))
        else:
            r = get("search/advanced", {"site": s, "fromdate": FROM, "todate": TO, "answers": 2, "sort": "creation", "order": "asc",
                                         "pagesize": 100, "page": p, "filter": FILTER})
            if "error_id" in r: print("error", s, p, r.get("error_name")); sys.exit(1)
            json.dump(r, open(f, "w")); print(s, p, len(r["items"]), r.get("total"), "quota", r.get("quota_remaining"), flush=True)
            if r.get("quota_remaining", 999) < 20: sys.exit(0)
            time.sleep(max(1.0, float(r.get("backoff", 0)) + 0.5))
        if not r.get("has_more"): break
        p += 1
print("fill done")
