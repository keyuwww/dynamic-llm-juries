#!/usr/bin/env python
"""BFF debate rounds on split items: D1 evidence debate ("evidence") and self-revision ("self").
Adapted from judgebench/debate.py (same rule, same 1,536-token cap, same forced verdict), for one response and
CORRECT/INCORRECT verdicts.

  python bff_debate.py --round 1 --model qwen3.5-9b --r0 runs/full --out runs/full/debate --conds evidence,self

Split items = items whose three round-0 verdicts are all present and not all equal (as on JudgeBench); written by gate.py
to <r0>/split_items.json. Resumable: one JSONL line per (cond, item); finished items are skipped.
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
from run_round0 import force_verdicts, label_token_ids, verdict_probs  # noqa: E402

JUDGES = list(B.MODELS)
MAX_DEBATE_TOKENS = 1536
NAMES = {j: f"Judge {i + 1}" for i, j in enumerate(JUDGES)}

EVIDENCE_RULE = ("Change your verdict ONLY if you are shown a concrete error in your own solution, or a calculation "
                 "or fact you can verify yourself. Do NOT change it just because other judges disagree.")
EVIDENCE_INSTR = """You are {me}, one of three judges deciding whether the assistant's FINAL response in the conversation below correctly answers the user's final question. The judges disagree.
Below are your own earlier answer, solution and verdict, and each other judge's answer, solution, verdict and short reason.
First compare YOUR answer with the assistant's final response. Then write a short message (at most 150 words) that points to the SPECIFIC step, fact or number where you think another judge's solution is wrong, or, if you now find an error in your own solution, say exactly where.
{rule}
End with exactly one final line: VERDICT: CORRECT or VERDICT: INCORRECT"""
SELF_INSTR = """You are a judge deciding whether the assistant's FINAL response in the conversation below correctly answers the user's final question.
Below are your own earlier answer, solution, verdict and reasoning. You see no other judges.
Re-check your work: compare YOUR answer with the assistant's final response, and check your solution step by step. Keep your verdict if it holds up, or change it if you find an error.
Write a short message (at most 150 words) saying what you checked and whether you keep or change your verdict.
End with exactly one final line: VERDICT: CORRECT or VERDICT: INCORRECT"""


def label(v):
    return {1: "CORRECT", 0: "INCORRECT"}.get(v, "none (no verdict)")


def ans(a):
    return a if a else "none given"


def solution_part(text):
    t = B.final_text(text)
    k = t.upper().rfind("MY ANSWER")
    if k < 0:
        return t[:1500]
    nl = t.find("\n", k)
    return t[:nl if nl > 0 else len(t)][-1500:]


def reason_part(text):
    t = B.final_text(text)
    k = t.upper().rfind("MY ANSWER")
    if k < 0:
        return t[-500:]
    nl = t.find("\n", k)
    return t[nl:].strip()[:500] if nl > 0 else ""


def load_split(r0):
    return json.load(open(os.path.join(r0, "split_items.json")))


def load_states(r0, out, rnd, cond, judges=None):
    st = {}
    for j in JUDGES:
        for line in open(os.path.join(r0, f"{j}__round0.jsonl")):
            r = json.loads(line)
            st.setdefault(r["item_id"], {})[j] = dict(verdict=r["verdict"], solution=solution_part(r["text"]),
                                                     reason=reason_part(r["text"]), own_answer=r.get("own_answer"), message=None)
    for k in range(1, rnd + 1):
        for j in (judges or JUDGES):
            for line in open(os.path.join(out, f"{cond}_r{k}__{j}.jsonl")):
                r = json.loads(line)
                s = st[r["item_id"]][j]
                s["verdict"] = r["verdict_after"]
                s["message"] = B.final_text(r["text"])[-1200:]
    return st


def build(cond, me, x, states):
    s_me = states[me]
    lines = [SELF_INSTR if cond == "self" else EVIDENCE_INSTR.format(me=NAMES[me], rule=EVIDENCE_RULE)]
    lines.append(f"\n[The Start of the Conversation]\n{B.render_conv(x['conv'])}\n[The End of the Conversation]\n")
    lines.append(f"[Your answer] {ans(s_me['own_answer'])}\n[Your earlier solution]\n{s_me['solution']}\n"
                 f"[Your current verdict] {label(s_me['verdict'])}\n" + (f"[Your short reason] {s_me['reason']}\n" if cond == "self" else ""))
    if s_me["message"]:
        lines.append(f"[Your last {'re-check' if cond == 'self' else 'debate'} message]\n{s_me['message']}\n")
    if cond == "evidence":
        for j in JUDGES:
            if j == me:
                continue
            s = states[j]
            lines.append(f"[{NAMES[j]}'s answer] {ans(s['own_answer'])}\n[{NAMES[j]}'s solution]\n{s['solution']}\n"
                         f"[{NAMES[j]}'s current verdict] {label(s['verdict'])}\n[{NAMES[j]}'s short reason] {s['reason']}\n")
            if s["message"]:
                lines.append(f"[{NAMES[j]}'s last debate message]\n{s['message']}\n")
    return "\n".join(lines)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--round", type=int, required=True, choices=[1, 2])
    ap.add_argument("--model", required=True, choices=JUDGES)
    ap.add_argument("--r0", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--conds", default="evidence,self")
    ap.add_argument("--chunk", type=int, default=32)
    ap.add_argument("--max-model-len", type=int, default=16384)
    ap.add_argument("--gpu-mem", type=float, default=0.90)
    ap.add_argument("--dry-run", action="store_true", help="print one prompt per cond and exit (CPU)")
    a = ap.parse_args()
    os.makedirs(a.out, exist_ok=True)
    items = B.load_items()
    split = load_split(a.r0)
    work = []
    for cond in a.conds.split(","):
        need = [a.model] if cond == "self" else JUDGES
        for k in range(1, a.round):
            for j in need:
                have = done_keys(os.path.join(a.out, f"{cond}_r{k}__{j}.jsonl"), "item_id")
                miss = set(split) - have
                assert not miss, f"{cond} round {k} for {j} is missing {len(miss)} split items"
        states = load_states(a.r0, a.out, a.round - 1, cond, judges=need)
        path = os.path.join(a.out, f"{cond}_r{a.round}__{a.model}.jsonl")
        done = done_keys(path, "item_id")
        work += [(cond, i, states[i], path) for i in split if i not in done]
        if a.dry_run and split:
            print(f"{'=' * 100}\n{cond} r{a.round} {a.model} {split[0]}\n{'=' * 100}\n{build(cond, a.model, items[split[0]], states[split[0]])}")
    print(f"[bff debate r{a.round} {a.model}] {len(split)} split items; {len(work)} (cond, item) units to do", flush=True)
    if a.dry_run or not work:
        return

    from vllm import SamplingParams
    _, tmpl_kw = B.MODELS[a.model]
    is_oss = a.model.startswith("gpt-oss")
    t0 = time.time()
    llm = B.make_llm(a.model, max_model_len=a.max_model_len, gpu_memory_utilization=a.gpu_mem, enable_prefix_caching=True, seed=0)
    tok = llm.get_tokenizer()
    lab = label_token_ids(tok)
    load_s = time.time() - t0
    sp = SamplingParams(n=1, temperature=0.0, max_tokens=MAX_DEBATE_TOKENS, logprobs=5, seed=0, skip_special_tokens=not is_oss)
    budget = a.max_model_len - MAX_DEBATE_TOKENS
    gen_s, n_tok, n_trunc = 0.0, 0, 0
    for c0 in range(0, len(work), a.chunk):
        chunk = work[c0:c0 + a.chunk]
        prompts = []
        for cond, i, states, _ in chunk:
            s = tok.apply_chat_template([dict(role="user", content=build(cond, a.model, items[i], states))], tokenize=False,
                                        add_generation_prompt=True, **tmpl_kw)
            ids = tok(s, add_special_tokens=False)["input_ids"]
            if len(ids) > budget:
                n_trunc += 1
                ids = ids[-budget:]
            prompts.append(dict(prompt_token_ids=ids))
        t1 = time.time()
        outs = llm.generate(prompts, [sp] * len(prompts), use_tqdm=False)
        gen_s += time.time() - t1
        by_path, need_force = {}, []
        for (cond, i, states, path), o, pr in zip(chunk, outs, prompts):
            c = o.outputs[0]
            n_tok += len(c.token_ids)
            fin = c.finish_reason != "length"
            v = B.parse_verdict(B.final_text(c.text)) if fin else None
            before = states[a.model]["verdict"]
            pc, pi = verdict_probs(c, tok, lab) if v is not None else (None, None)
            row = dict(item_id=i, qid=items[i]["qid"], model=a.model, cond=cond, round=a.round, gold=items[i]["gold"],
                       verdict_before=before, verdict_parsed=v, verdict_after=v if v is not None else before,
                       kept_previous=v is None, forced=False, p_correct=pc, p_incorrect=pi, finish_reason=c.finish_reason,
                       n_tokens=len(c.token_ids), n_prompt=len(pr["prompt_token_ids"]), text=c.text)
            by_path.setdefault(path, []).append(row)
            if v is None:
                row["unparsed_finished"] = fin
                need_force.append((row, list(pr["prompt_token_ids"]), list(c.token_ids)))
        if need_force:
            t2 = time.time()
            tmp = [(dict(text=r["text"], finish_reason=r["finish_reason"]), p, g) for r, p, g in need_force]
            n_tok += force_verdicts(llm, tok, tmp, is_oss, SamplingParams, lab)
            gen_s += time.time() - t2
            for (row, _, _), (t, _, _) in zip(need_force, tmp):
                row.update(forced=True, forced_text=t.get("forced_text"), p_correct=t.get("p_correct"), p_incorrect=t.get("p_incorrect"))
                if t.get("verdict") is not None:
                    row.update(verdict_parsed=t["verdict"], verdict_after=t["verdict"], kept_previous=False)
        for path, rows in by_path.items():
            append(path, rows)
        print(f"  chunk {c0 // a.chunk + 1}: {len(chunk)} units in {time.time() - t1:.0f}s, {len(need_force)} forced", flush=True)
    t = dict(model=a.model, stage=f"debate_r{a.round}", conds=a.conds, n_units=len(work), load_s=round(load_s, 1), gen_s=round(gen_s, 1),
             out_tokens=n_tok, n_prompt_truncated=n_trunc, time=time.strftime("%Y-%m-%d %H:%M:%S"))
    append(os.path.join(a.out, "timings.jsonl"), [t])
    print(json.dumps(t), flush=True)


if __name__ == "__main__":
    main()
