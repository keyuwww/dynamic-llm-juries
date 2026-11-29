"""Experiment 3 helpers. Calibration reuses Experiment 2's round-0 code unchanged (e2_common.run_round0: prompt v3, greedy,
forced verdict on cut-off or unparsed, own-answer follow-up, full traces); this module only adds the new candidates' specs
and the calibration pair set. Thinking is OFF for hybrid models (user decision 2026-11-24).
"""
import os
import random
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
for p in (os.path.join(HERE, "..", "exp2"), os.environ.get("E2_DIR", "")):
    if p and p not in sys.path:
        sys.path.insert(0, p)
import e2_common as E  # noqa: E402

NEW = {
    # Gemma 4: thinking is off unless enable_thinking=True (the template pre-fills an empty thought channel); set explicitly.
    "gemma-4-12b": dict(hf_id="google/gemma-4-12B-it", rev="43c9d014b231474fa7212dbb48a762566c2b255d", kind="hf",
                        tmpl={"enable_thinking": False}, cap=4096, followup=64, max_model_len=32768, gpu="L40S",
                        mm={"image": 0}),
    # GLM-4.7-Flash: enable_thinking=False makes the template end the prompt with "</think>" (no reasoning section).
    "glm-4.7-flash": dict(hf_id="zai-org/GLM-4.7-Flash", rev="7dd20894a642a0aa287e9827cb1a1f7f91386b67", kind="hf",
                          tmpl={"enable_thinking": False}, cap=4096, followup=64, max_model_len=32768, gpu="A100-80GB"),
    "gemma-3-27b": dict(hf_id="google/gemma-3-27b-it", rev="005ad3404e59d6023443cb575daa05336842228a", kind="hf",
                        tmpl={}, cap=4096, followup=64, max_model_len=32768, gpu="A100-80GB", mm={"image": 0}),
}
E.SPECS.update(NEW)
E.DOWNLOAD.update({"google/gemma-4-12B-it": dict(), "zai-org/GLM-4.7-Flash": dict(ignore_patterns=[".eval_results/*"]),
                   "google/gemma-3-27b-it": dict()})

REUSED = ["gpt-oss-20b", "mistral-small-3.2-24b", "phi-4", "gemma-3-12b"]  # Exp 2 round-0 Redux traces, same settings
CANDIDATES = list(NEW)
FAMILY = {"gpt-oss-20b": "OpenAI", "gemma-4-12b": "Google", "gemma-3-27b": "Google", "gemma-3-12b": "Google",
          "glm-4.7-flash": "Zhipu", "mistral-small-3.2-24b": "Mistral AI", "phi-4": "Microsoft"}
CALIB_SEED, N_CALIB = 0, 200


def calib_pair_ids():
    """200 MMLU-Redux pairs, random.Random(0).sample over the sorted Redux pair_ids (fixed before any calibration run)."""
    red = sorted(p["pair_id"] for p in E.load_items("exp2") if p["subset"] == "mmlu-redux")
    return sorted(random.Random(CALIB_SEED).sample(red, N_CALIB))


# ---- Amendment E3-1: calibration on MMLU-Pro. 1,049 LABEL_OK Pro pairs -> 200 calibration + 849 test (seed 0).
N_TEST = 849


def pro_split():
    """(calibration ids, test ids), both sorted. random.Random(0).sample over the sorted Pro LABEL_OK pair_ids."""
    pro = sorted(p["pair_id"] for p in E.load_items("exp2") if p["subset"] == "mmlu-pro")
    cal = sorted(random.Random(CALIB_SEED).sample(pro, N_CALIB))
    test = sorted(set(pro) - set(cal))
    assert len(pro) == 1049 and len(test) == N_TEST
    return cal, test


CALIB_SETS = {"calibration": calib_pair_ids, "calibration_pro": lambda: pro_split()[0]}


# ---- Amendment E3-2: Llama-3.3-70B-Instruct, 8-bit (vLLM dynamic FP8 from the official BF16 weights), one H200.
E.SPECS["llama-3.3-70b"] = dict(hf_id="meta-llama/Llama-3.3-70B-Instruct", rev="6f6073b423013f6a7d4d9f39144961bfbfbc386b",
                                kind="hf", tmpl={}, cap=4096, followup=64, max_model_len=32768, gpu="H200",
                                quantization="fp8")
E.DOWNLOAD["meta-llama/Llama-3.3-70B-Instruct"] = dict(ignore_patterns=["original/*"])
FAMILY["llama-3.3-70b"] = "Meta"
LLAMA_MIN_ACC = 64.0  # inclusion rule (E3-2): round-0 accuracy on the 200 Pro calibration pairs >= 64%, else stop

_make_llm_e2 = E.make_llm


def make_llm(name, model_path, gpu_mem=0.90):
    """E2's engine settings; a spec with `quantization` is loaded with it (Llama-3.3-70B: dynamic FP8)."""
    sp = E.SPECS[name]
    if not sp.get("quantization"):
        return _make_llm_e2(name, model_path, gpu_mem)
    from vllm import LLM
    return LLM(model=model_path, tokenizer=model_path, dtype="bfloat16", quantization=sp["quantization"],
               generation_config="vllm", max_model_len=sp["max_model_len"], gpu_memory_utilization=gpu_mem,
               enable_prefix_caching=True, seed=E.SEED)


E.make_llm = make_llm
