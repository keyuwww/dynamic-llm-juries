#!/usr/bin/env python3
"""RUNMA real-dollar attribution (estimate). The Modal meter (logs/modal_meter.log) lists running judge containers each minute; each
container-minute costs its GPU rate x 1.12 (tools/modal_meter.py). A container-minute is split among ledger teams by their modalj ledger
charges on that model in that minute; a minute with no charge (cold start wait, 5-minute idle tail) goes to the team that charged it
last (or, before any charge, the next team to charge it). Usage: real_cost.py START_HH:MM END_HH:MM (Mon Nov 30)."""
import json, re, sys, time, collections, datetime as dt
RATE = {"oss120": 3.95, "oss20": 3.95, "q36": 4.54, "nemo3": 4.54, "nemol": 4.54}; OVER = 1.12
MOD = {"openai/gpt-oss-20b": "oss20", "openai/gpt-oss-120b": "oss120", "Qwen/Qwen3.6-35B-A3B": "q36"}
day = dt.date(2026, 11, 30); a, b = sys.argv[1], sys.argv[2]
ts = lambda hm: time.mktime(dt.datetime.combine(day, dt.time(*map(int, hm.split(":")))).timetuple())
t0, t1 = ts(a), ts(b)
ch = collections.defaultdict(list)   # model -> [(t, team, cost)]
for l in open("ledger/log.jsonl"):
    try: r = json.loads(l)
    except Exception: continue
    if r.get("provider") != "modalj" or not (t0 - 3600 <= r["t"] <= t1 + 600): continue
    m = r["note"].split(" ")[0]
    if m in MOD: ch[MOD[m]].append((r["t"], r["team"], r["cost"]))
mins = []
for l in open("logs/modal_meter.log"):
    mm = re.match(r"Mon (\d\d:\d\d) .*containers \[(.*)\]", l)
    if not mm: continue
    t = ts(mm.group(1))
    if t0 <= t < t1: mins.append((t, [c.strip(" '") for c in mm.group(2).split(",") if c.strip()]))
out = collections.Counter(); unk = 0.0
for i, (t, cs) in enumerate(mins):
    w = (mins[i + 1][0] - t if i + 1 < len(mins) else 60) / 3600
    for c in cs:
        d = RATE[c] * OVER * w
        win = [(tm, cost) for (x, tm, cost) in [(x[0], x[1], x[2]) for x in ch[c]] if t <= x < t + 60 * max(1, w * 60)]
        if win:
            s = sum(cost for _, cost in win) or 1
            for tm, cost in win: out[tm] += d * cost / s
        else:
            prev = [x for x in ch[c] if x[0] < t]; nxt = [x for x in ch[c] if x[0] >= t]
            tm = prev[-1][1] if prev else (nxt[0][1] if nxt else "unknown")
            out[tm] += d
print(json.dumps({k: round(v, 2) for k, v in out.most_common()}), "total", round(sum(out.values()), 2))
