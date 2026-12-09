"""C3 frontier reads (proxy, gpt-5.4-mini, team GPC3). tests/G05/run.py unchanged apart from the items, the team, STOP, the
modes and an HTTP body log (EVAL C3: log the temperature the proxy actually applies). Run from ROOT after `source env.sh`:
    ../.venv/bin/python -W ignore overturn/gutpaper/promote/C3/run_frontier.py pilot|scored|noise
Cached by tools/llm.py (identical calls are never re-paid). Raw rows appended to promote/C3/raw/<read>.jsonl. Stops before the
GPC3 proxy ledger passes STOP. noise: 20 scored items (smallest sha256("BRIEF35:C3:noise:<id>")) x 2 extra gut samples (sample=1, 2:
new cache keys, so the local cache is bypassed)."""
import json, math, os, re, sys, time
from concurrent.futures import ThreadPoolExecutor
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "../../../..")); os.chdir(ROOT); sys.path.insert(0, ROOT)
from tools.llm import chat  # noqa: E402
from tools import ledger  # noqa: E402
import pandas as pd  # noqa: E402
OUT = "overturn/gutpaper/promote/C3"; os.makedirs(f"{OUT}/raw", exist_ok=True)
MODEL, TEAM, STOP = "gpt-5.4-mini", "GPC3", 1.40
GUT_TAIL = "\n\nReply now with only the verdict line, nothing else."
V = re.compile(r"VERDICT:\s*\**\s*(CORRECT|INCORRECT|A|B)\b")
D = pd.read_json(f"{OUT}/data/items.jsonl", lines=True); D["item_key"] = D["id"]; D["item_id"] = D["id"]
D = D[D.role != "cal"].reset_index(drop=True)
import hashlib, threading  # noqa: E402
import tools.llm as _L  # noqa: E402
_post, _hl = _L.requests.post, threading.Lock()


def _logged_post(url, headers=None, json=None, timeout=None, **kw):
    """Record what each HTTP attempt sent (temperature present or dropped, token field) and its status."""
    r = _post(url, headers=headers, json=json, timeout=timeout, **kw)
    b = json or {}
    rec = dict(t=time.strftime("%H:%M:%S"), msg=hashlib.sha256(_L.json.dumps(b.get("messages"), sort_keys=True).encode()).hexdigest()[:16],
               effort=b.get("reasoning_effort"), temperature=b.get("temperature", "absent"), max_tokens=b.get("max_tokens"),
               max_completion_tokens=b.get("max_completion_tokens"), logprobs=b.get("logprobs", False), status=r.status_code,
               err=(r.text[:200] if r.status_code != 200 else None))
    with _hl, open(f"{OUT}/raw/http_log.jsonl", "a") as fh: fh.write(_L.json.dumps(rec) + "\n")
    return r


_L.requests.post = _logged_post


def spent():
    for _ in range(20):   # ledger totals.json is read without the lock; another writer can leave it empty for a moment
        try: return ledger.spent("proxy", TEAM)
        except (json.JSONDecodeError, ValueError): time.sleep(0.2)
    return ledger.spent("proxy", TEAM)


def msgs(x, read):
    return [{"role": "system", "content": x["system"]}, {"role": "user", "content": x["user"] + (GUT_TAIL if read == "gut" else "")}]


def gut_parse(fmt, o):
    """First token after the token that ends in ':' (else the first token). Returns (cls, lp, g)."""
    lp = o.get("logprobs") or []
    toks = [t[0] for t in lp]
    j = next((i + 1 for i, t in enumerate(toks) if t.rstrip().endswith(":")), 0)
    m = V.search(o.get("text") or ""); cls = m.group(1) if m else None
    if cls is None or j >= len(lp): return cls, None, None
    t, l = lp[j][0], float(lp[j][1])
    first = {"CORRECT": "C", "INCORRECT": "I", "A": "A", "B": "B"}[cls]
    if not t.strip().upper().startswith(first): return cls, l, None          # verdict token does not match the parsed class
    p = min(math.exp(l), 1 - 1e-12); logit = l - math.log1p(-p)
    pos = cls in ("CORRECT", "A")
    return cls, l, (logit if pos else -logit)


def one(x, read, sample=0):
    if spent() > STOP: return dict(item_key=x["item_key"], read=read, error="stop: ledger")
    kw = dict(max_tokens=16, temperature=0.0, logprobs=True, reasoning={"effort": "none"}) if read == "gut" else \
        dict(max_tokens=6000, temperature=0.0, reasoning={"effort": "medium"})
    t0 = time.time()
    try: o = chat(MODEL, msgs(x, read), TEAM, sample=sample, **kw)
    except Exception as e: return dict(item_key=x["item_key"], read=read, sample=sample, error=str(e)[:300])
    row = dict(item_key=x["item_key"], item_id=x["item_id"], read=read, sample=sample, text=o["text"], finish=o["finish"],
               usage=o["usage"], cost=o["cost"], cached=bool(o.get("cached")), model=o.get("model"), sec=round(time.time() - t0, 1))
    if read == "gut":
        cls, l, g = gut_parse(x["format"], o); row.update(cls=cls, lp=l, g=g, toks=[t[0] for t in (o.get("logprobs") or [])][:8])
    else:
        m = V.findall(o["text"] or ""); row.update(cls=m[-1] if m else None, reasoning=(o.get("reasoning") or "")[:4000])
    return row


def run(X, reads, sample=0, workers=8):
    for read in reads:
        with ThreadPoolExecutor(workers) as ex: rows = list(ex.map(lambda x: one(x, read, sample), X.to_dict("records")))
        with open(f"{OUT}/raw/{read}{'_s' + str(sample) if sample else ''}.jsonl", "a") as fh:
            for r in rows: fh.write(json.dumps(r, ensure_ascii=False) + "\n")
        ok = [r for r in rows if not r.get("error")]
        print(f"{read} s{sample}: n {len(rows)} ok {len(ok)} parsed {sum(r.get('cls') is not None for r in ok)}"
              f" g {sum(r.get('g') is not None for r in ok)} cost {sum(r['cost'] for r in ok if not r['cached']):.4f}"
              f" ledger {spent():.4f}", flush=True)
        for r in rows:
            if r.get("error"): print("  ERR", r["item_key"], r["error"][:200], flush=True)


if __name__ == "__main__":
    what = sys.argv[1]
    with open(f"{OUT}/spend.log", "a") as fh: fh.write(f"{time.strftime('%Y-%m-%d %H:%M:%S')} before frontier {what}: GPC3 proxy ledger ${spent():.4f}\n")
    if what == "pilot": run(D[D.role == "pilot"], ["gut", "rsn"])
    elif what == "scored": run(D[D.role == "scored"], ["gut", "rsn"])
    elif what == "noise":
        S = D[D.role == "scored"].copy(); S["nh"] = [hashlib.sha256(f"BRIEF35:C3:noise:{i}".encode()).hexdigest() for i in S.id]
        N = S.sort_values("nh").head(20)
        for k in (1, 2): run(N, ["gut"], sample=k)
    with open(f"{OUT}/spend.log", "a") as fh: fh.write(f"{time.strftime('%Y-%m-%d %H:%M:%S')} after frontier {what}: GPC3 proxy ledger ${spent():.4f}\n")
