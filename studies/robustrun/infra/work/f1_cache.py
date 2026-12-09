"""INF: the proxy returns a cached response for a byte-identical body (same request id, no provider header). Which change gives a fresh
upstream draw? Team RBX4P. Appends cache_* rows to f1_checks.json."""
import json, os, sys, requests, time
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "../../../..")); os.chdir(ROOT); sys.path.insert(0, ROOT)
from tools import frontier as F, ledger
TEAM = "RBX4P"; OUT = "overturn/robustrun/infra/work/f1_checks.json"; res = json.load(open(OUT))
SYS = "You are a fair coin. Reply with exactly one letter."; U = "Flip the coin now. Reply with only H or T."
def row(r): return dict(text=r.get("text"), backend=r.get("backend"), lp=(r.get("logprobs") or [[None, None]])[0][:2], cost=r.get("cost"))
out = {}
out["metadata_s1"] = row(F.responses("gpt-6.1-terra", SYS, U, team=TEAM, effort="none", max_output_tokens=16, top_logprobs=5, extra={"metadata": {"draw": "1"}}))
out["metadata_s2"] = row(F.responses("gpt-6.1-terra", SYS, U, team=TEAM, effort="none", max_output_tokens=16, top_logprobs=5, extra={"metadata": {"draw": "2"}}))
out["metadata_s2_again"] = row(F.responses("gpt-6.1-terra", SYS, U, team=TEAM, effort="none", max_output_tokens=16, top_logprobs=5, extra={"metadata": {"draw": "2"}}, sample=9))
out["sonnet_a"] = row(F.messages("claude-sonnet-5-5", SYS, U, team=TEAM, thinking={"type": "between_tools"}, max_tokens=8))
out["sonnet_b_same_body"] = row(F.messages("claude-sonnet-5-5", SYS, U, team=TEAM, thinking={"type": "between_tools"}, max_tokens=8, sample=1))
out["sonnet_c_metadata"] = row(F.messages("claude-sonnet-5-5", SYS, U, team=TEAM, thinking={"type": "between_tools"}, max_tokens=8, extra={"metadata": {"user_id": "draw-1"}}))
res["cache_bust"] = out; json.dump(res, open(OUT, "w"), indent=1)
for k, v in out.items(): print(k, json.dumps(v))
print("RBX4P", ledger.spent("proxy", TEAM))
