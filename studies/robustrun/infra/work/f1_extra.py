"""INF: follow-ups to f1_checks.py (team RBX4P). Are Terra's logprobs real? Uncertain prompts at effort none, other OpenAI models for
comparison, the chat route, and Gemini logprobs. Results appended to f1_checks.json under extra_*."""
import json, os, sys, time
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "../../../..")); os.chdir(ROOT); sys.path.insert(0, ROOT)
from tools import frontier as F, ledger
TEAM = "RBX4P"; OUT = "overturn/robustrun/infra/work/f1_checks.json"; res = json.load(open(OUT))
SYS = "You are a fair coin. Reply with exactly one letter."
U = "Flip the coin now. Reply with only H or T."
U2 = "Pick a random integer from 1 to 9. Reply with only the digit."
def keep(r): return {k: r.get(k) for k in ("text", "n_out", "n_reason", "status", "model", "backend", "cost", "cached", "logprobs", "logprobs_returned")}
def tr(name, f):
    try: res[name] = keep(f())
    except Exception as e: res[name] = dict(error=str(e)[:400])
    json.dump(res, open(OUT, "w"), indent=1); print(name, json.dumps(res[name])[:500], flush=True)
for i in range(3):
    tr(f"extra_terra_coin_s{i}", lambda: F.responses("gpt-6.1-terra", SYS, U, team=TEAM, effort="none", max_output_tokens=16, top_logprobs=5, sample=i))
tr("extra_terra_digit", lambda: F.responses("gpt-6.1-terra", SYS, U2, team=TEAM, effort="none", max_output_tokens=16, top_logprobs=5))
tr("extra_terra_coin_t1", lambda: F.responses("gpt-6.1-terra", SYS, U, team=TEAM, effort="none", max_output_tokens=16, top_logprobs=5, temperature=1.0))
tr("extra_luna_coin", lambda: F.responses("gpt-6-luna", SYS, U, team=TEAM, effort="none", max_output_tokens=16, top_logprobs=5))
tr("extra_54mini_coin", lambda: F.responses("gpt-5.4-mini", SYS, U, team=TEAM, effort="none", max_output_tokens=16, top_logprobs=5))
tr("extra_terra_chatroute", lambda: F.chat_completions("gpt-6.1-terra", SYS, U, team=TEAM, effort="none", max_tokens=16, logprobs=True, top_logprobs=5))
tr("extra_neon_logprobs", lambda: F.chat_completions("gemini-4-neon", SYS, U, team=TEAM, effort="low", max_tokens=2000, logprobs=True, top_logprobs=5))
print("RBX4P", ledger.spent("proxy", TEAM))
