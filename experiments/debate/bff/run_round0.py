#!/usr/bin/env python
"""BFF round 0 (solve-then-judge), one greedy call per (judge, item). Adapted from judgebench/run_generate.py --stage solvejudge.

  python run_round0.py --model qwen3.5-9b --items pilot --out runs/pilot --max-new-tokens 4096

Resumable: one JSONL line per item, appended after each chunk; finished items are skipped on restart.
Forced verdict (pre-registered): if the output is cut off OR finished without a parseable verdict, append
"Time's up. Give your final verdict now.\nVERDICT:" and compare p(CORRECT) vs p(INCORRECT) at the next token.
No usable MY ANSWER line: one follow-up turn asks for the judge's own answer (own_answer_source="followup").
"""
import argparse
import json
import math
import os
import re
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, "..", "judgebench"))
import bff_common as B  # noqa: E402
from run_generate import answer_probs, append, done_keys  # noqa: E402


def label_token_ids(tok):
    """First token ids of CORRECT / INCORRECT, with and without a leading space."""
    ids = {"C": set(), "I": set()}
    for w, k in [("CORRECT", "C"), (" CORRECT", "C"), ("INCORRECT", "I"), (" INCORRECT", "I"),
                 ("Correct", "C"), (" Correct", "C"), ("Incorrect", "I"), (" Incorrect", "I")]:
        ids[k].add(tok(w, add_special_tokens=False)["input_ids"][0])
    assert not (ids["C"] & ids["I"]), ids
    return ids


def probs_from_logprobs(lp_dict, lab):
    pc = sum(math.exp(lp.logprob) for t, lp in lp_dict.items() if t in lab["C"])
    pi = sum(math.exp(lp.logprob) for t, lp in lp_dict.items() if t in lab["I"])
    return pc, pi


def verdict_probs(out, tok, lab):
    """p(CORRECT), p(INCORRECT) at the token right after the last 'VERDICT:' in the generated text."""
    if not out.logprobs:
        return None, None
    ids = list(out.token_ids)
    pieces = [tok.decode([t]) for t in ids]
    so_far, pos = "", None
    for i, p in enumerate(pieces):
        if so_far.rstrip().upper().endswith("VERDICT:") and p.strip():
            pos = i
        so_far += p
    if pos is None:
        return None, None
    return probs_from_logprobs(out.logprobs[pos], lab)


def force_verdicts(llm, tok, items, is_oss, SamplingParams, lab):
    prompts = []
    for row, p_ids, g_ids in items:
        suffix = B.FORCE_SUFFIX
        gen = tok.decode(g_ids)
        if is_oss:
            if "<|channel|>final<|message|>" not in gen:
                suffix = "<|end|><|start|>assistant<|channel|>final<|message|>" + B.FORCE_SUFFIX.lstrip()
            elif row["finish_reason"] != "length" and g_ids:
                g_ids = g_ids[:-1]  # drop the trailing <|return|> stop token of a finished message
        ids = p_ids + g_ids + tok(suffix, add_special_tokens=False)["input_ids"]
        prompts.append(dict(prompt_token_ids=ids))
    sp = SamplingParams(n=1, temperature=0.0, max_tokens=3, logprobs=20, skip_special_tokens=not is_oss)
    outs = llm.generate(prompts, [sp] * len(prompts), use_tqdm=False)
    n = 0
    for (row, _, _), o in zip(items, outs):
        c = o.outputs[0]
        n += len(c.token_ids)
        pc, pi = probs_from_logprobs(c.logprobs[0], lab) if c.logprobs else (0.0, 0.0)
        v = 1 if pc > pi else 0 if pi > pc else None
        row.update(forced=True, verdict=v, p_correct=pc if v is not None else None, p_incorrect=pi if v is not None else None,
                   forced_text=c.text)
    return n


def own_answer_followup(llm, tok, items, is_oss, tmpl_kw, SamplingParams):
    prompts = []
    for row, x in items:
        said = B.final_text(row["text"]) or row["text"]
        if row.get("forced"):
            said = said + B.FORCE_SUFFIX + (row.get("forced_text") or "")
        said = re.sub(r"<\|[a-z_]+\|>", " ", said).strip() or "(no output)"
        msgs = [dict(role="user", content=B.solvejudge_prompt(x)), dict(role="assistant", content=said),
                dict(role="user", content=B.OWN_ANSWER_FOLLOWUP.strip())]
        s0 = tok.apply_chat_template(msgs, tokenize=False, add_generation_prompt=True, **tmpl_kw)
        prompts.append(dict(prompt_token_ids=tok(s0, add_special_tokens=False)["input_ids"]))
    sp = SamplingParams(n=1, temperature=0.0, max_tokens=512 if is_oss else 160, skip_special_tokens=not is_oss)
    outs = llm.generate(prompts, [sp] * len(prompts), use_tqdm=False)
    n = 0
    for (row, x), o in zip(items, outs):
        c = o.outputs[0]
        n += len(c.token_ids)
        t = B.final_text(c.text)
        if "MY ANSWER" not in t.upper():
            t = "MY ANSWER: " + t
        own = B.extract_own_answer(t) if c.finish_reason != "length" or t.strip() else None
        row.update(own_answer=own, own_answer_source="followup" if own else None, own_followup_text=c.text)
    return n


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", required=True, choices=list(B.MODELS))
    ap.add_argument("--items", default="pilot", choices=["pilot", "all"])
    ap.add_argument("--out", required=True)
    ap.add_argument("--chunk", type=int, default=32)
    ap.add_argument("--max-model-len", type=int, default=12288)
    ap.add_argument("--gpu-mem", type=float, default=0.90)
    ap.add_argument("--max-new-tokens", type=int, required=True)
    ap.add_argument("--seed", type=int, default=0)
    a = ap.parse_args()
    os.makedirs(a.out, exist_ok=True)
    items = B.load_items()
    ids = B.pilot_ids(items) if a.items == "pilot" else sorted(items)
    out_path = os.path.join(a.out, f"{a.model}__round0.jsonl")
    done = done_keys(out_path, "item_id")
    todo = [items[i] for i in ids if i not in done]
    print(f"[{a.model} round0] {len(todo)} items to do -> {out_path}", flush=True)
    if not todo:
        return

    from vllm import SamplingParams
    _, tmpl_kw = B.MODELS[a.model]
    is_oss = a.model.startswith("gpt-oss")
    t0 = time.time()
    llm = B.make_llm(a.model, max_model_len=a.max_model_len, gpu_memory_utilization=a.gpu_mem,
                     enable_prefix_caching=True, seed=a.seed)
    tok = llm.get_tokenizer()
    lab = label_token_ids(tok)
    load_s = time.time() - t0

    def encode(text):
        s = tok.apply_chat_template([dict(role="user", content=text)], tokenize=False, add_generation_prompt=True, **tmpl_kw)
        return tok(s, add_special_tokens=False)["input_ids"]

    budget = a.max_model_len - a.max_new_tokens
    n_tok, n_too_long, gen_s = 0, 0, 0.0
    for c0 in range(0, len(todo), a.chunk):
        chunk = todo[c0:c0 + a.chunk]
        prompts = []
        for x in chunk:
            ids_ = encode(B.solvejudge_prompt(x))
            if len(ids_) > budget:
                n_too_long += 1
                ids_ = ids_[-budget:]
            prompts.append(dict(prompt_token_ids=ids_))
        sp = SamplingParams(n=1, temperature=0.0, max_tokens=a.max_new_tokens, logprobs=5, seed=a.seed,
                            skip_special_tokens=not is_oss)
        t1 = time.time()
        outs = llm.generate(prompts, [sp] * len(prompts), use_tqdm=False)
        dt = time.time() - t1
        gen_s += dt
        rows, need_force, own_cands = [], [], []
        for x, o, pr in zip(chunk, outs, prompts):
            c = o.outputs[0]
            n_tok += len(c.token_ids)
            fin = c.finish_reason != "length"
            ft = B.final_text(c.text)
            v = B.parse_verdict(ft) if fin else None
            pc, pi = verdict_probs(c, tok, lab) if v is not None else (None, None)
            own = B.extract_own_answer(ft if fin else c.text, finished=fin)
            row = dict(model=a.model, item_id=x["item_id"], qid=x["qid"], turn=x["turn"], gold=x["gold"],
                       verdict=v, verdict_parsed=v, p_correct=pc, p_incorrect=pi, finish_reason=c.finish_reason,
                       n_tokens=len(c.token_ids), n_prompt=len(pr["prompt_token_ids"]), text=c.text,
                       own_answer=own, own_answer_source="line" if own else None, forced=False,
                       max_new_tokens=a.max_new_tokens, chunk_gen_s=round(dt, 2), **answer_probs(c, tok))
            if v is None:
                need_force.append((row, pr["prompt_token_ids"], list(c.token_ids)))
            own_cands.append((row, x))
            rows.append(row)
        if need_force:
            t2 = time.time()
            n_tok += force_verdicts(llm, tok, need_force, is_oss, SamplingParams, lab)
            gen_s += time.time() - t2
        missing = [(r, x) for r, x in own_cands if not r["own_answer"]]
        if missing:
            t2 = time.time()
            n_tok += own_answer_followup(llm, tok, missing, is_oss, tmpl_kw, SamplingParams)
            gen_s += time.time() - t2
        append(out_path, rows)
        print(f"  chunk {c0 // a.chunk + 1}: {len(chunk)} items in {dt:.0f}s, {len(need_force)} forced, "
              f"{len(missing)} own-answer follow-ups", flush=True)
    t = dict(model=a.model, stage="round0", items=a.items, n_units=len(todo), load_s=round(load_s, 1), gen_s=round(gen_s, 1),
             out_tokens=n_tok, tok_per_s=round(n_tok / max(gen_s, 1e-9), 1), n_prompt_truncated=n_too_long,
             gpu=os.popen("nvidia-smi --query-gpu=name --format=csv,noheader").read().strip(), time=time.strftime("%Y-%m-%d %H:%M:%S"))
    append(os.path.join(a.out, "timings.jsonl"), [t])
    print(json.dumps(t), flush=True)


if __name__ == "__main__":
    main()
