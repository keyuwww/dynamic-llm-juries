import modal
app = modal.App("juries-plant-probe")
vimage = (modal.Image.debian_slim(python_version="3.12")
         .pip_install("vllm", "huggingface_hub[hf_transfer]")
         .env({"HF_HUB_ENABLE_HF_TRANSFER": "1", "VLLM_USE_V1": "1"}))
@app.function(image=vimage, cpu=2, memory=4096, timeout=600)
def probe():
    import subprocess, os, vllm
    d = os.path.dirname(vllm.__file__)
    sh = lambda c: subprocess.run(c, shell=True, capture_output=True, text=True).stdout
    return {"peft_helper": sh(f"sed -n 120,200p {d}/lora/peft_helper.py"),
            "is3d_set": sh(f"grep -rn 'is_3d_lora_weight' {d} --include=*.py | grep -v 'lora/model_manager\\|lora_model.py' | head -20"),
            "lora_cli": sh(f"grep -n 'lora' {d}/engine/arg_utils.py | head -50"),
            "lora_modules_parse": sh(f"grep -rn 'class LoRAModulePath\\|class LoRAParserAction' -A25 {d}/entrypoints | head -80"),
            "gptoss_3d": sh(f"grep -n 'is_3d_moe_weight\\|packed_modules_mapping\\|embedding_modules' -A3 {d}/model_executor/models/gpt_oss.py | head -30")}
@app.local_entrypoint()
def main():
    for k, v in probe.remote().items(): print(f"===== {k}\n{v}")
