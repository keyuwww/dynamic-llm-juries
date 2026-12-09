"""INF generator smoke (BRIEF46 item 5, cap $3): Nemotron 3 Nano 30B (BF16) on Modal juries-serve `nemo3` (H200, vLLM 0.34).
16 math problems written here (not MATH, not X5 items), 8 samples each at T 1.0, top_p 1.0 (the model card's generation config),
thinking off and thinking on. Reports parse rate, accuracy, problems with both a correct and a wrong sample (pairable), tokens, wall
time and throughput. Run from ROOT after `source env.sh`, detached:
  nohup ../.venv/bin/python overturn/robustrun/infra/work/nemo3_smoke.py > overturn/robustrun/infra/work/nemo3_smoke.out 2>&1 &"""
import json, os, re, subprocess, sys, time
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "../../../..")); os.chdir(ROOT); sys.path.insert(0, ROOT)
import numpy as np, requests
from tools import tinker_llm as T
M = "nvidia/NVIDIA-Nemotron-3-Nano-30B-A3B-BF16"; W = "overturn/robustrun/infra/work"; OUT = f"{W}/nemo3_smoke.json"
say = lambda s: print(time.strftime("%H:%M:%S"), s, flush=True)
PROBS = [("What is the sum of all positive divisors of 36?", 91), ("In how many ways can a committee of 3 be chosen from 10 people?", 120),
         ("What is the remainder when 2^100 is divided by 7?", 2), ("Solve for x: 3x + 7 = 2x - 5.", -12),
         ("What is the smallest positive integer n such that n! is divisible by 1000?", 15),
         ("How many positive integers less than 100 are divisible by 3 or 5?", 46), ("What is the minimum value of f(x) = x^2 - 4x + 7?", 3),
         ("How many diagonals does a convex decagon have?", 35), ("What is the units digit of 7^2026?", 9),
         ("What is the greatest common divisor of 462 and 1071?", 21), ("What is the area of the triangle with vertices (0,0), (6,0) and (2,5)?", 15),
         ("How many 4-digit palindromes are there?", 90), ("What is the sum of the roots of x^2 - 13x + 40 = 0?", 13),
         ("How many trailing zeros does 125! have?", 31), ("How many ordered triples of positive integers (a, b, c) satisfy a + b + c = 12?", 55),
         ("What is the remainder when 3^2026 is divided by 100?", 29)]
ASK = "Solve the following math problem. Put your final answer in \\boxed{}.\n\n"


def boxed(s):
    i = s.rfind("\\boxed{")
    if i < 0: return None
    j, d = i + 7, 1
    while j < len(s) and d:
        d += {"{": 1, "}": -1}.get(s[j], 0); j += 1
    a = s[i + 7:j - 1].replace(" ", "").replace("$", "")
    try: return float(a.replace(",", ""))
    except ValueError: return a


res = json.load(open(OUT)) if os.path.exists(OUT) else {}
c, tok = T._client(M)
url = json.load(open("tools/modal_serve_urls.json"))[M]
if "cold_start_s" not in res:
    t0 = time.time(); res["wake_t"] = t0; say("waking nemo3")
    while True:
        try:
            r = requests.get(url + "/v1/models", timeout=60)
            if r.status_code == 200: break
        except requests.RequestException: pass
        time.sleep(10)
    res["cold_start_s"] = round(time.time() - t0, 1); res["served"] = r.json()["data"][0]["id"]; json.dump(res, open(OUT, "w"), indent=1)
say(f"up after {res['cold_start_s']}s: {res['served']}")
for mode, think in (("nothink", False), ("think", True)):
    if mode in res: continue
    prompts = [tok.apply_chat_template([{"role": "user", "content": ASK + q}], tokenize=False, add_generation_prompt=True, enable_thinking=think)
               for q, _ in PROBS]
    t0 = time.time()
    outs = T.sample_raw(M, prompts, team="RBINF", max_tokens=8192 if think else 3072, temperature=1.0, n=8, seed=46, est_out=1500)
    wall = time.time() - t0
    per = []
    for (q, ans), o in zip(PROBS, outs):
        ss = o["samples"]; got = [boxed(s["text"]) for s in ss]
        ok = [g is not None and isinstance(g, float) and abs(g - ans) < 1e-9 for g in got]
        per.append(dict(q=q, ans=ans, got=[g if g is None or isinstance(g, (float, str)) else str(g) for g in got], ok=ok,
                        n_out=[s["n_out"] for s in ss], finish=[s["finish"] for s in ss], think_closed=[("</think>" in s["text"]) for s in ss]))
    n_out = sum(sum(p["n_out"]) for p in per)
    res[mode] = dict(wall_s=round(wall, 1), out_tokens=n_out, tok_per_s=round(n_out / wall, 1),
                     parse=float(np.mean([g is not None for p in per for g in p["got"]])),
                     acc=float(np.mean([k for p in per for k in p["ok"]])),
                     pairable=int(sum(any(p["ok"]) and not all(p["ok"]) for p in per)),
                     truncated=float(np.mean([f == "length" for p in per for f in p["finish"]])),
                     mean_out=float(np.mean([n for p in per for n in p["n_out"]])), p90_out=float(np.percentile([n for p in per for n in p["n_out"]], 90)),
                     example=outs[0]["samples"][0]["text"][-600:], per=per)
    json.dump(res, open(OUT, "w"), indent=1)
    say(f"{mode}: " + json.dumps({k: v for k, v in res[mode].items() if k not in ("per", "example")}))
try:
    cl = json.loads(subprocess.run(["../.venv/bin/modal", "container", "list", "--json"], capture_output=True, text=True).stdout or "[]")
    from datetime import datetime
    mine = [x for x in cl if x.get("app_name") == "juries-serve" and x.get("start_time", "Pending") != "Pending"
            and datetime.fromisoformat(x["start_time"]).timestamp() >= res["wake_t"] - 60]
    if len(mine) == 1: subprocess.run(["../.venv/bin/modal", "container", "stop", "-y", mine[0]["container_id"]]); say(f"stopped {mine[0]['container_id']}")
    else: say(f"not stopping: {len(mine)} juries-serve containers started since wake; scaledown in 5 minutes")
except Exception as e:
    say(f"container stop failed: {e}")
say("NEMO3 SMOKE DONE")
