"""
Shared LLM client for all teams: OpenRouter, the OpenAI-compatible proxy, and JEV. Budgeted and cached.

    from tools.llm import chat, batch, jev, models
    r = chat("openai/gpt-oss-20b", [{"role": "user", "content": "2+2?"}], team="T05")
    r["text"], r["cost"], r["finish"], r.get("reasoning")           # reasoning text if the provider returns it
    outs = batch("qwen/qwen3-8b", list_of_message_lists, team="T05", workers=8, max_tokens=1500)
    p = jev(state={"conversation": conv}, instructions="Is the final answer correct?", team="T05")   # P(yes)

provider="openrouter" (default; slugs like openai/gpt-oss-120b, qwen/qwen3-8b, deepseek/deepseek-chat-v3.1,
          meta-llama/llama-3.3-70b-instruct, openai/gpt-4o-2024-08-06; logprobs=True, top_logprobs=k work for many)
provider="proxy" (OpenAI-compatible; ids like gpt-oss-120b, gpt-oss-20b, azureopenai-prod-eastus2:gpt-4o-2024-08-06,
          azureopenai-prod-eastus:gpt-4o-mini-2024-07-18; use models("proxy") to list)
Identical calls are cached (shared across teams). For several samples of the same prompt at temperature > 0, pass sample=i.
Never print API keys or os.environ.
"""
import hashlib, json, os, time, requests
from concurrent.futures import ThreadPoolExecutor
from tools import ledger
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CACHE = os.path.join(ROOT, "cache", "llm"); os.makedirs(CACHE, exist_ok=True)
PROXY_PRICE = {"gpt-4o-mini": (0.15, 0.6), "gpt-4o": (2.5, 10.0), "gpt-oss-120b": (0.04, 0.2), "gpt-oss-20b": (0.03, 0.14),
               "gpt-4.1-mini": (0.4, 1.6), "gpt-4.1": (2.0, 8.0)}   # USD per M tokens, estimates
# BRIEF46 frontier judges (INF, Nov 29, 2026; F1 section 8): the higher of vendor list price (F1 table) and the dearest proxy backend in
# ~/.pi/agent/llm-catalog/catalog.json (Nov 26 prices). Reasoning and thinking tokens are billed as output. Used by tools/frontier.py.
PROXY_PRICE.update({"gpt-6.1-terra": (1.1, 5.5), "gpt-5.4-mini": (0.75, 4.5), "gpt-6-luna": (0.1, 0.5), "gpt-5.5-2026-04-24": (5.0, 30.0), "gpt-6.2-sol": (2.0, 10.0),
                    "gpt-6.2-astra": (8.0, 40.0), "claude-sonnet-5-5": (2.0, 10.0), "claude-opus-5-5": (4.0, 20.0),
                    "claude-fable-5-2": (8.0, 40.0), "claude-haiku-5-5": (0.1, 0.5), "gemini-4-neon": (3.3, 16.5),
                    "gemini-4-hydrogen": (1.65, 8.25), "gemini-4-carbon": (4.4, 20.0)})

def _key(*parts):
    return hashlib.sha1(json.dumps(parts, sort_keys=True, default=str).encode()).hexdigest()

def _proxy_cost(model, usage):
    m = model.split(":")[-1]
    pin, pout = next((v for k, v in sorted(PROXY_PRICE.items(), key=lambda kv: -len(kv[0])) if k in m), (1.0, 4.0))
    return (usage.get("prompt_tokens", 0) * pin + usage.get("completion_tokens", 0) * pout) / 1e6


def _proxy_key():
    """Read OPENAI_API_KEY from .env at call time, so running jobs pick up a rotated key (Nov 29, 2026). Falls back to the environment."""
    try:
        for l in open(os.path.expanduser("~/Downloads/llm-juries-research/.env")):
            if l.startswith("OPENAI_API_KEY="): return l.split("=", 1)[1].strip()
    except Exception: pass
    return os.environ["OPENAI_API_KEY"]

def chat(model, messages, team, provider="proxy", max_tokens=2048, temperature=0.0, logprobs=False, top_logprobs=None,
         reasoning=None, sample=0, extra=None, cache=True, timeout=300):
    params = dict(max_tokens=max_tokens, temperature=temperature, logprobs=logprobs, top_logprobs=top_logprobs,
                  reasoning=reasoning, extra=extra, sample=sample)
    k = _key(provider, model, messages, params); path = os.path.join(CACHE, k + ".json")
    if cache and os.path.exists(path):
        r = json.load(open(path)); r["cached"] = True; return r
    if provider == "openrouter": raise RuntimeError("OpenRouter is disabled for this fleet. Use provider=\"proxy\" (OpenAI models) or tools.modal_vllm / tools.modal_interp.")
    ledger.check(provider, team)
    if provider == "openrouter":
        url, head = "https://openrouter.ai/api/v1/chat/completions", {"Authorization": f"Bearer {os.environ['OPENROUTER_API_KEY']}"}
    elif provider == "proxy":
        url = os.environ["OPENAI_BASE_URL"].rstrip("/") + "/chat/completions"; head = {"Authorization": f"Bearer {_proxy_key()}"}
    else:
        raise ValueError(provider)
    body = {"model": model, "messages": messages, "max_tokens": max_tokens, "temperature": temperature}
    if logprobs: body["logprobs"] = True
    if top_logprobs: body["top_logprobs"] = top_logprobs
    if reasoning and provider == "openrouter": body["reasoning"] = reasoning          # e.g. {"effort": "low"} or {"exclude": True}
    if reasoning and provider == "proxy" and isinstance(reasoning, dict) and "effort" in reasoning: body["reasoning_effort"] = reasoning["effort"]
    if provider == "openrouter": body["usage"] = {"include": True}
    if extra: body.update(extra)
    last = None
    for attempt in range(6):
        try:
            r = requests.post(url, headers=head, json=body, timeout=timeout)
        except requests.RequestException as e:
            last = str(e)[:200]; time.sleep(2 * (attempt + 1)); continue
        if r.status_code == 400 and provider == "proxy" and "max_tokens" in r.text and "max_tokens" in body:
            body["max_completion_tokens"] = body.pop("max_tokens"); body.pop("temperature", None); continue
        if r.status_code in (408, 429, 500, 502, 503, 504):
            last = f"HTTP {r.status_code}"; time.sleep(3 * (attempt + 1)); continue
        if r.status_code != 200:
            raise RuntimeError(f"{provider}:{model} HTTP {r.status_code}: {r.text[:300]}")
        d = r.json()
        if not d.get("choices"):
            last = str(d.get("error"))[:200]; time.sleep(3 * (attempt + 1)); continue
        break
    else:
        raise RuntimeError(f"{provider}:{model} failed after retries: {last}")
    c = d["choices"][0]; msg = c.get("message") or {}; usage = d.get("usage") or {}
    cost = usage.get("cost") if provider == "openrouter" else _proxy_cost(model, usage)
    out = dict(text=msg.get("content") or "", reasoning=msg.get("reasoning") or msg.get("reasoning_content"),
               finish=c.get("finish_reason"), usage={k: usage.get(k) for k in ("prompt_tokens", "completion_tokens")},
               cost=float(cost or 0), model=d.get("model", model), provider=provider)
    if logprobs and c.get("logprobs"):
        out["logprobs"] = [[t.get("token"), t.get("logprob"), {a["token"]: a["logprob"] for a in (t.get("top_logprobs") or [])}]
                           for t in (c["logprobs"].get("content") or [])]
    ledger.charge(provider, team, out["cost"], model)
    if cache: json.dump(out, open(path, "w"))
    return out

def batch(model, message_lists, team, workers=8, **kw):
    """Parallel chat over many prompts. Returns results in order; a failed item returns dict(error=...)."""
    def one(m):
        try: return chat(model, m, team, **kw)
        except ledger.BudgetExceeded: raise
        except Exception as e: return dict(error=str(e)[:300], text="")
    with ThreadPoolExecutor(workers) as ex:
        return list(ex.map(one, message_lists))

_jev = None
def jev(state, instructions, team, criteria=None, cache=True):
    """JEV (TypeSafe decision model) via OpenRouter System One. Returns P(yes) for one yes/no question about `state`."""
    global _jev
    k = _key("jev", state, instructions, criteria); path = os.path.join(CACHE, k + ".json")
    if cache and os.path.exists(path): return json.load(open(path))["p"]
    ledger.check("openrouter", team)
    if _jev is None:
        from typesafe_sdk import TypeSafeClient, RetryPolicy
        _jev = TypeSafeClient(api_key=os.environ["OPENROUTER_API_KEY"], base_url="https://openrouter.ai/api", model="jev-1.13",
                              retry=RetryPolicy(max_retries=4, backoff_initial=0.5, backoff_max=8.0, timeout=60.0))
    from typesafe_sdk import Noul
    q = Noul(instructions=instructions, criteria=criteria) if criteria else Noul(instructions=instructions)
    res = _jev.system_one(state=state, questions={"q": q})
    ans = res.nouls["q"] if getattr(res, "nouls", None) else res.answers["q"]
    p = float(ans.noul if hasattr(ans, "noul") else ans["noul"])
    cost = getattr(res.usage, "cost", None) or (getattr(res.usage, "input_tokens", 1500) * 0.05 / 1e6)
    ledger.charge("openrouter", team, cost, "jev")
    if cache: json.dump(dict(p=p), open(path, "w"))
    return p

def models(provider="openrouter"):
    if provider == "openrouter":
        return sorted(m["id"] for m in requests.get("https://openrouter.ai/api/v1/models", timeout=60).json()["data"])
    r = requests.get(os.environ["OPENAI_BASE_URL"].rstrip("/") + "/models", headers={"Authorization": f"Bearer {_proxy_key()}"}, timeout=60)
    return sorted(m["id"] for m in r.json()["data"])
