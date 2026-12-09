"""Experiment 3 on Modal: calibration (round 0 on 200 MMLU-Redux pairs) for the new candidates.

Run from ~/experiment/debate_experiment (MODAL=~/envs/debate-vllm/bin/modal):
  $MODAL run mmlupro/exp3/modal_exp3.py::download        # new candidates' weights -> volume mmlupro-hf-cache (CPU, hf-andrew)
  $MODAL run mmlupro/exp3/modal_exp3.py::calibrate [--phase calibration|calibration_pro]  # 3 candidates, round 0 only
  $MODAL run mmlupro/exp3/modal_exp3.py::delete_model --hf-id meta-llama/Llama-3.1-8B-Instruct  # user-approved deletions only
  $MODAL volume get mmlupro-runs exp3/calibration mmlupro/exp3/

Containers exit 2 s after their step; nothing deployed. Weights reuse the volume `mmlupro-hf-cache`.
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

app = modal.App("mmlupro-debate-exp3", tags={"project": "mmlupro-debate", "experiment": "exp3"})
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
    .add_local_file(DATA, f"{CODE}/data/judgebench_ext.jsonl")
)
dl_image = modal.Image.debian_slim(python_version="3.12").uv_pip_install("huggingface_hub==2.4.0")
GPU_TIMEOUT = 2 * 3600
CHUNK_R0 = 64


def _e3():
    import sys
    sys.path.insert(0, f"{CODE}/mmlupro/exp3")
    import e3_common
    return e3_common


def _log(msg, phase):
    line = f"{time.strftime('%Y-%m-%d %H:%M:%S')} {msg}"
    print(line, flush=True)
    p = f"{RUNS_DIR}/exp3/{phase}/log.txt"
    os.makedirs(os.path.dirname(p), exist_ok=True)
    with open(p, "a") as f:
        f.write(line + "\n")


def _model_path(name):
    E = _e3().E
    sp = E.SPECS[name]
    p = f"{HF_DIR}/hub/models--{sp['hf_id'].replace('/', '--')}/snapshots/{sp['rev']}"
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
    """jobs: [(name, hf_id, revision, snapshot_download kwargs)]. Token from the user's `hf-andrew` secret, never printed."""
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


def _calib_step(name, phase):
    t_start = time.time()
    runs_vol.reload()
    M3 = _e3()
    E = M3.E
    base = f"{RUNS_DIR}/exp3/{phase}"
    os.makedirs(f"{base}/round0", exist_ok=True)
    sel = set(json.load(open(f"{base}/pairs.json")))
    pairs = [p for p in E.load_items("exp2") if p["pair_id"] in sel]
    assert len(pairs) == M3.N_CALIB, len(pairs)
    out = f"{base}/round0/{name}__round0.jsonl"
    if os.path.exists(out) and os.path.getsize(out) > 0:  # end a half-written last line before appending
        with open(out, "rb") as f:
            f.seek(-1, 2)
            last = f.read(1)
        if last != b"\n":
            with open(out, "a") as f:
                f.write("\n")
    t0 = time.time()
    llm = E.make_llm(name, _model_path(name))
    load_s = time.time() - t0
    _log(f"[{phase} {name}] model loaded in {load_s:.0f}s", phase)
    st = E.run_round0(llm, name, pairs, out, chunk=CHUNK_R0, on_chunk=runs_vol.commit, log=lambda m: _log(m, phase))
    st.update(phase=phase, step="round0", model=name, load_s=round(load_s, 1), wall_s=round(time.time() - t_start, 1),
              gpu=E.SPECS[name]["gpu"], time=time.strftime("%Y-%m-%d %H:%M:%S"))
    E.M.append(f"{base}/timings.jsonl", [st])
    runs_vol.commit()
    _log(f"[{phase} {name}] done: {st}", phase)
    return st


_GPU_KW = dict(image=image, volumes={HF_DIR: hf_vol, RUNS_DIR: runs_vol}, timeout=GPU_TIMEOUT, scaledown_window=2,
               retries=modal.Retries(max_retries=1, initial_delay=5.0))


@app.function(gpu="L40S", **_GPU_KW)
def gpu_l40s(name: str, phase: str):
    return _calib_step(name, phase)


@app.function(gpu="A100-80GB", **_GPU_KW)
def gpu_a100(name: str, phase: str):
    return _calib_step(name, phase)


@app.function(gpu="H200", **_GPU_KW)
def gpu_h200(name: str, phase: str):
    return _calib_step(name, phase)


GPU_FN = {"L40S": gpu_l40s, "A100-80GB": gpu_a100, "H200": gpu_h200}


@app.function(image=image, volumes={RUNS_DIR: runs_vol}, timeout=600, scaledown_window=2)
def write_pairs(ids: list, phase: str):
    base = f"{RUNS_DIR}/exp3/{phase}"
    os.makedirs(base, exist_ok=True)
    p = f"{base}/pairs.json"
    if os.path.exists(p):
        assert json.load(open(p)) == ids, "calibration pairs on the volume differ from the local selection"
    else:
        json.dump(ids, open(p, "w"), indent=0)
    runs_vol.commit()


@app.local_entrypoint()
def download(only: str = ""):
    import sys
    sys.path.insert(0, HERE)
    import e3_common as M3
    E = M3.E
    names = only.split(",") if only else M3.CANDIDATES
    jobs = [(n, E.SPECS[n]["hf_id"], E.SPECS[n]["rev"], E.DOWNLOAD[E.SPECS[n]["hf_id"]]) for n in names]
    print(json.dumps(download_weights.remote(jobs), indent=1))


@app.local_entrypoint()
def calibrate(only: str = "", phase: str = "calibration_pro"):
    import sys
    sys.path.insert(0, HERE)
    import e3_common as M3
    E = M3.E
    write_pairs.remote(M3.CALIB_SETS[phase](), phase)
    names = only.split(",") if only else M3.CANDIDATES
    calls = [GPU_FN[E.SPECS[n]["gpu"]].spawn(n, phase) for n in names]
    for n, c in zip(names, calls):
        try:
            print(n, c.get())
        except Exception as e:
            print(n, "FAILED:", type(e).__name__, str(e)[:500])


@app.function(image=dl_image, volumes={HF_DIR: hf_vol}, timeout=1800, cpu=1, memory=2048, scaledown_window=2)
def delete_model_weights(hf_id: str, dry_run: bool = True):
    """Delete one model from the HF cache volume, including the shared-blob files its symlinks point to (huggingface_hub 2.x
    keeps large files in hub/blobs/). A target is deleted only if no other model's link points to it."""
    import shutil
    hub = f"{HF_DIR}/hub"
    mdir = f"{hub}/models--{hf_id.replace('/', '--')}"
    if not os.path.isdir(mdir):
        return dict(error=f"not found: {mdir}")

    def targets(d):
        t = set()
        for root, _, fs in os.walk(d):
            for f in fs:
                p = os.path.join(root, f)
                if os.path.islink(p):
                    r = os.path.realpath(p)
                    if not r.startswith(os.path.realpath(d) + "/"):
                        t.add(r)
        return t
    mine = targets(mdir)
    others = set()
    for m in os.listdir(hub):
        if m.startswith("models--") and f"{hub}/{m}" != mdir:
            others |= targets(f"{hub}/{m}")
    shared = mine & others
    ext = [t for t in mine - others if os.path.isfile(t)]
    size = sum(os.path.getsize(t) for t in ext) + sum(os.path.getsize(os.path.join(r, f)) for r, _, fs in os.walk(mdir)
                                                      for f in fs if not os.path.islink(os.path.join(r, f)))
    out = dict(model_dir=mdir, external_blobs=len(ext), shared_with_other_models=len(shared), gb=round(size / 1e9, 2),
               dry_run=dry_run)
    if not dry_run:
        for t in ext:
            os.remove(t)
        shutil.rmtree(mdir)
        hf_vol.commit()
        out["deleted"] = True
    print(out, flush=True)
    return out


@app.local_entrypoint()
def delete_model(hf_id: str, really: bool = False):
    for h in hf_id.split(","):
        print(delete_model_weights.remote(h, dry_run=not really))
