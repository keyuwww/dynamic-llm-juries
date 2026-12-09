#!/usr/bin/env python3
"""RUNMA: X2 Modal reads per freeze A (PROTOCOL_A section 4). Cached and resumable: rerunning makes no paid call for rows already in
X2/run/raw/. Reads no label and computes no accuracy.

    ../.venv/bin/python -W ignore overturn/robustrun/X2/run_x2.py pilot   # x2_pilot uids, team RBPIL, cap $6
    ../.venv/bin/python -W ignore overturn/robustrun/X2/run_x2.py main oss20   # resume one juror beside a live run (own lock)
    ../.venv/bin/python -W ignore overturn/robustrun/X2/run_x2.py main    # all 2,563 read items, team RBX2, cap $24 (ledger; raised from $15, DEVIATIONS.md)

guard(): BRIEF46's $60 real Modal window (budget.json baseline vs ledger/modal_meter.json) and cache/MODAL_BLOCK, checked before
each stage. The ledger cap stops a team inside a stage (checked before every chunk)."""
import json, os, sys, time
ROOT = os.path.expanduser("~/Downloads/llm-juries-research/interp_oct17"); os.chdir(ROOT)
sys.path.insert(0, "overturn/robustrun/freeze")
import analyze_a as A  # noqa: E402  (imports the kit as A.K, checks nothing at import)
K = A.K
P = "overturn/robustrun"; OUT = f"{P}/X2/run"; LOG = f"{OUT}/run.log"
TEAMS = {"pilot": ("RBPIL", 6.0), "main": ("RBX2", 24.0)}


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


def main(stage, jurors=("oss20", "oss120", "q36")):
    os.makedirs(OUT, exist_ok=True)
    A.check_freeze()
    K.SEED, K.SEED2 = 441, 442
    I = A.item_table(); items = A.k_items(I)
    assert len(items) == 2563, len(items)
    ids = sorted(I[I.x2_pilot].uid) if stage == "pilot" else None
    team, cap = TEAMS[stage]
    log(f"start {stage}: {len(ids) if ids else len(items)} items, team {team}, ledger cap ${cap}, seeds {K.SEED}/{K.SEED2}, "
        f"MAXT {K.MAXT}, ledger spent ${K.ledger.spent('modalj', team):.3f}")
    if not guard(stage): sys.exit(2)
    t0 = time.time()
    if len(jurors) < 3:   # resume of single jurors beside a live run: own lock file, writes only those jurors' raw files
        base = K.Lock; tag = "_".join(jurors)
        K.Lock = lambda path: base(path.replace("run.lock", f"run.{tag}.lock"))
    res = K.run_reads(items, list(jurors), team=team, cap=cap, out=OUT, ids=ids, log=log)
    log(f"done {stage} in {(time.time() - t0) / 60:.1f} min; {team} ledger ${res['spent']:.3f}; real window ${real_spent()[0]:.2f}")


if __name__ == "__main__":
    main(sys.argv[1], tuple(sys.argv[2].split(",")) if len(sys.argv) > 2 else ("oss20", "oss120", "q36"))
