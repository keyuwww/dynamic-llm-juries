"""RUNP: X4 frontier reads on the proxy (BRIEF46, PROTOCOL_A sections 3 X4 and 4). Nov 30, 2026.

    ../.venv/bin/python -W ignore overturn/robustrun/X4/run_x4.py pilot <judge> [workers]
    ../.venv/bin/python -W ignore overturn/robustrun/X4/run_x4.py caps                  # rule 22 caps from pilot reads -> X4/caps.json
    ../.venv/bin/python -W ignore overturn/robustrun/X4/run_x4.py main <judge> [workers]

Items, prompts and settings come only from freeze/analyze_a.py (x4_item, x4_prompt, X4_READS, X4_TEAM). Rows go to
X4/reads/<judge>.jsonl: the tools/frontier.py return dict plus judge, uid, read, sample (and phase, cap). A failed call writes
`error`. Resumable: a (judge, uid, read, sample) with a row and no error is skipped; error rows are retried on the next run.
Nothing here reads labels or gold, and nothing computes accuracy.

Spend stop (rule 24), main only: items in x4_order; before an item starts, the judge stops if
    ledger spend(team) + reserved(in-flight items) + need(item) > cap,  need = mult x 2 x dearest pilot item, mult 3 on x4_noise items
and reserved = mult x dearest pilot item per in-flight item (calls in flight are not yet charged).
Auth: an HTTP 401 or 403 pauses every worker; one poller probes GET /v1/models every 5 minutes (free) and resumes on 200.
"""
import json, os, sys, threading, time, traceback
import requests
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "../../..")); os.chdir(ROOT); sys.path.insert(0, ROOT)
sys.path.insert(0, "overturn/robustrun/freeze")
import analyze_a as A  # noqa: E402
from tools import frontier as F, ledger  # noqa: E402
from tools.llm import _proxy_key  # noqa: E402

X4 = "overturn/robustrun/X4"; RD = f"{X4}/reads"; os.makedirs(RD, exist_ok=True)
LOG = f"{X4}/run.log"; CAPS = f"{X4}/caps.json"
RSN = {"terra": ["rsn"], "sonnet": ["rsn"], "opus": ["high"]}
PILOT_CAP = 32000          # pilot reasoned reads run at the rule-22 ceiling, so the pilot sees natural lengths
_wl = threading.Lock(); _ll = threading.Lock()


def spent(team):
    """ledger.spent reads totals.json without the lock, so a concurrent write can give a partial file. Retry."""
    for k in range(50):
        try: return ledger.spent("proxy", team)
        except (json.JSONDecodeError, ValueError): time.sleep(0.2)
    return ledger.spent("proxy", team)


def log(msg):
    line = f"{time.strftime('%m-%d %H:%M:%S')} {msg}"
    with _ll, open(LOG, "a") as fh: fh.write(line + "\n")
    print(line, flush=True)


def rows(judge):
    p = f"{RD}/{judge}.jsonl"; out = []
    if os.path.exists(p):
        for l in open(p):
            try: out.append(json.loads(l))
            except json.JSONDecodeError: pass
    return out


def write(judge, rec):
    with _wl, open(f"{RD}/{judge}.jsonl", "a") as fh: fh.write(json.dumps(rec) + "\n")


# ---------------------------------------------------------------- auth pause
AUTH_OK = threading.Event(); AUTH_OK.set(); _pl = threading.Lock(); _polling = [False]


def probe():
    try:
        r = requests.get(os.environ["OPENAI_BASE_URL"].rstrip("/") + "/models", headers={"Authorization": f"Bearer {_proxy_key()}"}, timeout=60)
        return r.status_code
    except Exception as e:
        return type(e).__name__


def auth_fail(where):
    with _pl:
        if _polling[0]: return
        _polling[0] = True; AUTH_OK.clear()
    log(f"AUTH failure ({where}); pausing all workers, polling every 5 minutes")

    def poll():
        while True:
            time.sleep(300); s = probe(); log(f"AUTH poll: /v1/models -> {s}")
            if s == 200: break
        with _pl: _polling[0] = False
        AUTH_OK.set(); log("AUTH ok again; resuming")
    threading.Thread(target=poll, daemon=True).start()


def is_auth(e): return any(f"HTTP {c}" in str(e) for c in (401, 403))


# ---------------------------------------------------------------- one call
def call(judge, read, it, team, cap, sample):
    model, fn, kw, _tail = A.X4_READS[judge][read]
    kw = dict(kw)
    if read in RSN[judge]:
        kw["max_output_tokens" if fn == "responses" else "max_tokens"] = cap
    system, user = A.x4_prompt(it, read)
    f = F.responses if fn == "responses" else F.messages
    return f(model, system, user, team=team, sample=sample, **kw)


def do_read(judge, uid, it, read, sample, team, cap, phase):
    auth_tries = 0
    while True:
        AUTH_OK.wait()
        try:
            r = call(judge, read, it, team, cap, sample)
            rec = dict(r); rec.update(judge=judge, uid=uid, read=read, sample=sample, phase=phase, cap=cap if read in RSN[judge] else None)
            write(judge, rec); return r.get("cost") or 0.0
        except ledger.BudgetExceeded as e:
            write(judge, dict(judge=judge, uid=uid, read=read, sample=sample, phase=phase, error=f"BudgetExceeded: {e}"[:400]))
            raise
        except json.JSONDecodeError:   # ledger.check's unlocked read of totals.json raced a write; nothing was sent
            time.sleep(0.5); continue
        except Exception as e:
            if is_auth(e) and auth_tries < 3:
                auth_tries += 1; auth_fail(f"{judge} {read} {uid}: {str(e)[:120]}"); time.sleep(2); continue
            write(judge, dict(judge=judge, uid=uid, read=read, sample=sample, phase=phase, error=f"{type(e).__name__}: {e}"[:400]))
            log(f"ERROR {judge} {read} {uid} s{sample}: {str(e)[:200]}")
            return 0.0


# ---------------------------------------------------------------- runs
def todo(judge, uid, samples, done):
    return [(rd, s) for rd in A.X4_READS[judge] for s in samples if (uid, rd, s) not in done]


def done_set(judge):
    d = set()
    for r in rows(judge):
        if r.get("uid") and not r.get("error") and r.get("text") is not None: d.add((r["uid"], r["read"], int(r.get("sample") or 0)))
    return d


def caps_for(judge):
    C = json.load(open(CAPS))[judge]; return C


def dearest(judge, pilot_uids):
    by = {}
    for r in rows(judge):
        if r.get("uid") in pilot_uids and r.get("phase") == "pilot" and not r.get("error"): by[r["uid"]] = by.get(r["uid"], 0) + (r.get("cost") or 0)
    return max(by.values()) if by else None


def run(phase, judge, workers):
    IF = A.item_table(); I = IF.set_index("uid", drop=False)
    if phase == "pilot":
        uids = sorted(I[I.x4_pilot].uid); team, tcap = A.X4_TEAM["pilot"]
        capd = {"sm": PILOT_CAP, "se": PILOT_CAP}; dear = None
    else:
        col = "x4_opus" if judge == "opus" else "x4"
        uids = list(I[I[col]].sort_values("x4_order").uid); team, tcap = A.X4_TEAM[judge]
        capd = caps_for(judge); dear = dearest(judge, set(I[I.x4_pilot].uid))
        assert dear, "no pilot rows: run the pilot first"
    done = done_set(judge)
    log(f"START {phase} {judge}: {len(uids)} items, team {team} cap ${tcap}, spent ${spent(team):.4f}, caps {capd}, "
        f"dearest pilot item {dear}, workers {workers}, already done reads {len(done)}")
    q = list(uids); ql = threading.Lock(); state = dict(reserved=0.0, stopped=None, n=0, cost=0.0)

    def nxt():
        with ql:
            while q:
                if state["stopped"]: return None
                u = q[0]; it = I.loc[u]
                samples = (0, 1, 2) if (phase == "main" and bool(it.x4_noise)) else (0,)
                if not todo(judge, u, samples, done): q.pop(0); continue
                if phase == "main":
                    mult = len(samples); need = mult * 2 * dear; sp = spent(team)
                    if sp + state["reserved"] + need > tcap:
                        state["stopped"] = f"spend stop before item x4_order {int(it.x4_order)}: spent ${sp:.3f} + reserved ${state['reserved']:.3f} + need ${need:.3f} > ${tcap}"
                        log(f"STOP {judge}: {state['stopped']}"); return None
                    res = mult * dear; state["reserved"] += res
                else: res = 0.0
                q.pop(0); return u, samples, res
            return None

    def worker():
        while True:
            t = nxt()
            if t is None: return
            u, samples, res = t; it = A.x4_item(u, IF)   # the frozen builder; label is carried but never used here
            cap = capd["sm" if I.at[u, "source"] == "sm" else "se"]
            c = 0.0
            try:
                for rd, s in todo(judge, u, samples, done):
                    c += do_read(judge, u, it, rd, s, team, cap, phase)
            except ledger.BudgetExceeded as e:
                with ql: state["stopped"] = f"ledger BudgetExceeded: {e}"
                log(f"STOP {judge}: ledger {e}")
            finally:
                with ql:
                    state["reserved"] -= res; state["n"] += 1; state["cost"] += c; n = state["n"]
                if n % 25 == 0: log(f"{phase} {judge}: {n} items this run, ${state['cost']:.3f} this run, team spent ${spent(team):.3f}")
    ts = [threading.Thread(target=worker) for _ in range(workers)]
    for t in ts: t.start()
    for t in ts: t.join()
    log(f"END {phase} {judge}: {state['n']} items this run, ${state['cost']:.3f}, team spent ${spent(team):.4f}, stopped={state['stopped']}")


def caps():
    """Rule 22: per judge and source, twice the largest pilot reasoned output-token count, rounded up to 1,000, clamped 4,000 to 32,000."""
    I = A.item_table().set_index("uid"); P = set(I[I.x4_pilot].index); out = {}
    for j in A.X4J:
        mx = {"sm": 0, "se": 0}
        for r in rows(j):
            if r.get("phase") == "pilot" and r.get("uid") in P and r.get("read") in RSN[j] and not r.get("error"):
                s = I.at[r["uid"], "source"]; mx[s] = max(mx[s], int(r.get("n_out") or 0))
        assert all(mx.values()), f"{j}: no pilot reasoned reads for a source: {mx}"
        out[j] = {s: int(min(32000, max(4000, -(-2 * v // 1000) * 1000))) for s, v in mx.items()}
        out[j]["_pilot_max_out"] = mx
    json.dump(out, open(CAPS, "w"), indent=1); log(f"CAPS {out}"); return out


if __name__ == "__main__":
    a = sys.argv[1:]
    try:
        if a[0] == "caps": caps()
        else: run(a[0], a[1], int(a[2]) if len(a) > 2 else 8)
    except Exception:
        log("CRASH " + traceback.format_exc()[-800:]); raise
