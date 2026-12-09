"""BRIEF45 JBUILD: Jev as the question classifier (PROTOCOL.md sections 1 and 5). Built on Keyu's Jev client
(overturn/pivot/team/repo/experiments/common/backends.py; call shape as in jev_router/run_jev_router.py). Run from ROOT (interp_oct17):

    PY=../.venv/bin/python
    $PY overturn/freshroute/JC/code/run_jev_classify.py --mock                      # offline, all questions, writes *_mock.jsonl
    $PY overturn/freshroute/JC/code/run_jev_classify.py --pilot                     # 40 dev questions, both classifiers, prints checks
    $PY overturn/freshroute/JC/code/run_jev_classify.py                             # full run, every question, both classifiers
    $PY overturn/freshroute/JC/code/run_jev_classify.py --retest                    # second call on the 200 retest questions
    $PY overturn/freshroute/JC/code/run_jev_classify.py --para                      # the 100 paraphrases

Blinding: reads only JC/data/questions.parquet (qkey, text, flags) or, with --para, only JC/data/paraphrase.parquet (qkey, text).
It never opens qmap.parquet, the reads, the items tables or any label file. State sent: {"question": <shown text>}. Nothing else.
Key: TYPESAFE_API_KEY from the environment or from ~/Downloads/llm-juries-research/.env. Never printed or logged.
Cache: one line per (classifier, qkey) in JC/jev/{choice,noul}[_retest|_para][_mock].jsonl. Reruns skip cached questions and retry
failures. Pilot answers land in the main cache and are reused by the full run. Spend cap: stops when logged spend passes --cap.

OpenRouter route (deviation, Isaac Nov 30, logged in JC/DEVIATIONS.md): `--via openrouter` builds
TypeSafeClient(api_key=<OPENROUTER_API_KEY from .env at runtime>, base_url="https://openrouter.ai/api", model="jev-1.13"), the route of
jev_audit.py. Every call is wrapped in tools.ledger: check("openrouter", "JCRUN") before, charge("openrouter", "JCRUN", cost) after
(cost = input tokens x $0.05 per 1M; the SDK's Usage carries no cost field). BudgetExceeded stops the run (hard $2 cap). The served
snapshot (response .model) is saved per answer; the pin is the first served string in the real caches (or --served), and any other
string stops the run."""
import argparse, json, os, random, re, sys, threading, time
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]                     # interp_oct17
JC = ROOT / "overturn/freshroute/JC"
COMMON = ROOT / "overturn/pivot/team/repo/experiments/common"
ENV = ROOT.parent / ".env"
PRICE = 0.042 / 1e6                                             # USD per input token (run_jev_router.py PRICE_PER_M_INPUT)
MODEL = "jev-1.13.0"
OR_MODEL, OR_BASE, OR_PRICE, OR_TEAM = "jev-1.13", "https://openrouter.ai/api", 0.05 / 1e6, "JCRUN"   # OpenRouter route (deviation)
_SECRETS = []                                                   # key values to mask in error text; never printed

# ---------------------------------------------------------------------------------------------- frozen texts (PROTOCOL section 1)
CHOICE_INSTR = ("Label this question REASONING, HOLISTIC or MIXED, judging only from the text: could a careful judge check the answer "
                "(math, code, a rule or format constraint, a count, a fact derivable or verifiable from the item)? REASONING = the answer "
                "can be checked (math, code, a rule or format constraint, a count, a fact the judge can derive or verify from the item); "
                "HOLISTIC = taste, style, open-ended quality or judgement with no checkable core; MIXED = both.")
CHOICE_CRIT = {
    "REASONING": "the answer can be checked (math, code, a rule or format constraint, a count, a fact the judge can derive or verify from the item)",
    "HOLISTIC": "taste, style, open-ended quality or judgement with no checkable core",
    "MIXED": "both: the answer can be checked in part, and it also turns on taste, style, open-ended quality or judgement",
}
NOUL_INSTR = "Could a careful grader verify an answer to this question by working it out?"
NOUL_CRIT = {"true": "Yes: an answer can be checked (math, code, a rule or format constraint, a count, a fact the judge can derive or "
                     "verify from the item).",
             "false": "No: judging an answer is taste, style, open-ended quality or judgement with no checkable core."}
CLASSES = ("REASONING", "HOLISTIC", "MIXED")


def load_key():
    """Put TYPESAFE_API_KEY in os.environ from .env if missing. Returns True if a key is present. The value is never printed."""
    if os.environ.get("TYPESAFE_API_KEY"): return True
    if ENV.exists():
        for line in ENV.read_text().splitlines():
            m = re.match(r"\s*(?:export\s+)?TYPESAFE_API_KEY\s*=\s*(.*)$", line)
            if m:
                v = m.group(1).strip().strip('"').strip("'")
                if v: os.environ["TYPESAFE_API_KEY"] = v; return True
    return False


def load_or_key():
    """Return OPENROUTER_API_KEY from the environment or .env, read at runtime. Never printed; not put in os.environ."""
    v = os.environ.get("OPENROUTER_API_KEY", "")
    if not v and ENV.exists():
        for line in ENV.read_text().splitlines():
            m = re.match(r"\s*(?:export\s+)?OPENROUTER_API_KEY\s*=\s*(.*)$", line)
            if m: v = m.group(1).strip().strip('"').strip("'"); break
    if v: _SECRETS.append(v)
    return v or None


_LEDGER_LOCK = threading.Lock()


def ledger_do(fn, *args, **kw):
    """tools.ledger reads totals.json without its file lock, so a read can land mid-write (empty file, JSONDecodeError). Serialize
    within this process and retry the torn read; BudgetExceeded passes through."""
    for k in range(20):
        try:
            with _LEDGER_LOCK: return fn(*args, **kw)
        except ValueError:
            time.sleep(0.05 * (k + 1))
    with _LEDGER_LOCK: return fn(*args, **kw)


def scrub(s):
    """Remove anything that looks like the key from an error message before it is printed."""
    s = str(s)
    for k in [os.environ.get("TYPESAFE_API_KEY")] + _SECRETS:
        if k: s = s.replace(k, "***")
    s = re.sub(r"(/keys/)[0-9a-fA-F]+", r"\1***", s)              # OpenRouter key id in limit errors
    return re.sub(r"(Bearer\s+)\S+", r"\1***", s)[:300]


# ---------------------------------------------------------------------------------------------- backends
class Jev:
    def __init__(self, model, via="typesafe", key=None):
        sys.path.insert(0, str(COMMON))
        from backends import Backend, get_noul, get_choice_probs
        self.get_noul, self.get_choice = get_noul, get_choice_probs
        if via == "openrouter":   # same Backend object and ask() as Keyu's path; only the client is built with OpenRouter's base
            from typesafe_sdk import TypeSafeClient, RetryPolicy, Noul, Choice
            b = Backend.__new__(Backend); b.name, b.clm_model, b.Noul, b.Choice = "jev", None, Noul, Choice
            b.client = TypeSafeClient(api_key=key, base_url=OR_BASE, model=model,
                                      retry=RetryPolicy(max_retries=4, backoff_initial=0.5, backoff_max=8.0, timeout=60.0))
            self.b = b
        else:
            self.b = Backend("jev", model)

    def questions(self, clf):
        if clf == "choice": return {"label": self.b.Choice(instructions=CHOICE_INSTR, criteria=dict(CHOICE_CRIT))}
        return {"checkable": self.b.Noul(instructions=NOUL_INSTR, criteria=dict(NOUL_CRIT))}

    def __call__(self, clf, text):
        t0 = time.time(); res, meta = self.b.ask({"question": text}, self.questions(clf)); lat = time.time() - t0
        out = dict(latency=round(lat, 4), in_tok=meta["in_tok"], jev_model=meta["backend_model"])
        if clf == "choice": out["probs"] = self.get_choice(res, "label")
        else: out["p_check"] = self.get_noul(res, "checkable")
        return out


class Mock:
    """Offline stand-in. Builds the same SDK question objects (so the request shape is validated) and returns fake answers that
    depend on the question text only (a few surface cues plus a seeded hash), never on any label, benchmark or outcome."""
    CUE = re.compile(r"\d|calculat|comput|code|python|function|how many|solve|equation|exactly|format|json|true or false|which of",
                     re.I)

    def __init__(self, seed=0):
        self.seed = seed
        try:
            from typesafe_sdk import Noul, Choice
            self.Noul, self.Choice = Noul, Choice
        except ImportError:
            self.Noul = self.Choice = None

    def __call__(self, clf, text):
        if self.Choice is not None:   # same construction as Jev.questions; raises if the frozen texts break the SDK schema
            q = (self.Choice(instructions=CHOICE_INSTR, criteria=dict(CHOICE_CRIT)) if clf == "choice"
                 else self.Noul(instructions=NOUL_INSTR, criteria=dict(NOUL_CRIT)))
            q.model_dump()
        rng = random.Random(f"{self.seed}:{clf}:{text}")
        cues = len(self.CUE.findall(text[:2000])); short = len(text) < 400
        z = 0.6 * min(cues, 5) - (0.8 if short else 0.0) + rng.gauss(0, 1.0)
        p = 1 / (1 + pow(2.718281828, -z))
        n_in = (len(json.dumps({"question": text})) + len(CHOICE_INSTR if clf == "choice" else NOUL_INSTR)) // 4
        out = dict(latency=round(rng.uniform(0.07, 0.4), 4), in_tok=n_in, jev_model="mock")
        if clf == "choice":
            zs = {"REASONING": z, "HOLISTIC": -z + rng.gauss(0, 0.5), "MIXED": rng.gauss(-0.5, 0.5)}
            e = {k: pow(2.718281828, v) for k, v in zs.items()}; tot = sum(e.values())
            out["probs"] = {k: v / tot for k, v in e.items()}
        else:
            out["p_check"] = min(max(p + rng.gauss(0, 0.1), 0.0), 1.0)
        return out


# ---------------------------------------------------------------------------------------------- validation
def validate(clf, r, mock):
    """Return '' if the answer is valid, else the reason. Model pin is checked separately (it stops the run)."""
    if clf == "choice":
        p = r.get("probs") or {}
        if set(p) != set(CLASSES): return f"choice keys {sorted(p)}"
        if abs(sum(p.values()) - 1) > 0.01: return f"choice probs sum {sum(p.values()):.4f}"
        if any(not (0 <= v <= 1) for v in p.values()): return "choice prob outside [0, 1]"
    else:
        v = r.get("p_check")
        if v is None or not (0 <= v <= 1): return f"p_check {v}"
    return ""


def label_of(probs):
    """argmax; ties (should not occur) go to REASONING."""
    best = max(probs.values()); return next(c for c in CLASSES if probs[c] == best)


# ---------------------------------------------------------------------------------------------- run
def load_questions(a):
    import pandas as pd
    if a.para:
        P = pd.read_parquet(JC / "data/paraphrase.parquet", columns=["qkey", "text"])
        return [dict(qkey=k, text=t) for k, t in zip(P.qkey, P.text)]
    Q = pd.read_parquet(JC / "data/questions.parquet", columns=["qkey", "text", "pilot", "retest"])
    if a.pilot: Q = Q[Q.pilot]
    if a.retest: Q = Q[Q.retest]
    rows = [dict(qkey=k, text=t) for k, t in zip(Q.qkey, Q.text)]
    if a.limit:
        random.Random(a.seed).shuffle(rows); rows = rows[: a.limit]
    return rows


def cache_path(clf, a):
    tag = "_retest" if a.retest else ("_para" if a.para else "")
    return JC / "jev" / f"{clf}{tag}{'_mock' if a.mock else ''}.jsonl"


def read_cache(p):
    done = {}
    if p.exists():
        for line in p.read_text().splitlines():
            if line.strip():
                r = json.loads(line); done[r["qkey"]] = r
    return done


def wiretest(n=5):
    """Offline check of the real Jev path (Backend, SDK question objects, answer parsing) with the network call replaced by a fake
    that returns the API's answer shape. No request is sent. A placeholder key is set in-process only if none is present."""
    import pandas as pd
    if not load_key(): os.environ["TYPESAFE_API_KEY"] = "placeholder-not-a-key"
    j = Jev(MODEL); sent = []

    def fake(state, questions, **kw):
        assert set(state) == {"question"}, state
        for name, q in questions.items():
            d = q.model_dump() if hasattr(q, "model_dump") else dict(q); sent.append((name, d))
            assert d["instructions"] in (CHOICE_INSTR, NOUL_INSTR)
        res = type("R", (), {})()
        res.answers = {name: ({"type": "choice", "choice": "REASONING", "probabilities": {"REASONING": .7, "HOLISTIC": .2, "MIXED": .1}}
                              if name == "label" else {"type": "noul", "noul": 0.8}) for name in questions}
        res.usage = type("U", (), {"input_tokens": 123})(); res.model = MODEL; return res
    j.b.client.system_one = fake
    Q = pd.read_parquet(JC / "data/questions.parquet", columns=["qkey", "text"]).head(n)
    out = [(clf, j(clf, t)) for t in Q.text for clf in ("choice", "noul")]
    ok = all(not validate(c, r, False) and r["jev_model"] == MODEL and r["in_tok"] == 123 for c, r in out)
    ok &= {n for n, _ in sent} == {"label", "checkable"} and all(d["type"] in ("choice", "noul") for _, d in sent)
    ok &= [d for n, d in sent if n == "label"][0]["criteria"] == CHOICE_CRIT
    print(json.dumps(dict(wiretest="PASS" if ok else "FAIL", calls=len(out), example_choice=out[0][1], example_noul=out[1][1])))
    return ok


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--classifier", default="choice,noul"); ap.add_argument("--mock", action="store_true")
    ap.add_argument("--limit", type=int); ap.add_argument("--pilot", action="store_true"); ap.add_argument("--retest", action="store_true")
    ap.add_argument("--para", action="store_true"); ap.add_argument("--workers", type=int, default=8)
    ap.add_argument("--model", default=MODEL); ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--tries", type=int, default=3, help="attempts per question per run (on top of the SDK's own retries)")
    ap.add_argument("--cap", type=float, default=5.0, help="stop when the spend logged across all real caches passes this (USD)")
    ap.add_argument("--wiretest", action="store_true", help="offline check of the real Jev code path, no request sent")
    ap.add_argument("--via", choices=("typesafe", "openrouter"), default="typesafe", help="openrouter: logged deviation, ledger team JCRUN")
    ap.add_argument("--served", help="openrouter: expected served snapshot; default the first one in the real caches or the first response")
    a = ap.parse_args()
    OR = a.via == "openrouter" and not a.mock
    if a.via == "openrouter":
        if a.model == MODEL: a.model = OR_MODEL
        if a.cap == 5.0: a.cap = 2.0
    price = OR_PRICE if OR else PRICE
    if a.wiretest: sys.exit(0 if wiretest() else 1)
    assert sum([a.pilot, a.retest, a.para]) <= 1, "pick at most one of --pilot, --retest, --para"
    clfs = [c.strip() for c in a.classifier.split(",") if c.strip()]
    assert set(clfs) <= {"choice", "noul"}, clfs
    or_key, ledger = None, None
    if OR:
        if a.model != OR_MODEL: sys.exit(f"the OpenRouter deviation requests {OR_MODEL}; got --model {a.model}")
        or_key = load_or_key()
        if not or_key: sys.exit("OPENROUTER_API_KEY not set (environment or .env).")
        sys.path.insert(0, str(ROOT)); from tools import ledger
        ledger_do(ledger.check, "openrouter", OR_TEAM)
    elif not a.mock:
        if a.model != MODEL: sys.exit(f"the protocol pins {MODEL}; got --model {a.model}")
        if not load_key(): sys.exit("TYPESAFE_API_KEY not set (environment or .env). Use --mock for an offline run.")
    (JC / "jev").mkdir(parents=True, exist_ok=True)
    rows = load_questions(a)
    real = [r for f in sorted((JC / "jev").glob("*.jsonl")) if "_mock" not in f.name for r in read_cache(f).values()]
    pin = [a.served or next((r["jev_model"] for r in real if r.get("via") == "openrouter"), None)] if OR else [a.model]
    spent0 = 0.0 if a.mock else sum((r.get("in_tok") or 0) * price for f in (JC / "jev").glob("*.jsonl") if "_mock" not in f.name
                                     for r in read_cache(f).values())
    backend = (Mock(a.seed + (1 if a.retest else 2 if a.para else 0)) if a.mock
               else Jev(a.model, a.via, or_key) if OR else Jev(a.model))   # mock retest and para: fresh noise
    stop = threading.Event(); lock = threading.Lock(); spend = [spent0]; summary = {}
    for clf in clfs:
        cp = cache_path(clf, a); done = read_cache(cp); todo = [r for r in rows if r["qkey"] not in done]
        print(f"[{clf}] {len(rows)} questions, {len(done)} cached, {len(todo)} to run, model {'mock' if a.mock else a.model}", file=sys.stderr)
        err, bad = 0, {}

        def one(it):
            last = ""
            for k in range(a.tries):
                if stop.is_set(): return None, "stopped"
                if OR:
                    try:
                        ledger_do(ledger.check, "openrouter", OR_TEAM)
                    except ledger.BudgetExceeded as e:
                        stop.set(); return None, f"BUDGET {scrub(e)}"
                try:
                    r = backend(clf, it["text"])
                except Exception as e:  # network or API error, retried
                    last = f"{type(e).__name__}: {scrub(e)}"
                    if OR and ("PermissionDenied" in last or "limit exceeded" in last.lower()):   # OpenRouter key limit: stop, do not spin
                        stop.set(); return None, f"KEYLIMIT {last[:160]}"
                    time.sleep(min(2 ** k, 8)); continue
                if OR:
                    r["usd"] = round((r.get("in_tok") or 0) * OR_PRICE, 8); r["via"], r["requested_model"] = "openrouter", a.model
                    ledger_do(ledger.charge, "openrouter", OR_TEAM, r["usd"], note=f"BRIEF45 jev {clf}")
                    with lock:
                        if pin[0] is None: pin[0] = r.get("jev_model"); print(f"[pin] served snapshot {pin[0]!r}", file=sys.stderr)
                if not a.mock and r.get("jev_model") != pin[0]:
                    stop.set(); return None, f"MODEL {r.get('jev_model')!r} != {pin[0]}"
                why = validate(clf, r, a.mock)
                if not why: return r, ""
                last = f"invalid: {why}"
            return None, last

        with open(cp, "a") as fh, ThreadPoolExecutor(a.workers) as ex:
            fut = {ex.submit(one, it): it for it in todo}
            for i, f in enumerate(as_completed(fut), 1):
                it = fut[f]; r, why = f.result()
                if r is None:
                    err += 1; bad[it["qkey"]] = why
                    if why.startswith(("MODEL", "BUDGET", "KEYLIMIT")): print(f"[stop] {why}", file=sys.stderr)
                    continue
                rec = dict(qkey=it["qkey"], classifier=clf, **r)
                if clf == "choice": rec["label"] = label_of(r["probs"])
                rec["t"] = time.strftime("%Y-%m-%d %H:%M:%S")
                with lock:
                    fh.write(json.dumps(rec) + "\n"); fh.flush(); done[it["qkey"]] = rec
                    if not a.mock:
                        spend[0] += (r.get("in_tok") or 0) * price
                        if spend[0] > a.cap and not stop.is_set():
                            stop.set(); print(f"[stop] spend ${spend[0]:.4f} passed the cap ${a.cap}", file=sys.stderr)
                if i % 200 == 0: print(f"  [{clf}] {i}/{len(todo)}", file=sys.stderr)
        got = [done[r["qkey"]] for r in rows if r["qkey"] in done]
        tok = sum(r.get("in_tok") or 0 for r in got); lat = sorted(r["latency"] for r in got)
        s = dict(n=len(rows), answered=len(got), failed=err, in_tok=tok, usd=round(tok * price, 5),
                 in_tok_mean=round(tok / max(len(got), 1), 1), lat_p50=lat[len(lat) // 2] if lat else None,
                 lat_p95=lat[int(0.95 * (len(lat) - 1))] if lat else None, models=sorted({r.get("jev_model") for r in got}))
        if clf == "choice":
            from collections import Counter
            s["labels"] = dict(Counter(r["label"] for r in got))
            s["probs_sum_ok"] = all(abs(sum(r["probs"].values()) - 1) <= 0.01 for r in got)
        else:
            s["p_check_in_range"] = all(0 <= r["p_check"] <= 1 for r in got)
        if bad: s["failures_sample"] = dict(list(bad.items())[:5])
        summary[clf] = s
        if stop.is_set(): break
    if a.pilot or a.limit:   # project the full cost from this sample's mean input tokens
        nq = len(__import__("pandas").read_parquet(JC / "data/questions.parquet", columns=["qkey"]))
        summary["projected_full_usd"] = round(sum(nq * summary[c]["in_tok_mean"] * price for c in summary if c in clfs), 4)
    if not a.mock: summary["spend_logged_usd"] = round(spend[0], 5)
    if OR: summary.update(via="openrouter", requested_model=a.model, served_pin=pin[0],
                          ledger_JCRUN_usd=round(ledger_do(ledger.spent, "openrouter", OR_TEAM), 6))
    print(json.dumps(summary, indent=1))
    sys.exit(2 if stop.is_set() else 0)


if __name__ == "__main__":
    main()
