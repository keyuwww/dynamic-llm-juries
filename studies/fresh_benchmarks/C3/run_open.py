"""C3 open-judge gut reads (Modal via tools/tinker_llm.py, team GPC3). One detached process per model, from ROOT after `source env.sh`:
    nohup ../.venv/bin/python -W ignore overturn/gutpaper/promote/C3/run_open.py <oss20|oss120|q36> <pilot|full> > .../logs/<j>_<mode>.log 2>&1 &
Read: kit 1-token gut (K.prompt 'gut', POINT / PAIR_IF, original shown order only, no swap), T 0, seed 351, top-1 logprob; the same
params as kit._juror's gut read. pilot = the 30 pilot items (first 5 test items per benchmark); full = all 540 items.
Cached and resumable in raw/<j>__gut.jsonl. Lock: run_<j>.lock. Meter `spend` before and after goes to spend.log."""
import json, os, sys, time
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "../../../..")); os.chdir(ROOT)
sys.path.insert(0, "overturn/sweep/kit"); import kit as K  # noqa: E402
C3 = "overturn/gutpaper/promote/C3"; RAW = f"{C3}/raw"; os.makedirs(RAW, exist_ok=True)
TEAM, CAP, SEED = "GPC3", 1.50, 351


def meter():
    try: return json.load(open("ledger/modal_meter.json")).get("spend")
    except Exception: return None


def main(j, mode):
    log = lambda s: print(time.strftime("%H:%M:%S"), j, mode, s, flush=True)  # noqa: E731
    items = [json.loads(l) for l in open(f"{C3}/data/items.jsonl")]
    its = K.load_items([{k: v for k, v in x.items() if k not in ("system", "user")} for x in items], cal_n=0)
    if mode == "pilot": its = [x for x, r in zip(its, items) if r["role"] == "pilot"]
    m = K.S.model_of(j); fam = K.P.family(m); tk = None if fam == "oss" else K.S.tok(j)
    jobs = [dict(item_id=x["id"], juror=j, read="gut", fmt=x["format"], model=m, prompt=K.prompt(j, x, "gut", tokenizer=tk)) for x in its]
    led0, m0 = K.ledger.spent("tinker", TEAM), meter()
    with open(f"{C3}/spend.log", "a") as f: f.write(f"{time.strftime('%Y-%m-%d %H:%M:%S')} before open {j} {mode}: meter spend={m0} GPC3 modalj ledger=${led0:.4f}\n")
    try:
        with K.Lock(f"{C3}/run_{j}.lock"):
            rows = K.batch(jobs, f"{RAW}/{j}__gut.jsonl", TEAM, "sample", CAP, lambda jb, o: K.parse_gut(jb["fmt"], o), chunk=100, log=log,
                           max_tokens=1, temperature=0.0, topk_logprobs=1, est_out=1, seed=SEED)
            log(f"gut done {len(rows)}; unparsed {sum(r.get('margin') is None for r in rows)}")
    finally:
        led1, m1 = K.ledger.spent("tinker", TEAM), meter()
        with open(f"{C3}/spend.log", "a") as f:
            f.write(f"{time.strftime('%Y-%m-%d %H:%M:%S')} after open {j} {mode}: meter spend={m1} GPC3 modalj ledger=${led1:.4f} burst=${led1 - led0:.4f}\n")


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
