"""
Judge models served with vLLM on Modal (replaces Tinker sampling from Nov 23, 2026). One OpenAI-compatible server per model,
scale to zero after 5 idle minutes, at most 1 container per model. Weights live in the `hf-weights` volume.

    modal run tools/modal_serve.py::download_all      # one-time weight download (CPU containers)
    modal deploy tools/modal_serve.py                 # deploy the servers; URLs go to tools/modal_serve_urls.json
Clients: tools/tinker_llm.py (JUDGE_BACKEND=modal, the default). Spend is metered by tools/modal_meter.py (hard cap).
"""
import subprocess
import modal

app = modal.App("juries-serve")
image = (modal.Image.debian_slim(python_version="3.12")
         .pip_install("vllm", "huggingface_hub[hf_transfer]")
         .env({"HF_HUB_ENABLE_HF_TRANSFER": "1", "VLLM_USE_V1": "1"}))
weights = modal.Volume.from_name("hf-weights", create_if_missing=True)
vcache = modal.Volume.from_name("vllm-cache", create_if_missing=True)
VOLS = {"/root/.cache/huggingface": weights, "/root/.cache/vllm": vcache}

# key: (HF repo, GPU, extra vllm flags)
MODELS = {
    "oss120": ("openai/gpt-oss-120b", "H100", ""),
    "oss20": ("openai/gpt-oss-20b", "H100", ""),
    "q36": ("Qwen/Qwen3.6-35B-A3B", "H200", ""),
    "nemol": ("nvidia/NVIDIA-Nemotron-3.5-Lightning-30B-A3B-BF16", "H200", "--trust-remote-code"),
    # BRIEF46 X5 generator (not a judge), added Nov 29, 2026 by INF. Raw completions; X5G sets thinking in the prompt.
    "nemo3": ("nvidia/NVIDIA-Nemotron-3-Nano-30B-A3B-BF16", "H200", "--trust-remote-code"),
}
IGNORE = ["original/*", "metal/*", "*.pth", "*.gguf"]


@app.function(image=image, volumes=VOLS, timeout=3 * 3600, cpu=8, memory=32768)
def download(repo: str):
    from huggingface_hub import snapshot_download
    p = snapshot_download(repo, ignore_patterns=IGNORE)
    weights.commit()
    return p


@app.local_entrypoint()
def download_all():
    for p in download.map([m[0] for m in MODELS.values()]):
        print("downloaded", p)


def _serve(key):
    repo, _, extra = MODELS[key]
    cmd = (f"HF_HUB_OFFLINE=1 vllm serve {repo} --served-model-name {repo} --host 0.0.0.0 --port 8000 --max-model-len 32768 "
           f"--gpu-memory-utilization 0.92 --max-num-seqs 128 --disable-log-requests {extra}")
    subprocess.Popen(cmd, shell=True)


SERVE = dict(image=image, volumes=VOLS, scaledown_window=300, timeout=24 * 3600, max_containers=1)


@app.function(gpu=MODELS["oss120"][1], **SERVE)
@modal.concurrent(max_inputs=256)
@modal.web_server(port=8000, startup_timeout=30 * 60)
def oss120():
    _serve("oss120")


@app.function(gpu=MODELS["oss20"][1], **SERVE)
@modal.concurrent(max_inputs=256)
@modal.web_server(port=8000, startup_timeout=30 * 60)
def oss20():
    _serve("oss20")


@app.function(gpu=MODELS["q36"][1], **SERVE)
@modal.concurrent(max_inputs=256)
@modal.web_server(port=8000, startup_timeout=30 * 60)
def q36():
    _serve("q36")


@app.function(gpu=MODELS["nemol"][1], **SERVE)
@modal.concurrent(max_inputs=256)
@modal.web_server(port=8000, startup_timeout=30 * 60)
def nemol():
    _serve("nemol")


@app.function(gpu=MODELS["nemo3"][1], **SERVE)
@modal.concurrent(max_inputs=256)
@modal.web_server(port=8000, startup_timeout=30 * 60)
def nemo3():
    _serve("nemo3")
