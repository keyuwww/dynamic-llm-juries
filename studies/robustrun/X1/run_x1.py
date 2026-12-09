#!/usr/bin/env python3
"""RUNMB: X1 Modal reads per freeze B (PROTOCOL_B rules B14 to B18, B24 and section 4). Rows go to X1/run/<judge>.jsonl, one per
judge x item x probe (B18). Cached and resumable: a (x1_uid, probe) row already written without error is skipped, and every model call
is also cached on disk (completions by T.sample_raw's cache, prefills under cache/tinker with key 'x1prefill'). Computes no score and
reads no answer (B18, B28): it uses only x1_uid, group and the prompt strings from analyze_b.x1_items() and x1_prompt().

    ../.venv/bin/python -W ignore overturn/robustrun/X1/run_x1.py pilot   # x1_pilot (105 items), team RBPIL
    ../.venv/bin/python -W ignore overturn/robustrun/X1/run_x1.py main    # all 1,044 items, team RBX1

Settings (B17): completions T.sample_raw(model, prompts, team, max_tokens=128, temperature=0.0, seed=441), greedy. Prefill: the
token ids of tok.encode(text, add_special_tokens=False), max_tokens=1, temperature=0, prompt_logprobs=0 (the call
T.continuation_logprob makes), keeping each token's logprob (the first token's None)."""
import json, os, sys, threading, time
from concurrent.futures import ThreadPoolExecutor
ROOT = os.path.expanduser("~/Downloads/llm-juries-research/interp_oct17"); os.chdir(ROOT)
sys.path.insert(0, "overturn/robustrun/freeze")
import analyze_b as A  # noqa: E402
K = A.K; T = K.T; ledger = K.ledger
P = "overturn/robustrun"; OUT = f"{P}/X1/run"; LOG = f"{OUT}/run.log"
TEAMS = {"pilot": A.PIL_TEAM, "main": A.X1_TEAM}
PROBES = ("raw", "guided", "general", "prefill")
CHUNK = 96; _wlock = threading.Lock()


def log(s):
    line = f"{time.strftime('%Y-%m-%d %H:%M:%S')} {s}"
    print(line, flush=True)
    with _wlock: open(LOG, "a").write(line + "\n")


def real_spent():
    b = json.load(open(f"{P}/budget.json")); m = json.load(open("ledger/modal_meter.json"))
    return float(m["spend"]) - float(b["baseline"]), float(b["budget"])


def guard(stage):
    s, cap = real_spent()
    if os.path.exists("cache/MODAL_BLOCK"): log(f"guard: MODAL_BLOCK present, stopping before {stage}"); return False
    if s >= cap: log(f"guard: BRIEF46 Modal window spent ${s:.2f} >= ${cap:.2f}, stopping before {stage}"); return False
    log(f"guard ok before {stage}: BRIEF46 Modal window ${s:.2f} of ${cap:.2f}"); return True


def done_keys(path):
    out = set()
    if os.path.exists(path):
        for l in open(path):
            try: r = json.loads(l)
            except json.JSONDecodeError: continue
            if not r.get("error"): out.add((r["x1_uid"], r["probe"]))
    return out


def prefill(model, texts, team):
    """Per-token prompt logprobs of each text (B17). Cached per (model, text). Returns list of dicts tok_lp, n_tok."""
    c, tok = T._client(model); out = [None] * len(texts); todo = {}
    for i, s in enumerate(texts):
        path = os.path.join(T.CACHE, T._key("x1prefill", model, s) + ".json")
        if os.path.exists(path): out[i] = json.load(open(path))
        else: todo[i] = (tok.encode(s, add_special_tokens=False), path)
    if todo:
        n_in = sum(len(ids) for ids, _ in todo.values())
        ledger.check(T.PROV, team, T._cost(model, n_in, len(todo)))

        def one(i):
            ids = todo[i][0]
            d = c.post(dict(prompt=ids, max_tokens=1, temperature=0.0, prompt_logprobs=0))
            pl = d["choices"][0]["prompt_logprobs"]; lp = []
            for j, v in enumerate(pl):
                if j == 0 or not v: lp.append(None); continue
                e = v.get(str(ids[j])) or next(iter(v.values()))
                lp.append(float(e["logprob"]))
            assert len(lp) == len(ids), (len(lp), len(ids))
            return dict(tok_lp=lp, n_tok=len(ids))
        with ThreadPoolExecutor(max_workers=min(32, len(todo))) as ex:
            vals = dict(zip(todo, ex.map(one, list(todo))))
        for i, v in vals.items():
            tmp = todo[i][1] + ".tmp"; json.dump(v, open(tmp, "w")); os.replace(tmp, todo[i][1]); out[i] = v
        ledger.charge(T.PROV, team, T._cost(model, n_in, len(todo)), f"{model} x1 prefill x{len(todo)} (modal)")
    return out


def call(model, probe, prompts, team):
    if probe == "prefill": return prefill(model, prompts, team)
    return T.sample_raw(model, prompts, team, max_tokens=A.MAX_NEW, temperature=0.0, seed=441)


def row(it, j, probe, model, r=None, err=None):
    d = dict(x1_uid=it["x1_uid"], judge=j, probe=probe, model=model)
    if err is not None: return dict(d, error=err)
    if probe == "prefill": return dict(d, tok_lp=r["tok_lp"], n_tok=r["n_tok"])
    return dict(d, text=r["text"], n_out=r["n_out"], finish=r["finish"])


def judge_run(j, its, team, errs):
    model = K.S.model_of(j); path = f"{OUT}/{j}.jsonl"
    try:
        for probe in PROBES:
            have = done_keys(path); todo = [it for it in its if (it["x1_uid"], probe) not in have]
            log(f"{j} {probe}: {len(its) - len(todo)} done, {len(todo)} to read")
            for k in range(0, len(todo), CHUNK):
                sl = todo[k:k + CHUNK]; prompts = [A.x1_prompt(j, it, probe) for it in sl]; rows = None
                for att in range(4):
                    try: rows = [row(it, j, probe, model, r) for it, r in zip(sl, call(model, probe, prompts, team))]; break
                    except (ledger.BudgetExceeded, AssertionError): raise
                    except ValueError:   # a 4xx on some item: read one by one and record the failures (B18 'error')
                        rows = []
                        for it, p in zip(sl, prompts):
                            try: rows.append(row(it, j, probe, model, call(model, probe, [p], team)[0]))
                            except ValueError as e: rows.append(row(it, j, probe, model, err=str(e)[:300]))
                        break
                    except Exception as e:
                        w = 30 * 2 ** att; log(f"{j} {probe} chunk {k} retry {att + 1}/4 in {w}s: {type(e).__name__}: {str(e)[:200]}")
                        T._clients.pop(model, None); time.sleep(w)
                if rows is None: raise RuntimeError(f"{j} {probe} chunk {k} failed after 4 tries")
                with _wlock, open(path, "a") as fh:
                    for r in rows: fh.write(json.dumps(r) + "\n")
                log(f"{j} {probe} {min(k + CHUNK, len(todo))}/{len(todo)}; {team} ledger ${ledger.spent(T.PROV, team):.3f}")
    except BaseException as e:
        errs[j] = e; log(f"{j} FAILED {type(e).__name__}: {str(e)[:300]}")


def main(stage, jurors=tuple(A.JUR)):
    os.makedirs(OUT, exist_ok=True)
    A.check_freeze()
    I = A.x1_items(); assert len(I) == 1044, len(I)
    if stage == "pilot": I = I[I.x1_pilot]; assert len(I) == 105, len(I)
    its = [dict(x1_uid=r.x1_uid, group=r.group, text=r.text, prefix=r.prefix) for r in I.itertuples()]
    team = TEAMS[stage]
    log(f"start {stage}: {len(its)} items x {len(PROBES)} probes, jurors {list(jurors)}, team {team}, "
        f"ledger spent ${ledger.spent(T.PROV, team):.3f}")
    if not guard(stage): sys.exit(2)
    t0 = time.time(); errs = {}
    with K.Lock(f"{OUT}/run.lock"):
        th = [threading.Thread(target=judge_run, args=(j, its, team, errs)) for j in jurors]
        for t in th: t.start()
        for t in th: t.join()
    log(f"done {stage} in {(time.time() - t0) / 60:.1f} min; {team} ledger ${ledger.spent(T.PROV, team):.3f}; "
        f"real window ${real_spent()[0]:.2f}; failed: {sorted(errs) or 'none'}")
    if errs: sys.exit(1)


if __name__ == "__main__":
    main(sys.argv[1], tuple(sys.argv[2].split(",")) if len(sys.argv) > 2 else tuple(A.JUR))
