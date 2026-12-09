"""BRIEF34 Stage A freeze (PROTOCOL.md 2.9, 6). Run from interp_oct17/:
    ../.venv/bin/python -W ignore overturn/gutaxes/A/code/freeze.py --write        # before the dev run
    ../.venv/bin/python -W ignore overturn/gutaxes/A/code/freeze.py --dev-order    # after the dev run, before the held-out join
verify(stage) returns the list of mismatching paths (empty = OK)."""
import glob, hashlib, json, os, sys, time
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "../../../..")); os.chdir(ROOT)
A = "overturn/gutaxes/A"; FZ = f"{A}/FREEZE.json"
def sha(p): return hashlib.sha256(open(p, "rb").read()).hexdigest()
def paths():
    return (["overturn/gutaxes/PROTOCOL.md", "overturn/checkroute/analysis/frozen.py", "overturn/sweep/kit/kit.py",
             "overturn/checkroute/data/reads_all.parquet", "overturn/checkroute/data/items_all.parquet", "overturn/checkroute/data/units.parquet",
             f"{A}/data/features.parquet", f"{A}/data/objective.parquet", f"{A}/data/diff_units.parquet"]
            + sorted(glob.glob(f"{A}/code/*.py")) + sorted(glob.glob("overturn/checkroute/labels/B*.jsonl")))
def write(note):
    sys.path.insert(0, f"{A}/code"); import frozen_a as FA
    d = dict(written=time.ctime(), note=note, split=dict(dev=FA.DEV, held=FA.HELD), sha256={p: sha(p) for p in paths()})
    json.dump(d, open(FZ, "w"), indent=1); print("wrote", FZ, len(d["sha256"]), "files")
def add_dev_order():
    d = json.load(open(FZ)); p = f"{A}/out/dev_order.json"; d["dev_order_sha256"] = sha(p); d["dev_order_added"] = time.ctime()
    json.dump(d, open(FZ, "w"), indent=1); print("dev_order", d["dev_order_sha256"][:12])
def verify(stage):
    if not os.path.exists(FZ): return ["no FREEZE.json"]
    d = json.load(open(FZ)); bad = [p for p, h in d["sha256"].items() if not os.path.exists(p) or sha(p) != h]
    if stage == "heldout":
        p = f"{A}/out/dev_order.json"
        if "dev_order_sha256" not in d or not os.path.exists(p) or sha(p) != d["dev_order_sha256"]: bad.append(p)
    return bad
if __name__ == "__main__":
    if "--write" in sys.argv: write(sys.argv[sys.argv.index("--write") + 1] if len(sys.argv) > 2 else "")
    elif "--dev-order" in sys.argv: add_dev_order()
    else: print(verify("heldout"))
