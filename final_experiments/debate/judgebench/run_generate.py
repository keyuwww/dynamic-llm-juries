#!/usr/bin/env python
"""Resumable vLLM generation for JudgeBench solve labels and round-0 verdicts.

  python run_generate.py --model qwen3.5-4b --stage solve,judge,solvejudge --questions pilot --out runs/pilot
  (several stages share one model load; each stage has its own output file)

Checkpointing: questions are processed in chunks of --chunk (default 4). After each chunk, one JSONL
line per question (solve) or per pair (judge) is appended and fsync'd. On restart, finished
questions/pairs are skipped, so at most one chunk is lost if the session dies. --chunk 1 saves
after every single question (slower: less batching).

Outputs (in --out):
  <model>__solve.jsonl   one line per question: n samples, each with text, extracted answer, finish reason
  <model>__judge.jsonl   one line per pair: verdict (1=A, 0=B, None), p(A)/p(B) at the verdict token
  timings.jsonl          one line per run: load time, generation time, tokens
"""
import argparse
import json
import os
import random
import re
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import jb_common as C  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))


def pilot_qids(questions, n=20, seed=0):
    """Stratified by source family, proportional (459 qs: mmlu 264, reasoning 116, math 79 -> 11/5/4)."""
    path = os.path.join(HERE, "pilot_questions.json")
    if os.path.exists(path):
        return json.load(open(path))
    rng = random.Random(seed)
    by = {}
    for q in questions.values():
        by.setdefault(C.family(q["source"]), []).append(q["qid"])
    quota = {"mmlu-pro": 11, "livebench-reasoning": 5, "livebench-math": 4}
    out = []
    for fam, k in quota.items():
        ids = sorted(by[fam])
        out += rng.sample(ids, k)
    json.dump(out, open(path, "w"), indent=1)
    return out


def done_keys(path, key):
    s = set()
    if os.path.exists(path):
        for line in open(path):
            try:
                s.add(json.loads(line)[key])
            except (json.JSONDecodeError, KeyError):
                pass  # a half-written last line from a killed run is ignored and redone
    return s


def append(path, rows):
    with open(path, "a") as f:
        for r in rows:
            f.write(json.dumps(r) + "\n")
        f.flush()
        os.fsync(f.fileno())


def verdict_probs(out, tok):
    """p(A), p(B) at the position of the last '[[A]]'/'[[B]]' verdict letter, from top-k logprobs."""
    if not out.logprobs:
        return None, None
    ids = list(out.token_ids)
    pieces = [tok.decode([t]) for t in ids]
    text_so_far = ""
    pos = None
    for i, p in enumerate(pieces):
        tail = text_so_far.rstrip()
        if p.strip() in ("A", "B") and (tail.endswith("[[") or tail.upper().endswith("VERDICT:")):
            pos = i
        text_so_far += p
    if pos is None:
        return None, None
    import math
    pa = pb = 0.0
    for tid, lp in out.logprobs[pos].items():
        s = (lp.decoded_token if lp.decoded_token is not None else tok.decode([tid])).strip()
        if s == "A":
            pa += math.exp(lp.logprob)
        elif s == "B":
            pb += math.exp(lp.logprob)
    return pa, pb


def answer_probs(out, tok):
    """Confidence in the judge's own answer: logprobs of the sampled tokens on its last 'MY ANSWER:' line.
    ans_logprob_sum = log P(answer string); ans_first_p = P(first answer token); ans_min_p = least likely token."""
    import math
    empty = dict(ans_logprob_sum=None, ans_first_p=None, ans_min_p=None, ans_n_tokens=0)
    if not out.logprobs:
        return empty
    ids = list(out.token_ids)
    pieces = [tok.decode([t]) for t in ids]
    starts, pos = [], 0
    for p in pieces:
        starts.append(pos)
        pos += len(p)
    text = "".join(pieces)
    k = text.upper().rfind("MY ANSWER")
    if k < 0:
        return empty
    colon = text.find(":", k)
    if colon < 0:
        return empty
    nl = text.find("\n", colon + 1)
    nl = len(text) if nl < 0 else nl
    span = [i for i, s0 in enumerate(starts) if colon + 1 <= s0 < nl and pieces[i].strip()]
    if not span:
        return empty
    lps = [out.logprobs[i][ids[i]].logprob for i in span if ids[i] in out.logprobs[i]]
    if not lps:
        return empty
    return dict(ans_logprob_sum=sum(lps), ans_first_p=math.exp(lps[0]), ans_min_p=math.exp(min(lps)), ans_n_tokens=len(lps))


def force_verdicts(llm, tok, items, is_oss, SamplingParams):
    """Cut-off solvejudge outputs: append "Time's up. Give your final verdict now.\nVERDICT:" to the judge's own
    partial output and read the next token's A/B probabilities. Rows are updated in place, forced=True."""
    import math
    prompts = []
    for row, p_ids, g_ids in items:
        suffix = C.FORCE_SUFFIX
        if is_oss and "<|channel|>final<|message|>" not in row["text"]:
            # cut off inside the analysis channel: close it and answer in the final channel
            suffix = "<|end|><|start|>assistant<|channel|>final<|message|>" + C.FORCE_SUFFIX.lstrip()
        ids = p_ids + g_ids + tok(suffix, add_special_tokens=False)["input_ids"]
        prompts.append(dict(prompt_token_ids=ids))
    sp = SamplingParams(n=1, temperature=0.0, max_tokens=4, logprobs=20, skip_special_tokens=not is_oss)
    outs = llm.generate(prompts, [sp] * len(prompts), use_tqdm=False)
    n = 0
    for (row, _, _), o in zip(items, outs):
        c = o.outputs[0]
        n += len(c.token_ids)
        pa = pb = 0.0
        if c.logprobs:
            for tid, lp in c.logprobs[0].items():
                s0 = (lp.decoded_token if lp.decoded_token is not None else tok.decode([tid])).strip()
                if s0 == "A":
                    pa += math.exp(lp.logprob)
                elif s0 == "B":
                    pb += math.exp(lp.logprob)
        v = 1 if pa > pb else 0 if pb > pa else None
        row.update(forced=True, verdict=v, p_A=pa if v is not None else None, p_B=pb if v is not None else None,
                   forced_text=c.text)
    return n


def own_answer_followup(llm, tok, items, is_oss, tmpl_kw, SamplingParams):
    """No usable 'MY ANSWER:' line: ask in a second turn for the answer the judge computed itself.
    Recorded as own_answer_source='followup' (the judge has already seen the responses: report separately)."""
    prompts = []
    for row, u in items:
        said = C.final_text(row["text"]) or row["text"]
        if row.get("forced"):
            said = said + C.FORCE_SUFFIX + (row.get("forced_text") or "")
        # chat templates (gpt-oss) reject raw channel/special markers inside a message
        said = re.sub(r"<\|[a-z_]+\|>", " ", said).strip() or "(no output)"
        msgs = [dict(role="user", content=C.solvejudge_prompt(u)), dict(role="assistant", content=said),
                dict(role="user", content=C.OWN_ANSWER_FOLLOWUP.strip())]
        s0 = tok.apply_chat_template(msgs, tokenize=False, add_generation_prompt=True, **tmpl_kw)
        prompts.append(dict(prompt_token_ids=tok(s0, add_special_tokens=False)["input_ids"]))
    sp = SamplingParams(n=1, temperature=0.0, max_tokens=256 if is_oss else 64, skip_special_tokens=not is_oss)
    outs = llm.generate(prompts, [sp] * len(prompts), use_tqdm=False)
    n = 0
    for (row, u), o in zip(items, outs):
        c = o.outputs[0]
        n += len(c.token_ids)
        t = C.final_text(c.text)
        if "MY ANSWER" not in t.upper():
            t = "MY ANSWER: " + t
        own = C.extract_own_answer(t, u["question"], u["source"])
        row.update(own_answer=own, own_answer_source="followup" if own is not None else None, own_followup_text=c.text)
    return n


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", required=True, choices=list(C.MODELS))
    ap.add_argument("--stage", required=True, help="one or more of solve,judge,solvejudge (comma-separated; one model load)")
    ap.add_argument("--questions", default="pilot", choices=["pilot", "all"])
    ap.add_argument("--out", required=True)
    ap.add_argument("--n-samples", type=int, default=4)
    ap.add_argument("--temperature", type=float, default=0.7)
    ap.add_argument("--chunk", type=int, default=4)
    ap.add_argument("--max-model-len", type=int, default=12288)
    ap.add_argument("--gpu-mem", type=float, default=0.90)
    ap.add_argument("--max-num-seqs", type=int, default=0)
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--max-new-tokens", type=int, default=C.MAX_NEW_TOKENS, help="per-model cap (2048 default)")
    ap.add_argument("--no-force", action="store_true", help="solvejudge: skip the forced-verdict follow-up")
    ap.add_argument("--quantization", default=None, help="e.g. fp8 (fallback if bf16 does not fit)")
    a = ap.parse_args()

    os.makedirs(a.out, exist_ok=True)
    pairs, questions = C.load_items()
    qids = pilot_qids(questions) if a.questions == "pilot" else sorted(questions)
    stages = a.stage.split(",")
    assert all(s in ("solve", "judge", "solvejudge") for s in stages), stages
    plan = []
    for stage in stages:
        out_path = os.path.join(a.out, f"{a.model}__{stage}.jsonl")
        if stage == "solve":
            todo_units = [questions[q] for q in qids if q not in done_keys(out_path, "qid")]
        else:
            qset = set(qids)
            done = done_keys(out_path, "pair_id")
            todo_units = [p for p in pairs if p["qid"] in qset and p["pair_id"] not in done]
        print(f"[{a.model} {stage}] {len(todo_units)} units to do -> {out_path}", flush=True)
        if todo_units:
            plan.append((stage, out_path, todo_units))
    if not plan:
        return

    from vllm import LLM, SamplingParams
    hf_id, tmpl_kw = C.MODELS[a.model]
    is_oss = a.model.startswith("gpt-oss")
    t0 = time.time()
    llm = C.make_llm(a.model, max_model_len=a.max_model_len, gpu_memory_utilization=a.gpu_mem,
                     enable_prefix_caching=True, seed=a.seed, **(dict(max_num_seqs=a.max_num_seqs) if a.max_num_seqs else {}),
                     **(dict(quantization=a.quantization) if a.quantization else {}))
    tok = llm.get_tokenizer()
    load_s = time.time() - t0

    def encode(text):
        s = tok.apply_chat_template([dict(role="user", content=text)], tokenize=False,
                                    add_generation_prompt=True, **tmpl_kw)
        return tok(s, add_special_tokens=False)["input_ids"]

    for stage, out_path, todo_units in plan:
        budget = a.max_model_len - a.max_new_tokens
        n_tok = 0
        n_too_long = 0
        gen_s = 0.0
        for c0 in range(0, len(todo_units), a.chunk):
            chunk = todo_units[c0:c0 + a.chunk]
            prompts, sps = [], []
            for u in chunk:
                ids = encode(C.solve_prompt(u) if stage == "solve" else C.solvejudge_prompt(u) if stage == "solvejudge" else C.judge_prompt(u))
                if len(ids) > budget:
                    n_too_long += 1
                    ids = ids[-budget:]  # left-truncate, as in the team's vllm_generate.py
                prompts.append(dict(prompt_token_ids=ids))
                key = u["qid"] if stage == "solve" else u["pair_id"]
                seed = (int(C.qid_of(f"{a.seed}|{key}"), 16) % (2 ** 31)) if stage == "solve" else a.seed
                if stage == "solve":
                    sps.append(SamplingParams(n=a.n_samples, temperature=a.temperature, top_p=1.0, top_k=-1,
                                              max_tokens=a.max_new_tokens, seed=seed,
                                              skip_special_tokens=not is_oss))
                else:
                    sps.append(SamplingParams(n=1, temperature=0.0, max_tokens=a.max_new_tokens, logprobs=5,
                                              seed=seed, skip_special_tokens=not is_oss))
            t1 = time.time()
            outs = llm.generate(prompts, sps, use_tqdm=False)
            dt = time.time() - t1
            gen_s += dt
            rows = []
            need_force = []
            own_cands = []
            for u, o, pr in zip(chunk, outs, prompts):
                if stage == "solve":
                    samples = []
                    for c in o.outputs:
                        n_tok += len(c.token_ids)
                        fin = c.finish_reason != "length"
                        ft = C.final_text(c.text)
                        ans = C.extract_answer(ft, u["question"], u["source"]) if fin else None
                        samples.append(dict(text=c.text, final=ft, answer=ans, finish_reason=c.finish_reason,
                                            n_tokens=len(c.token_ids), abstain=ans is None))
                    rows.append(dict(model=a.model, qid=u["qid"], source=u["source"], n_prompt=len(pr["prompt_token_ids"]),
                                     temperature=a.temperature, max_new_tokens=a.max_new_tokens, samples=samples,
                                     chunk_gen_s=round(dt, 2)))
                else:
                    c = o.outputs[0]
                    n_tok += len(c.token_ids)
                    fin = c.finish_reason != "length"
                    ft = C.final_text(c.text)
                    v = C.parse_verdict(ft) if fin else None
                    pa, pb = verdict_probs(c, tok) if v is not None else (None, None)
                    row = dict(model=a.model, stage=stage, pair_id=u["pair_id"], qid=u["qid"], source=u["source"], gold=u["gold"],
                               verdict=v, p_A=pa, p_B=pb, finish_reason=c.finish_reason, n_tokens=len(c.token_ids),
                               n_prompt=len(pr["prompt_token_ids"]), text=c.text, chunk_gen_s=round(dt, 2))
                    if stage == "solvejudge":
                        own = C.extract_own_answer(ft if fin else c.text, u["question"], u["source"], finished=fin)
                        row.update(own_answer=own, prompt_version=C.SOLVEJUDGE_VERSION, max_new_tokens=a.max_new_tokens,
                                   quantization=a.quantization or "none",
                                   forced=False, **answer_probs(c, tok))
                        row["own_answer_source"] = "line" if own is not None else None
                        if not fin and not a.no_force:
                            need_force.append((row, pr["prompt_token_ids"], list(c.token_ids)))
                        own_cands.append((row, u))
                    rows.append(row)
            if need_force:
                t2 = time.time()
                n_tok += force_verdicts(llm, tok, need_force, is_oss, SamplingParams)
                gen_s += time.time() - t2
            missing = [(r, u) for r, u in own_cands if r["own_answer"] is None]
            if missing:
                t2 = time.time()
                n_tok += own_answer_followup(llm, tok, missing, is_oss, tmpl_kw, SamplingParams)
                gen_s += time.time() - t2
            append(out_path, rows)
            print(f"  chunk {c0 // a.chunk + 1}: {len(chunk)} units in {dt:.0f}s"
                  + (f" (+{len(need_force)} forced)" if need_force else ""), flush=True)

        t = dict(model=a.model, stage=stage, questions=a.questions, n_units=len(todo_units), load_s=round(load_s, 1),
                 gen_s=round(gen_s, 1), out_tokens=n_tok, tok_per_s=round(n_tok / max(gen_s, 1e-9), 1),
                 n_prompt_truncated=n_too_long, n_samples=a.n_samples if stage == "solve" else 1,
                 gpu=os.popen("nvidia-smi --query-gpu=name --format=csv,noheader").read().strip(),
                 time=time.strftime("%Y-%m-%d %H:%M:%S"))
        append(os.path.join(a.out, "timings.jsonl"), [t])
        print(json.dumps(t), flush=True)
        load_s = 0.0  # the model load is counted once, on the first stage


if __name__ == "__main__":
    main()
