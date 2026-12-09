"""INF: does the proxy also cache /v1/chat/completions (tools/llm.py route, C3's noise check)? gpt-5.4-mini, 2 identical calls + 1 with user."""
import json, os, sys
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "../../../..")); os.chdir(ROOT); sys.path.insert(0, ROOT)
from tools import frontier as F, ledger
TEAM = "RBX4P"; OUT = "overturn/robustrun/infra/work/f1_checks.json"; res = json.load(open(OUT))
SYS = "You are a fair coin. Reply with exactly one letter."; U = "Flip the coin now. Reply with only H or T."
out = {}
for k, s in (("a", 0), ("b_same_body", 0), ("c_user", 3)):
    r = F.chat_completions("gpt-5.4-mini", SYS, U, team=TEAM, effort="none", max_tokens=32, sample=s, cache=False, extra={"max_completion_tokens": 32})
    out[k] = dict(text=r["text"], backend=r["backend"], cost=r["cost"])
res["chat_cache"] = out; json.dump(res, open(OUT, "w"), indent=1)
for k, v in out.items(): print(k, json.dumps(v))
print("RBX4P", ledger.spent("proxy", TEAM))
