"""Experiment 3 pilot / full run on Modal (amendment E3-2): round 0 (5 judges in parallel) -> evidence debate + self-revision
round 1 (5 judges in parallel). Response 1/2 format, one restricted re-ask (e3_run.py). Scoring is done locally.

Run from ~/experiment/debate_experiment (MODAL=~/envs/debate-vllm/bin/modal):
  $MODAL run --detach mmlupro/exp3/modal_exp3_run.py::pilot           # 50 pairs from the 849 test pairs (seed 0)
  $MODAL run --detach mmlupro/exp3/modal_exp3_run.py::full            # all 1,049 pairs (pre-registered)
  $MODAL volume get --force mmlupro-runs exp3/pilot mmlupro/exp3/traces/

The orchestrator is non-preemptible with no automatic retry (lesson from Exp 2); a judge whose step is complete is skipped, so
a stopped run is resumed with the same command. GPU containers exit 2 s after their step. Each container writes its own log
and timings file (concurrent appends to one shared file lost lines in the calibration runs).
"""
import json
import os
import time

import modal

HERE = os.path.dirname(os.path.abspath(__file__))
MMDIR = os.path.join(HERE, "..")
E2DIR = os.path.join(MMDIR, "exp2")
JB = os.path.join(HERE, "..", "..", "judgebench")
DATA = os.path.join(HERE, "..", "..", "..", "external", "judgebench_ext.jsonl")

app = modal.App("mmlupro-debate-exp3-run", tags={"project": "mmlupro-debate", "experiment": "exp3"})
hf_vol = modal.Volume.from_name("mmlupro-hf-cache", create_if_missing=False)
runs_vol = modal.Volume.from_name("mmlupro-runs", create_if_missing=False)
HF_DIR, RUNS_DIR, CODE = "/hf", "/runs", "/root/code"

image = (
    modal.Image.debian_slim(python_version="3.12")
    .uv_pip_install("vllm==0.33.0", "torch==2.14.0", "transformers==5.20.2", "tokenizers==0.23.3",
                    "huggingface_hub==2.4.0", "numpy")
    .env({"HF_HOME": HF_DIR, "VLLM_USE_FLASHINFER_SAMPLER": "0", "JB_DIR": f"{CODE}/judgebench", "MM_DIR": f"{CODE}/mmlupro",
          "MM_DATA": f"{CODE}/data/judgebench_ext.jsonl", "TOKENIZERS_PARALLELISM": "false",
          "E2_DIR": f"{CODE}/mmlupro/exp2"})
    .add_local_file(os.path.join(JB, "jb_common.py"), f"{CODE}/judgebench/jb_common.py")
    .add_local_file(os.path.join(JB, "debate.py"), f"{CODE}/judgebench/debate.py")
    .add_local_file(os.path.join(JB, "run_generate.py"), f"{CODE}/judgebench/run_generate.py")
    .add_local_file(os.path.join(MMDIR, "mm_common.py"), f"{CODE}/mmlupro/mm_common.py")
    .add_local_file(os.path.join(E2DIR, "e2_common.py"), f"{CODE}/mmlupro/exp2/e2_common.py")
    .add_local_file(os.path.join(HERE, "e3_common.py"), f"{CODE}/mmlupro/exp3/e3_common.py")
    .add_local_file(os.path.join(HERE, "e3_run.py"), f"{CODE}/mmlupro/exp3/e3_run.py")
    .add_local_file(DATA, f"{CODE}/data/judgebench_ext.jsonl")
)
GPU_TIMEOUT = 4 * 3600
CHUNK_R0, CHUNK_R1 = 64, 32


def _r():
    import sys
    sys.path.insert(0, f"{CODE}/mmlupro/exp3")
    import e3_run
    return e3_run


def _log(phase, msg, who="orchestrator"):
    line = f"{time.strftime('%Y-%m-%d %H:%M:%S')} {msg}"
    print(line, flush=True)
    p = f"{RUNS_DIR}/exp3/{phase}/logs/{who}.txt"
    os.makedirs(os.path.dirname(p), exist_ok=True)
    with open(p, "a") as f:
        f.write(line + "\n")


def _model_path(E, name):
    sp = E.SPECS[name]
    p = f"{HF_DIR}/hub/models--{sp['hf_id'].replace('/', '--')}/snapshots/{sp['rev']}"
    idx = f"{p}/model.safetensors.index.json"
    need = (sorted(set(json.load(open(idx))["weight_map"].values())) if os.path.exists(idx) else ["model.safetensors"])
    need += ["config.json", "tokenizer_config.json"]
    missing = [f for f in need if not os.path.exists(f"{p}/{f}")]
    if missing:
        raise RuntimeError(f"weights incomplete in volume for {sp['hf_id']}@{sp['rev'][:7]}: missing {missing}")
    return p


def _gpu_step(phase, name, what):
    t_start = time.time()
    runs_vol.reload()
    R = _r()
    E = R.E
    base = f"{RUNS_DIR}/exp3/{phase}"
    panel = json.load(open(f"{base}/panel.json"))
    sel = set(json.load(open(f"{base}/pairs.json")))
    pairs = [p for p in E.load_items("exp2") if p["pair_id"] in sel]
    os.makedirs(f"{base}/round0", exist_ok=True)
    os.makedirs(f"{base}/round1", exist_ok=True)
    outs = [f"{base}/round0/{name}__round0.jsonl"] if what == "round0" else \
        [f"{base}/round1/{c}_r1__{name}.jsonl" for c in ("evidence", "self")]
    log = lambda m: _log(phase, m, f"{name}__{what}")  # noqa: E731
    for p in outs:  # end a half-written last line before appending
        if os.path.exists(p) and os.path.getsize(p) > 0:
            with open(p, "rb") as f:
                f.seek(-1, 2)
                last = f.read(1)
            if last != b"\n":
                with open(p, "a") as f:
                    f.write("\n")
                log(f"[{what} {name}] repaired a half-written last line in {p}")
    t0 = time.time()
    llm = E.make_llm(name, _model_path(E, name))
    load_s = time.time() - t0
    log(f"[{what} {name}] model loaded in {load_s:.0f}s")
    if what == "round0":
        st = R.run_round0(llm, name, pairs, outs[0], chunk=CHUNK_R0, on_chunk=runs_vol.commit, log=log)
    else:
        pmap = {p["pair_id"]: p for p in pairs}
        st = R.run_round1(llm, name, pmap, f"{base}/round0", f"{base}/round1", panel, ["evidence", "self"],
                          chunk=CHUNK_R1, on_chunk=runs_vol.commit, log=log)
    st.update(phase=phase, step=what, model=name, load_s=round(load_s, 1), wall_s=round(time.time() - t_start, 1),
              gpu=E.SPECS[name]["gpu"], time=time.strftime("%Y-%m-%d %H:%M:%S"))
    os.makedirs(f"{base}/timings", exist_ok=True)
    E.M.append(f"{base}/timings/{name}__{what}.jsonl", [st])
    runs_vol.commit()
    log(f"[{what} {name}] done: {st}")
    return st


_GPU_KW = dict(image=image, volumes={HF_DIR: hf_vol, RUNS_DIR: runs_vol}, timeout=GPU_TIMEOUT, scaledown_window=2,
               retries=modal.Retries(max_retries=2, initial_delay=5.0))


@app.function(gpu="A100-80GB", **_GPU_KW)
def gpu_a100(phase: str, name: str, what: str):
    return _gpu_step(phase, name, what)


@app.function(gpu="H200", **_GPU_KW)
def gpu_h200(phase: str, name: str, what: str):
    return _gpu_step(phase, name, what)


GPU_FN = {"A100-80GB": gpu_a100, "H200": gpu_h200}


@app.function(image=image, volumes={RUNS_DIR: runs_vol}, timeout=12 * 3600, scaledown_window=2, nonpreemptible=True)
def orchestrate(phase: str, n_pairs: int):
    R = _r()
    E = R.E
    base = f"{RUNS_DIR}/exp3/{phase}"
    os.makedirs(base, exist_ok=True)
    runs_vol.reload()
    ids = sorted(R.M3.pro_split()[0] + R.M3.pro_split()[1]) if phase == "full" else R.pilot_pair_ids(n_pairs)
    assert len(ids) == n_pairs, (phase, len(ids), n_pairs)
    for fn, val in (("panel.json", R.PANEL), ("pairs.json", ids)):
        p = f"{base}/{fn}"
        if os.path.exists(p):
            assert json.load(open(p)) == val, f"{fn} on the volume differs from the code"
        else:
            json.dump(val, open(p, "w"), indent=0)
    runs_vol.commit()
    panel = R.PANEL
    t0 = time.time()

    def n_rows(p):
        return len(E.M.read_rows(p)) if os.path.exists(p) else 0

    def run_step(what, complete):
        todo = [j for j in panel if not complete(j)]
        for j in panel:
            if j not in todo:
                _log(phase, f"=== {what} {j}: already complete, skipped")
        calls = [GPU_FN[E.SPECS[j]["gpu"]].spawn(phase, j, what) for j in todo]
        out = []
        for j, c in zip(todo, calls):
            try:
                out.append(c.get())
            except Exception as e:
                _log(phase, f"=== {what} {j} FAILED: {type(e).__name__}: {str(e)[:500]}")
                raise
        return out

    _log(phase, f"=== orchestrate {phase}: panel {panel}; {n_pairs} pairs; round 0 start")
    r0 = run_step("round0", lambda j: n_rows(f"{base}/round0/{j}__round0.jsonl") == n_pairs)
    runs_vol.reload()
    n_split = len(E.split_pairs(E.load_r0_states(f"{base}/round0", panel), panel))
    _log(phase, f"=== round 0 done in {time.time() - t0:.0f}s; {n_split} split pairs; round 1 start")
    r1 = run_step("round1", lambda j: all(n_rows(f"{base}/round1/{c}_r1__{j}.jsonl") == n_split for c in ("evidence", "self")))
    _log(phase, f"=== finished in {time.time() - t0:.0f}s")
    return dict(round0=r0, round1=r1, n_split=n_split, wall_s=round(time.time() - t0))


@app.local_entrypoint()
def pilot(n: int = 50):
    print(json.dumps(orchestrate.remote("pilot", n), indent=1, default=str))


@app.local_entrypoint()
def full():
    """All 1,049 MMLU-Pro LABEL_OK pairs (pre-registered primary set). Run with --detach."""
    print(json.dumps(orchestrate.remote("full", 1049), indent=1, default=str))
