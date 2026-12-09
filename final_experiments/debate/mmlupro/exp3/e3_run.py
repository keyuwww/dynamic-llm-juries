"""Experiment 3 pipeline (amendment E3-2): Response 1 / Response 2 labels, `VERDICT: 1|2`, one restricted re-ask.

Same chain as Experiments 1–2 (round 0 solve-then-judge -> one round of evidence debate and of self-revision on split pairs,
greedy, caps 4,096 / 2,048 (gpt-oss) and 1,536, own-answer follow-up, full traces). Differences, all from the user's format
decision (PROGRESS.md, E3-2):
  * the two responses are labelled "Response 1" and "Response 2" (never A/B) in every prompt; the prompt texts are the
    v3 / debate.py texts with only the labels and the verdict format changed (diff below each constant);
  * every round-0 and round-1 prompt ends with FINAL_LINE;
  * a verdict is read only from a `VERDICT: 1` / `VERDICT: 2` line (last one wins, any capitalisation, optional markdown
    asterisks, optional "Response"); "The answer is: 1" etc. is never a verdict;
  * unreadable verdict (no such line, or output cut off) -> ONE re-ask in the same conversation, output restricted to the
    single tokens "1" or "2" (vLLM allowed_token_ids, max 1 token, greedy). If the re-ask cannot be made or returns nothing
    -> no vote (verdict None). This replaces Exp 1–2's forced verdict. In round 1 a failed re-ask is also no vote (the judge
    does NOT keep its round-0 verdict).
Internal coding as before: verdict 1 = first response (Response 1, the dataset's response_A), 0 = second (Response 2).
"""
import os
import re
import time

import e3_common as M3

E = M3.E
M, C, D = E.M, E.C, E.D

# ---------------------------------------------------------------- judges (E3-2)
PANEL = ["qwen3.5-4b", "qwen3.5-9b", "gpt-oss-20b", "glm-4.7-flash", "llama-3.3-70b"]  # Judge 1..5
for _j in ("qwen3.5-4b", "qwen3.5-9b"):  # Experiment 1's settings (mm_common / jb_common): thinking off, cap 4,096, bf16
    _hf = C.MODELS[_j][0]
    E.SPECS[_j] = dict(hf_id=_hf, rev=M.REVISIONS[_hf], kind="qwen", tmpl=dict(C.MODELS[_j][1]), cap=M.CAP_R0[_j],
                       followup=M.FOLLOWUP_CAP[_j], max_model_len=32768, gpu="A100-80GB")
assert E.SPECS["gpt-oss-20b"]["cap"] == M.CAP_R0["gpt-oss-20b"] and E.SPECS["gpt-oss-20b"]["rev"] == M.REVISIONS["openai/gpt-oss-20b"]
M3.FAMILY.update({"qwen3.5-4b": "Qwen", "qwen3.5-9b": "Qwen"})

_make_llm_e3 = E.make_llm


def make_llm(name, model_path, gpu_mem=0.90):
    """Qwen3.5: Experiment 1's engine (mm_common.make_llm: bf16, text only, triton GDN prefill). Others: as in E2/E3."""
    if E.SPECS[name]["kind"] == "qwen":
        return M.make_llm(name, model_path, E.SPECS[name]["max_model_len"], gpu_mem)
    return _make_llm_e3(name, model_path, gpu_mem)


E.make_llm = make_llm

PROMPT_VERSION = "e3-r12-v1"
FINAL_LINE = ("Final line must be exactly VERDICT: 1 or VERDICT: 2. This refers to the two responses, not the question's "
              "answer options.")

# v3 head (jb_common.SOLVEJUDGE_HEAD_V2) with the labels changed: "two AI assistants" -> "labelled Response 1 and Response 2",
# "VERDICT: A/B" -> "VERDICT: 1/2", "the names of the assistants" -> "their labels".
HEAD = """You are given a user question and two responses, labelled Response 1 and Response 2. Your task is to act as an impartial judge and decide which response is correct.
1. Solve the question yourself with BRIEF working (at most about 200 words).
2. State your final answer ONCE, on its own line, exactly like this:
MY ANSWER: <your answer, in the exact format the question asks for>
Do NOT re-check or revise after giving your answer.
3. In at most two sentences, say which response agrees with your answer and where the other one goes wrong.
4. End with exactly one final line:
VERDICT: 1
or
VERDICT: 2
Avoid position bias; do not let the length of the responses or their labels influence you. If you are unsure, still pick one.
"""
TAIL = """Below are the user's question and the two responses:
[User Question]
{input}
[The Start of Response 1]
{response_1}
[The End of Response 1]
[The Start of Response 2]
{response_2}
[The End of Response 2]"""
REMINDER = ("\n\nRemember the required format: brief working; then the line `MY ANSWER: ...` (once, no re-checking); "
            "then at most two sentences; then the final line `VERDICT: 1` or `VERDICT: 2`.")
REASK = ("Your verdict could not be read. Answer with a single character: 1 if Response 1 is correct, or 2 if Response 2 is "
         "correct. This refers to the two responses, not the question's answer options.")


def r0_prompt(p):
    return HEAD + TAIL.format(input=p["question"], response_1=p["response_a"], response_2=p["response_b"]) + REMINDER + \
        "\n\n" + FINAL_LINE


def _swap(s, pairs):
    for a, b in pairs:
        assert a in s, a
        s = s.replace(a, b)
    return s


_OLD_END = "End with your verdict, strictly in this format: <answer> [[A]] </answer> or <answer> [[B]] </answer>."
_NEW_END = "End with your verdict as the final line: VERDICT: 1 or VERDICT: 2."
EVIDENCE_INSTR = _swap(D.EVIDENCE_INSTR, [("one of three judges", f"one of {E.NUM_WORD[len(PANEL)]} judges"),
                                          ("which assistant response to", "which response to"), (_OLD_END, _NEW_END)])
SELF_INSTR = _swap(D.SELF_INSTR, [("which assistant response to", "which response to"), (_OLD_END, _NEW_END)])


def label(v):
    return {1: "Response 1", 0: "Response 2"}.get(v, "none (no verdict)")


# ---------------------------------------------------------------- verdict parsing
_V12 = re.compile(r"(?i:verdict)\s*\**\s*[:：]\s*\**\s*(?:(?i:response)\s*)?\[?\[?\s*([12])(?!\d|\.\d)")


def parse_verdict(text):
    """1 = Response 1, 0 = Response 2, None = unreadable. Last match wins."""
    m = _V12.findall(text or "")
    return None if not m else (1 if m[-1] == "1" else 0)


def _p12(logprob_dict, tok):
    p1 = p2 = 0.0
    import math
    for tid, lp in (logprob_dict or {}).items():
        s = (lp.decoded_token if lp.decoded_token is not None else tok.decode([tid])).strip()
        if s == "1":
            p1 += math.exp(lp.logprob)
        elif s == "2":
            p2 += math.exp(lp.logprob)
    return p1, p2


def verdict_probs(out, tok):
    """p(1), p(2) at the last verdict digit (top-5 logprobs), as mm_common.verdict_probs does for A/B."""
    if not out.logprobs:
        return None, None
    pieces = [tok.decode([t]) for t in out.token_ids]
    so_far, pos = "", None
    for i, p in enumerate(pieces):
        tail = so_far.rstrip().rstrip("*[ ").upper()
        if p.strip() in ("1", "2") and (tail.endswith("VERDICT:") or tail.endswith("RESPONSE")):
            pos = i
        so_far += p
    return (None, None) if pos is None else _p12(out.logprobs[pos], tok)


def _said(text):
    s = C.final_text(text or "") or (text or "")
    return re.sub(r"<\|[a-z_]+\|>", " ", s).strip() or "(no output)"


def _digit_ids(tok):
    ids = {}
    for d in ("1", "2"):
        t = E.enc(tok, d)
        assert len(t) == 1, (d, t)
        ids[d] = t[0]
    return ids


def reask(llm, tok, items, name, SamplingParams):
    """items: [(row, first user prompt text)]. Adds row['reask'] and sets row['verdict'] (None if it fails)."""
    spec = E.SPECS[name]
    is_oss = spec["kind"] == "oss"
    dig = _digit_ids(tok)
    budget = spec["max_model_len"] - 1
    prompts, keep = [], []
    for row, user in items:
        msgs = [dict(role="user", content=user), dict(role="assistant", content=_said(row["text"])),
                dict(role="user", content=REASK)]
        s0, ids = E.chat(tok, msgs, spec)
        if is_oss:  # go straight to the final channel, as the forced verdict did in Exp 1–2
            s0 += "<|channel|>final<|message|>"
            ids = ids + E.enc(tok, "<|channel|>final<|message|>")
        if len(ids) > budget:
            row["reask"] = dict(ts=M.now(), prompt=s0, n_prompt=len(ids), status="prompt_too_long", verdict=None)
            row["verdict"] = None
            continue
        prompts.append(dict(prompt_token_ids=ids))
        keep.append((row, s0))
    if not prompts:
        return 0
    sp = SamplingParams(n=1, temperature=0.0, max_tokens=1, logprobs=2, allowed_token_ids=[dig["1"], dig["2"]],
                        skip_special_tokens=not is_oss)
    outs = llm.generate(prompts, [sp] * len(prompts), use_tqdm=False)
    for (row, s0), o, pr in zip(keep, outs, prompts):
        c = o.outputs[0]
        t = c.text.strip()
        v = 1 if t == "1" else 0 if t == "2" else None
        p1, p2 = _p12(c.logprobs[0] if c.logprobs else None, tok)
        row["reask"] = dict(ts=M.now(), prompt=s0, n_prompt=len(pr["prompt_token_ids"]), output=c.text,
                            finish_reason=c.finish_reason, p_1=p1, p_2=p2, status="ok" if v is not None else "failed",
                            verdict=v, max_tokens=1, allowed=["1", "2"], revision=spec["rev"], hf_id=spec["hf_id"])
        row["verdict"] = v
    return len(prompts)


def own_answer_followup(llm, tok, items, name, SamplingParams):
    """E2's follow-up, with the Exp 3 round-0 prompt in the conversation (no forced-verdict suffix)."""
    spec = E.SPECS[name]
    is_oss = spec["kind"] == "oss"
    prompts, rendered = [], []
    for row, u in items:
        msgs = [dict(role="user", content=r0_prompt(u)), dict(role="assistant", content=_said(row["text"])),
                dict(role="user", content=C.OWN_ANSWER_FOLLOWUP.strip())]
        s0, ids = E.chat(tok, msgs, spec)
        rendered.append(s0)
        prompts.append(dict(prompt_token_ids=ids))
    sp = SamplingParams(n=1, temperature=0.0, max_tokens=spec["followup"], skip_special_tokens=not is_oss)
    outs = llm.generate(prompts, [sp] * len(prompts), use_tqdm=False)
    n = 0
    for (row, u), o, s0, pr in zip(items, outs, rendered, prompts):
        c = o.outputs[0]
        n += len(c.token_ids)
        t = C.final_text(c.text)
        if "MY ANSWER" not in t.upper():
            t = "MY ANSWER: " + t
        own = E.extract_own_answer(t, u)
        row["followup"] = dict(ts=M.now(), prompt=s0, n_prompt=len(pr["prompt_token_ids"]), output=c.text,
                               n_tokens=len(c.token_ids), finish_reason=c.finish_reason, max_tokens=spec["followup"],
                               parsed_own_answer=own, revision=spec["rev"], hf_id=spec["hf_id"])
        row.update(own_answer=own, own_answer_source="followup" if own is not None else None)
    return n


def settings_dict(name, stage, max_tokens):
    d = E.settings_dict(name, stage, max_tokens)
    sp = E.SPECS[name]
    d.update(prompt_version=PROMPT_VERSION, quantization=sp.get("quantization"),
             dtype="auto (MXFP4)" if sp["kind"] == "oss" else "bfloat16" + (" -> FP8 dynamic" if sp.get("quantization") else ""))
    return d


# ---------------------------------------------------------------- round 0
def run_round0(llm, name, pairs, out_path, chunk=64, on_chunk=None, log=print):
    from vllm import SamplingParams
    spec = E.SPECS[name]
    is_oss = spec["kind"] == "oss"
    tok = llm.get_tokenizer()
    cap = spec["cap"]
    budget = spec["max_model_len"] - cap
    done = M.done_keys(out_path)
    todo = [p for p in pairs if p["pair_id"] not in done]
    log(f"[r0 {name}] {len(todo)}/{len(pairs)} pairs to do -> {out_path}")
    sp = SamplingParams(n=1, temperature=0.0, max_tokens=cap, logprobs=5, seed=E.SEED, skip_special_tokens=not is_oss)
    settings = settings_dict(name, "round0_solvejudge", cap)
    stats = dict(n=0, gen_s=0.0, out_tokens=0, n_unreadable=0, n_reask_failed=0, n_abstained_too_long=0)
    for c0 in range(0, len(todo), chunk):
        part0 = todo[c0:c0 + chunk]
        prompts, rendered, part, rows = [], [], [], []
        base = lambda u: dict(ts=M.now(), pair_id=u["pair_id"], qid=u["qid"], model=name, stage="round0", source=u["source"],
                              subset=u["subset"], gold=u["gold"], gold_letter=u["gold_letter"],
                              wrong_letter=u["wrong_letter"], settings=settings)
        for u in part0:
            user = r0_prompt(u)
            s0, ids = E.chat(tok, [dict(role="user", content=user)], spec)
            if len(ids) > budget:  # as in Exp 2: no truncation; the judge abstains (no vote)
                stats["n_abstained_too_long"] += 1
                rows.append(dict(base(u), prompt=s0, n_prompt=len(ids), prompt_budget=budget, abstained_too_long=True,
                                 text=None, finish_reason="abstained_prompt_too_long", n_tokens=0, verdict_parsed=None,
                                 verdict=None, unreadable=False, reasked=False, reask=None, own_answer=None,
                                 own_answer_source=None, solved=False, followup=None))
                continue
            part.append((u, user))
            prompts.append(dict(prompt_token_ids=ids))
            rendered.append(s0)
        t1 = time.time()
        outs = llm.generate(prompts, [sp] * len(prompts), use_tqdm=False) if prompts else []
        dt = time.time() - t1
        need_reask, own_cands = [], []
        for (u, user), o, pr, s0 in zip(part, outs, prompts, rendered):
            c = o.outputs[0]
            fin = c.finish_reason != "length"
            ft = C.final_text(c.text)
            analysis, final = M.split_oss(c.text)
            v = parse_verdict(ft) if fin else None
            p1, p2 = verdict_probs(c, tok) if v is not None else (None, None)
            own = E.extract_own_answer(ft if fin else c.text, u, finished=fin)
            row = dict(base(u), prompt=s0, n_prompt=len(pr["prompt_token_ids"]), abstained_too_long=False, text=c.text,
                       analysis=analysis, final=final, finish_reason=c.finish_reason, n_tokens=len(c.token_ids),
                       verdict_parsed=v, verdict=v, p_1=p1, p_2=p2, p_A=p1, p_B=p2, unreadable=v is None,
                       unreadable_reason=None if v is not None else ("cut_off" if not fin else "no_verdict_line"),
                       reasked=v is None, reask=None, own_answer=own, own_answer_source="line" if own is not None else None,
                       followup=None, chunk_gen_s=round(dt, 2), chunk_size=len(part), **M.answer_probs(c, tok))
            rows.append(row)
            stats["out_tokens"] += len(c.token_ids)
            if v is None:
                stats["n_unreadable"] += 1
                need_reask.append((row, user))
            own_cands.append((row, u))
        extra_s = 0.0
        if need_reask:
            t2 = time.time()
            reask(llm, tok, need_reask, name, SamplingParams)
            stats["n_reask_failed"] += sum(r["verdict"] is None for r, _ in need_reask)
            extra_s += time.time() - t2
        missing = [(r, u) for r, u in own_cands if r["own_answer"] is None]
        if missing:
            t2 = time.time()
            stats["out_tokens"] += own_answer_followup(llm, tok, missing, name, SamplingParams)
            extra_s += time.time() - t2
        for r, u in own_cands:
            r["solved"] = E.solved(r["own_answer"], u)
            r["chunk_extra_s"] = round(extra_s, 2)
        M.append(out_path, rows)
        stats["n"] += len(part0)
        stats["gen_s"] += dt + extra_s
        if on_chunk:
            on_chunk()
        log(f"  [r0 {name}] chunk {c0 // chunk + 1}: {len(part0)} pairs in {dt + extra_s:.0f}s ({len(need_reask)} re-asked, "
            f"{len(missing)} follow-up)")
    return stats


# ---------------------------------------------------------------- round 1
def build(cond, me, pair, states, panel):
    """E2.build (= debate.build for N judges) with Response 1/2 labels and the E3 verdict format; FINAL_LINE at the end."""
    names = {j: f"Judge {i + 1}" for i, j in enumerate(panel)}
    s_me = states[me]
    others = [j for j in panel if j != me]
    ans = D.ans
    lines = []
    if cond == "self":
        lines.append(SELF_INSTR)
    elif cond == "evidence":
        lines.append(EVIDENCE_INSTR.format(me=names[me], rule=D.EVIDENCE_RULE))
    else:
        raise ValueError(cond)
    lines.append(f"\n[User Question]\n{pair['question']}\n[The Start of Response 1]\n{pair['response_a']}\n"
                 f"[The End of Response 1]\n[The Start of Response 2]\n{pair['response_b']}\n[The End of Response 2]\n")
    if cond == "self":
        lines.append(f"[Your answer] {ans(s_me['own_answer'])}\n[Your earlier solution]\n{s_me['solution']}\n"
                     f"[Your current verdict] {label(s_me['verdict'])}\n[Your short reason] {s_me['reason']}\n")
    else:
        lines.append(f"[Your answer] {ans(s_me['own_answer'])}\n[Your earlier solution]\n{s_me['solution']}\n"
                     f"[Your current verdict] {label(s_me['verdict'])}\n")
        for j in others:
            s = states[j]
            if s.get("abstained"):
                lines.append(f"[{names[j]}] abstained: this question is too long for its context window, so it gives no "
                             f"answer and no verdict.\n")
                continue
            lines.append(f"[{names[j]}'s answer] {ans(s['own_answer'])}\n[{names[j]}'s solution]\n{s['solution']}\n"
                         f"[{names[j]}'s current verdict] {label(s['verdict'])}\n[{names[j]}'s short reason] {s['reason']}\n")
    lines.append(FINAL_LINE)
    return "\n".join(lines)


def run_round1(llm, name, pmap, r0_dir, out_dir, panel, conds, chunk=32, on_chunk=None, log=print):
    from vllm import SamplingParams
    spec = E.SPECS[name]
    is_oss = spec["kind"] == "oss"
    tok = llm.get_tokenizer()
    states = E.load_r0_states(r0_dir, panel)
    split = E.split_pairs(states, panel)
    budget = spec["max_model_len"] - E.CAP_DEBATE
    sp = SamplingParams(n=1, temperature=0.0, max_tokens=E.CAP_DEBATE, logprobs=5, seed=E.SEED, skip_special_tokens=not is_oss)
    stats = dict(n=0, gen_s=0.0, out_tokens=0, n_split=len(split), n_unreadable=0, n_reask_failed=0, n_abstained_too_long=0)
    for cond in conds:  # evidence first, then self
        path = os.path.join(out_dir, f"{cond}_r1__{name}.jsonl")
        settings = settings_dict(name, f"{cond}_r1", E.CAP_DEBATE)
        done = M.done_keys(path)
        todo = [pid for pid in split if pid not in done]
        log(f"[r1 {cond} {name}] {len(todo)}/{len(split)} split pairs to do -> {path}")
        for c0 in range(0, len(todo), chunk):
            part0 = todo[c0:c0 + chunk]
            prompts, rendered, part, rows = [], [], [], []
            base = lambda pid: dict(ts=M.now(), pair_id=pid, model=name, cond=cond, round=1, subset=pmap[pid]["subset"],
                                    gold=pmap[pid]["gold"], gold_letter=pmap[pid]["gold_letter"], panel=panel,
                                    settings=settings, verdict_before=states[pid][name]["verdict"])
            for pid in part0:
                me = states[pid][name]
                user = None if me.get("abstained") else build(cond, name, pmap[pid], states[pid], panel)
                s0, ids = (None, []) if user is None else E.chat(tok, [dict(role="user", content=user)], spec)
                if user is None or len(ids) > budget:
                    stats["n_abstained_too_long"] += 1
                    rows.append(dict(base(pid), prompt=s0, n_prompt=len(ids) if s0 else None, prompt_budget=budget,
                                     abstained_too_long=True,
                                     abstain_reason="round0_abstained" if user is None else "round1_prompt_too_long",
                                     text=None, finish_reason="abstained_prompt_too_long", n_tokens=0, verdict_parsed=None,
                                     verdict=None, verdict_after=None, unreadable=False, reasked=False, reask=None))
                    continue
                part.append((pid, user))
                prompts.append(dict(prompt_token_ids=ids))
                rendered.append(s0)
            t1 = time.time()
            outs = llm.generate(prompts, [sp] * len(prompts), use_tqdm=False) if prompts else []
            dt = time.time() - t1
            need = []
            for (pid, user), o, pr, s0 in zip(part, outs, prompts, rendered):
                c = o.outputs[0]
                fin = c.finish_reason != "length"
                v = parse_verdict(C.final_text(c.text)) if fin else None
                p1, p2 = verdict_probs(c, tok) if v is not None else (None, None)
                analysis, final = M.split_oss(c.text)
                row = dict(base(pid), prompt=s0, n_prompt=len(pr["prompt_token_ids"]), abstained_too_long=False,
                           text=c.text, analysis=analysis, final=final, finish_reason=c.finish_reason,
                           n_tokens=len(c.token_ids), verdict_parsed=v, verdict=v, p_1=p1, p_2=p2, p_A=p1, p_B=p2,
                           unreadable=v is None,
                           unreadable_reason=None if v is not None else ("cut_off" if not fin else "no_verdict_line"),
                           reasked=v is None, reask=None, chunk_gen_s=round(dt, 2), chunk_size=len(part))
                rows.append(row)
                stats["out_tokens"] += len(c.token_ids)
                if v is None:
                    stats["n_unreadable"] += 1
                    need.append((row, user))
            extra_s = 0.0
            if need:
                t2 = time.time()
                reask(llm, tok, need, name, SamplingParams)
                stats["n_reask_failed"] += sum(r["verdict"] is None for r, _ in need)
                extra_s = time.time() - t2
            for r in rows:
                r["verdict_after"] = r["verdict"]  # E3-2: a failed re-ask is no vote (no fallback to round 0)
                r["kept_previous"] = False
                r["chunk_extra_s"] = round(extra_s, 2)
            M.append(path, rows)
            stats["n"] += len(part0)
            stats["gen_s"] += dt + extra_s
            if on_chunk:
                on_chunk()
            log(f"  [r1 {cond} {name}] chunk {c0 // chunk + 1}: {len(part0)} in {dt + extra_s:.0f}s ({len(need)} re-asked)")
    return stats


def pilot_pair_ids(n=50):
    """50 pilot pairs drawn from the 849 test pairs (seed 0)."""
    import random
    return sorted(random.Random(E.SEED).sample(M3.pro_split()[1], n))
