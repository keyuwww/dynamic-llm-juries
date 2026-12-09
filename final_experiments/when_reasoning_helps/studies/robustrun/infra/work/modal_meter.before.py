#!/usr/bin/env python3
"""Real-dollar meter for the Modal judge servers (Isaac's caps, Nov 23, 2026).

Spend since the switch = max(billing delta, live estimate):
- billing delta: `modal billing summary --json` (metered cost net of free storage and egress allowance) minus the baseline at start;
- live estimate: running containers of app `juries-serve` x their GPU price, every minute (billing can lag).
At DISCOVERY ($150): write overturn/novel5/STOP (discovery ends, wrap-up continues) and notify.
At HARD ($300): stop the app, write cache/MODAL_BLOCK (tools/tinker_llm.py refuses calls), notify, exit.
State in ledger/modal_meter.json. Status line in logs/modal_meter.log.
"""
import json, os, subprocess, time
from datetime import datetime

ROOT = os.path.expanduser("~/Downloads/llm-juries-research/interp_oct17")
MODAL = os.path.expanduser("~/Downloads/llm-juries-research/.venv/bin/modal")
STATE, LOG = f"{ROOT}/ledger/modal_meter.json", f"{ROOT}/logs/modal_meter.log"
BLOCK, STOP = f"{ROOT}/cache/MODAL_BLOCK", f"{ROOT}/overturn/novel5/STOP"
DISCOVERY, HARD = 150.0, 300.0
RATE = {"H100": 3.95, "H200": 4.54, "B200": 6.25, "A100": 2.50, "L40S": 1.95}
GPU_OF = {"oss120": "H100", "oss20": "H100", "q36": "H200", "nemol": "H200"}
OVERHEAD = 1.12   # CPU and memory on top of the GPU price


def sh(args):
    return subprocess.run(args, capture_output=True, text=True, timeout=120).stdout


def note(msg):
    subprocess.call(["osascript", "-e", f'display notification "{msg[:180]}" with title "Modal meter"'])


def billing_net():
    d = json.loads(sh([MODAL, "billing", "summary", "--json"]))
    a = d["adjustments"]
    return datetime.now().strftime("%Y-%m"), float(d["metered_cost"]) + float(a["free_storage"]) + float(a["network_egress_allowance"])


def live_containers():
    """One entry per running GPU container of the deployed servers (function stats from the Modal SDK)."""
    import modal
    out = []
    for k in GPU_OF:
        try: out += [k] * int(modal.Function.from_name("juries-serve", k).get_current_stats().num_total_runners)
        except Exception: pass
    return out


st = json.load(open(STATE)) if os.path.exists(STATE) else {}
if not st:
    m, b = billing_net(); st = dict(started=time.time(), month=m, base=b, prior_months=0.0, live=0.0, billing=0.0, flags=[])
last = time.time()
while True:
    now = time.time(); dt = now - last; last = now
    cs = live_containers()
    st["live"] += sum(RATE[GPU_OF[c]] for c in cs) * OVERHEAD * dt / 3600
    try:
        m, b = billing_net()
        if m != st["month"]:   # month rolled over: bank the old month, new baseline 0
            st["prior_months"] += st["billing"]; st["month"], st["base"] = m, 0.0
        st["billing"] = max(0.0, b - st["base"])
    except Exception:
        pass
    spend = max(st["prior_months"] + st["billing"], st["live"])
    st["spend"] = round(spend, 3)
    with open(LOG, "a") as f:
        f.write(f"{time.strftime('%a %H:%M')} spend ${spend:.2f} (billing ${st['prior_months'] + st['billing']:.2f}, live ${st['live']:.2f}) containers {cs}\n")
    if spend >= DISCOVERY and "discovery" not in st["flags"]:
        st["flags"].append("discovery")
        if not os.path.exists(STOP): open(STOP, "w").write(f"Modal discovery budget ${DISCOVERY:.0f} reached")
        note(f"${DISCOVERY:.0f} reached: discovery stops, wrap-up continues")
    if spend >= HARD and "hard" not in st["flags"]:
        st["flags"].append("hard"); open(BLOCK, "w").write(f"Modal hard cap ${HARD:.0f} reached at {time.ctime()}")
        sh([MODAL, "app", "stop", "juries-serve"]); note(f"Hard cap ${HARD:.0f} reached: servers stopped, calls blocked")
        json.dump(st, open(STATE, "w"), indent=1); break
    json.dump(st, open(STATE, "w"), indent=1)
    time.sleep(60)
