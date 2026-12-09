"""SAUD v2: sent prompts. Rebuild a hash sample of confirmation jobs with B/code/common.prompt and check the stored cache key, and that
a reference prompt holds the block once and the no-reference prompt none. Also re-derive the split, dup and placebo-third flags."""
import sys, json, hashlib, random
sys.path.insert(0, "overturn/gutaxes/B/code")
import common as C
from common import K, S
items = {x["id"]: x for x in C.load_items()}
H = lambda s: int(hashlib.sha256(s.encode()).hexdigest(), 16)
# flags
bad = dict(split=0, dup=0, third=0)
for x in items.values():
    if x["split"] == "test":
        bad["split"] += (("dev" if H(f"BRIEF34:B:{x['qcluster']}") % 3 == 0 else "conf") != x["bsplit"])
        if x["bsplit"] == "conf":
            bad["dup"] += ((H(f"BRIEF34:DUP:{x['id']}") % 10 == 0) != x["dup"])
            bad["third"] += ((H(f"BRIEF34:PL:{x['qcluster']}") % 3 == 0) != x["pl_third"])
print("flag mismatches", bad)
out = {}
for j in C.JURORS:
    tk = None if j != "q36" else S.tok(j)
    for cell in ("G0", "G1", "R1", "Gpl", "R1d"):
        rows = [r for r in K._rows(C.raw(j, cell)) if not r["item_id"].endswith("-sw") and items[r["item_id"]]["bsplit"] == "conf"]
        rows = sorted(rows, key=lambda r: H("SAUD:key:" + r["item_id"]))[:25]; ok = blk = 0
        for r in rows:
            x = items[r["item_id"]]; ref = C.shown_ref(x, cell); rd = "gut" if cell.startswith("G") else "reasoned"
            p = C.prompt(j, x, rd, ref, tk); ok += S.key("sample", S.model_of(j), p, r["params"]) == r["key"]
            blk += p.count(C.REF_HEAD) == (0 if ref is None else 1)
        out[f"{j}:{cell}"] = (ok, blk, len(rows)); print(j, cell, ok, blk, len(rows), flush=True)
json.dump(dict(flags=bad, keys=out), open("overturn/gutaxes/audit_work/v2/keys.json", "w"), indent=1)
