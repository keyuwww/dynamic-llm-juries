"""HFILL (Nov 30, 2026, $0, no model calls): robustrun's split rows for the page's forest (card A), at 6 decimals.

Run from interp_oct17:  ../.venv/bin/python ../paper/v2/recompute/hfill_robust.py

Uses robustrun's frozen analyze_a functions (S_of, x4_rows) on the frozen run's saved frames (freeze/out_a/x2_test.parquet and
x4_frame.parquet), with only the rounding swapped: summ() rounds to 6 decimals, not 3, so the page's half-up rounding does not
double-round (HA3FIX rule). Does not run analyze_a's main. Every 3-decimal value it shares with freeze/out_a/results.json is asserted
equal after rounding. Status of each row:
  - X2 P1a block (three open judges, pooled): pre-registered primary, HOLDS.
  - X2 P1b block (Stack Exchange only): pre-registered primary, UNRESOLVED (its gold gate failed).
  - X4 pooled and per vendor: pre-registered primary, HOLDS by the frozen rule (audit score 2).
  - X4 on the 552 items both vendors kept: post hoc (ANA_work/posthoc_x4.py gives the S, this adds the per-class gains). Exploratory.
Writes hfill_robust.csv beside this file.
"""
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

IP = Path(__file__).resolve().parents[3] / "interp_oct17"
FZ = IP / "overturn/robustrun/freeze"
sys.path.insert(0, str(FZ))
import analyze_a as A  # noqa: E402


def summ6(v, k=100.0):
    v = np.asarray(v, float); bs = v[1:][np.isfinite(v[1:])]
    return dict(pt=round(k * float(v[0]), 6), lo=round(k * float(np.percentile(bs, 2.5)), 6), hi=round(k * float(np.percentile(bs, 97.5)), 6))


R = json.loads((FZ / "out_a/results.json").read_text())
A.summ = summ6  # S_of looks summ up at call time, so this is the only change to the frozen code path

T = pd.read_parquet(FZ / "out_a/x2_test.parquet")
F = pd.read_parquet(FZ / "out_a/x4_frame.parquet")
Tt, _ = A.x4_rows(F, "terra")
Ts, _ = A.x4_rows(F, "sonnet")
Tk = Tt[Tt.uid.isin(set(Ts.uid))]

blocks = {
    ("after_training", "open", "P1a"): (A.S_of(T), R["x2"]["primary"]["P1a"]["block"]),
    ("after_training", "open_se", "P1b"): (A.S_of(T[T.source == "se"]), R["x2"]["primary"]["P1b"]["block"]),
    ("frontier", "both", "X4"): (A.S_of(pd.concat([Tt, Ts], ignore_index=True)), R["x4"]["primary"]["X4"]["pooled"]),
    ("frontier", "terra", "X4"): (A.S_of(Tt), R["x4"]["primary"]["X4"]["per_vendor"]["terra"]),
    ("frontier", "sonnet", "X4"): (A.S_of(Ts), R["x4"]["primary"]["X4"]["per_vendor"]["sonnet"]),
    ("frontier", "both_matched", "X4 post hoc"): (A.S_of(pd.concat([Tk, Ts], ignore_index=True)), None),
}
rows = []
for (st, key, part), (mine, frozen) in blocks.items():
    for blk in ("S", "gain_check", "gain_hol"):
        if frozen is not None:  # the frozen run's 3-decimal values
            for f in ("pt", "lo", "hi"):
                assert round(mine[blk][f], 3) == frozen[blk][f], (st, key, blk, f, mine[blk][f], frozen[blk][f])
    for klass, blk, n in (("checkable", "gain_check", "n_rows_check"), ("holistic", "gain_hol", "n_rows_hol"), ("split", "S", None)):
        rows.append(dict(set=st, judge=key, part=part, klass=klass, gain=mine[blk]["pt"], lo=mine[blk]["lo"], hi=mine[blk]["hi"],
                         n_calls=(mine[n] if n else mine["n_rows_check"] + mine["n_rows_hol"]),
                         n_items=(mine[n.replace("rows", "items")] if n else mine["n_items_check"] + mine["n_items_hol"])))
out = pd.DataFrame(rows)
# the matched S equals ANA's post hoc +1.92 [-1.76, +5.55]
m = out[(out.judge == "both_matched") & (out.klass == "split")].iloc[0]
assert "%+.2f [%+.2f, %+.2f]" % (m.gain, m.lo, m.hi) == json.loads((IP / "overturn/robustrun/ANA_work/posthoc_x4.json").read_text())["pooled_on_common_items"]
out.to_csv(Path(__file__).with_suffix(".csv"), index=False)
print(out.to_string(index=False))
