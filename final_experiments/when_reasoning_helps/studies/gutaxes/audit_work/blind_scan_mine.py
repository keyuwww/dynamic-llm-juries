"""SAUD independent labeller transcript scan: every tool call in any event, deduplicated by id."""
import glob, json, re, collections, os
FORB = ["reads_all", "items_all", "units.parquet", "diff_units", "objective", "checkroute/labels", "checkroute/data", "checkroute/build",
        "checkroute/analysis", "INVENTORY", "bench/B", "sweep/SW", "scale/OX02", "next/XB", "fleet_oct15", "A/out", "A/data", "gold", "verdict"]
def walk(x):
    if isinstance(x, dict):
        if x.get("type") in ("toolCall", "tool_use") and "arguments" in x or "input" in x and x.get("type") == "tool_use":
            yield x.get("id"), x.get("name"), x.get("arguments", x.get("input", {}))
        for v in x.values(): yield from walk(v)
    elif isinstance(x, list):
        for v in x: yield from walk(v)
rep = {}; agg = collections.Counter()
for p in sorted(glob.glob("out/DL*.jsonl")):
    nm = os.path.basename(p)[2:-6]; seen = {}; 
    for ln in open(p, errors="ignore"):
        try: o = json.loads(ln)
        except Exception: continue
        for cid, tool, arg in walk(o):
            if cid and cid not in seen: seen[cid] = (tool, arg)
    hits, others, proto, scripts = [], [], 0, 0
    for cid, (tool, arg) in seen.items():
        s = json.dumps(arg)
        if tool == "write":
            if str(arg.get("path", "")).endswith(".py"): scripts += 1
            continue
        s2 = re.sub(r"<<-?\s*'?\"?(\w+)'?\"?\\n.*?\\n\1", "<<H", s, flags=re.S)
        for f in FORB:
            if f in s2: hits.append(f)
        for m in re.finditer(r"labels/([DQ]\d{2,3})\.(jsonl|md)", s2):
            if m.group(1) != nm: others.append(m.group(0))
        if "PROTOCOL.md" in s2 and "checkroute" not in s2.split("PROTOCOL.md")[0][-12:]: proto += 1
        if tool == "bash" and re.search(r"cat\s*>\s*\S+\.py|python3? \S+\.py", s): scripts += 1
    rep[nm] = dict(calls=len(seen), forbidden=sorted(set(hits)), other_labels=sorted(set(others)), protocol_reads=proto, py_scripts=scripts)
    agg["any_forbidden"] += bool(hits); agg["other"] += bool(others); agg["read_protocol"] += proto > 0; agg["calls"] += len(seen); agg["scripts"] += scripts > 0
json.dump(rep, open("audit_work/blind_scan_mine.json", "w"), indent=1)
print(dict(agg))
for k, v in rep.items():
    if v["forbidden"]: print("FORB", k, v["forbidden"])
