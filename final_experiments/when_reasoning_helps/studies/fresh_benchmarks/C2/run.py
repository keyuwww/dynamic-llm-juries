"""C2 fresh gut reads, both shown orders (tests/G09/run.py with the item source changed to data/items.jsonl). From ROOT, after
`source env.sh`:
    nohup ../.venv/bin/python -W ignore overturn/gutpaper/promote/C2/run.py <juror> <pilot|full> > overturn/gutpaper/promote/C2/run_<juror>_<mode>.log 2>&1 &
Prompts: kit K.prompt (PAIR_IF, no rubric, no reference; byte-identical to B2 common.judge_prompt used by G09) on the item and on
K.swap(item) (A and B exchanged, label flipped). Read: 1 token after VERDICT:, T 0, seed 351, top-1 logprob. Parse: kit parse_gut
(= B2 parse_gut = OV07 gut_read). Cached and resumable in run/<juror>/<juror>__<orig|swap>.jsonl. Holds run/<juror>/run.lock (one
process per model). Team GPC2, ledger cap 3.90 (EVAL.md section 5 hard cap 4.00). Meter spend before and after goes to spend.log."""
import json, os, sys, time
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "../../../..")); os.chdir(ROOT)
sys.path.insert(0, "overturn/sweep/kit"); import kit as K  # noqa: E402
W = "overturn/gutpaper/promote/C2"
TEAM, CAP, SEED = "GPC2", 3.90, 351


def meter():
    try: return json.load(open("ledger/modal_meter.json")).get("spend")
    except Exception: return None


def items(): return [json.loads(l) for l in open(f"{W}/data/items.jsonl") if l.strip()]


def jobs(j, phase):
    m = K.S.model_of(j); fam = K.P.family(m); tk = None if fam == "oss" else K.S.tok(j); out = {"orig": [], "swap": []}
    for x in items():
        if phase == "pilot" and not x["meta"]["pilot"]: continue
        for o, it in (("orig", x), ("swap", K.swap(x))):
            out[o].append(dict(juror=j, model=m, item_id=x["id"], cell=x["meta"]["cell"], bench=x["meta"]["bench"], order=o,
                               gold=int(it["label"]), split=x["split"], pilot=bool(x["meta"]["pilot"]),
                               prompt=K.prompt(j, it, "gut", tokenizer=tk)))
    return out


def main(j, phase):
    log = lambda s: print(time.strftime("%H:%M:%S"), j, phase, s, flush=True)  # noqa: E731
    d = f"{W}/run/{j}"; os.makedirs(d, exist_ok=True)
    led0 = K.ledger.spent("tinker", TEAM); m0 = meter()
    with open(f"{W}/spend.log", "a") as f: f.write(f"{time.strftime('%Y-%m-%d %H:%M:%S')} start {j} {phase} meter_spend={m0} ledger_GPC2={led0:.4f}\n")
    try:
        with K.Lock(f"{d}/run.lock"):
            J = jobs(j, phase)
            gp = lambda jb, o: K.parse_gut("pairwise", o)  # noqa: E731
            for o in ("orig", "swap"):
                rows = K.batch(J[o], f"{d}/{j}__{o}.jsonl", TEAM, "sample", CAP, gp, chunk=100, log=log,
                               max_tokens=1, temperature=0.0, topk_logprobs=1, est_out=1, seed=SEED)
                log(f"{o} done {len(rows)}; unparsed {sum(r.get('margin') is None for r in rows)}")
        log(f"DONE; {TEAM} ledger ${K.ledger.spent('tinker', TEAM):.4f}")
    finally:
        led1 = K.ledger.spent("tinker", TEAM); m1 = meter()
        with open(f"{W}/spend.log", "a") as f:
            f.write(f"{time.strftime('%Y-%m-%d %H:%M:%S')} end {j} {phase} meter_spend={m1} ledger_GPC2={led1:.4f} burst_ledger={led1 - led0:.4f}\n")


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
