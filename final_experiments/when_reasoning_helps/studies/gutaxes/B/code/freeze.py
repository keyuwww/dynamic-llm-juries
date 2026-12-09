"""Write B/FREEZE.json: sha256 of PROTOCOL.md, the Stage B code, the item table and the reused kit and prompt files (PROTOCOL 3.8, 6).
run.py checks every hash before any paid read. Run: ../.venv/bin/python -W ignore overturn/gutaxes/B/code/freeze.py"""
import glob, hashlib, json, os, sys, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common as C  # noqa: E402
files = (["overturn/gutaxes/PROTOCOL.md"] + sorted(glob.glob(f"{C.B}/code/*.py")) + [C.ITEMS, f"{C.B}/data/build_log.json",
         "overturn/sweep/kit/kit.py", "../share/gut_check/lib/prompts.py", "overturn/research/OV07_work/run_new.py",
         "overturn/checkroute/analysis/frozen.py", "overturn/checkroute/data/reads_all.parquet"])
sha = {p: hashlib.sha256(open(p, "rb").read()).hexdigest() for p in files}
json.dump(dict(written=time.strftime("%Y-%m-%d %H:%M:%S"), by="BPIL", note="written before any Stage B paid read; B/raw empty",
               raw_files=len(glob.glob(f"{C.RAW}/*.jsonl")), sha256=sha), open(f"{C.B}/FREEZE.json", "w"), indent=1)
print(json.dumps(sha, indent=1))
