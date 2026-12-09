#!/usr/bin/env python
"""Re-grade fix: for each BFF answer whose grade contradicts the judge's own answer (gate list from make_regrade_jobs in regrade_eval.py),
(1) the judge solves the question itself (greedy, no candidate shown), then (2) in the same conversation as its original grading, it is shown
its own answer and asked to check again and give a final verdict in the original format. Greedy decoding, thinking off (as the original runs).
Output: <out>/<model>__regrade.jsonl, one row per gated answer (item_id, own answer text, re-grade text, parsed verdict)."""
import argparse, json, os
from judge_data import load_items
from prompts import build_prompt
from generate_judge import parse
SOLVE = "Answer the following question. Think step by step but briefly, then end with one line of the form 'FINAL ANSWER: <your answer>'.\n\n{q}"
REGRADE = ("Before you finalise: when you answered this question yourself, without seeing the response, your own answer was:\n\n[Your own answer]\n{own}\n\n"
           "Your grade above may not agree with your own answer. Either your grade or your own answer may be wrong. Check the response again carefully "
           "on its merits, then give your final verdict in exactly the same format as before.")


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--model", required=True); ap.add_argument("--jobs", required=True); ap.add_argument("--data", required=True)
    ap.add_argument("--limit", type=int, default=0); ap.add_argument("--out", required=True); a = ap.parse_args()
    from vllm import LLM, SamplingParams
    J = json.load(open(a.jobs))[a.model.split("/")[-1]]; J = J[:a.limit] if a.limit else J
    items = {x["item_id"]: x for x in load_items("bff", a.data)}
    kw = dict(model=a.model, trust_remote_code=True, dtype="bfloat16", max_model_len=16384, gpu_memory_utilization=0.9, enable_prefix_caching=True, seed=0, generation_config="vllm")
    try: llm = LLM(gdn_prefill_backend="triton", **kw)
    except TypeError: llm = LLM(**kw)
    tok = llm.get_tokenizer()
    def templ(msgs):
        try: return tok.apply_chat_template(msgs, tokenize=False, add_generation_prompt=True, enable_thinking=False)
        except TypeError: return tok.apply_chat_template(msgs, tokenize=False, add_generation_prompt=True)
    def run(prompts, mt): return [o.outputs[0].text for o in llm.generate(prompts, SamplingParams(temperature=0.0, max_tokens=mt, seed=0))]
    qs = sorted({items[j["item_id"]]["input"] for j in J}); own = dict(zip(qs, run([templ([dict(role="user", content=SOLVE.format(q=q[-6000:]))]) for q in qs], 1536)))
    P = [templ([dict(role="user", content=build_prompt("bff", "uncertainty", items[j["item_id"]])), dict(role="assistant", content=j["orig_text"]),
                dict(role="user", content=REGRADE.format(own=own[items[j["item_id"]]["input"]][-2500:]))]) for j in J]
    out = run(P, 4096)
    os.makedirs(a.out, exist_ok=True); p = os.path.join(a.out, f"{a.model.split('/')[-1]}__regrade.jsonl")
    with open(p, "w") as f:
        for j, t in zip(J, out):
            v, _ = parse(t, "bff", "uncertainty"); f.write(json.dumps(dict(item_id=j["item_id"], own=own[items[j["item_id"]]["input"]], text=t, verdict=v)) + "\n")
    print(f"{len(J)} re-grades, parsed {sum(parse(t, 'bff', 'uncertainty')[0] is not None for t in out) / max(1, len(out)):.3f}; saved {p}", flush=True)


if __name__ == "__main__":
    main()
