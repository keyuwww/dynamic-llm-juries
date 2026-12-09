"""Pick 20 test rows for hand reading: 12 by hash, 8 where SWAVG and the majority T30 verdict disagree. Prints the shown prompt parts."""
import hashlib, json, os, sys
import numpy as np, pandas as pd
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "../../../..")); os.chdir(ROOT)
W = "overturn/gutpaper/promote/C2"; T = pd.read_parquet(f"{W}/out/test_scored.parquet")
it = {json.loads(l)["id"]: json.loads(l) for l in open(f"{W}/data/items.jsonl")}
h = lambda s: hashlib.sha256(s.encode()).hexdigest()
T["h"] = [h(f"BRIEF35:C2:hand:{j}|{i}") for j, i in zip(T.juror, T.item_id)]
T["dis"] = (T.ok_SWAVG == 1) != (T.ok_T30 > 0.5)
pick = pd.concat([T.sort_values("h").head(12), T[T.dis & ~T.index.isin(T.sort_values("h").head(12).index)].sort_values("h").head(8)])
json.dump(list(zip(pick.juror, pick.item_id)), open(f"{W}/out/hand_ids.json", "w"))
cut = lambda s, n: s if len(s) <= n else s[:n] + f" [...{len(s) - n} chars]"
for r in pick.itertuples():
    x = it[r.item_id]
    print(f"=== {r.juror} {r.item_id} {r.cell} gold={'A' if r.gold else 'B'} m={r.m:+.2f} m_sw={r.m_sw:+.2f} m2={r.m2:+.2f} "
          f"SWAVG ok={int(r.ok_SWAVG)} RAW ok={int(r.ok_RAW)} meanT30 ok={r.ok_T30:.2f}")
    print("Q:", cut(x["question"], 400).replace("\n", " "))
    print("A:", cut(x["response_a"], 350).replace("\n", " "))
    print("B:", cut(x["response_b"], 350).replace("\n", " "))
