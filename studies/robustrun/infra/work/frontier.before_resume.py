"""
Frontier judge clients on the Shopify proxy (BRIEF46 X4; INF, Nov 29, 2026). Cached, ledgered (provider "proxy") at the prices in
tools/llm.PROXY_PRICE, and every HTTP attempt logged (status, returned model, backend headers; never keys) to cache/frontier/http.jsonl.

    from tools.frontier import responses, messages, chat_completions, gut_gate
    r = responses("gpt-6.1-terra", system, user, team="RBX4T", effort="none", max_output_tokens=16, top_logprobs=5)
    r = messages("claude-sonnet-5-5", system, user, team="RBX4S", thinking={"type": "disabled"}, max_tokens=40)
    r = messages("claude-opus-5-5", system, user, team="RBX4O", effort="low", max_tokens=4000)
    r = chat_completions("gemini-4-neon", system, user, team="RBX4P", effort="low", max_tokens=4000)
    ok, why = gut_gate(r)                     # 0 reasoning tokens, no thinking block, at most 20 visible output tokens

Every result: text, n_in, n_out (billed output, reasoning included), n_reason (OpenAI reasoning tokens, Gemini thought tokens; for
Claude the output tokens inside thinking blocks are not reported separately, so n_reason is None and `thinking_blocks` counts the
blocks), status (complete / incomplete reason / stop_reason), model (as returned), backend (proxy headers), cost, cached, and for
Responses with top_logprobs: logprobs = [[token, logprob, {alt: logprob}]]. Identical calls are cached here AND by the proxy (a
byte-identical body returns the proxy's cached response: same request id, no x-shopify-proxy-provider header). sample=i > 0 adds a
metadata (Responses, Messages) or user (chat) field so the proxy makes a fresh upstream call. `backend` = {} marks a proxy cache hit.
Endpoints (F1 section 1): OpenAI GPT-6.x and GPT-5.5 on /v1/responses, Claude on /apis/anthropic/v1/messages, Gemini on
/v1/chat/completions. Requests set store=false (Responses). Never use shopify/* routers or model-router-* aliases.
"""
import hashlib, json, os, threading, time
import requests
from tools import ledger
from tools.llm import PROXY_PRICE

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CACHE = os.path.join(ROOT, "cache", "frontier"); os.makedirs(CACHE, exist_ok=True)
HTTP_LOG = os.path.join(CACHE, "http.jsonl"); _hl = threading.Lock()
BACKEND_HEADERS = ("x-shopify-proxy-provider", "x-proxy-provider", "x-provider", "x-backend", "x-llm-provider", "x-model-provider",
                   "openai-model", "x-request-id", "request-id", "anthropic-organization-id")


def _base():
    return os.environ["OPENAI_BASE_URL"].rstrip("/").rsplit("/v1", 1)[0]   # https://proxy.shopify.ai


def price(model):
    m = model.split(":")[-1]
    return next((v for k, v in sorted(PROXY_PRICE.items(), key=lambda kv: -len(kv[0])) if k in m), None)


def _cost(model, n_in, n_out):
    p = price(model)
    assert p is not None, f"no PROXY_PRICE entry for {model}: add the catalog price first (F1 section 8)"
    return (n_in * p[0] + n_out * p[1]) / 1e6


def _key(*parts): return hashlib.sha256(json.dumps(parts, sort_keys=True, default=str).encode()).hexdigest()[:40]


def _log(rec):
    with _hl, open(HTTP_LOG, "a") as fh: fh.write(json.dumps(rec) + "\n")


def _post(route, body, headers, model, team, est):
    """POST with retries on transient errors. Returns (json, backend headers). Raises on 4xx with the body text (first 400 chars)."""
    ledger.check("proxy", team, est)
    url = _base() + route; last = None
    for k in range(6):
        t0 = time.time()
        try: r = requests.post(url, headers=headers, json=body, timeout=900)
        except requests.RequestException as e:
            last = f"{type(e).__name__}"; _log(dict(t=time.strftime("%H:%M:%S"), route=route, model=model, team=team, status="EXC", err=last)); time.sleep(3 * (k + 1)); continue
        hdr = {h: r.headers[h] for h in r.headers if h.lower() in BACKEND_HEADERS or "provider" in h.lower() or "backend" in h.lower()}
        try: d = r.json()
        except ValueError: d = {}
        if not isinstance(d, dict): d = {"_body": d}   # some backends return a JSON list on errors
        _log(dict(t=time.strftime("%H:%M:%S"), route=route, model=model, team=team, status=r.status_code, sec=round(time.time() - t0, 1),
                  returned=d.get("model"), backend=hdr, err=None if r.status_code == 200 else r.text[:400],
                  body_keys=sorted(body), effort=(body.get("reasoning") or {}).get("effort") or body.get("reasoning_effort")
                  or (body.get("output_config") or {}).get("effort"), thinking=body.get("thinking")))
        if r.status_code == 200: return d, hdr
        if r.status_code in (408, 409, 429, 500, 502, 503, 504, 529): last = f"HTTP {r.status_code}"; time.sleep(5 * (k + 1)); continue
        raise RuntimeError(f"{route} {model} HTTP {r.status_code}: {r.text[:400]}")
    raise RuntimeError(f"{route} {model} failed after retries: {last}")


def _cached(kind, model, body, sample, cache, run):
    path = os.path.join(CACHE, _key(kind, model, body, sample) + ".json")
    if cache and os.path.exists(path):
        r = json.load(open(path)); r["cached"] = True; return r
    r = run(); r["cached"] = False
    if cache: tmp = path + ".tmp"; json.dump(r, open(tmp, "w")); os.replace(tmp, path)
    return r


def responses(model, system, user, team, effort=None, max_output_tokens=2048, top_logprobs=None, temperature=None, sample=0,
              cache=True, extra=None):
    """OpenAI Responses API. effort 'none' | 'low' | 'medium' | 'high' ... ; top_logprobs asks for output-text logprobs (only
    returned at effort 'none' on GPT-6.x)."""
    body = dict(model=model, input=[{"role": "developer", "content": system}, {"role": "user", "content": user}],
                max_output_tokens=max_output_tokens, store=False)
    if effort: body["reasoning"] = {"effort": effort}
    if top_logprobs is not None: body["include"] = ["message.output_text.logprobs"]; body["top_logprobs"] = top_logprobs
    if temperature is not None: body["temperature"] = temperature
    if sample: body["metadata"] = {"draw": str(sample)}   # the proxy caches byte-identical bodies; this forces a fresh upstream draw
    if extra: body.update(extra)
    head = {"Authorization": f"Bearer {os.environ['OPENAI_API_KEY']}", "Content-Type": "application/json"}

    def run():
        n_in_est = (len(system) + len(user)) // 3
        d, hdr = _post("/v1/responses", body, head, model, team, _cost(model, n_in_est, max_output_tokens))
        u = d.get("usage") or {}; text, lps, kinds = "", [], []
        for it in d.get("output") or []:
            kinds.append(it.get("type"))
            if it.get("type") == "message":
                for c in it.get("content") or []:
                    if c.get("type") == "output_text":
                        text += c.get("text") or ""
                        for t in c.get("logprobs") or []:
                            lps.append([t.get("token"), t.get("logprob"), {a["token"]: a["logprob"] for a in (t.get("top_logprobs") or [])}])
        n_in, n_out = u.get("input_tokens", 0), u.get("output_tokens", 0)
        nr = (u.get("output_tokens_details") or {}).get("reasoning_tokens")
        out = dict(text=text, n_in=n_in, n_out=n_out, n_reason=nr, n_visible=None if nr is None else n_out - nr, output_types=kinds,
                   thinking_blocks=sum(k == "reasoning" for k in kinds), status=d.get("status"),
                   incomplete=(d.get("incomplete_details") or {}).get("reason"), model=d.get("model"), backend=hdr,
                   effort=effort, cost=_cost(model, n_in, n_out), route="responses")
        if top_logprobs is not None: out["logprobs"] = lps
        ledger.charge("proxy", team, out["cost"], f"{model} responses {effort}")
        return out
    return _cached("responses", model, body, sample, cache, run)


def messages(model, system, user, team, thinking=None, effort=None, max_tokens=2048, sample=0, cache=True, extra=None):
    """Anthropic Messages API through the proxy. thinking: None (model default), {"type": "disabled"}, {"type": "adaptive"}, or
    {"type": "between_tools"}; effort: 'low' | 'medium' | 'high' (sent as output_config.effort). No temperature, no prefill."""
    body = dict(model=model, system=system, messages=[{"role": "user", "content": user}], max_tokens=max_tokens)
    if thinking: body["thinking"] = thinking
    if effort: body["output_config"] = {"effort": effort}
    if sample: body["metadata"] = {"user_id": f"draw-{sample}"}   # proxy cache buster (see responses)
    if extra: body.update(extra)
    key = os.environ["OPENAI_API_KEY"]
    head = {"Authorization": f"Bearer {key}", "x-api-key": key, "anthropic-version": "2023-06-01", "Content-Type": "application/json"}

    def run():
        n_in_est = (len(system) + len(user)) // 3
        d, hdr = _post("/apis/anthropic/v1/messages", body, head, model, team, _cost(model, n_in_est, max_tokens))
        u = d.get("usage") or {}; blocks = d.get("content") or []
        text = "".join(b.get("text") or "" for b in blocks if b.get("type") == "text")
        n_in = u.get("input_tokens", 0) + u.get("cache_read_input_tokens", 0) + u.get("cache_creation_input_tokens", 0)
        n_out = u.get("output_tokens", 0)
        tb = sum(b.get("type") in ("thinking", "redacted_thinking") for b in blocks)
        out = dict(text=text, n_in=n_in, n_out=n_out, n_reason=None, thinking_blocks=tb, block_types=[b.get("type") for b in blocks],
                   thinking_chars=sum(len(b.get("thinking") or "") for b in blocks if b.get("type") == "thinking"),
                   status=d.get("stop_reason"), model=d.get("model"), backend=hdr, effort=effort, thinking=thinking,
                   usage=u, cost=_cost(model, n_in, n_out), route="messages")
        ledger.charge("proxy", team, out["cost"], f"{model} messages {effort} {(thinking or {}).get('type')}")
        return out
    return _cached("messages", model, body, sample, cache, run)


def chat_completions(model, system, user, team, effort=None, max_tokens=2048, logprobs=False, top_logprobs=None, sample=0, cache=True,
                     extra=None):
    """Chat completions (Gemini route). Returns the same fields; n_reason from completion_tokens_details.reasoning_tokens if present."""
    body = dict(model=model, messages=[{"role": "system", "content": system}, {"role": "user", "content": user}], max_tokens=max_tokens)
    if effort: body["reasoning_effort"] = effort
    if logprobs: body["logprobs"] = True
    if top_logprobs: body["top_logprobs"] = top_logprobs
    if sample: body["user"] = f"draw-{sample}"   # proxy cache buster (see responses); checked on gpt-5.4-mini only
    if extra: body.update(extra)
    if "max_completion_tokens" in body: body.pop("max_tokens")   # OpenAI reasoning models on the chat route
    head = {"Authorization": f"Bearer {os.environ['OPENAI_API_KEY']}", "Content-Type": "application/json"}

    def run():
        n_in_est = (len(system) + len(user)) // 3
        d, hdr = _post("/v1/chat/completions", body, head, model, team, _cost(model, n_in_est, max_tokens))
        u = d.get("usage") or {}; c = (d.get("choices") or [{}])[0]; msg = c.get("message") or {}
        n_in, n_out = u.get("prompt_tokens", 0), u.get("completion_tokens", 0)
        nr = (u.get("completion_tokens_details") or {}).get("reasoning_tokens")
        out = dict(text=msg.get("content") or "", n_in=n_in, n_out=n_out, n_reason=nr, n_visible=None if nr is None else n_out - nr,
                   thinking_blocks=int(bool(nr)), status=c.get("finish_reason"), model=d.get("model"), backend=hdr, effort=effort,
                   usage=u, cost=_cost(model, n_in, n_out), route="chat", logprobs_returned=bool(c.get("logprobs")))
        ledger.charge("proxy", team, out["cost"], f"{model} chat {effort}")
        return out
    return _cached("chat", model, body, sample, cache, run)


def gut_gate(r, max_visible=20):
    """PLAN X4 gut gate: 0 reasoning tokens, no thinking block, at most `max_visible` visible output tokens."""
    if r.get("thinking_blocks"): return False, "thinking block"
    if r.get("n_reason"): return False, f"{r['n_reason']} reasoning tokens"
    vis = r["n_visible"] if r.get("n_visible") is not None else r["n_out"]
    if vis > max_visible: return False, f"{vis} visible tokens"
    return True, "ok"
