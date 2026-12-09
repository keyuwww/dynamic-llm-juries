"""BRIEF34 ADIS: scan labeller transcripts (out/DL*.jsonl) for tool calls that open a forbidden path or another labeller's output.
Write calls and heredoc bodies are ignored (writing text that mentions a path is not opening it). $0, reads no gold."""
import glob, json, os, re, collections
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "../../../..")); os.chdir(ROOT)
O = "overturn/gutaxes/out"
FORB = ["reads_all", "items_all", "units.parquet", "diff_units", "objective.parquet", "objective.json", "checkroute/labels", "INVENTORY",
        "checkroute/build", "checkroute/analysis", "checkroute/data/ana", "bbeh_solve", "bench/B1", "bench/B2", "bench/B3", "sweep/SW",
        "scale/OX02", "next/XB", "A/data", "A/out"]
def calls(p):
    for ln in open(p, encoding="utf-8", errors="ignore"):
        try: o = json.loads(ln)
        except Exception: continue
        msg = (o.get("message") or {}) if o.get("type") == "message_end" else None
        if not msg or msg.get("role") != "assistant": continue
        for c in msg.get("content", []):
            if c.get("type") == "toolCall": yield c["id"], c["name"], c.get("arguments", {})
def strip_heredoc(cmd):
    return re.sub(r"<<-?\s*'?\"?(\w+)'?\"?\n.*?\n\1\b", "<<HEREDOC", cmd, flags=re.S)
rep = {}; agg = collections.Counter()
for p in sorted(glob.glob(f"{O}/DL*.jsonl")):
    name = os.path.basename(p)[2:-6]; seen = set(); hits, other, n = [], [], 0
    for cid, tool, arg in calls(p):
        if cid in seen or tool == "write": continue
        seen.add(cid); n += 1
        s = strip_heredoc(arg.get("command", "")) if tool == "bash" else json.dumps(arg)
        for f in FORB:
            if f in s: hits.append(f"{f}: {s[:240]}")
        for m in re.finditer(r"labels/([DQ]\d{2,3})\.(jsonl|md)", s):
            if m.group(1) != name: other.append(s[:240])
    rep[name] = dict(tool_calls=n, forbidden=sorted(set(hits)), other_labels=sorted(set(other)))
    agg["forbidden"] += bool(hits); agg["other_label_files"] += bool(other)
json.dump(rep, open("overturn/gutaxes/A/out/blind_scan.json", "w"), indent=1)
print("transcripts", len(rep), dict(agg), "tool calls", sum(v["tool_calls"] for v in rep.values()))
for k, v in rep.items():
    if v["forbidden"]: print("FORB", k, v["forbidden"][:4])
for k, v in rep.items():
    if v["other_labels"]: print("OTHER", k, v["other_labels"][:1])
