"""JAUD: timeline of paid calls vs the freeze and the freeze check."""
import json, os, time
import pandas as pd
os.chdir(os.path.expanduser("~/Downloads/llm-juries-research/interp_oct17"))
JC = "overturn/freshroute/JC"
L = pd.DataFrame([json.loads(l) for l in open("ledger/log.jsonl") if l.strip()]); L = L[L.provider == "openrouter"]
L["ts"] = pd.to_datetime(L.t, unit="s").dt.tz_localize("UTC").dt.tz_convert("America/New_York").dt.strftime("%m-%d %H:%M:%S")
for team, g in L.groupby("team"): print(team, len(g), "first", g.ts.min(), "last", g.ts.max(), "usd", round(g.cost.sum(), 6))
mt = lambda p: time.strftime("%H:%M:%S", time.localtime(os.path.getmtime(p)))
print("FREEZE.json", mt(f"{JC}/FREEZE.json"), "| freeze_check_before", mt(f"{JC}/run_work/freeze_check_before.json"), "| frozen client copy", mt(f"{JC}/run_work/run_jev_classify.frozen.py"))
