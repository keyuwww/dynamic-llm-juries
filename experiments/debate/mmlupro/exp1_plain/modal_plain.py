"""Exploratory (not pre-registered): one round of plain debate (B4) on Experiment 1's 1,049 MMLU-Pro pairs, 3 judges.

Reuses Experiment 1's round-0 traces (copied read-only into the image) and Experiment 1's round-1 code unchanged
(mm_common.run_round1 with conds=["plain"] -> JudgeBench debate.build("plain")). One A100 per judge, in parallel.

  $MODAL run --detach mmlupro/exp1_plain/modal_plain.py::plain
  $MODAL volume get --force mmlupro-runs exp1_plain mmlupro/exp1_plain/traces_volume
"""
import json
import os
import time

import modal

HERE = os.path.dirname(os.path.abspath(__file__))
MMDIR = os.path.join(HERE, "..")
JB = os.path.join(MMDIR, "..", "judgebench")
DATA = os.path.join(MMDIR, "..", "..", "external", "judgebench_ext.jsonl")
R0 = os.path.join(MMDIR, "traces", "full", "round0")
JUDGES = ["qwen3.5-4b", "qwen3.5-9b", "gpt-oss-20b"]

app = modal.App("mmlupro-exp1-plain", tags={"project": "mmlupro-debate", "experiment": "exp1-plain-exploratory"})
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
    .add_local_file(DATA, f"{CODE}/data/judgebench_ext.jsonl")
    .add_local_dir(R0, f"{CODE}/exp1_round0")
)
MAX_MODEL_LEN = 32768  # as Exp 1 (modal_app.MAX_MODEL_LEN)


def _mm():
    import sys
    sys.path.insert(0, f"{CODE}/mmlupro")
    import mm_common
    return mm_common


def _log(name, msg):
    line = f"{time.strftime('%Y-%m-%d %H:%M:%S')} {msg}"
    print(line, flush=True)
    p = f"{RUNS_DIR}/exp1_plain/logs/{name}.txt"
    os.makedirs(os.path.dirname(p), exist_ok=True)
    with open(p, "a") as f:
        f.write(line + "\n")


def _model_path(mm, hf_id):
    p = f"{HF_DIR}/hub/models--{hf_id.replace('/', '--')}/snapshots/{mm.REVISIONS[hf_id]}"
    idx = json.load(open(f"{p}/model.safetensors.index.json"))
    need = sorted(set(idx["weight_map"].values())) + ["config.json", "tokenizer.json", "tokenizer_config.json"]
    missing = [f for f in need if not os.path.exists(f"{p}/{f}")]
    if missing:
        raise RuntimeError(f"weights incomplete in volume for {hf_id}: missing {missing}")
    return p


@app.function(image=image, gpu="A100-80GB", volumes={HF_DIR: hf_vol, RUNS_DIR: runs_vol}, timeout=3 * 3600,
              scaledown_window=2, retries=modal.Retries(max_retries=2, initial_delay=5.0))
def plain_step(name: str):
    t_start = time.time()
    runs_vol.reload()
    mm = _mm()
    out_dir = f"{RUNS_DIR}/exp1_plain/round1"
    os.makedirs(out_dir, exist_ok=True)
    p = f"{out_dir}/plain_r1__{name}.jsonl"
    if os.path.exists(p) and os.path.getsize(p) > 0:  # end a half-written last line before appending
        with open(p, "rb") as f:
            f.seek(-1, 2)
            if f.read(1) != b"\n":
                open(p, "a").write("\n")
    pmap = {q["pair_id"]: q for q in mm.load_items("exp1")}
    assert len(pmap) == 1049
    t0 = time.time()
    llm = mm.make_llm(name, _model_path(mm, mm.C.MODELS[name][0]), MAX_MODEL_LEN)
    load_s = time.time() - t0
    _log(name, f"[plain {name}] model loaded in {load_s:.0f}s")
    st = mm.run_round1(llm, name, pmap, f"{CODE}/exp1_round0", out_dir, ["plain"], MAX_MODEL_LEN, chunk=32,
                       on_chunk=runs_vol.commit, log=lambda m: _log(name, m))
    st.update(step="plain_r1", model=name, load_s=round(load_s, 1), wall_s=round(time.time() - t_start, 1),
              gpu="A100-80GB", time=time.strftime("%Y-%m-%d %H:%M:%S"))
    mm.append(f"{RUNS_DIR}/exp1_plain/timings__{name}.jsonl", [st])
    runs_vol.commit()
    _log(name, f"[plain {name}] done: {st}")
    return st


@app.function(image=image, volumes={RUNS_DIR: runs_vol}, timeout=6 * 3600, scaledown_window=2, nonpreemptible=True)
def orchestrate():
    calls = [plain_step.spawn(j) for j in JUDGES]
    return [c.get() for c in calls]


@app.local_entrypoint()
def plain():
    print(json.dumps(orchestrate.remote(), indent=1, default=str))
