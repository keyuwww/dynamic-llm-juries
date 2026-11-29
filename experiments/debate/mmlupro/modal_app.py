"""Experiment 1 on Modal: round 0 -> evidence debate round 1 -> self-revision round 1 -> scoring.

Entry points (run from ~/experiment; MODAL=~/envs/debate-vllm/bin/modal):
  $MODAL run debate_experiment/mmlupro/modal_app.py::download          # weights -> volume (CPU only)
  $MODAL run debate_experiment/mmlupro/modal_app.py::pilot             # 20 pairs, whole chain (GPU)
  $MODAL run --detach debate_experiment/mmlupro/modal_app.py::full     # 1,049 pairs, whole chain (GPU), detached
  $MODAL volume get mmlupro-runs exp1/<phase> debate_experiment/mmlupro/runs/   # copy results back

Design
  * One A100-80GB container per judge (3 in parallel) for each GPU step; containers exit when their step ends
    (scaledown_window=2 s, no min_containers, nothing deployed): nothing stays warm.
  * The chain is run by a small CPU function (`orchestrate`), so with `modal run --detach` it keeps going if the local
    session ends.
  * Outputs are append-only JSONL on the `mmlupro-runs` volume, committed after every chunk; every step skips pairs it
    already finished, so a preempted/retried container resumes where it stopped.
  * Weights: pinned revisions (same snapshots as the JudgeBench run) in the `mmlupro-hf-cache` volume.
"""
import os
import time

import modal

HERE = os.path.dirname(os.path.abspath(__file__))
JB = os.path.join(HERE, "..", "judgebench")
DATA = os.path.join(HERE, "..", "..", "external", "judgebench_ext.jsonl")

APP_TAG = {"project": "mmlupro-debate"}
app = modal.App("mmlupro-debate-exp1", tags=APP_TAG)

hf_vol = modal.Volume.from_name("mmlupro-hf-cache", create_if_missing=True, version=2)
runs_vol = modal.Volume.from_name("mmlupro-runs", create_if_missing=True, version=2)
HF_DIR, RUNS_DIR, CODE = "/hf", "/runs", "/root/code"

# Same package versions as ~/envs/debate-vllm (JudgeBench run).
image = (
    modal.Image.debian_slim(python_version="3.12")
    .uv_pip_install("vllm==0.33.0", "torch==2.14.0", "transformers==5.20.2", "tokenizers==0.23.3",
                    "huggingface_hub==2.4.0", "numpy")
    .env({"HF_HOME": HF_DIR, "VLLM_USE_FLASHINFER_SAMPLER": "0", "JB_DIR": f"{CODE}/judgebench",
          "MM_DATA": f"{CODE}/data/judgebench_ext.jsonl", "TOKENIZERS_PARALLELISM": "false"})
    .add_local_file(os.path.join(JB, "jb_common.py"), f"{CODE}/judgebench/jb_common.py")
    .add_local_file(os.path.join(JB, "debate.py"), f"{CODE}/judgebench/debate.py")
    .add_local_file(os.path.join(JB, "run_generate.py"), f"{CODE}/judgebench/run_generate.py")
    .add_local_file(os.path.join(HERE, "mm_common.py"), f"{CODE}/mmlupro/mm_common.py")
    .add_local_file(os.path.join(HERE, "score_exp1.py"), f"{CODE}/mmlupro/score_exp1.py")
    .add_local_file(DATA, f"{CODE}/data/judgebench_ext.jsonl")
)
dl_image = modal.Image.debian_slim(python_version="3.12").uv_pip_install("huggingface_hub==2.4.0")

MAX_MODEL_LEN = 32768  # longest round-0 prompt is ~17.2k tokens: no prompt is truncated (JudgeBench used 12,288 / 16,384)
GPU = "A100-80GB"
GPU_TIMEOUT = 4 * 3600
CHUNK_R0, CHUNK_R1 = 64, 32


def _mm():
    import sys
    sys.path.insert(0, f"{CODE}/mmlupro")
    import mm_common
    return mm_common


def _model_path(hf_id):
    """Pinned snapshot dir in the volume. Not snapshot_download(local_files_only=True): it rejects the gpt-oss snapshot
    because original/ and metal/ (unused by vLLM) were deliberately not downloaded, as on JudgeBench."""
    import glob
    import json
    mm = _mm()
    p = f"{HF_DIR}/hub/models--{hf_id.replace('/', '--')}/snapshots/{mm.REVISIONS[hf_id]}"
    idx = json.load(open(f"{p}/model.safetensors.index.json"))
    need = sorted(set(idx["weight_map"].values())) + ["config.json", "tokenizer.json", "tokenizer_config.json"]
    missing = [f for f in need if not os.path.exists(f"{p}/{f}")]
    if missing or not glob.glob(f"{p}/*.safetensors"):
        raise RuntimeError(f"weights incomplete in volume for {hf_id}: missing {missing}")
    return p


def _log(phase, msg):
    line = f"{time.strftime('%Y-%m-%d %H:%M:%S')} {msg}"
    print(line, flush=True)
    p = f"{RUNS_DIR}/exp1/{phase}/log.txt"
    os.makedirs(os.path.dirname(p), exist_ok=True)
    with open(p, "a") as f:
        f.write(line + "\n")


@app.function(image=dl_image, volumes={HF_DIR: hf_vol}, timeout=3600, cpu=4, memory=8192, scaledown_window=2)
def download_weights():
    os.environ["HF_HOME"] = HF_DIR
    from huggingface_hub import snapshot_download
    revs = {"Qwen/Qwen3.5-4B": "851bf6e806efd8d0a36b00ddf55e13ccb7b8cd0a",
            "Qwen/Qwen3.5-9B": "c202236235762e1c871ad0ccb60c8ee5ba337b9a",
            "openai/gpt-oss-20b": "6cee5e81ee83917806bbde320786a8fb61efebee"}
    out = {}
    for hf_id, rev in revs.items():
        t0 = time.time()
        kw = dict(ignore_patterns=["original/*", "metal/*"]) if "gpt-oss" in hf_id else {}
        p = snapshot_download(hf_id, revision=rev, **kw)
        size = sum(os.path.getsize(os.path.join(d, f)) for d, _, fs in os.walk(p, followlinks=True) for f in fs)
        out[hf_id] = dict(path=p, gb=round(size / 1e9, 1), s=round(time.time() - t0))
        print(hf_id, out[hf_id], flush=True)
        hf_vol.commit()
    return out


def _gpu_step(phase, model_short, what, limit):
    """Runs in a GPU container. what = 'round0' or 'round1'."""
    t_start = time.time()
    runs_vol.reload()
    mm = _mm()
    hf_id, _ = mm.C.MODELS[model_short]
    pairs = mm.load_items("exp1")
    if limit:
        import json
        sel = json.load(open(f"{RUNS_DIR}/exp1/{phase}/pairs.json"))
        pairs = [p for p in pairs if p["pair_id"] in set(sel)]
    base = f"{RUNS_DIR}/exp1/{phase}"
    os.makedirs(f"{base}/round0", exist_ok=True)
    os.makedirs(f"{base}/round1", exist_ok=True)
    t0 = time.time()
    llm = mm.make_llm(model_short, _model_path(hf_id), MAX_MODEL_LEN)
    load_s = time.time() - t0
    _log(phase, f"[{what} {model_short}] model loaded in {load_s:.0f}s")
    if what == "round0":
        st = mm.run_round0(llm, model_short, pairs, f"{base}/round0/{model_short}__round0.jsonl", MAX_MODEL_LEN,
                           chunk=CHUNK_R0, on_chunk=runs_vol.commit, log=lambda m: _log(phase, m))
    else:
        pmap = {p["pair_id"]: p for p in pairs}
        st = mm.run_round1(llm, model_short, pmap, f"{base}/round0", f"{base}/round1", ["evidence", "self"],
                           MAX_MODEL_LEN, chunk=CHUNK_R1, on_chunk=runs_vol.commit, log=lambda m: _log(phase, m))
    st.update(phase=phase, step=what, model=model_short, load_s=round(load_s, 1), wall_s=round(time.time() - t_start, 1),
              gpu=GPU, time=time.strftime("%Y-%m-%d %H:%M:%S"))
    mm.append(f"{base}/timings.jsonl", [st])
    runs_vol.commit()
    _log(phase, f"[{what} {model_short}] done: {st}")
    return st


@app.function(image=image, gpu=GPU, volumes={HF_DIR: hf_vol, RUNS_DIR: runs_vol}, timeout=GPU_TIMEOUT,
              scaledown_window=2, retries=modal.Retries(max_retries=2, initial_delay=5.0))
def gpu_step(phase: str, model_short: str, what: str, limit: int = 0):
    return _gpu_step(phase, model_short, what, limit)


@app.function(image=image, volumes={RUNS_DIR: runs_vol}, timeout=600, scaledown_window=2)
def check_and_score(phase: str, expect: int):
    """Completeness check (every judge has every pair), then score_exp1.py -> RESULTS.md on the volume."""
    import subprocess
    runs_vol.reload()
    mm = _mm()
    base = f"{RUNS_DIR}/exp1/{phase}"
    problems = []
    for j in mm.JUDGES:
        n = len(mm.read_rows(f"{base}/round0/{j}__round0.jsonl"))
        if n != expect:
            problems.append(f"round0 {j}: {n}/{expect}")
    states = mm.load_r0_states(f"{base}/round0")
    split = mm.split_pairs(states)
    for c in ("evidence", "self"):
        for j in mm.JUDGES:
            p = f"{base}/round1/{c}_r1__{j}.jsonl"
            n = len(mm.read_rows(p)) if os.path.exists(p) else 0
            if n != len(split):
                problems.append(f"{c} r1 {j}: {n}/{len(split)}")
    res = subprocess.run(["python", f"{CODE}/mmlupro/score_exp1.py", "--run", base, "--out", f"{base}/RESULTS.md",
                          "--title", f"Experiment 1 (MMLU-Pro, LABEL_OK), {phase}: results"],
                         capture_output=True, text=True)
    if problems:
        with open(f"{base}/RESULTS.md", "a") as f:
            f.write("\n## INCOMPLETE RUN\n" + "\n".join(f"- {x}" for x in problems) + "\n")
    runs_vol.commit()
    return dict(problems=problems, n_split=len(split), stderr=res.stderr[-2000:], rc=res.returncode)


@app.function(image=image, volumes={RUNS_DIR: runs_vol}, timeout=12 * 3600, scaledown_window=2,
              retries=modal.Retries(max_retries=1, initial_delay=10.0))
def orchestrate(phase: str, limit: int = 0, seed: int = 0):
    """round 0 (3 judges in parallel) -> evidence debate + self-revision round 1 (3 in parallel) -> scoring."""
    import json
    import random
    base = f"{RUNS_DIR}/exp1/{phase}"
    os.makedirs(base, exist_ok=True)
    judges = ["qwen3.5-4b", "qwen3.5-9b", "gpt-oss-20b"]
    expect = 1049
    if limit:
        runs_vol.reload()
        sel_path = f"{base}/pairs.json"
        if not os.path.exists(sel_path):  # fixed once; a resumed pilot uses the same pairs
            ids = sorted(p["pair_id"] for p in _mm().load_items("exp1"))
            json.dump(sorted(random.Random(seed).sample(ids, limit)), open(sel_path, "w"), indent=0)
            runs_vol.commit()
        expect = limit
    t0 = time.time()
    _log(phase, f"=== orchestrate {phase}: round 0 start")
    r0 = list(gpu_step.starmap([(phase, j, "round0", limit) for j in judges]))
    _log(phase, f"=== round 0 done in {time.time() - t0:.0f}s; debate + self-revision round 1 start")
    r1 = list(gpu_step.starmap([(phase, j, "round1", limit) for j in judges]))
    _log(phase, f"=== round 1 done; scoring")
    sc = check_and_score.remote(phase, expect)
    _log(phase, f"=== finished in {time.time() - t0:.0f}s; scoring: {sc}")
    return dict(round0=r0, round1=r1, score=sc, wall_s=round(time.time() - t0))


@app.local_entrypoint()
def download():
    print(download_weights.remote())


@app.local_entrypoint()
def pilot(n: int = 20):
    print(orchestrate.remote("pilot", limit=n))


@app.local_entrypoint()
def full():
    print(orchestrate.remote("full", limit=0))
