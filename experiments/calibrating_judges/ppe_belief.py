#!/usr/bin/env python
"""PPE correctness sets (MMLU-Pro, MATH, GPQA; lmarena-ai/PPE-*-Best-of-K) for the belief rule. One model load, greedy, thinking off.
Items (fixed, seed 0): per dataset N question rows; per row K random candidate responses (label = the dataset's correctness score; candidate's
final answer = the dataset's parsed_outputs). For each item the model grades the candidate (single-response prompt, as BFF), with the probability
of its verdict word (judge's own confidence). For each question row the model also solves it once ("FINAL ANSWER: ..."), for the belief rule.
Matching own answer vs candidate answer is done afterwards (ppe_eval.py) by answer comparison, no LLM.
Output: <out>/<model>__ppe_grades.jsonl and <model>__ppe_solves.jsonl."""
import argparse, json, math, os, re
import numpy as np
from prompts import SINGLE_HEAD, SINGLE_TAIL
from generate_judge import parse
DS = {"mmlupro": "lmarena-ai/PPE-MMLU-Pro-Best-of-K", "math": "lmarena-ai/PPE-MATH-Best-of-K", "gpqa": "lmarena-ai/PPE-GPQA-Best-of-K"}
TASK = ("The conversation is a question with a single correct final answer (multiple choice or math). The final response is correct if its final answer "
        "is correct; the quality of the explanation does not matter, but a wrong or missing final answer makes it incorrect.")
SOLVE_TAIL = ("\n\nSolve this yourself. Think step by step but briefly, then end with one line of the form 'FINAL ANSWER: <your answer>' "
              "(for a multiple-choice question, just the letter).")


def items_for(n, k):
    from datasets import load_dataset
    out, qs = [], []
    for name, path in DS.items():
        d = load_dataset(path, split="train"); rng = np.random.default_rng(0); rows = rng.permutation(len(d))[:n]
        for r in rows:
            x = d[int(r)]; nresp = sum(1 for c in x if c.startswith("response_") and x[c]); ks = rng.permutation(nresp)[:k]
            qid = f"{name}-{x['question_id']}-{x.get('model_name', '')}"; qs.append(dict(qid=qid, ds=name, prompt=x["prompt"]))
            for kk in ks:
                out.append(dict(item_id=f"{qid}-r{kk + 1}", qid=qid, ds=name, prompt=x["prompt"], response=x[f"response_{kk + 1}"],
                                label=int(bool(x["scores"][kk])), cand=x["parsed_outputs"][kk]))
    return out, qs


def verdict_prob(tok, ids, lps):
    """probability of the first token of the verdict word inside the last <answer> ... </answer>"""
    tail0 = max(0, len(ids) - 120); pieces = [tok.decode([t]) for t in ids[tail0:]]; s = "".join(pieces)
    m = list(re.finditer(r"<answer>\s*(INCORRECT|CORRECT)", s, flags=re.I))
    if not m: return None
    pos = m[-1].start(1); acc = 0
    for i, p in enumerate(pieces):
        if acc + len(p) > pos: return math.exp(lps[tail0 + i][ids[tail0 + i]].logprob)
        acc += len(p)
    return None


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--model", required=True); ap.add_argument("--n", type=int, default=300); ap.add_argument("--k", type=int, default=4)
    ap.add_argument("--tp", type=int, default=1); ap.add_argument("--limit", type=int, default=0); ap.add_argument("--no-solve", action="store_true"); ap.add_argument("--think", action="store_true"); ap.add_argument("--ds", default=""); ap.add_argument("--out", required=True); a = ap.parse_args()
    from vllm import LLM, SamplingParams
    items, qs = items_for(a.n, a.k)
    if a.ds: items = [x for x in items if x["ds"] == a.ds]; qs = [q for q in qs if q["ds"] == a.ds]
    if a.limit: items = items[:a.limit]; qs = [q for q in qs if q["qid"] in {i["qid"] for i in items}]
    kw = dict(model=a.model, trust_remote_code=True, dtype="bfloat16", max_model_len=20480, gpu_memory_utilization=0.9, enable_prefix_caching=True, seed=0,
              generation_config="vllm", tensor_parallel_size=a.tp, **({"disable_custom_all_reduce": True} if a.tp > 1 else {}))
    try: llm = LLM(gdn_prefill_backend="triton", **kw)
    except TypeError: llm = LLM(**kw)
    tok = llm.get_tokenizer()
    def templ(t):
        try: return tok.apply_chat_template([dict(role="user", content=t)], tokenize=False, add_generation_prompt=True, enable_thinking=a.think)
        except TypeError: return tok.apply_chat_template([dict(role="user", content=t)], tokenize=False, add_generation_prompt=True)
    def clip(t, n): ids = tok(t, add_special_tokens=False)["input_ids"]; return t if len(ids) <= n else tok.decode(ids[-n:])
    os.makedirs(a.out, exist_ok=True); tag = a.model.split("/")[-1] + ("-think" if a.think else "")
    P = [templ(SINGLE_HEAD.format(task=TASK) + SINGLE_TAIL.format(input=clip(x["prompt"], 3000), response=clip(x["response"], 6000))) for x in items]
    outs = llm.generate(P, SamplingParams(temperature=0.0, max_tokens=12288 if a.think else 4096, seed=0, logprobs=1))
    with open(os.path.join(a.out, f"{tag}__ppe_grades.jsonl"), "w") as f:
        for x, o in zip(items, outs):
            c = o.outputs[0]; v, _ = parse(c.text, "bff", "uncertainty")
            f.write(json.dumps(dict(item_id=x["item_id"], qid=x["qid"], ds=x["ds"], label=x["label"], cand=x["cand"], verdict=v, n_out=len(c.token_ids),
                                    verdict_prob=verdict_prob(tok, list(c.token_ids), c.logprobs), finish=c.finish_reason, text=c.text[-1500:])) + "\n")
    print(f"grades: {len(items)}, parsed {np.mean([parse(o.outputs[0].text, 'bff', 'uncertainty')[0] is not None for o in outs]):.3f}", flush=True)
    if not a.no_solve:
        so = llm.generate([templ(clip(q["prompt"], 3000) + SOLVE_TAIL) for q in qs], SamplingParams(temperature=0.0, max_tokens=2048, seed=0))
        with open(os.path.join(a.out, f"{tag}__ppe_solves.jsonl"), "w") as f:
            for q, o in zip(qs, so):
                t = o.outputs[0].text; fa = (re.findall(r"FINAL ANSWER:\s*(.+)", t, flags=re.I) or [None])[-1]
                f.write(json.dumps(dict(qid=q["qid"], ds=q["ds"], final=fa, finish=o.outputs[0].finish_reason, text=t[-1500:])) + "\n")
        print(f"solves: {len(qs)}, with a final answer {np.mean([bool(re.findall(r'FINAL ANSWER:', o.outputs[0].text, flags=re.I)) for o in so]):.3f}", flush=True)


if __name__ == "__main__":
    main()
