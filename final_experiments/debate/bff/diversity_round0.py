#!/usr/bin/env python
"""Feasibility only: run the FROZEN BFF round-0 prompt (run_round0.py, unchanged) with an extra judge model on the 20 pilot items.
  python diversity_round0.py --model phi-4 --out runs/diversity_pilot --max-new-tokens 4096
The extra models are added in-process; bff_common / run_round0 / jb_common are not modified."""
import os
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, "..", "judgebench"))
import bff_common as B  # noqa: E402

EXTRA = {"phi-4": ("microsoft/phi-4", {}, dict(quantization="fp8", dtype="bfloat16")),
         "granite-3.3-8b": ("ibm-granite/granite-3.3-8b-instruct", {}, dict(dtype="bfloat16"))}
_orig = B.make_llm


def make_llm(short, **kw):
    if short not in EXTRA:
        return _orig(short, **kw)
    from vllm import LLM
    hf, _, extra = EXTRA[short]
    t0 = time.time()
    llm = LLM(model=hf, generation_config="vllm", **extra, **kw)
    print(f"[load] {short} ({hf}, {extra}) loaded in {time.time() - t0:.0f}s", flush=True)
    return llm


for k, (hf, tk, _) in EXTRA.items():
    B.MODELS[k] = (hf, tk)
B.make_llm = make_llm
import run_round0  # noqa: E402

run_round0.B.make_llm = make_llm
if __name__ == "__main__":
    sys.argv += ["--items", "pilot"]
    run_round0.main()
