#!/usr/bin/env python
"""JudgeBench-ext (judgebench_ext.jsonl.gz, shared by the team): 600 random pairs (seed 0). The judge picks the better response (paper's PaV
pairwise prompt, greedy, thinking off) and, unless --no-solve, answers each question once ("FINAL ANSWER: <letter>"). Verdict-letter
probability saved for the confidence baseline. Output: <out>/<model>__grades.jsonl, <model>__solves.jsonl."""
import argparse, gzip, json, math, os, re
import numpy as np
from prompts import build_prompt
from generate_judge import parse
ASK = "\n\nIgnore the formatting instruction above. Think step by step but briefly, then end with one line of the form 'FINAL ANSWER: <letter>'."
ap = argparse.ArgumentParser(); ap.add_argument("--model", required=True); ap.add_argument("--n", type=int, default=600); ap.add_argument("--no-solve", action="store_true"); ap.add_argument("--out", required=True); a = ap.parse_args()
from vllm import LLM, SamplingParams
R = [json.loads(l) for l in gzip.open("judgebench_ext.jsonl.gz", "rt")]; R = [R[i] for i in np.random.default_rng(0).permutation(len(R))[:a.n]]
kw = dict(model=a.model, trust_remote_code=True, dtype="bfloat16", max_model_len=16384, gpu_memory_utilization=0.9, enable_prefix_caching=True, seed=0, generation_config="vllm")
try: llm = LLM(gdn_prefill_backend="triton", **kw)
except TypeError: llm = LLM(**kw)
tok = llm.get_tokenizer()
def templ(t):
    try: return tok.apply_chat_template([dict(role="user", content=t)], tokenize=False, add_generation_prompt=True, enable_thinking=False)
    except TypeError: return tok.apply_chat_template([dict(role="user", content=t)], tokenize=False, add_generation_prompt=True)
def clip(t, n): ids = tok(t, add_special_tokens=False)["input_ids"]; return t if len(ids) <= n else tok.decode(ids[-n:])
def vprob(ids, lps):
    tail0 = max(0, len(ids) - 80); pieces = [tok.decode([t]) for t in ids[tail0:]]; s = "".join(pieces)
    m = list(re.finditer(r"\[\[([AB])\]\]", s))
    if not m or lps is None: return None
    pos = m[-1].start(1); acc = 0
    for i, p in enumerate(pieces):
        if acc + len(p) > pos: return math.exp(lps[tail0 + i][ids[tail0 + i]].logprob)
        acc += len(p)
    return None
os.makedirs(a.out, exist_ok=True); tag = a.model.split("/")[-1]
P = [templ(build_prompt("judgebench", "uncertainty", dict(input=clip(x["question"], 3000), response_1=clip(x["response_A"], 3000), response_2=clip(x["response_B"], 3000)))) for x in R]
outs = llm.generate(P, SamplingParams(temperature=0.0, max_tokens=3072, seed=0, logprobs=1))
with open(os.path.join(a.out, f"{tag}__grades.jsonl"), "w") as f:
    for x, o in zip(R, outs):
        c = o.outputs[0]; v, _ = parse(c.text, "judgebench")
        f.write(json.dumps(dict(pair_id=x["pair_id"], gold=x["gold"], wrong=x["wrong_letter"], label=x["label"], audit=x["audit"], verdict=v, vprob=vprob(list(c.token_ids), c.logprobs), finish=c.finish_reason)) + "\n")
print(f"{tag} grades {len(R)} parsed {np.mean([parse(o.outputs[0].text, 'judgebench')[0] is not None for o in outs]):.3f}", flush=True)
if not a.no_solve:
    so = llm.generate([templ(clip(x["question"], 3000) + ASK) for x in R], SamplingParams(temperature=0.0, max_tokens=2048, seed=0))
    with open(os.path.join(a.out, f"{tag}__solves.jsonl"), "w") as f:
        for x, o in zip(R, so):
            fa = (re.findall(r"FINAL ANSWER:\s*\**\(?([A-J])\b", o.outputs[0].text, flags=re.I) or [None])[-1]
            f.write(json.dumps(dict(pair_id=x["pair_id"], own=fa.upper() if fa else None)) + "\n")
    print(f"{tag} solves with letter {np.mean([bool(re.findall(r'FINAL ANSWER:', o.outputs[0].text, flags=re.I)) for o in so]):.3f}", flush=True)
