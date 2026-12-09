"""
BACKEND NOTE (Nov 23, 2026): judge sampling now runs on vLLM servers on Isaac's Modal (tools/modal_serve.py), not Tinker.
Same functions, same cache. Served models: openai/gpt-oss-120b, openai/gpt-oss-20b, Qwen/Qwen3.6-35B-A3B,
nvidia/NVIDIA-Nemotron-3.5-Lightning-30B-A3B-BF16. Other models (Kimi, Nemotron Super, Qwen3.5-397B) raise a clear error.
Spend is charged to ledger provider "modalj" at the same per-token prices (team caps unchanged); real GPU dollars are
metered by tools/modal_meter.py, which blocks all calls at the hard cap (cache/MODAL_BLOCK).

Tinker (Thinking Machines) sampling for open-weights judges, with disk cache and ledger caps. Priority backend (with Modal).

    from tools.tinker_llm import chat, sample_raw, verdict_margin, models
    outs = chat("openai/gpt-oss-20b", [msgs1, msgs2], team="F01", reasoning_effort="low", max_tokens=4096)
    outs = sample_raw("openai/gpt-oss-20b", [harmony_text_with_prefill], team="F02", max_tokens=600, temperature=1.0, n=4, seed=0)
    m = verdict_margin("openai/gpt-oss-20b", [prefix_ending_in_VERDICT_colon], team="F01")   # log P(" INCORRECT") - log P(" CORRECT")

Each result dict: text (decoded, special tokens kept), final (text after the last final-channel header, if any),
n_in, n_out, finish ("stop"|"length"), and for n > 1 a list under "samples". Results are cached by (model, prompt, params).
Raw prompts: pass fully rendered text (e.g. tools.modal_interp.harmony_prompt(...) plus "<|channel|>analysis<|message|>" + prefix).
Models: openai/gpt-oss-20b, openai/gpt-oss-120b, deepseek-ai/DeepSeek-V3.1, Qwen/Qwen3-8B, Qwen/Qwen3.5-9B(-Base), Qwen/Qwen3.6-35B-A3B,
Qwen/Qwen3.5-35B-A3B-Base, nvidia Nemotron, moonshotai/Kimi-K2.6, ... (models() lists all). gpt-oss-safeguard is NOT on Tinker (use Modal).
Cost is estimated from token counts x the price table below (Tinker docs, fetched Oct 5 2026; conservative) and charged to the
ledger under provider "tinker" before results are returned; a BudgetExceeded error means stop and report.
"""
import hashlib, json, os, sys, threading
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from tools import ledger

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CACHE = os.path.join(ROOT, "cache", "tinker"); os.makedirs(CACHE, exist_ok=True)
PRICE = {  # $ per million tokens (in, out); unknown models fall back to DEFAULT
    "openai/gpt-oss-20b": (0.18, 0.45), "openai/gpt-oss-120b": (0.33, 0.84), "deepseek-ai/DeepSeek-V3.1": (1.695, 4.215),
    "Qwen/Qwen3.5-4B": (0.33, 1.005), "Qwen/Qwen3.5-9B": (0.66, 1.995), "Qwen/Qwen3.6-35B-A3B": (0.54, 1.335),
    "nvidia/NVIDIA-Nemotron-3-Nano-30B-A3B-BF16": (0.195, 0.495), "nvidia/NVIDIA-Nemotron-3-Super-120B-A12B-BF16": (0.57, 1.44),
    # added Nov 2 by the orchestrator from the list prices in oct25/M07/tinker_pricing_page.txt (PANELA/PANELB found DEFAULT under-charging)
    "moonshotai/Kimi-K2.6": (2.205, 5.49), "Qwen/Qwen3.8-27B": (0.6975, 5.595), "Qwen/Qwen3-8B": (0.195, 0.60), "Qwen/Qwen3.5-397B-A17B": (1.65, 7.50),
}
DEFAULT = (1.0, 3.0)
_lock = threading.Lock(); _clients = {}; _service = None
BACKEND = os.environ.get("JUDGE_BACKEND", "modal")
PROV = "modalj" if BACKEND == "modal" else "tinker"
URLS = os.path.join(ROOT, "tools", "modal_serve_urls.json")
BLOCK = os.path.join(ROOT, "cache", "MODAL_BLOCK")
_toks = {}


class _Modal:
    """Minimal client for a vLLM OpenAI-compatible server on Modal (raw completions with token ids, prompt logprobs)."""
    def __init__(self, model):
        urls = json.load(open(URLS))
        if model not in urls:
            raise ValueError(f"{model} is not served on Modal. Served: {sorted(urls)}")
        self.model, self.url = model, urls[model].rstrip("/") + "/v1/completions"

    def post(self, body, tries=8):
        import requests, time
        if os.path.exists(BLOCK):
            raise ledger.BudgetExceeded("Modal hard cap reached (cache/MODAL_BLOCK). Stop spending and report what you have.")
        last = None
        for k in range(tries):
            try:
                r = requests.post(self.url, json=dict(body, model=self.model), timeout=3600)
                if r.status_code == 200: return r.json()
                last = f"HTTP {r.status_code}: {r.text[:300]}"
                if r.status_code in (400, 404, 422): raise ValueError(last)
            except (requests.ConnectionError, requests.Timeout) as e:
                last = f"{type(e).__name__}: {e}"
            time.sleep(min(20 * (k + 1), 120))
        raise RuntimeError(f"Modal server for {self.model} failed after {tries} tries: {last}")


def _base(model):
    """BRIEF46 plant adapters ("openai/gpt-oss-20b-plant-<name>", tools/modal_plant.py) use their base model's tokenizer and price."""
    return model.split("-plant-")[0] if "-plant-" in model else model


def _tokenizer(model):
    if model not in _toks:
        from transformers import AutoTokenizer
        _toks[model] = AutoTokenizer.from_pretrained(_base(model), trust_remote_code=True)
    return _toks[model]


def _modal_sample(c, tok, ids, max_tokens, temperature, n, seed, stop, topk):
    body = dict(prompt=ids, max_tokens=max_tokens, temperature=temperature, n=n, seed=seed, stop=stop,
                skip_special_tokens=False, spaces_between_special_tokens=False, return_token_ids=True)
    if topk: body["logprobs"] = topk
    d = c.post({k: v for k, v in body.items() if v is not None})
    out = []
    for ch in sorted(d["choices"], key=lambda x: x.get("index", 0)):
        tids = ch.get("token_ids")
        text = tok.decode(tids, skip_special_tokens=False) if tids is not None else ch["text"]
        n_out = len(tids) if tids is not None else len(tok.encode(ch["text"], add_special_tokens=False))
        s = dict(text=text, final=_final(text), n_out=n_out, finish=str(ch.get("finish_reason") or ""))
        if topk and ch.get("logprobs"): s["logprobs"] = ch["logprobs"].get("token_logprobs")
        out.append(s)
    return out


def _svc():
    global _service
    if _service is None:
        import tinker
        _service = tinker.ServiceClient()
    return _service


def _client(model):
    with _lock:
        if model not in _clients:
            if BACKEND == "modal":
                _clients[model] = (_Modal(model), _tokenizer(model))
            else:
                c = _svc().create_sampling_client(base_model=model)
                _clients[model] = (c, c.get_tokenizer())
        return _clients[model]


def models():
    if BACKEND == "modal": return sorted(json.load(open(URLS)))
    return [m.model_name for m in _svc().get_server_capabilities().supported_models]


def _cost(model, n_in, n_out):
    pin, pout = PRICE.get(_base(model), DEFAULT)
    return (n_in * pin + n_out * pout) / 1e6


def _key(*parts):
    return hashlib.sha256(json.dumps(parts, sort_keys=True, default=str).encode()).hexdigest()[:32]


def _final(text):
    tag = "<|channel|>final<|message|>"
    return text.rsplit(tag, 1)[1].replace("<|return|>", "").replace("<|end|>", "").strip() if tag in text else ""


def render(model, messages, reasoning_effort=None, add_generation_prompt=True):
    """Chat messages -> the exact prompt text the model sees (tokenizer chat template; harmony for gpt-oss)."""
    _, tok = _client(model)
    kw = {"reasoning_effort": reasoning_effort} if reasoning_effort else {}
    return tok.apply_chat_template(messages, tokenize=False, add_generation_prompt=add_generation_prompt, **kw)


def sample_raw(model, prompts, team, max_tokens=2048, temperature=0.0, n=1, seed=None, stop=None, topk_logprobs=0, est_out=None):
    """Sample continuations of fully rendered prompt strings. Returns one dict per prompt (with 'samples' if n > 1)."""
    if BACKEND != "modal": from tinker import types
    c, tok = _client(model)
    params = dict(max_tokens=max_tokens, temperature=temperature, n=n, seed=seed, stop=stop, topk=topk_logprobs)
    keys = [_key("sample", model, p, params) for p in prompts]
    paths = [os.path.join(CACHE, k + ".json") for k in keys]
    todo = [i for i, p in enumerate(paths) if not os.path.exists(p)]
    if todo:
        toks = {i: tok.encode(prompts[i], add_special_tokens=False) for i in todo}
        est = sum(_cost(model, len(toks[i]), n * (est_out or max_tokens // 4)) for i in todo)
        ledger.check(PROV, team, est)
        if BACKEND == "modal":
            from concurrent.futures import ThreadPoolExecutor
            with ThreadPoolExecutor(max_workers=min(64, len(todo))) as ex:
                res = dict(zip(todo, ex.map(lambda i: _modal_sample(c, tok, toks[i], max_tokens, temperature, n, seed, stop, topk_logprobs), todo)))
            spent = 0.0
            for i in todo:
                samples = res[i]; n_out = sum(x["n_out"] for x in samples); cost = _cost(model, len(toks[i]), n_out); spent += cost
                out = dict(samples[0], n_in=len(toks[i]), cost=cost, model=model, backend="modal") if n == 1 else dict(samples=samples, n_in=len(toks[i]), cost=cost, model=model, backend="modal")
                tmp = paths[i] + ".tmp"; json.dump(out, open(tmp, "w")); os.replace(tmp, paths[i])
            ledger.charge(PROV, team, spent, f"{model} x{len(todo)} n={n} (modal)")
            return [json.load(open(p)) for p in paths]
        sp = types.SamplingParams(max_tokens=max_tokens, temperature=temperature, seed=seed, stop=stop)
        futs = {i: c.sample(prompt=types.ModelInput.from_ints(toks[i]), num_samples=n, sampling_params=sp,
                            topk_sample_logprobs=topk_logprobs) for i in todo}
        spent = 0.0
        for i, f in futs.items():
            r = f.result(); samples = []
            for s in r.sequences:
                ids = list(s.tokens); text = tok.decode(ids, skip_special_tokens=False)
                d = dict(text=text, final=_final(text), n_out=len(ids), finish=str(getattr(s, "stop_reason", "")))
                if topk_logprobs and getattr(s, "logprobs", None) is not None:
                    d["logprobs"] = list(s.logprobs)
                samples.append(d)
            n_out = sum(s["n_out"] for s in samples); cost = _cost(model, len(toks[i]), n_out); spent += cost
            out = dict(samples[0], n_in=len(toks[i]), cost=cost, model=model) if n == 1 else dict(samples=samples, n_in=len(toks[i]), cost=cost, model=model)
            tmp = paths[i] + ".tmp"; json.dump(out, open(tmp, "w")); os.replace(tmp, paths[i])
        ledger.charge("tinker", team, spent, f"{model} x{len(todo)} n={n}")
    return [json.load(open(p)) for p in paths]


def chat(model, message_lists, team, reasoning_effort=None, **kw):
    """Chat messages (list of message lists) -> sample_raw on the rendered prompts."""
    return sample_raw(model, [render(model, m, reasoning_effort) for m in message_lists], team, **kw)


def continuation_logprob(model, prefixes, continuations, team):
    """Teacher-forced sum of log P(continuation tokens | prefix) for each (prefix, continuation) pair (compute_logprobs)."""
    if BACKEND != "modal": from tinker import types
    c, tok = _client(model)
    out, futs, n_in = [None] * len(prefixes), {}, 0
    for i, (p, cont) in enumerate(zip(prefixes, continuations)):
        path = os.path.join(CACHE, _key("lp", model, p, cont) + ".json")
        if os.path.exists(path):
            out[i] = json.load(open(path)); continue
        a = tok.encode(p, add_special_tokens=False); b = tok.encode(p + cont, add_special_tokens=False)
        k = len(b) - len(a)
        assert b[:len(a)] == a and k > 0, "continuation does not tokenize cleanly after the prefix"
        futs[i] = ((b, k) if BACKEND == "modal" else c.compute_logprobs(types.ModelInput.from_ints(b), prompt_logprobs_last_n=k), k, path); n_in += len(b)
    if futs and BACKEND == "modal":
        ledger.check(PROV, team, _cost(model, n_in, 0))
        def one(bk):
            b, k = bk
            d = c.post(dict(prompt=b, max_tokens=1, temperature=0.0, prompt_logprobs=0))
            pl = d["choices"][0]["prompt_logprobs"]
            return float(sum(next(iter(v.values()))["logprob"] if str(b[j]) not in v else v[str(b[j])]["logprob"] for j, v in enumerate(pl) if j >= len(b) - k and v))
        from concurrent.futures import ThreadPoolExecutor
        with ThreadPoolExecutor(max_workers=min(64, len(futs))) as ex:
            vals = dict(zip(futs, ex.map(lambda i: one(futs[i][0]), list(futs))))
        for i, (bk, k, path) in futs.items():
            v = dict(lp=vals[i], n_tok=k); json.dump(v, open(path, "w")); out[i] = v
        ledger.charge(PROV, team, _cost(model, n_in, 0), f"{model} logprobs x{len(futs)} (modal)")
        futs = {}
    if futs:
        ledger.check("tinker", team, _cost(model, n_in, 0))
        for i, (f, k, path) in futs.items():
            lps = f.result(); v = dict(lp=float(sum(x for x in lps[-k:] if x is not None)), n_tok=k)
            json.dump(v, open(path, "w")); out[i] = v
        ledger.charge("tinker", team, _cost(model, n_in, 0), f"{model} logprobs x{len(futs)}")
    return [o["lp"] for o in out]


def verdict_margin(model, prefixes, team, pos=" CORRECT", neg=" INCORRECT"):
    """log P(neg) - log P(pos) after each prefix (prefix should end with 'VERDICT:'). Negative = the model says CORRECT."""
    lp_pos = continuation_logprob(model, prefixes, [pos] * len(prefixes), team)
    lp_neg = continuation_logprob(model, prefixes, [neg] * len(prefixes), team)
    return [n_ - p_ for p_, n_ in zip(lp_pos, lp_neg)]
