"""Stage B runner (PROTOCOL 3.3, 3.7). From interp_oct17/ with ../.venv/bin/python -W ignore:

  run.py plan   --stage pilot|dev|conf|lite     $0: jobs, prompt checks, foreign cache hits, ledger and real-dollar estimates
  run.py launch --stage ...                     gates (freeze, G0 cap, spend), then one detached process per juror (nohup)
  run.py juror <j> --stage ...                  one juror's cells in order (gut cells first), cached and resumable

Rows go to B/raw/<juror>__<cell>.jsonl (forced margins for unparsed reasoned verdicts: <juror>__<cell>_forced.jsonl).
Seed 341 (duplicates 342). Ledger team GXB, Modal only via tools/tinker_llm.py. Spend lines go to B/out/spend.log."""
import argparse, json, os, subprocess, sys, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common as C            # noqa: E402
from common import K, S, P, T_DUP  # noqa: E402,F401
import numpy as np            # noqa: E402
T = S.T                       # tools/tinker_llm.py

STAGE_REAL_CAP = {"pilot": 6.0}     # Isaac, Nov 25: pilot <= $6 real (was $4)
REAL_PER_LEDGER = 1 / 1.65          # PROTOCOL 3.7: ledger ran about 1.65 x real since the meter started
COLD = 0.7                           # $ per cold start (BRIEF34)


def log(*a):
    s = time.strftime("%Y-%m-%d %H:%M:%S ") + " ".join(str(x) for x in a)
    print(s, flush=True)
    os.makedirs(C.OUT, exist_ok=True)
    with open(f"{C.OUT}/run.log", "a") as f: f.write(s + "\n")


def spend_line(tag):
    s = f"{time.strftime('%Y-%m-%d %H:%M:%S')} {tag} meter_spend {C.meter():.3f} program {C.program_spend():.3f} GXB_ledger {C.ledger_spent():.4f} cap {C.ledger_cap():.2f}"
    os.makedirs(C.OUT, exist_ok=True)
    with open(f"{C.OUT}/spend.log", "a") as f: f.write(s + "\n")
    return s


def params(j, cell):
    read, _, temp, seed = C.CELLS[cell]; fam = P.family(S.model_of(j))
    if read == "gut": return dict(max_tokens=1, temperature=0.0, topk_logprobs=1, est_out=1, seed=seed)
    return dict(max_tokens=C.MAXT_RSN, temperature=temp, seed=seed, est_out=K.EST[fam])


# ---------------------------------------------------------------- real dollars: meter delta since the stage launched
def meter_start(stage):
    f = f"{C.OUT}/meter_start_{stage}.json"
    return json.load(open(f))["spend"] if os.path.exists(f) else None


def stage_real(stage):
    """Shared meter spend since this stage launched. Counts any other team's containers too, so it is an upper bound on GXB."""
    s0 = meter_start(stage)
    return None if s0 is None else C.meter() - s0


def jobs(j, cell, items, stage, tk=None):
    """Jobs for one juror x cell. Gut cells add the swapped copy of every pairwise item (same reference)."""
    read = C.CELLS[cell][0]; m = S.model_of(j); xs = C.cell_items(items, cell, stage); out = []; nblk = 0
    if read == "gut": xs = xs + [K.swap(x) for x in xs if x["format"] == "pairwise"]
    for x in xs:
        ref = C.shown_ref(x, cell)
        p = C.prompt(j, x, "gut" if read == "gut" else "reasoned", ref, tk)
        nblk += C.check_block(p, x, ref)
        out.append(dict(item_id=x["id"], juror=j, cell=cell, read=read, fmt=x["format"], model=m, prompt=p))
    return out, nblk


def own_keys(path): return {r["key"] for r in K._rows(path)}


def foreign_hits(jbs, path, prm):
    """Cache hits (tinker_llm disk cache) whose run_batch key is not already in this cell's own raw file."""
    if not jbs: return 0, 0
    pr = {k: v for k, v in prm.items() if k != "est_out"}; mine = own_keys(path); hits = foreign = 0
    for jb in jbs:
        cached = not S._fresh_sample(jb["model"], [jb["prompt"]], prm)[0]
        if cached:
            hits += 1
            if S.key("sample", jb["model"], jb["prompt"], pr) not in mine: foreign += 1
    return hits, foreign


# ---------------------------------------------------------------- price model from saved no-reference reads (same items)
def saved_tokens():
    """Per juror x item: saved n_in and n_out of the gut and reasoned reads (SW2 run/raw, B2 raw/full), seed 201, Tinker."""
    d = {}
    for j in C.JURORS:
        for src, path in (("SW2", f"overturn/sweep/SW2/run/raw/{j}__"), ("B2", f"overturn/bench/B2/raw/full/{j}__")):
            for rd in ("gut", "rsn"):
                for r in K._rows(path + rd + ".jsonl"):
                    if r.get("n_in") is None: continue
                    d.setdefault((j, rd, r["item_id"]), (r["n_in"], r.get("n_out") or 0, r.get("finish")))
    return d


def estimate(items, stage, cells=None):
    """Ledger dollars (tinker_llm prices x tokens) and real dollars for a stage. Reference cells add the reference's tokens
    (chars / 3.5). Real central = ledger x 1 / 1.65 + 3 cold starts; high = 1.5 x compute + cold starts (PROTOCOL 3.7)."""
    D = saved_tokens(); out = {}; miss = 0
    for j in C.JURORS:
        m = S.model_of(j); fam = P.family(m); tot = 0.0; tot_out = 0; n = 0
        for cell in (cells or C.stage_cells(stage)):
            read = C.CELLS[cell][0]; xs = C.cell_items(items, cell, stage)
            for x in xs:
                rows = [x["id"]] + ([x["id"] + "-sw"] if (read == "gut" and x["format"] == "pairwise") else [])
                for rid in rows:
                    t = D.get((j, read, x["id"]))
                    if t is None: miss += 1; t = (np.median([v[0] for k, v in D.items() if k[0] == j and k[1] == read]), K.EST[fam], "")
                    ref = C.shown_ref(x, cell); n_in = t[0] + (len(ref) / 3.5 + 20 if ref else 0)
                    n_out = 1 if read == "gut" else (C.MAXT_RSN if t[2] == "length" else min(t[1], C.MAXT_RSN))  # saved length stops run to 8,192
                    tot += T._cost(m, n_in, n_out); tot_out += n_out; n += 1
        out[j] = dict(reads=n, ledger=round(tot, 4), out_tokens=int(tot_out))
    L = sum(v["ledger"] for v in out.values()); comp = L * REAL_PER_LEDGER; cold = COLD * len(C.JURORS)
    return dict(per_juror=out, ledger=round(L, 3), real_central=round(comp + cold, 2), real_high=round(1.5 * comp + cold, 2),
                real_compute=round(comp, 2), cold_starts=round(cold, 2), missing_saved_rows=miss)


# ---------------------------------------------------------------- gates
def freeze_ok():
    f = f"{C.B}/FREEZE.json"
    if not os.path.exists(f): return False, "B/FREEZE.json missing"
    import hashlib
    Z = json.load(open(f)); bad = [p for p, s in Z["sha256"].items() if hashlib.sha256(open(p, "rb").read()).hexdigest() != s]
    return (not bad), ("freeze ok" if not bad else f"FREEZE mismatch: {bad}")


def g0_ok(stage):
    """PROTOCOL 3.7 G0: the GXB ledger cap is at $26, or Isaac approved B-lite in B/G0_APPROVAL.txt (agents never write it)."""
    cap = C.ledger_cap()
    if cap >= C.LEDGER_NEED: return True, f"GXB ledger cap ${cap:.2f} >= ${C.LEDGER_NEED:.2f}"
    if os.path.exists(f"{C.B}/G0_APPROVAL.txt") and "B-lite" in open(f"{C.B}/G0_APPROVAL.txt").read() and stage in ("pilot", "lite"):
        return True, f"GXB cap ${cap:.2f}, B-lite approved in B/G0_APPROVAL.txt"
    return False, f"G0 not met: GXB ledger cap is ${cap:.2f}, protocol needs ${C.LEDGER_NEED:.2f} or a B-lite approval from Isaac"


def spend_ok(est_real_high, est_ledger, stage):
    prog = C.program_spend(); led = C.ledger_spent(); cap = C.ledger_cap(); why = []
    if prog + est_real_high > C.HARD_STOP: why.append(f"program ${prog:.2f} + high ${est_real_high:.2f} > ${C.HARD_STOP}")
    if stage in STAGE_REAL_CAP and est_real_high > STAGE_REAL_CAP[stage]:
        why.append(f"{stage} high ${est_real_high:.2f} above the ${STAGE_REAL_CAP[stage]:.2f} cap")
    if led + 1.25 * est_ledger > cap: why.append(f"GXB ledger ${led:.2f} + 1.25 x ${est_ledger:.2f} > cap ${cap:.2f}")
    return (not why), why


# ---------------------------------------------------------------- commands
def cmd_plan(stage, items, check_hits=True):
    rep = dict(stage=stage, cells={}, blocks={}, hits={}, foreign={})
    for j in C.JURORS:
        tk = None if P.family(S.model_of(j)) == "oss" else S.tok(j)
        for cell in C.stage_cells(stage):
            jb, nb = jobs(j, cell, items, stage, tk); k = f"{j}__{cell}"
            rep["cells"][k] = len(jb); rep["blocks"][k] = nb
            if check_hits:
                h, f = foreign_hits(jb, C.raw(j, cell), params(j, cell)); rep["hits"][k] = h; rep["foreign"][k] = f
    rep["estimate"] = estimate(items, stage)
    rep["g0"] = g0_ok(stage); rep["freeze"] = freeze_ok()
    os.makedirs(C.OUT, exist_ok=True); json.dump(rep, open(f"{C.OUT}/plan_{stage}.json", "w"), indent=1, default=str)
    return rep


def cmd_launch(stage, items):
    ok, why = freeze_ok()
    if not ok: sys.exit(f"STOP: {why}")
    ok, why = g0_ok(stage)
    if not ok: sys.exit(f"STOP: {why}")
    E = estimate(items, stage); ok, why = spend_ok(E["real_high"], E["ledger"], stage)
    log("launch", stage, spend_line(f"launch {stage}"), json.dumps(E))
    if not ok: sys.exit(f"STOP: {why}")
    json.dump(dict(spend=C.meter(), t=time.strftime("%Y-%m-%d %H:%M:%S")), open(f"{C.OUT}/meter_start_{stage}.json", "w"))
    pids = []
    for j in C.JURORS:
        lk = f"{C.B}/run.{j}.lock"
        if os.path.exists(lk):
            try: os.kill(int(open(lk).read().split()[0]), 0); sys.exit(f"STOP: {lk} held by a live process")
            except (OSError, ValueError): pass
        o = open(f"{C.OUT}/juror_{j}_{stage}.out", "a")
        p = subprocess.Popen(["nohup", sys.executable, "-W", "ignore", os.path.abspath(__file__), "juror", j, "--stage", stage],
                             stdout=o, stderr=subprocess.STDOUT, cwd=C.ROOT, start_new_session=True)
        pids.append(p.pid)
    if stage in STAGE_REAL_CAP:
        o = open(f"{C.OUT}/watch_{stage}.out", "a")
        w = subprocess.Popen(["nohup", sys.executable, "-W", "ignore", os.path.abspath(__file__), "watch", ",".join(map(str, pids)), "--stage", stage],
                             stdout=o, stderr=subprocess.STDOUT, cwd=C.ROOT, start_new_session=True)
        pids.append(w.pid)
    open(f"{C.B}/run.lock", "w").write(" ".join(map(str, pids)) + f" {stage} {time.strftime('%Y-%m-%d %H:%M:%S')}\n")
    log("launched", stage, pids)


def cmd_watch(pids, stage, every=30):
    """Kill the juror processes if the meter delta since launch passes the stage's real cap less a $0.6 margin for the
    containers' 5 minute idle tail. Exits when every juror process is gone."""
    cap = STAGE_REAL_CAP[stage] - 0.6
    while any(_alive(p) for p in pids):
        d = stage_real(stage)
        if d is not None and d > cap:
            for p in pids:
                try: os.kill(p, 15)
                except OSError: pass
            open(f"{C.OUT}/STOP_{stage}", "w").write(f"meter delta ${d:.2f} > ${cap:.2f}\n"); log("watch STOP", stage, f"${d:.2f}"); return
        time.sleep(every)
    log("watch done", stage, f"meter delta ${stage_real(stage):.2f}")


def _alive(p):
    """True if pid p runs and is not a zombie."""
    try: os.kill(p, 0)
    except OSError: return False
    st = subprocess.run(["ps", "-o", "stat=", "-p", str(p)], capture_output=True, text=True).stdout.strip()
    return bool(st) and not st.startswith("Z")


def cmd_juror(j, stage, items):
    ok, why = freeze_ok()
    if not ok: sys.exit(f"STOP: {why}")
    ok, why = g0_ok(stage)
    if not ok: sys.exit(f"STOP: {why}")
    m = S.model_of(j); fam = P.family(m); tk = None if fam == "oss" else S.tok(j); cap = C.ledger_cap()
    with K.Lock(f"{C.B}/run.{j}.lock"):
        for cell in C.stage_cells(stage):
            jb, nb = jobs(j, cell, items, stage, tk)
            if not jb: continue
            prm = params(j, cell); path = C.raw(j, cell)
            h, f = foreign_hits(jb, path, prm)
            if f: log(j, cell, f"STOP: {f} foreign cache hits"); sys.exit(2)
            E = estimate(items, stage, [cell]); e = E["per_juror"][j]["ledger"]
            ok, why = spend_ok(0.0, e, stage)
            if not ok: log(j, cell, "STOP", why); sys.exit(3)
            d = stage_real(stage)
            if stage in STAGE_REAL_CAP and (d is None or d > STAGE_REAL_CAP[stage] - 0.6):
                log(j, cell, f"STOP: meter delta since launch {d} vs cap ${STAGE_REAL_CAP[stage]:.2f}"); sys.exit(3)
            log(j, cell, f"start {len(jb)} jobs, blocks {nb}, resumed {h}", spend_line(f"before {j} {cell}"))
            parse = (lambda jb_, o: K.parse_gut(jb_["fmt"], o)) if C.CELLS[cell][0] == "gut" else (lambda jb_, o: K.parse_rsn(j, jb_["fmt"], o))
            rows = K.batch(jb, path, C.TEAM, "sample", cap, parse, chunk=100 if C.CELLS[cell][0] == "gut" else 48,
                           log=lambda s: log(j, cell, s), **prm)
            if C.CELLS[cell][0] == "rsn":
                byid = {x["id"]: x for x in items}; fj = []
                for r in rows:
                    if r["v"] == -1 and r.get("text"):
                        x = byid[r["item_id"]]
                        fj.append(dict(item_id=x["id"], juror=j, cell=cell, read="forced", fmt=x["format"], model=m, src_key=r["key"],
                                       prompt=C.prompt(j, x, "reasoned", C.shown_ref(x, cell), tk) + S.analysis_of(m, r["text"]) + S.CLOSE[fam]))
                for fmt in K.FORMATS:
                    fx = [x for x in fj if x["fmt"] == fmt]
                    if fx:
                        pos, neg = K.FORCED_TOK[fmt]
                        K.batch(fx, C.raw(j, cell, "_forced"), C.TEAM, "margin", cap, chunk=100, log=lambda s: log(j, cell, s), pos=pos, neg=neg)
                log(j, cell, f"done {len(rows)}, unparsed {sum(r['v'] == -1 for r in rows)}, length {sum(r.get('finish') == 'length' for r in rows)}")
            else:
                log(j, cell, f"done {len(rows)}, off-class {sum(r.get('margin') is None for r in rows)}")
            log(j, cell, spend_line(f"after {j} {cell}"))
    log(j, "all cells done", stage)


if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("cmd"); ap.add_argument("juror", nargs="?"); ap.add_argument("--stage", required=True)
    ap.add_argument("--no-hits", action="store_true")
    a = ap.parse_args(); items = C.load_items()
    if a.cmd == "plan": print(json.dumps(cmd_plan(a.stage, items, not a.no_hits), indent=1, default=str))
    elif a.cmd == "launch": cmd_launch(a.stage, items)
    elif a.cmd == "juror": cmd_juror(a.juror, a.stage, items)
    elif a.cmd == "watch": cmd_watch([int(p) for p in a.juror.split(",")], a.stage)
    else: sys.exit(a.cmd)
