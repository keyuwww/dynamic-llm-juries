"""C3A: recompute the tinker cache path of every C3 open gut read and date the cache file; list cache hits (paid == 0)."""
import json, os, sys, datetime
ROOT = os.getcwd(); sys.path.insert(0, "overturn/sweep/kit"); sys.path.insert(0, "tools")
import kit as K
import tinker_llm as T
C3 = "overturn/gutpaper/promote/C3"
items = [json.loads(l) for l in open(f"{C3}/data/items.jsonl")]; role = {x["id"]: x["role"] for x in items}
its = K.load_items([{k: v for k, v in x.items() if k not in ("system", "user")} for x in items], cal_n=0)
p4 = datetime.datetime(2026, 11, 25, 1, 22, 47).timestamp()
params = dict(max_tokens=1, temperature=0.0, n=1, seed=351, stop=None, topk=1)
for j in ("oss20", "oss120", "q36"):
    m = K.S.model_of(j); fam = K.P.family(m); tk = None if fam == "oss" else K.S.tok(j)
    raw = {r["item_id"]: r for r in map(json.loads, open(f"{C3}/raw/{j}__gut.jsonl"))}
    pre = 0; miss = 0; mts = []; hits = {}
    for x in its:
        p = K.prompt(j, x, "gut", tokenizer=tk)
        path = os.path.join(T.CACHE, T._key("sample", m, p, params) + ".json")
        if not os.path.exists(path): miss += 1; continue
        mt = os.path.getmtime(path); mts.append(mt); pre += mt < p4
        # also check older seed 201 key for the same prompt
        p201 = os.path.exists(os.path.join(T.CACHE, T._key("sample", m, p, dict(params, seed=201)) + ".json"))
        if p201: hits.setdefault("seed201", []).append(x["id"])
        r = raw[x["id"]]
        if not r.get("paid"): hits.setdefault(role[x["id"]], []).append(x["id"])
    print(j, "cache files found", len(mts), "missing", miss, "pre-Phase-4", pre,
          "mtime range", datetime.datetime.fromtimestamp(min(mts)).strftime("%H:%M:%S"), datetime.datetime.fromtimestamp(max(mts)).strftime("%H:%M:%S"),
          "paid==0 by role", {k: len(v) for k, v in hits.items()})
    nonpilot = [i for k, v in hits.items() if k not in ("pilot",) for i in v]
    print("   non-pilot zero-paid examples", nonpilot[:8])
