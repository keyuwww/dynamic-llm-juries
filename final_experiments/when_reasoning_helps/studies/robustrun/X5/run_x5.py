#!/usr/bin/env python3
"""RUNMB: X5 Modal reads per freeze B (PROTOCOL_B rules B4, B10, B11 and section 4). Cached and resumable: rerunning makes no paid call
for rows already in X5/run/raw/. Reads no label and computes no accuracy (rule B28): items come from analyze_b.x5_k_items(), whose
`label` field K.run_reads never puts in a prompt. Item order is x5_k_items()'s (problems interleaved, both arms together; FRTB).

    ../.venv/bin/python -W ignore overturn/robustrun/X5/run_x5.py pilot   # x5_pilot pairs (164), team RBPIL
    ../.venv/bin/python -W ignore overturn/robustrun/X5/run_x5.py main    # all 1,640 pairs, team RBX5 (pilot rows are cache hits)

guard(): BRIEF46's $60 real Modal window (budget.json baseline vs ledger/modal_meter.json) and cache/MODAL_BLOCK, checked before each
stage. The ledger cap stops a team inside a stage (checked before every chunk)."""
import json, os, sys, time
ROOT = os.path.expanduser("~/Downloads/llm-juries-research/interp_oct17"); os.chdir(ROOT)
sys.path.insert(0, "overturn/robustrun/freeze")
import analyze_b as A  # noqa: E402  (imports the kit as A.K)
K = A.K
P = "overturn/robustrun"; OUT = f"{P}/X5/run"; LOG = f"{OUT}/run.log"
TEAMS = {"pilot": (A.PIL_TEAM, 6.0), "main": (A.X5_TEAM, 18.0)}


def log(s):
    line = f"{time.strftime('%Y-%m-%d %H:%M:%S')} {s}"
    print(line, flush=True); open(LOG, "a").write(line + "\n")


def real_spent():
    b = json.load(open(f"{P}/budget.json")); m = json.load(open("ledger/modal_meter.json"))
    return float(m["spend"]) - float(b["baseline"]), float(b["budget"])


def guard(stage):
    s, cap = real_spent()
    if os.path.exists("cache/MODAL_BLOCK"): log(f"guard: MODAL_BLOCK present, stopping before {stage}"); return False
    if s >= cap: log(f"guard: BRIEF46 Modal window spent ${s:.2f} >= ${cap:.2f}, stopping before {stage}"); return False
    log(f"guard ok before {stage}: BRIEF46 Modal window ${s:.2f} of ${cap:.2f}"); return True


def main(stage, jurors=tuple(A.JUR)):
    os.makedirs(OUT, exist_ok=True)
    A.check_freeze()
    K.SEED, K.SEED2 = 441, 442
    X = A.x5_table(); items = A.x5_k_items(X)
    assert len(items) == 1640, len(items)
    ids = sorted(X[X.x5_pilot].item_id) if stage == "pilot" else None
    if ids is not None: assert len(ids) == 164, len(ids)
    team, cap = TEAMS[stage]
    log(f"start {stage}: {len(ids) if ids else len(items)} pairs, jurors {list(jurors)}, team {team}, ledger cap ${cap}, seeds "
        f"{K.SEED}/{K.SEED2}, MAXT {K.MAXT}, ledger spent ${K.ledger.spent('modalj', team):.3f}")
    if not guard(stage): sys.exit(2)
    t0 = time.time()
    if len(jurors) < 3:   # resume of single jurors beside a live run: own lock file
        base = K.Lock; tag = "_".join(jurors)
        K.Lock = lambda path: base(path.replace("run.lock", f"run.{tag}.lock"))
    res = K.run_reads(items, list(jurors), team=team, cap=cap, out=OUT, ids=ids, log=log)
    log(f"done {stage} in {(time.time() - t0) / 60:.1f} min; {team} ledger ${res['spent']:.3f}; real window ${real_spent()[0]:.2f}")


if __name__ == "__main__":
    main(sys.argv[1], tuple(sys.argv[2].split(",")) if len(sys.argv) > 2 else tuple(A.JUR))
