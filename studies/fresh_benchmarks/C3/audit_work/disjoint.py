"""C3A independent disjointness check. Run from ROOT with ../.venv/bin/python."""
import json, os, re, glob, datetime
import pandas as pd
C3 = "overturn/gutpaper/promote/C3"
norm = lambda s: re.sub(r"\s+", " ", str(s)).strip().lower()
it = pd.DataFrame([json.loads(l) for l in open(f"{C3}/data/items.jsonl")])
print("items", len(it), "unique ids", it.id.nunique())
A = pd.read_parquet("overturn/checkroute/data/items_all.parquet")
R = pd.read_parquet("overturn/checkroute/data/reads_all.parquet", columns=None)
print("reads_all cols", R.columns.tolist()[:30], len(R))
saved = set(A.question.map(norm)) | set(A.answer.map(norm))
saved.discard("") ; saved.discard("nan")
def texts(r):
    out = [r.question]
    for c in ("response", "response_a", "response_b"):
        if isinstance(r.get(c), str) and r.get(c) not in ("nan", ""): out.append(r[c])
    return [norm(x) for x in out if isinstance(x, str)]
it["hit_exact"] = it.apply(lambda r: any(t in saved for t in texts(r)), axis=1)
# looser: 300-char prefix of each text matched against prefixes of saved question/answer texts
pref = set(s[:300] for s in saved if len(s) >= 80)
it["hit_prefix"] = it.apply(lambda r: any(len(t) >= 80 and t[:300] in pref for t in texts(r)), axis=1)
print("exact text hits vs items_all:", it.hit_exact.sum(), " prefix hits:", it.hit_prefix.sum())
print(it[it.hit_prefix][["id", "bench", "role"]].to_string() if it.hit_prefix.any() else "")
# reads_all: item ids or keys of these benchmarks
for c in ("bench", "item_key", "item_id"):
    if c in R: print("reads_all", c, "overlap with C3 ids:", len(set(R[c].astype(str)) & set(it.id)))
if "bench" in R: print("reads_all benches", sorted(R.bench.unique()))
# prior tests
def load(p): return pd.DataFrame([json.loads(l) for l in open(p)])
for p in ["overturn/gutpaper/tests/G05/items.jsonl", "overturn/gutpaper/tests/G07/data/items_final.jsonl", "overturn/gutpaper/tests/G10/data/items.jsonl"]:
    P = load(p); idc = [c for c in ("id", "item_id", "item_key", "uid") if c in P]
    ids = set().union(*[set(P[c].astype(str)) for c in idc]) if idc else set()
    tx = set()
    for c in ("question", "response", "response_a", "response_b", "user", "document", "doc", "summary"):
        if c in P: tx |= set(P[c].dropna().map(norm))
    tx.discard("nan")
    th = it.apply(lambda r: any(t in tx for t in texts(r)), axis=1)
    print(p, "rows", len(P), "id overlap", len(ids & set(it.id)), "text overlap", int(th.sum()), "cols", P.columns.tolist()[:14])
# SummEdits documents: C3 summedits question vs any G07 text field containing the doc
G7 = load("overturn/gutpaper/tests/G07/data/items_final.jsonl")
g7se = G7[G7.apply(lambda r: "summedit" in json.dumps(r.to_dict(), default=str).lower()[:2000], axis=1)]
g7docs = set(); 
for c in G7.columns:
    if G7[c].dtype == object: g7docs |= set(g7se[c].dropna().astype(str).map(norm))
se = it[it.bench == "summedits"]
docs = se.question.map(norm)
print("G07 summedits rows", len(g7se), "C3 summedits docs equal to a G07 text:", int(docs.isin(g7docs).sum()),
      " C3 docs contained in any G07 summedits user prompt:", int(sum(any(d[:400] in g for g in g7docs) for d in docs)))
# within C3 SummEdits: documents shared across roles (cal vs scored) is fine; report cluster counts
print("summedits docs", docs.nunique(), "of", len(se))
# cache keys: see cachecheck.py (recomputes tinker cache paths)
# G05 prompts: is any C3 question (first 300 chars) inside a G05 user prompt?
G5 = load("overturn/gutpaper/tests/G05/items.jsonl"); u5 = [norm(x) for x in G5.user]
print("C3 questions inside a G05 prompt:", int(sum(any(norm(q)[:300] in u for u in u5) for q in it.question)))
# other promote item sets overlap (allowed, just reported)
for c in ("C1", "C2"):
    P = load(f"overturn/gutpaper/promote/{c}/data/items.jsonl"); print(c, "id overlap with C3", len(set(P.id) & set(it.id)), "C3 roles of overlap", it[it.id.isin(set(P.id))].role.value_counts().to_dict())
