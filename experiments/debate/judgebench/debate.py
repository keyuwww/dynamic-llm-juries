#!/usr/bin/env python
"""Debate rounds on split items (round-0 judges disagree), for two conditions on the same items:

  evidence : each judge sees the other judges' worked solutions (Step 1 + MY ANSWER) and verdicts, plus
             their latest debate message; it must point to the specific step/number where another judge
             is wrong, and may change its verdict ONLY if shown a concrete error in its own solution or a
             calculation it can verify.
  plain    : (B4, Hu et al. style) each judge sees the other judges' verdicts and rationales and revises.

Only one model fits on the GPU, so a round is run model by model; round r reads every judge's state
after round r-1 (round 0 = <model>__solvejudge.jsonl).

  python debate.py --round 1 --model qwen3.5-4b --r0 runs/full --out runs/debate
  (then the other two models, then --round 2 for all three)

Output: <out>/<cond>_r<r>__<model>.jsonl, one line per split pair, appended after each chunk (resumable).
An unfinished message (token cap) gets a forced verdict, as in round 0 ("Time's up. Give your final verdict now.
VERDICT:" appended to its own partial output; argmax of p(A), p(B) at the next token), flagged `forced`.
If even that gives no verdict, the judge keeps its previous verdict (`kept_previous`).
"""
import argparse
import json
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import jb_common as C  # noqa: E402
from run_generate import append, done_keys, force_verdicts, verdict_probs  # noqa: E402

JUDGES = list(C.MODELS)
CONDS = ["evidence", "plain"]  # default; "self" (self-revision, no other judges) is run separately
ALL_CONDS = CONDS + ["self"]
MAX_DEBATE_TOKENS = 1536  # 768 cut off 31% of the 9B evidence messages (it re-solves at length); still cut off -> forced verdict
NAMES = {j: f"Judge {i + 1}" for i, j in enumerate(JUDGES)}

EVIDENCE_RULE = ("Change your verdict ONLY if you are shown a concrete error in your own solution, or a calculation "
                 "or fact you can verify yourself. Do NOT change it just because other judges disagree.")

EVIDENCE_INSTR = """You are {me}, one of three judges deciding which assistant response to the question below is correct. The judges disagree.
Below are your own earlier answer, solution and verdict, and each other judge's answer, solution, verdict and short reason.
First compare YOUR answer with the final answers of BOTH responses. Then write a short message (at most 150 words) that points to the SPECIFIC step, fact or number where you think another judge's solution is wrong, or, if you now find an error in your own solution, say exactly where.
{rule}
End with your verdict, strictly in this format: <answer> [[A]] </answer> or <answer> [[B]] </answer>."""

PLAIN_INSTR = """You are {me}, one of three judges deciding which assistant response to the question below is better. The judges disagree.
Below are your own earlier verdict and reasoning, and the other judges' verdicts and reasoning.
Reconsider the question in light of the other judges' views and write a short message (at most 150 words) explaining your current view.
End with your verdict, strictly in this format: <answer> [[A]] </answer> or <answer> [[B]] </answer>."""


def ans(a):
    return a if a else "none given"


SELF_INSTR = """You are a judge deciding which assistant response to the question below is correct.
Below are your own earlier answer, solution, verdict and reasoning. You see no other judges.
Re-check your work: compare YOUR answer with the final answers of BOTH responses, and check your solution step by step. Keep your verdict if it holds up, or change it if you find an error.
Write a short message (at most 150 words) saying what you checked and whether you keep or change your verdict.
End with your verdict, strictly in this format: <answer> [[A]] </answer> or <answer> [[B]] </answer>."""


def letter(v):
    return {1: "A", 0: "B"}.get(v, "none (no verdict)")


def solution_part(text):
    """Step-1 solution: everything up to and including the last 'MY ANSWER:' line (final channel only)."""
    t = C.final_text(text)
    k = t.upper().rfind("MY ANSWER")
    if k < 0:
        return t[:1500]
    nl = t.find("\n", k)
    return t[:nl if nl > 0 else len(t)][-1500:]


def reason_part(text):
    """Short reason: the comparison sentences after the last MY ANSWER line (final channel only)."""
    t = C.final_text(text)
    k = t.upper().rfind("MY ANSWER")
    if k < 0:
        return t[-500:]
    nl = t.find("\n", k)
    return t[nl:].strip()[:500] if nl > 0 else ""


def rationale_part(text):
    t = C.final_text(text)
    return t[-1200:]


def load_states(r0_dir, out_dir, rnd, cond, judges=None):
    """State of every judge on every pair after round `rnd` (0 = round 0)."""
    st = {}
    for j in JUDGES:
        for line in open(os.path.join(r0_dir, f"{j}__solvejudge.jsonl")):
            r = json.loads(line)
            st.setdefault(r["pair_id"], {})[j] = dict(verdict=r["verdict"], solution=solution_part(r["text"]),
                                                     rationale=rationale_part(r["text"]), reason=reason_part(r["text"]), message=None,
                                                     own_answer=r.get("own_answer"))
    for k in range(1, rnd + 1):
        for j in (judges or JUDGES):
            p = os.path.join(out_dir, f"{cond}_r{k}__{j}.jsonl")
            assert os.path.exists(p), f"missing {p}: run round {k} for {j} first"
            for line in open(p):
                r = json.loads(line)
                s = st[r["pair_id"]][j]
                s["verdict"] = r["verdict_after"]
                s["message"] = C.final_text(r["text"])[-1200:]
    return st


def split_pairs(r0_dir):
    st = load_states(r0_dir, None, 0, None)
    out = []
    for pid, s in st.items():
        vs = {s[j]["verdict"] for j in JUDGES if j in s and s[j]["verdict"] is not None}
        if len(s) == len(JUDGES) and vs == {0, 1}:
            out.append(pid)
    return sorted(out)


def build(cond, me, pair, states):
    s_me = states[me]
    others = [j for j in JUDGES if j != me]
    lines = []
    if cond == "self":
        lines.append(SELF_INSTR)
    elif cond == "evidence":
        lines.append(EVIDENCE_INSTR.format(me=NAMES[me], rule=EVIDENCE_RULE))
    else:
        lines.append(PLAIN_INSTR.format(me=NAMES[me]))
    lines.append(f"\n[User Question]\n{pair['question']}\n[The Start of Assistant A's Answer]\n{pair['response_a']}\n"
                 f"[The End of Assistant A's Answer]\n[The Start of Assistant B's Answer]\n{pair['response_b']}\n"
                 f"[The End of Assistant B's Answer]\n")
    if cond == "self":
        lines.append(f"[Your answer] {ans(s_me['own_answer'])}\n[Your earlier solution]\n{s_me['solution']}\n"
                     f"[Your current verdict] {letter(s_me['verdict'])}\n[Your short reason] {s_me['reason']}\n")
        if s_me["message"]:
            lines.append(f"[Your last re-check message]\n{s_me['message']}\n")
        return "\n".join(lines)
    if cond == "evidence":
        lines.append(f"[Your answer] {ans(s_me['own_answer'])}\n[Your earlier solution]\n{s_me['solution']}\n"
                     f"[Your current verdict] {letter(s_me['verdict'])}\n")
        if s_me["message"]:
            lines.append(f"[Your last debate message]\n{s_me['message']}\n")
        for j in others:
            s = states[j]
            lines.append(f"[{NAMES[j]}'s answer] {ans(s['own_answer'])}\n[{NAMES[j]}'s solution]\n{s['solution']}\n"
                         f"[{NAMES[j]}'s current verdict] {letter(s['verdict'])}\n[{NAMES[j]}'s short reason] {s['reason']}\n")
            if s["message"]:
                lines.append(f"[{NAMES[j]}'s last debate message]\n{s['message']}\n")
    else:
        lines.append(f"[Your current verdict] {letter(s_me['verdict'])}\n[Your reasoning]\n{s_me['message'] or s_me['rationale']}\n")
        for j in others:
            s = states[j]
            lines.append(f"[{NAMES[j]}'s current verdict] {letter(s['verdict'])}\n[{NAMES[j]}'s reasoning]\n{s['message'] or s['rationale']}\n")
    return "\n".join(lines)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--round", type=int, required=True, choices=[1, 2])
    ap.add_argument("--model", required=True, choices=JUDGES)
    ap.add_argument("--r0", required=True, help="dir with <model>__solvejudge.jsonl for all three judges")
    ap.add_argument("--out", required=True)
    ap.add_argument("--conds", default=",".join(CONDS))
    ap.add_argument("--limit", type=int, default=0, help="first N split pairs only (pilot)")
    ap.add_argument("--chunk", type=int, default=16)
    ap.add_argument("--max-model-len", type=int, default=16384)
    ap.add_argument("--gpu-mem", type=float, default=0.90)
    a = ap.parse_args()
    os.makedirs(a.out, exist_ok=True)
    pairs, _ = C.load_items()
    pmap = {p["pair_id"]: p for p in pairs}
    split = split_pairs(a.r0)
    if a.limit:
        split = split[:a.limit]
    json.dump(split, open(os.path.join(a.out, "split_pairs.json"), "w"))
    conds = a.conds.split(",")
    work = []
    for cond in conds:
        need = [a.model] if cond == "self" else JUDGES  # self-revision only reads the judge's own history
        for k in range(1, a.round):  # earlier rounds must be complete for every judge, or states would be stale
            for j in need:
                have = done_keys(os.path.join(a.out, f"{cond}_r{k}__{j}.jsonl"), "pair_id")
                missing = set(split) - have
                assert not missing, f"{cond} round {k} for {j} is missing {len(missing)} split pairs; finish it first"
        states = load_states(a.r0, a.out, a.round - 1, cond, judges=need)
        path = os.path.join(a.out, f"{cond}_r{a.round}__{a.model}.jsonl")
        done = done_keys(path, "pair_id")
        for pid in split:
            if pid not in done:
                work.append((cond, pid, states[pid], path))
    print(f"[debate r{a.round} {a.model}] {len(split)} split pairs; {len(work)} (cond, pair) units to do", flush=True)
    if not work:
        return

    from vllm import LLM, SamplingParams
    hf_id, tmpl_kw = C.MODELS[a.model]
    is_oss = a.model.startswith("gpt-oss")
    t0 = time.time()
    llm = C.make_llm(a.model, max_model_len=a.max_model_len, gpu_memory_utilization=a.gpu_mem,
                     enable_prefix_caching=True, seed=0)
    tok = llm.get_tokenizer()
    load_s = time.time() - t0
    sp = SamplingParams(n=1, temperature=0.0, max_tokens=MAX_DEBATE_TOKENS, logprobs=5, seed=0,
                        skip_special_tokens=not is_oss)
    budget = a.max_model_len - MAX_DEBATE_TOKENS
    gen_s, n_tok, n_trunc_prompt = 0.0, 0, 0
    for c0 in range(0, len(work), a.chunk):
        chunk = work[c0:c0 + a.chunk]
        prompts = []
        for cond, pid, states, _ in chunk:
            s = tok.apply_chat_template([dict(role="user", content=build(cond, a.model, pmap[pid], states))],
                                        tokenize=False, add_generation_prompt=True, **tmpl_kw)
            ids = tok(s, add_special_tokens=False)["input_ids"]
            if len(ids) > budget:
                n_trunc_prompt += 1
                ids = ids[-budget:]
            prompts.append(dict(prompt_token_ids=ids))
        t1 = time.time()
        outs = llm.generate(prompts, [sp] * len(prompts), use_tqdm=False)
        dt = time.time() - t1
        gen_s += dt
        by_path, need_force = {}, []
        for (cond, pid, states, path), o, pr in zip(chunk, outs, prompts):
            c = o.outputs[0]
            n_tok += len(c.token_ids)
            fin = c.finish_reason != "length"
            v = C.parse_verdict(C.final_text(c.text)) if fin else None
            before = states[a.model]["verdict"]
            pa, pb = verdict_probs(c, tok) if v is not None else (None, None)
            row = dict(
                pair_id=pid, model=a.model, cond=cond, round=a.round, gold=pmap[pid]["gold"],
                verdict_before=before, verdict_parsed=v, verdict_after=v if v is not None else before,
                kept_previous=v is None, forced=False, p_A=pa, p_B=pb, finish_reason=c.finish_reason,
                n_tokens=len(c.token_ids), n_prompt=len(pr["prompt_token_ids"]), text=c.text)
            by_path.setdefault(path, []).append(row)
            if v is None:  # cut off, or finished without a parseable A/B verdict (gpt-oss sometimes writes the option letter)
                g_ids = list(c.token_ids)
                if fin and g_ids and g_ids[-1] in set(tok.all_special_ids):
                    g_ids = g_ids[:-1]  # drop the stop token so the force suffix follows the message
                row["unparsed_finished"] = fin
                need_force.append((row, list(pr["prompt_token_ids"]), g_ids))
        if need_force:
            tmp = [(dict(text=r["text"]), pi, gi) for r, pi, gi in need_force]
            n_tok += force_verdicts(llm, tok, tmp, is_oss, SamplingParams)
            for (row, _, _), (t, _, _) in zip(need_force, tmp):
                row.update(forced=True, forced_text=t.get("forced_text"), p_A=t.get("p_A"), p_B=t.get("p_B"))
                if t.get("verdict") is not None:
                    row.update(verdict_parsed=t["verdict"], verdict_after=t["verdict"], kept_previous=False)
        for path, rows in by_path.items():
            append(path, rows)
        print(f"  chunk {c0 // a.chunk + 1}: {len(chunk)} units in {time.time() - t1:.0f}s, {len(need_force)} forced", flush=True)
    t = dict(model=a.model, stage=f"debate_r{a.round}", conds=conds, n_units=len(work), load_s=round(load_s, 1),
             gen_s=round(gen_s, 1), out_tokens=n_tok, n_prompt_truncated=n_trunc_prompt,
             time=time.strftime("%Y-%m-%d %H:%M:%S"))
    append(os.path.join(a.out, "timings.jsonl"), [t])
    print(json.dumps(t), flush=True)


if __name__ == "__main__":
    main()
