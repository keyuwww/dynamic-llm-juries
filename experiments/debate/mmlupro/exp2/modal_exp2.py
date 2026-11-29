"""Experiment 2 on Modal: round 0 -> evidence debate round 1 -> self-revision round 1 -> scoring, five judges.

Run from ~/experiment (MODAL=~/envs/debate-vllm/bin/modal):
  $MODAL run debate_experiment/mmlupro/exp2/modal_exp2.py::download            # new judges' weights -> volume (CPU)
  $MODAL run debate_experiment/mmlupro/exp2/modal_exp2.py::download --backup   # Granite only (if the swap rule fires)
  $MODAL run debate_experiment/mmlupro/exp2/modal_exp2.py::pilot               # 20 pairs (10 MMLU-Pro + 10 Redux)
  $MODAL run --detach debate_experiment/mmlupro/exp2/modal_exp2.py::full       # 1,879 pairs
  $MODAL volume get mmlupro-runs exp2/<phase> debate_experiment/mmlupro/exp2/traces/

Each judge runs on the smallest GPU that holds its bf16 weights (MXFP4 for gpt-oss) plus a 32k-token KV cache:
L4 (gpt-oss-20b), L40S (Gemma-3-12B, Llama-3.1-8B, Phi-4, Granite), A100-80GB (Mistral-Small-3.2-24B). Containers exit
2 s after their step (no min_containers, nothing deployed). Weights: volume `mmlupro-hf-cache` (gpt-oss reused from Exp 1).
The panel (after the pilot swap rule) is read from `exp2/panel.json` on the runs volume if present.
"""
import json
import os
import time

import modal

HERE = os.path.dirname(os.path.abspath(__file__))
MMDIR = os.path.join(HERE, "..")
JB = os.path.join(HERE, "..", "..", "judgebench")
DATA = os.path.join(HERE, "..", "..", "..", "external", "judgebench_ext.jsonl")

app = modal.App("mmlupro-debate-exp2", tags={"project": "mmlupro-debate", "experiment": "exp2"})
hf_vol = modal.Volume.from_name("mmlupro-hf-cache", create_if_missing=False)
runs_vol = modal.Volume.from_name("mmlupro-runs", create_if_missing=False)
HF_DIR, RUNS_DIR, CODE = "/hf", "/runs", "/root/code"

image = (
    modal.Image.debian_slim(python_version="3.12")
    .uv_pip_install("vllm==0.33.0", "torch==2.14.0", "transformers==5.20.2", "tokenizers==0.23.3",
                    "huggingface_hub==2.4.0", "numpy")
    .env({"HF_HOME": HF_DIR, "VLLM_USE_FLASHINFER_SAMPLER": "0", "JB_DIR": f"{CODE}/judgebench", "MM_DIR": f"{CODE}/mmlupro",
          "MM_DATA": f"{CODE}/data/judgebench_ext.jsonl", "TOKENIZERS_PARALLELISM": "false"})
    .add_local_file(os.path.join(JB, "jb_common.py"), f"{CODE}/judgebench/jb_common.py")
    .add_local_file(os.path.join(JB, "debate.py"), f"{CODE}/judgebench/debate.py")
    .add_local_file(os.path.join(JB, "run_generate.py"), f"{CODE}/judgebench/run_generate.py")
    .add_local_file(os.path.join(MMDIR, "mm_common.py"), f"{CODE}/mmlupro/mm_common.py")
    .add_local_file(os.path.join(HERE, "e2_common.py"), f"{CODE}/mmlupro/exp2/e2_common.py")
    .add_local_file(os.path.join(HERE, "score_exp2.py"), f"{CODE}/mmlupro/exp2/score_exp2.py")
    .add_local_file(DATA, f"{CODE}/data/judgebench_ext.jsonl")
)
dl_image = modal.Image.debian_slim(python_version="3.12").uv_pip_install("huggingface_hub==2.4.0")

GPU_TIMEOUT = 6 * 3600
CHUNK_R0, CHUNK_R1 = 64, 32


def _e2():
    import sys
    sys.path.insert(0, f"{CODE}/mmlupro/exp2")
    import e2_common
    return e2_common


def _log(phase, msg):
    line = f"{time.strftime('%Y-%m-%d %H:%M:%S')} {msg}"
    print(line, flush=True)
    p = f"{RUNS_DIR}/exp2/{phase}/log.txt"
    os.makedirs(os.path.dirname(p), exist_ok=True)
    with open(p, "a") as f:
        f.write(line + "\n")


def _model_path(name):
    """Pinned snapshot folder in the volume; checks the files the loader needs are present."""
    E = _e2()
    sp = E.SPECS[name]
    p = f"{HF_DIR}/hub/models--{sp['hf_id'].replace('/', '--')}/snapshots/{sp['rev']}"
    if sp["kind"] == "mistral":
        need = ["consolidated.safetensors", "params.json", "tekken.json"]
    else:
        idx = f"{p}/model.safetensors.index.json"
        need = (sorted(set(json.load(open(idx))["weight_map"].values())) if os.path.exists(idx) else ["model.safetensors"])
        need += ["config.json", "tokenizer_config.json"]
    missing = [f for f in need if not os.path.exists(f"{p}/{f}")]
    if missing:
        raise RuntimeError(f"weights incomplete in volume for {sp['hf_id']}@{sp['rev'][:7]}: missing {missing}")
    return p


@app.function(image=dl_image, volumes={HF_DIR: hf_vol}, secrets=[modal.Secret.from_name("hf-andrew")], timeout=7200,
              cpu=4, memory=8192, scaledown_window=2)
def download_weights(jobs: list):
    """jobs: [(name, hf_id, revision, snapshot_download kwargs)]. Downloads each model at its pinned revision and reports
    success or the error per model (the token, from the user's `hf-andrew` secret, is never printed;
    Ingrid's `huggingface` secret is no longer used, per the user 2026-11-24)."""
    os.environ["HF_HOME"] = HF_DIR
    from huggingface_hub import snapshot_download
    out = {}
    for name, hf_id, rev, kw in jobs:
        t0 = time.time()
        try:
            p = snapshot_download(hf_id, revision=rev, **kw)
            size = sum(os.path.getsize(os.path.join(d, f)) for d, _, fs in os.walk(p, followlinks=True) for f in fs)
            out[name] = dict(ok=True, gb=round(size / 1e9, 1), s=round(time.time() - t0))
        except Exception as e:  # report, e.g. gated-access errors, without stopping the other downloads
            out[name] = dict(ok=False, error=f"{type(e).__name__}: {str(e)[:300]}")
        print(name, out[name], flush=True)
        hf_vol.commit()
    return out


def _gpu_step(phase, name, what):
    t_start = time.time()
    runs_vol.reload()
    E = _e2()
    base = f"{RUNS_DIR}/exp2/{phase}"
    panel = json.load(open(f"{base}/panel.json"))
    pairs = E.load_items("exp2")
    sel_path = f"{base}/pairs.json"
    if os.path.exists(sel_path):
        sel = set(json.load(open(sel_path)))
        pairs = [p for p in pairs if p["pair_id"] in sel]
    os.makedirs(f"{base}/round0", exist_ok=True)
    os.makedirs(f"{base}/round1", exist_ok=True)
    outs = [f"{base}/round0/{name}__round0.jsonl"] if what == "round0" else \
        [f"{base}/round1/{c}_r1__{name}.jsonl" for c in ("evidence", "self")]
    for p in outs:  # a container killed mid-write can leave a half line; end it so the next append starts on a new line
        if os.path.exists(p) and os.path.getsize(p) > 0:
            with open(p, "rb") as f:
                f.seek(-1, 2)
                last = f.read(1)
            if last != b"\n":
                with open(p, "a") as f:
                    f.write("\n")
                _log(phase, f"[{what} {name}] repaired a half-written last line in {p}")
    t0 = time.time()
    llm = E.make_llm(name, _model_path(name))
    load_s = time.time() - t0
    _log(phase, f"[{what} {name}] model loaded in {load_s:.0f}s")
    if what == "round0":
        st = E.run_round0(llm, name, pairs, f"{base}/round0/{name}__round0.jsonl", chunk=CHUNK_R0, on_chunk=runs_vol.commit,
                          log=lambda m: _log(phase, m))
    else:
        pmap = {p["pair_id"]: p for p in pairs}
        st = E.run_round1(llm, name, pmap, f"{base}/round0", f"{base}/round1", panel, ["evidence", "self"],
                          chunk=CHUNK_R1, on_chunk=runs_vol.commit, log=lambda m: _log(phase, m))
    st.update(phase=phase, step=what, model=name, load_s=round(load_s, 1), wall_s=round(time.time() - t_start, 1),
              gpu=E.SPECS[name]["gpu"], time=time.strftime("%Y-%m-%d %H:%M:%S"))
    E.M.append(f"{base}/timings.jsonl", [st])
    runs_vol.commit()
    _log(phase, f"[{what} {name}] done: {st}")
    return st


_GPU_KW = dict(image=image, volumes={HF_DIR: hf_vol, RUNS_DIR: runs_vol}, timeout=GPU_TIMEOUT, scaledown_window=2,
               retries=modal.Retries(max_retries=2, initial_delay=5.0))


@app.function(gpu="L4", **_GPU_KW)
def gpu_l4(phase: str, name: str, what: str):
    return _gpu_step(phase, name, what)


@app.function(gpu="L40S", **_GPU_KW)
def gpu_l40s(phase: str, name: str, what: str):
    return _gpu_step(phase, name, what)


@app.function(gpu="A100-80GB", **_GPU_KW)
def gpu_a100(phase: str, name: str, what: str):
    return _gpu_step(phase, name, what)


GPU_FN = {"L4": gpu_l4, "L40S": gpu_l40s, "A100-80GB": gpu_a100}


@app.function(image=image, volumes={RUNS_DIR: runs_vol}, timeout=900, scaledown_window=2)
def check_and_score(phase: str):
    import subprocess
    runs_vol.reload()
    E = _e2()
    base = f"{RUNS_DIR}/exp2/{phase}"
    panel = json.load(open(f"{base}/panel.json"))
    expect = len(json.load(open(f"{base}/pairs.json"))) if os.path.exists(f"{base}/pairs.json") else 1879
    problems = []
    for j in panel:
        p = f"{base}/round0/{j}__round0.jsonl"
        n = len(E.M.read_rows(p)) if os.path.exists(p) else 0
        if n != expect:
            problems.append(f"round0 {j}: {n}/{expect}")
    split = E.split_pairs(E.load_r0_states(f"{base}/round0", panel), panel)
    for c in ("evidence", "self"):
        for j in panel:
            p = f"{base}/round1/{c}_r1__{j}.jsonl"
            n = len(E.M.read_rows(p)) if os.path.exists(p) else 0
            if n != len(split):
                problems.append(f"{c} r1 {j}: {n}/{len(split)}")
    res = subprocess.run(["python", f"{CODE}/mmlupro/exp2/score_exp2.py", "--run", base, "--out", f"{base}/RESULTS.md",
                          "--title", f"Experiment 2, {phase}: results"], capture_output=True, text=True)
    if problems:
        with open(f"{base}/RESULTS.md", "a") as f:
            f.write("\n## INCOMPLETE RUN\n" + "\n".join(f"- {x}" for x in problems) + "\n")
    runs_vol.commit()
    return dict(problems=problems, n_split=len(split), stderr=res.stderr[-3000:], rc=res.returncode)


# Non-preemptible and no automatic retry (2026-11-24): in the first full-run attempt the orchestrator was preempted at
# 19:58 UTC and Modal's retry restarted it while its round-1 GPU calls were still running (risk of two writers on one
# trace file). Now a failed orchestrator just stops; the run is resumed by hand and finished steps are skipped.
@app.function(image=image, volumes={RUNS_DIR: runs_vol}, timeout=20 * 3600, scaledown_window=2, nonpreemptible=True)
def orchestrate(phase: str, n_pro: int = 0, n_redux: int = 0, seed: int = 0, panel: list = None):
    """round 0 (all judges in parallel) -> evidence debate + self-revision round 1 (all in parallel) -> scoring."""
    import random
    E = _e2()
    base = f"{RUNS_DIR}/exp2/{phase}"
    os.makedirs(base, exist_ok=True)
    runs_vol.reload()
    panel_path = f"{base}/panel.json"
    if panel:
        json.dump(panel, open(panel_path, "w"))
    elif not os.path.exists(panel_path):
        json.dump(E.PANEL, open(panel_path, "w"))
    panel = json.load(open(panel_path))
    if n_pro or n_redux:
        sel_path = f"{base}/pairs.json"
        if not os.path.exists(sel_path):  # fixed once; a resumed or re-run pilot uses the same pairs
            items = E.load_items("exp2")
            rng = random.Random(seed)
            pro = sorted(p["pair_id"] for p in items if p["subset"] == "mmlu-pro")
            red = sorted(p["pair_id"] for p in items if p["subset"] == "mmlu-redux")
            json.dump(sorted(rng.sample(pro, n_pro) + rng.sample(red, n_redux)), open(sel_path, "w"), indent=0)
    runs_vol.commit()
    t0 = time.time()
    sel_path = f"{base}/pairs.json"
    n_expect = len(json.load(open(sel_path))) if os.path.exists(sel_path) else len(E.load_items("exp2"))

    def n_rows(p):
        return len(E.M.read_rows(p)) if os.path.exists(p) else 0

    def run_step(what, complete):
        todo = [j for j in panel if not complete(j)]
        for j in panel:
            if j not in todo:
                _log(phase, f"=== {what} {j}: already complete, skipped")
        calls = [GPU_FN[E.SPECS[j]["gpu"]].spawn(phase, j, what) for j in todo]
        return [c.get() for c in calls]

    _log(phase, f"=== orchestrate {phase}: panel {panel}; round 0 start")
    r0 = run_step("round0", lambda j: n_rows(f"{base}/round0/{j}__round0.jsonl") == n_expect)
    _log(phase, f"=== round 0 done in {time.time() - t0:.0f}s; debate + self-revision round 1 start")
    runs_vol.reload()
    n_split = len(E.split_pairs(E.load_r0_states(f"{base}/round0", panel), panel))
    r1 = run_step("round1", lambda j: all(n_rows(f"{base}/round1/{c}_r1__{j}.jsonl") == n_split for c in ("evidence", "self")))
    _log(phase, "=== round 1 done; scoring")
    sc = check_and_score.remote(phase)
    _log(phase, f"=== finished in {time.time() - t0:.0f}s; scoring: {sc}")
    return dict(round0=r0, round1=r1, score=sc, wall_s=round(time.time() - t0))


@app.local_entrypoint()
def download(backup: bool = False, only: str = ""):
    import sys
    sys.path.insert(0, HERE)
    import e2_common as E
    names = only.split(",") if only else [E.BACKUP] if backup else [j for j in E.PANEL if j != "gpt-oss-20b"]
    jobs = [(n, E.SPECS[n]["hf_id"], E.SPECS[n]["rev"], E.DOWNLOAD[E.SPECS[n]["hf_id"]]) for n in names]
    print(json.dumps(download_weights.remote(jobs), indent=1))


@app.local_entrypoint()
def pilot(phase: str = "pilot", panel: str = ""):
    print(orchestrate.remote(phase, n_pro=10, n_redux=10, panel=panel.split(",") if panel else None))


@app.local_entrypoint()
def full(panel: str = ""):
    print(orchestrate.remote("full", panel=panel.split(",") if panel else None))
