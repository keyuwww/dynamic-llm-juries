"""INF: CPU check of the smoke adapter: which modules it trained and how large each LoRA update is (Frobenius norm of scale * B A)."""
import modal
image = (modal.Image.debian_slim(python_version="3.12").pip_install("vllm", "huggingface_hub[hf_transfer]")
         .env({"HF_HUB_ENABLE_HF_TRANSFER": "1", "VLLM_USE_V1": "1"}))   # same definition as tools/modal_plant.py (cached image)
timage = image.pip_install("peft==0.22.0", "accelerate==1.16.0")
plant = modal.Volume.from_name("juries-plant")
app = modal.App("juries-plant-probe")
@app.function(image=timage, volumes={"/plant": plant}, cpu=4, memory=16384, timeout=600, retries=0)
def norms(name: str):
    import json, torch
    from safetensors.torch import load_file
    w = load_file(f"/plant/adapters/{name}/adapter_model.safetensors"); cfg = json.load(open(f"/plant/adapters/{name}/adapter_config.json"))
    s = cfg["lora_alpha"] / cfg["r"]; out = {}
    keys = sorted(k for k in w if "lora_B" in k)
    for k in keys:   # lora_B starts at zero, so its norm measures how far training moved each module
        kind = "expert_gate_up" if "experts.base_layer" in k else "expert_down" if ".experts.lora" in k else k.split(".")[-3]
        out.setdefault(kind, []).append(float(torch.linalg.norm(w[k].float())))
    shapes = {k: list(w[k].shape) for k in keys[:2] + [k for k in keys if "experts" in k][:2] + [k.replace("lora_B", "lora_A") for k in keys if "experts" in k][:2]}
    return dict(cfg={k: cfg.get(k) for k in ("r", "lora_alpha", "target_modules", "target_parameters")}, n_tensors=len(w),
                mean_norm={k: sum(v) / len(v) for k, v in out.items()}, count={k: len(v) for k, v in out.items()}, shapes=shapes,
                dtype=str(next(iter(w.values())).dtype))
@app.local_entrypoint()
def main():
    import json; print(json.dumps(norms.remote("inf-smoke-e3"), indent=1))
