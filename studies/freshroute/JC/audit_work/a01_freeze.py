"""JAUD: independent freeze check. Recompute every sha256 in FREEZE.json, check the frozen client copy, list real outputs and mtimes."""
import hashlib, json, os, glob, time
os.chdir(os.path.expanduser("~/Downloads/llm-juries-research/interp_oct17"))
JC = "overturn/freshroute/JC"
F = json.load(open(f"{JC}/FREEZE.json"))
sha = lambda p: hashlib.sha256(open(p, "rb").read()).hexdigest()
bad = [p for p, h in F["sha256"].items() if (sha(p) if os.path.exists(p) else "missing") != h]
print("frozen_at", F["frozen_at"], "files", len(F["sha256"]), "jev_dir_at_freeze", F["jev_dir_at_freeze"])
print("mismatched", bad)
cl = f"{JC}/code/run_jev_classify.py"
print("frozen copy matches FREEZE hash:", sha(f"{JC}/run_work/run_jev_classify.frozen.py") == F["sha256"][cl])
# files in JC code/data that are not hashed
for p in sorted(glob.glob(f"{JC}/code/*") + glob.glob(f"{JC}/data/*")):
    if os.path.isfile(p) and p not in F["sha256"]: print("not hashed:", p)
mt = lambda p: time.strftime("%H:%M:%S", time.localtime(os.path.getmtime(p)))
for p in [f"{JC}/code/analyze.py", f"{JC}/code/selftest.txt", f"{JC}/code/freeze.py", cl, f"{JC}/FREEZE.json"] + sorted(glob.glob(f"{JC}/jev/*.jsonl")):
    print("mtime", mt(p), p)
print("real outputs", sorted(f for f in glob.glob(f"{JC}/jev/*.jsonl") if not f.endswith("_mock.jsonl")))
print("out/ exists:", os.path.exists(f"{JC}/out"))
