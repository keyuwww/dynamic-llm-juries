"""INF probe 2 (CPU only): peft on the vLLM image; how vLLM 0.34 loads MoE LoRA weights for gpt-oss."""
import modal
app = modal.App("juries-plant-probe")
vimage = (modal.Image.debian_slim(python_version="3.12")
         .pip_install("vllm", "huggingface_hub[hf_transfer]")
         .env({"HF_HUB_ENABLE_HF_TRANSFER": "1", "VLLM_USE_V1": "1"}))
timage = vimage.pip_install("peft", "accelerate")

@app.function(image=timage, cpu=2, memory=4096, timeout=600)
def probe():
    import subprocess, os, inspect, traceback
    out = {}
    try:
        import torch, transformers, peft, vllm
        out.update(torch=str(torch.__version__), transformers=str(transformers.__version__), peft=str(peft.__version__))
        from peft import LoraConfig
        out["target_parameters"] = "target_parameters" in inspect.signature(LoraConfig).parameters
        from transformers.models.gpt_oss import modeling_gpt_oss as m
        out["classes"] = [n for n in dir(m) if n.startswith("GptOss")]
        out["experts_init"] = inspect.getsource(m.GptOssExperts.__init__)[:1500]
        out["experts_fwd"] = inspect.getsource(m.GptOssExperts.forward)[:2500]
        out["router_init"] = inspect.getsource(m.GptOssTopKRouter.__init__)[:800]
        d = os.path.dirname(vllm.__file__)
        sh = lambda c: subprocess.run(c, shell=True, capture_output=True, text=True).stdout
        out["vllm_gptoss_lora"] = sh(f"grep -n 'lora\\|packed_modules\\|expert' {d}/model_executor/models/gpt_oss.py | head -60")
        out["vllm_lora_moe_names"] = sh(f"grep -n 'w13\\|w2\\|gate_up\\|down_proj\\|experts\\.' {d}/lora/model_manager.py {d}/lora/utils.py {d}/lora/lora_model.py 2>/dev/null | head -60")
        out["vllm_lora_files"] = sh(f"ls {d}/lora {d}/lora/layers")
        out["docs"] = sh(f"grep -rn 'target_parameters\\|3D\\|is_3d' {d}/lora | grep -v pyc | head -30")
    except Exception:
        out["err"] = traceback.format_exc()[-3000:]
    return {k: str(v) for k, v in out.items()}

@app.local_entrypoint()
def main():
    r = probe.remote()
    for k, v in r.items(): print(f"===== {k}\n{v}")
