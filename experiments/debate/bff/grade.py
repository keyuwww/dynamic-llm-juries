#!/usr/bin/env python
"""Cross-grading of "solved" (pre-registered): grader model G grades the round-0 MY ANSWER of each OTHER judge against
the expert reference. solved(judge, item) = both other judges say CORRECT (see score / pilot_report).

  python grade.py --grader gpt-oss-20b --out runs/pilot --max-new-tokens 1024

Reads <out>/<judge>__round0.jsonl for the two other judges; writes <out>/grades__by_<grader>.jsonl (one line per
(item, judge graded)); resumable. A judge with no own answer is not graded (unsolved). Cut-off or unparsed grades
get the forced verdict, as in round 0.
"""
import argparse
import json
import os
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, "..", "judgebench"))
import bff_common as B  # noqa: E402
from run_generate import append, done_keys  # noqa: E402
from run_round0 import force_verdicts, label_token_ids  # noqa: E402


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--grader", required=True, choices=list(B.MODELS))
    ap.add_argument("--out", required=True)
    ap.add_argument("--chunk", type=int, default=64)
    ap.add_argument("--max-model-len", type=int, default=12288)
    ap.add_argument("--gpu-mem", type=float, default=0.90)
    ap.add_argument("--max-new-tokens", type=int, default=1024)
    ap.add_argument("--seed", type=int, default=0)
    a = ap.parse_args()
    items = B.load_items()
    out_path = os.path.join(a.out, f"grades__by_{a.grader}.jsonl")
    done = done_keys(out_path, "key")
    todo = []
    for j in B.MODELS:
        if j == a.grader:
            continue
        for line in open(os.path.join(a.out, f"{j}__round0.jsonl")):
            r = json.loads(line)
            key = f"{r['item_id']}|{j}"
            if r.get("own_answer") and key not in done:
                todo.append((key, j, items[r["item_id"]], r["own_answer"]))
    print(f"[grader {a.grader}] {len(todo)} answers to grade -> {out_path}", flush=True)
    if not todo:
        return

    from vllm import SamplingParams
    _, tmpl_kw = B.MODELS[a.grader]
    is_oss = a.grader.startswith("gpt-oss")
    t0 = time.time()
    llm = B.make_llm(a.grader, max_model_len=a.max_model_len, gpu_memory_utilization=a.gpu_mem,
                     enable_prefix_caching=True, seed=a.seed)
    tok = llm.get_tokenizer()
    lab = label_token_ids(tok)
    load_s = time.time() - t0
    n_tok, gen_s = 0, 0.0
    for c0 in range(0, len(todo), a.chunk):
        chunk = todo[c0:c0 + a.chunk]
        prompts = []
        for key, j, x, own in chunk:
            s = tok.apply_chat_template([dict(role="user", content=B.grader_prompt(x, own))], tokenize=False,
                                        add_generation_prompt=True, **tmpl_kw)
            ids = tok(s, add_special_tokens=False)["input_ids"][-(a.max_model_len - a.max_new_tokens):]
            prompts.append(dict(prompt_token_ids=ids))
        sp = SamplingParams(n=1, temperature=0.0, max_tokens=a.max_new_tokens, seed=a.seed, skip_special_tokens=not is_oss)
        t1 = time.time()
        outs = llm.generate(prompts, [sp] * len(prompts), use_tqdm=False)
        dt = time.time() - t1
        gen_s += dt
        rows, need_force = [], []
        for (key, j, x, own), o, pr in zip(chunk, outs, prompts):
            c = o.outputs[0]
            n_tok += len(c.token_ids)
            fin = c.finish_reason != "length"
            v = B.parse_verdict(B.final_text(c.text)) if fin else None
            row = dict(key=key, item_id=x["item_id"], qid=x["qid"], turn=x["turn"], judge=j, grader=a.grader, own_answer=own,
                       verdict=v, verdict_parsed=v, finish_reason=c.finish_reason, n_tokens=len(c.token_ids), forced=False,
                       text=c.text)
            if v is None:
                need_force.append((row, pr["prompt_token_ids"], list(c.token_ids)))
            rows.append(row)
        if need_force:
            t2 = time.time()
            n_tok += force_verdicts(llm, tok, need_force, is_oss, SamplingParams, lab)
            gen_s += time.time() - t2
        append(out_path, rows)
        print(f"  chunk {c0 // a.chunk + 1}: {len(chunk)} grades in {dt:.0f}s, {len(need_force)} forced", flush=True)
    t = dict(model=a.grader, stage="grade", n_units=len(todo), load_s=round(load_s, 1), gen_s=round(gen_s, 1), out_tokens=n_tok,
             gpu=os.popen("nvidia-smi --query-gpu=name --format=csv,noheader").read().strip(), time=time.strftime("%Y-%m-%d %H:%M:%S"))
    append(os.path.join(a.out, "timings.jsonl"), [t])
    print(json.dumps(t), flush=True)


if __name__ == "__main__":
    main()
