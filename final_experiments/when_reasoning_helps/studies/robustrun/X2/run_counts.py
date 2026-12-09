#!/usr/bin/env python3
"""RUNMA counts from X2/run/raw (label-free, no gold): rows, distinct items, unparsed and cap hits per judge x read x site cell,
ledger cost, errors, and the freeze-A completeness rule (an item needs gut, swapped gut and a reasoned row). Writes X2/run/counts.json."""
import collections, json, os, sys
ROOT = os.path.expanduser("~/Downloads/llm-juries-research/interp_oct17"); os.chdir(ROOT)
import pandas as pd
P = "overturn/robustrun"; RAW = f"{P}/X2/run/raw"
I = pd.read_csv(f"{P}/freeze/items_a.csv", keep_default_na=False, dtype=str)
I = I[I.read_x2 == "True"]
cell = dict(zip(I.uid, I.cell_site)); lvl = dict(zip(I.uid, I.level)); noise = set(I[I.x2_noise == "True"].uid)
need = I.groupby("cell_site").uid.apply(set).to_dict()
out = dict(reads={}, completeness={}, errors={})
for j in ("oss20", "oss120", "q36"):
    have = collections.defaultdict(set)
    for rd in ("gut", "rsn", "forced", "rsn2"):
        p = f"{RAW}/{j}__{rd}.jsonl"
        if not os.path.exists(p): continue
        rows = []
        for l in open(p):
            try: rows.append(json.loads(l))
            except json.JSONDecodeError: pass
        c = collections.defaultdict(lambda: dict(rows=0, items=set(), unparsed=0, cap=0, ledger=0.0, n_out=0, err=0))
        for r in rows:
            iid = r["item_id"]; u = iid[:-3] if iid.endswith("-sw") else iid; k = cell.get(u, "?")
            d = c[k]; d["rows"] += 1; d["items"].add(iid); d["ledger"] += float(r.get("paid") or 0)
            d["unparsed"] += int(r.get("v") == -1); d["cap"] += int(r.get("finish") == "length"); d["n_out"] += int(r.get("n_out") or 0)
            d["err"] += int(bool(r.get("error")))
            if rd == "gut": have["gut_sw" if iid.endswith("-sw") else "gut"].add(u)
            if rd == "rsn": have["rsn"].add(u)
        out["reads"][f"{j}|{rd}"] = {k: dict(rows=d["rows"], distinct=len(d["items"]), unparsed=d["unparsed"], cap=d["cap"],
                                             ledger=round(d["ledger"], 4), mean_out=round(d["n_out"] / max(d["rows"], 1)), errors=d["err"])
                                     for k, d in sorted(c.items())}
    for k, s in need.items():
        full = s & have["gut"] & have["gut_sw"] & have["rsn"]
        out["completeness"][f"{j}|{k}"] = dict(need=len(s), complete=len(full), missing=len(s) - len(full))
json.dump(out, open(f"{P}/X2/run/counts.json", "w"), indent=1)
for k, v in out["reads"].items(): print(k, json.dumps(v))
for k, v in out["completeness"].items(): print("complete", k, v)
