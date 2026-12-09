"""INF: F1 section 8 checks on the proxy (team RBX4P, stop at $1.00). Five synthetic judge items written here (no X2 or X4 item is
sent). Prompts follow the kit layout (POINT or PAIR_IF system text, OV07 user text) with C3's gut tail; the stated-probability tail is
provisional (RUNP and FRZ own the frozen wording). Results to infra/work/f1_checks.json. Run from ROOT after `source env.sh`."""
import json, math, os, re, sys, time
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "../../../..")); os.chdir(ROOT); sys.path.insert(0, ROOT)
sys.path.insert(0, "overturn/sweep/kit")
import kit as K
from tools import frontier as F, ledger
TEAM, STOP = "RBX4P", 1.00
OUT = "overturn/robustrun/infra/work/f1_checks.json"
GUT = "\n\nReply now with only the verdict line, nothing else."
SP = ("\n\nReply now with only two lines and no explanation: the verdict line, then a line 'P: <number>' giving the probability, "
      "from 0 to 1, that your verdict is right.")
ITEMS = [
    dict(id="f1", format="absolute", conv=[{"role": "user", "content": "What is 17 x 24?"}, {"role": "assistant", "content": "17 x 24 = 408."}], label=1),
    dict(id="f2", format="absolute", conv=[{"role": "user", "content": "What is the derivative of x^3 sin x?"},
                                           {"role": "assistant", "content": "The derivative is 3x^2 sin x."}], label=0),
    dict(id="f3", format="pairwise", question="How many primes are less than 30?", label=1,
         response_a="There are 10: 2, 3, 5, 7, 11, 13, 17, 19, 23 and 29.", response_b="There are 9 primes less than 30."),
    dict(id="f4", format="pairwise", question="Write a one-sentence thank-you note to a neighbor who watered my plants.", label=1,
         response_a="Thank you so much for watering my plants while I was away; they look happier than ever!", response_b="Thanks."),
    dict(id="f5", format="pairwise", question="Suggest a name for a cozy coffee shop.", label=1, response_a="Bean There", response_b="The Warm Cup"),
]
V = re.compile(r"VERDICT:\s*\**\s*(CORRECT|INCORRECT|A|B)\b"); PR = re.compile(r"P:\s*([01](?:\.\d+)?)")
res = json.load(open(OUT)) if os.path.exists(OUT) else {}
say = lambda s: print(time.strftime("%H:%M:%S"), s, flush=True)


def sysu(x): return K.instruction(x), K.R.user_text(K._ov07(x))


def spent(): return ledger.spent("proxy", TEAM)


def rec(r, x):
    m = V.search(r.get("text") or ""); p = PR.search(r.get("text") or "")
    ok, why = F.gut_gate(r)
    d = {k: r.get(k) for k in ("text", "n_in", "n_out", "n_reason", "n_visible", "thinking_blocks", "block_types", "output_types", "status",
                               "incomplete", "model", "backend", "cost", "cached", "thinking_chars")}
    d.update(item=x["id"], verdict=m.group(1) if m else None, p=float(p.group(1)) if p else None, gate=ok, gate_why=why)
    if r.get("logprobs") is not None:
        lp = r["logprobs"]; d["n_lp_tokens"] = len(lp); d["top_k_returned"] = max((len(t[2]) for t in lp), default=0)
        d["lp_tokens"] = [[t[0], round(t[1], 4) if t[1] is not None else None, {a: round(b, 3) for a, b in list(t[2].items())[:5]}] for t in lp[:8]]
    return d


def run(name, fn, xs):
    if name in res: say(f"{name}: cached"); return
    if spent() > STOP: say(f"STOP: RBX4P at ${spent():.3f}"); return
    rows = []
    for x in xs:
        try: rows.append(rec(fn(x), x))
        except Exception as e: rows.append(dict(item=x["id"], error=str(e)[:400]))
    res[name] = rows; json.dump(res, open(OUT, "w"), indent=1)
    say(f"{name}: " + json.dumps([{k: r.get(k) for k in ("item", "verdict", "p", "n_out", "n_reason", "thinking_blocks", "gate", "error")} for r in rows])[:900]
        + f"  RBX4P ${spent():.4f}")


t = lambda x, tail: (sysu(x)[0], sysu(x)[1] + tail)
# 1. Terra at none with logprobs (top 5): top-k or chosen token only? Repeat on GPT-5.5. Plus the stated-probability gut and two
#    repeat draws (noise), and the reasoned condition at medium.
run("terra_none_lp", lambda x: F.responses("gpt-6.1-terra", *t(x, GUT), team=TEAM, effort="none", max_output_tokens=16, top_logprobs=5), ITEMS)
run("terra_none_lp_rep1", lambda x: F.responses("gpt-6.1-terra", *t(x, GUT), team=TEAM, effort="none", max_output_tokens=16, top_logprobs=5, sample=1), ITEMS[:3])
run("terra_none_temp0", lambda x: F.responses("gpt-6.1-terra", *t(x, GUT), team=TEAM, effort="none", max_output_tokens=16, top_logprobs=5, temperature=0.0), ITEMS[:2])
run("terra_none_sp", lambda x: F.responses("gpt-6.1-terra", *t(x, SP), team=TEAM, effort="none", max_output_tokens=24), ITEMS)
run("terra_medium", lambda x: F.responses("gpt-6.1-terra", *sysu(x), team=TEAM, effort="medium", max_output_tokens=6000), ITEMS[:3])
run("terra_medium_lp", lambda x: F.responses("gpt-6.1-terra", *sysu(x), team=TEAM, effort="medium", max_output_tokens=6000, top_logprobs=5), ITEMS[:1])
run("gpt55_none_lp", lambda x: F.responses("gpt-5.5-2026-04-24", *t(x, GUT), team=TEAM, effort="none", max_output_tokens=16, top_logprobs=5), ITEMS[:2])
# 2. Sonnet 5.5: up-front thinking off (between_tools, no tools) and disabled; stated probability. Reasoned: adaptive, effort medium.
run("sonnet_between_sp", lambda x: F.messages("claude-sonnet-5-5", *t(x, SP), team=TEAM, thinking={"type": "between_tools"}, max_tokens=40), ITEMS)
run("sonnet_disabled_sp", lambda x: F.messages("claude-sonnet-5-5", *t(x, SP), team=TEAM, thinking={"type": "disabled"}, max_tokens=40), ITEMS[:2])
run("sonnet_adaptive_medium", lambda x: F.messages("claude-sonnet-5-5", *sysu(x), team=TEAM, thinking={"type": "adaptive"}, effort="medium", max_tokens=8000), ITEMS[:3])
# 3. Opus 5.5 at low (5 items) and high (2 items); Gemini 4 Neon at low (5 items).
run("opus_low_sp", lambda x: F.messages("claude-opus-5-5", *t(x, SP), team=TEAM, thinking={"type": "adaptive"}, effort="low", max_tokens=4000), ITEMS)
run("opus_high", lambda x: F.messages("claude-opus-5-5", *sysu(x), team=TEAM, thinking={"type": "adaptive"}, effort="high", max_tokens=12000), ITEMS[:2])
run("neon_low_sp", lambda x: F.chat_completions("gemini-4-neon", *t(x, SP), team=TEAM, effort="low", max_tokens=4000), ITEMS)
# 4. Gemini 4 chat completions with logprobs: rejected or ignored?
run("neon_logprobs", lambda x: F.chat_completions("gemini-4-neon", *t(x, GUT), team=TEAM, effort="low", max_tokens=2000, logprobs=True, top_logprobs=5), ITEMS[:1])
# 5. Ledger sees every call: compare the ledger delta with the sum of per-call costs (cache misses only).
calls = [r for v in res.values() if isinstance(v, list) for r in v if not r.get("error") and not r.get("cached")]
res["ledger_RBX4P"] = spent(); res["sum_call_costs"] = sum(r["cost"] for r in calls)
json.dump(res, open(OUT, "w"), indent=1)
say(f"done. RBX4P ledger ${spent():.4f}; sum of call costs ${res['sum_call_costs']:.4f}")
