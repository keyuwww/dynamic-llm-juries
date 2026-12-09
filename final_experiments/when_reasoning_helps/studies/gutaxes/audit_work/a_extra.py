"""SAUD: skeptic claim 1 (all 6 orders of D and C on held-out), label file hashes, spend."""
import sys, os, json, glob, hashlib, itertools
import numpy as np, pandas as pd
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from a_core import *  # noqa
T, _, _ = load(); S = T[T.half == "held"].reset_index(drop=True); okR = S.okR.values
res = {}
for col, levs in (("D", ("EASY", "MEDIUM", "HARD")), ("C", ("HOLISTIC", "MIXED", "REASONING"))):
    for perm in itertools.permutations(levs):
        rat = ({c: i for i, c in enumerate(perm)}, {}, 0.0)
        ok, _, s = route(S, col, rat); res[f"{col}:{'>'.join(perm)}"] = round(100 * (ok - okR).mean(), 2)
res["label_sha256"] = {os.path.basename(p): hashlib.sha256(open(p, "rb").read()).hexdigest() for p in sorted(glob.glob(f"{GX}/labels/*.jsonl"))}
res["label_sha256_all"] = hashlib.sha256("".join(res["label_sha256"].values()).encode()).hexdigest()
m = json.load(open("ledger/modal_meter.json")); res["meter_spend"] = m["spend"]
res["gx_ledger_lines"] = sum(1 for l in open("ledger/log.jsonl") if '"GX' in l)
json.dump(res, open(f"{W}/a_extra.json", "w"), indent=1)
print({k: v for k, v in res.items() if k != "label_sha256"})
