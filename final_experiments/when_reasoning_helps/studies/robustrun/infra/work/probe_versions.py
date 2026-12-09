"""INF probe (CPU only): vLLM version in the juries-serve image, its gpt-oss LoRA support; latest peft/transformers gpt-oss LoRA hooks."""
import modal
app = modal.App("juries-plant-probe")
vimage = (modal.Image.debian_slim(python_version="3.12")
         .pip_install("vllm", "huggingface_hub[hf_transfer]")
         .env({"HF_HUB_ENABLE_HF_TRANSFER": "1", "VLLM_USE_V1": "1"}))
timage = modal.Image.debian_slim(python_version="3.12").pip_install("torch", "transformers", "peft", "accelerate")

@app.function(image=vimage, cpu=2, memory=4096, timeout=600)
def vprobe():
    import subprocess, vllm, os, inspect
    out = {"vllm": vllm.__version__}
    d = os.path.dirname(vllm.__file__)
    p = f"{d}/model_executor/models/gpt_oss.py"
    src = open(p).read()
    out["gpt_oss_class_line"] = [l for l in src.splitlines() if l.startswith("class GptOssForCausalLM")]
    out["lora_mentions"] = [l.strip() for l in src.splitlines() if "lora" in l.lower()][:20]
    out["nemotron_h"] = os.path.exists(f"{d}/model_executor/models/nemotron_h.py")
    out["fused_moe_lora"] = subprocess.run(f"grep -rl 'fused_moe_lora\\|FusedMoEWithLoRA' {d}/lora | head", shell=True, capture_output=True, text=True).stdout
    out["torch"] = subprocess.run("python -c 'import torch,transformers;print(torch.__version__, transformers.__version__)'", shell=True, capture_output=True, text=True).stdout
    return out

@app.function(image=timage, cpu=2, memory=4096, timeout=600)
def tprobe():
    import torch, transformers, peft, inspect, os
    out = dict(torch=torch.__version__, transformers=transformers.__version__, peft=peft.__version__)
    from peft import LoraConfig
    out["target_parameters"] = "target_parameters" in inspect.signature(LoraConfig).parameters
    from transformers.models.gpt_oss import modeling_gpt_oss as m
    src = inspect.getsource(m.GptOssExperts.forward)
    out["experts_forward_head"] = src[:1500]
    out["router_is_linear"] = "nn.Linear" in inspect.getsource(m.GptOssTopKRouter.__init__)
    return out

@app.local_entrypoint()
def main():
    import json
    print(json.dumps(vprobe.remote(), indent=1))
    print(json.dumps(tprobe.remote(), indent=1))
