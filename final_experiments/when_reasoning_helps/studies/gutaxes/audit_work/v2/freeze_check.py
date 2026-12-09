"""SAUD v2: check A and B freezes, label hashes vs the v1 audit, file times. Run from interp_oct17/."""
import json, hashlib, os, glob, datetime as dt
GX = "overturn/gutaxes"
def sh(p): return hashlib.sha256(open(p, "rb").read()).hexdigest()
def mt(p): return dt.datetime.fromtimestamp(os.path.getmtime(p)).strftime("%m-%d %H:%M:%S")
out = {}
for fz in ("A/FREEZE.json", "B/FREEZE.json", "B/FREEZE_pilot_dev.json"):
    d = json.load(open(f"{GX}/{fz}")); bad = []; n = 0
    for p, h in d["sha256"].items():
        q = p if os.path.exists(p) else os.path.join(GX, p) if os.path.exists(os.path.join(GX, p)) else os.path.join(GX, fz.split('/')[0], p)
        n += 1
        if not os.path.exists(q): bad.append((p, "missing")); continue
        if sh(q) != h: bad.append((p, "differs", mt(q)))
    out[fz] = dict(written=d.get("written"), n=n, bad=bad, note=d.get("note"), raw_files=d.get("raw_files"))
    print(fz, d.get("written"), n, "mismatch:", bad)
A = json.load(open(f"{GX}/A/FREEZE.json"))
dv = f"{GX}/A/out/dev_order.json"; print("dev_order", sh(dv) == A["dev_order_sha256"])
# diff between the two B freezes
b1 = json.load(open(f"{GX}/B/FREEZE_pilot_dev.json"))["sha256"]; b2 = json.load(open(f"{GX}/B/FREEZE.json"))["sha256"]
out["B_freeze_diff"] = sorted([k for k in set(b1) | set(b2) if b1.get(k) != b2.get(k)]); print("B freeze diff", out["B_freeze_diff"])
v1 = json.load(open(f"{GX}/audit_work/a_extra.json"))["label_sha256"]
now = {os.path.basename(p): sh(p) for p in sorted(glob.glob(f"{GX}/labels/*.jsonl"))}
out["labels_changed_since_v1"] = [k for k in set(v1) | set(now) if v1.get(k) != now.get(k)]; print("labels changed", out["labels_changed_since_v1"])
for p in ["A/RESULTS.md", "A/SKEPTIC.md", "B/code/common.py", "B/code/run.py", "B/code/frozen_b.py", "B/code/pairs.py", "B/code/build_items.py",
          "B/code/figs.py", "B/data/items.jsonl", "B/FREEZE.json", "B/FREEZE_pilot_dev.json", "B/out/b_dev_summary.json", "B/out/b_conf_summary.json",
          "B/out/frozen_conf.out", "B/out/b_floor.json", "B/DISC.md", "B/SKEPTIC.md", "B/CONF.md"]:
    print(f"{mt(f'{GX}/{p}')}  {p}")
json.dump(out, open(f"{GX}/audit_work/v2/freeze_check.json", "w"), indent=1, default=str)
