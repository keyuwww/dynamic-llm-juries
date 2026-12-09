"""AUD: recompute every sha256 in FREEZE_A.json and FREEZE_B.json, and list file mtimes/birthtimes against the first read."""
import hashlib, json, os, glob, time
os.chdir("/Users/isaac.chang/Downloads/llm-juries-research/interp_oct17")
P = "overturn/robustrun"
sha = lambda p: hashlib.sha256(open(p, "rb").read()).hexdigest()
ts = lambda t: time.strftime("%m-%d %H:%M:%S", time.localtime(t))
for fz in ("FREEZE_A.json", "FREEZE_B.json"):
    H = json.load(open(f"{P}/freeze/{fz}")); print("==", fz, "written", H.get("written"))
    for sec in ("sha256", "recorded"):
        bad = []; n = 0
        for p, h in H.get(sec, {}).items():
            n += 1
            if not os.path.exists(p): bad.append((p, "MISSING")); continue
            if sha(p) != h: bad.append((p, "MISMATCH"))
        print(f"  {sec}: {n} entries, {len(bad)} bad {bad}")
    for k in H:
        if k not in ("sha256", "recorded"): print("  ", k, str(H[k])[:200])
st = lambda p: os.stat(p)
for p in ["freeze/analyze_a.py", "freeze/FREEZE_A.json", "freeze/analyze_b.py", "freeze/FREEZE_B.json", "freeze/PROTOCOL_A.md", "freeze/PROTOCOL_B.md",
          "freeze/out_pilot_a", "freeze/out_pilot_b", "freeze/out_a/results.json", "freeze/out_b/results.json", "X3/work/plant/results.json", "X3/work/plant/PROTOCOL.md", "X3/work/plant/protocol_hash.txt"]:
    s = st(f"{P}/{p}"); print(f"{p:40s} mtime {ts(s.st_mtime)} birth {ts(s.st_birthtime)}")
# earliest record time inside raw reads
def first_t(f, key="t"):
    t = []
    for l in open(f):
        try: x = json.loads(l)
        except Exception: continue
        if key in x and x[key]: t.append(float(x[key]))
    return (ts(min(t)), ts(max(t))) if t else None
for f in sorted(glob.glob(f"{P}/X2/run/raw/*.jsonl") + glob.glob(f"{P}/X5/run/raw/*.jsonl")): print(f, first_t(f))
