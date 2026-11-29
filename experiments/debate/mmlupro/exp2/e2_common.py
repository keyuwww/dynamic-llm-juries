"""Experiment 2 (different panel; MMLU-Pro LABEL_OK + MMLU-Redux) helpers: judges, items, traced vLLM calls.

Same protocol as Experiment 1 (`../mm_common.py`, itself a port of the JudgeBench pipeline): prompt v3 solve-then-judge, greedy,
forced verdict on cut-off (round 0) and on cut-off or unparsed (round 1), own-answer follow-up, one round of evidence debate and
of self-revision on split pairs, full traces. Prompts and parsers are imported unchanged from `../../judgebench/` except for the
adaptations listed in PROGRESS.md ("Implementation details for Experiment 2"):
  * five judges: the evidence prompt says "one of five judges" and shows the four other judges (debate.build is written for 3);
  * MMLU-Redux own answer: the option letter is read from the MY ANSWER line (the JudgeBench parser expects MMLU-Pro's "KKKKK");
  * per-model loading: Mistral-Small-3.2 uses Mistral's tokenizer/weight format; Phi-4's context is 16,384 tokens.
"""
import json
import os
import re
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.environ.get("MM_DIR", os.path.join(HERE, "..")))
import mm_common as M  # noqa: E402  (helpers: files, trace, logprob parsing; imports jb_common as C and debate as D)

C, D = M.C, M.D
DATA = M.DATA
SEED = 0
FORCE_CAP = M.FORCE_CAP
CAP_DEBATE = M.CAP_DEBATE  # 1,536, as in Experiment 1

# Judges. Order = pre-registration order = "Judge 1".."Judge 5" in the debate prompt. Revisions pinned at download time.
SPECS = {
    "gpt-oss-20b": dict(hf_id="openai/gpt-oss-20b", rev="6cee5e81ee83917806bbde320786a8fb61efebee", kind="oss",
                        tmpl={"reasoning_effort": "low"}, cap=2048, followup=256, max_model_len=32768, gpu="A100-80GB"),  # amendment 3: A100 as in Exp 1
    "gemma-3-12b": dict(hf_id="google/gemma-3-12b-it", rev="96b6f1eccf38110c56df3a15bffe176da04bfd80", kind="hf",
                        tmpl={}, cap=4096, followup=64, max_model_len=32768, gpu="L40S", mm={"image": 0}),
    "mistral-small-3.2-24b": dict(hf_id="mistralai/Mistral-Small-3.2-24B-Instruct-2506",
                                  rev="95a6d26c4bfb886c58daf9d3f7332c857cb27b43", kind="mistral", tmpl={}, cap=4096,
                                  followup=64, max_model_len=32768, gpu="A100-80GB", mm={"image": 0}),
    "llama-3.1-8b": dict(hf_id="meta-llama/Llama-3.1-8B-Instruct", rev="0e9e39f249a16976918f6564b8830bc894c89659",
                         kind="hf", tmpl={}, cap=4096, followup=64, max_model_len=32768, gpu="L40S"),
    "phi-4": dict(hf_id="microsoft/phi-4", rev="2db69c1c3e91a05d2c64a3185acfbaf36f744e25", kind="hf", tmpl={}, cap=4096,
                  followup=64, max_model_len=16384, gpu="L40S"),  # Phi-4's native context is 16,384 tokens
    "granite-3.3-8b": dict(hf_id="ibm-granite/granite-3.3-8b-instruct", rev="51dd4bc2ade4059a6bd87649d68aa11e4fb2529b",
                           kind="hf", tmpl={}, cap=4096, followup=64, max_model_len=32768, gpu="L40S"),  # backup
}
PANEL = ["gpt-oss-20b", "gemma-3-12b", "mistral-small-3.2-24b", "llama-3.1-8b", "phi-4"]
BACKUP = "granite-3.3-8b"
NUM_WORD = {3: "three", 4: "four", 5: "five", 6: "six"}

# Weight files each judge needs in the volume (download patterns).
DOWNLOAD = {
    "openai/gpt-oss-20b": dict(ignore_patterns=["original/*", "metal/*"]),
    "google/gemma-3-12b-it": dict(),
    "mistralai/Mistral-Small-3.2-24B-Instruct-2506": dict(allow_patterns=["consolidated.safetensors", "params.json",
                                                                           "tekken.json", "SYSTEM_PROMPT.txt"]),
    "meta-llama/Llama-3.1-8B-Instruct": dict(ignore_patterns=["original/*"]),
    "microsoft/phi-4": dict(),
    "ibm-granite/granite-3.3-8b-instruct": dict(),
}


# ---------------------------------------------------------------- items
def load_items(subset="exp2"):
    """exp2: MMLU-Pro LABEL_OK (1,049) + all MMLU-Redux (830) = 1,879 pairs."""
    out = []
    for line in open(DATA):
        r = json.loads(line)
        pro = r["source"].startswith("mmlu-pro") and r["audit"] == "LABEL_OK"
        redux = r["source"].startswith("mmlu-redux")
        if not (pro or redux):
            continue
        assert r["label"] in ("A>B", "B>A"), r["pair_id"]
        out.append(dict(pair_id=r["pair_id"], qid=M.qid_of(r["question"]), question=r["question"],
                        response_a=r["response_A"], response_b=r["response_B"], gold=1 if r["label"] == "A>B" else 0,
                        gold_letter=r["gold"], wrong_letter=r["wrong_letter"], source=r["source"],
                        subset="mmlu-pro" if pro else "mmlu-redux", response_model=r["response_model"]))
    out.sort(key=lambda p: p["pair_id"])
    return out


# ---------------------------------------------------------------- own answer
_MY = re.compile(r"MY ANSWER\s*[:：]\s*(.+)", re.I)
_REDUX_PATS = [re.compile(r"answer\s+is\s*[:：]?\s*\(?\s*([A-D])\b", re.I),
               re.compile(r"^\(?\s*([A-D])\s*(?:\)|\.|:|$|\s)")]


def extract_own_answer(text, pair, finished=True):
    """MMLU-Pro: the JudgeBench parser, unchanged. MMLU-Redux: the option letter (A-D) from the last MY ANSWER line, accepting
    'B', '(B)', 'B) ...', 'B. ...', 'The answer is: B'. For a cut-off output only a completed line counts (as JudgeBench)."""
    if pair["subset"] == "mmlu-pro":
        return C.extract_own_answer(text, pair["question"], pair["source"], finished=finished)
    t = text or ""
    if not finished:
        k = t.upper().rfind("MY ANSWER")
        if k < 0 or "\n" not in t[k:]:
            return None
        t = t[:t.index("\n", k) + 1]
    m = _MY.findall(t)
    if not m:
        return None
    s = re.sub(r"[*_`$\\]", "", m[-1]).strip()
    for pat in _REDUX_PATS:
        x = pat.search(s)
        if x:
            return x.group(1).upper()
    return None


def solved(own, pair):
    return own is not None and own == pair["gold_letter"]


# ---------------------------------------------------------------- tokenizer helpers (HF and Mistral formats)
def chat(tok, msgs, spec):
    """(rendered prompt text, token ids). Mistral: mistral_common builds the ids; the rendered text is their decode."""
    if spec["kind"] == "mistral":
        ids = list(tok.apply_chat_template(msgs, add_generation_prompt=True))
        try:
            s = tok.decode(ids, skip_special_tokens=False)
        except TypeError:
            s = tok.decode(ids)
        return s, ids
    s = tok.apply_chat_template(msgs, tokenize=False, add_generation_prompt=True, **spec["tmpl"])
    return s, tok.encode(s, add_special_tokens=False)


def enc(tok, s):
    return list(tok.encode(s, add_special_tokens=False))


def make_llm(name, model_path, gpu_mem=0.90):
    from vllm import LLM
    sp = SPECS[name]
    kw = dict(model=model_path, generation_config="vllm", max_model_len=sp["max_model_len"],
              gpu_memory_utilization=gpu_mem, enable_prefix_caching=True, seed=SEED)
    if sp["kind"] == "oss":
        kw.update(tokenizer=model_path, dtype="auto")
    elif sp["kind"] == "mistral":
        kw.update(tokenizer=model_path, dtype="bfloat16", tokenizer_mode="mistral", config_format="mistral",
                  load_format="mistral")
    else:
        kw.update(tokenizer=model_path, dtype="bfloat16")
    if sp.get("mm"):
        kw["limit_mm_per_prompt"] = sp["mm"]
    return LLM(**kw)


def settings_dict(name, stage, max_tokens):
    import vllm
    sp = SPECS[name]
    return dict(hf_id=sp["hf_id"], revision=sp["rev"], stage=stage, temperature=0.0, max_tokens=max_tokens, logprobs=5,
                seed=SEED, max_model_len=sp["max_model_len"], chat_template_kwargs=sp["tmpl"], tokenizer_kind=sp["kind"],
                dtype="auto (MXFP4)" if sp["kind"] == "oss" else "bfloat16", vllm=vllm.__version__,
                gpu=os.popen("nvidia-smi --query-gpu=name --format=csv,noheader").read().strip(),
                prompt_version=C.SOLVEJUDGE_VERSION)


# ---------------------------------------------------------------- forced verdict / follow-up (traced)
# Amendment 3 (user, 2026-11-24): verdict parser = JudgeBench's (C.parse_verdict) plus "Verdict: A/B" in any capitalisation,
# with or without markdown asterisks (e.g. "**Verdict: A**", "**Verdict:** B", "**VERDICT**: A", "verdict - "? no: colon required).
# The letter itself must be a capital A or B; "The answer is: X" (an MMLU option letter) is never a verdict.
_VERDICT_E2 = re.compile(r"\[\[\s*([AB])\s*\]\]"
                         r"|(?i:verdict)\s*\**\s*[:：]\s*\**\s*(?:(?i:assistant|response)\s+)?\[?\[?\s*([AB])\b")


def parse_verdict(text):
    """1 = A, 0 = B, None = no verdict. Last match wins, as in C.parse_verdict."""
    m = _VERDICT_E2.findall(text or "")
    if not m:
        return None
    last = m[-1][0] or m[-1][1]
    return 1 if last == "A" else 0


def force_verdicts(llm, tok, items, is_oss, SamplingParams):
    prompts, suffixes = [], []
    for row, p_ids, g_ids in items:
        suffix = C.FORCE_SUFFIX
        if is_oss and "<|channel|>final<|message|>" not in row["text"]:
            suffix = "<|end|><|start|>assistant<|channel|>final<|message|>" + C.FORCE_SUFFIX.lstrip()
        suffixes.append(suffix)
        prompts.append(dict(prompt_token_ids=p_ids + g_ids + enc(tok, suffix)))
    sp = SamplingParams(n=1, temperature=0.0, max_tokens=FORCE_CAP, logprobs=20, skip_special_tokens=not is_oss)
    outs = llm.generate(prompts, [sp] * len(prompts), use_tqdm=False)
    n = 0
    for (row, _, g_ids), o, suf, pr in zip(items, outs, suffixes, prompts):
        c = o.outputs[0]
        n += len(c.token_ids)
        pa, pb = M.ab_probs(c.logprobs[0] if c.logprobs else None, tok)
        v = 1 if pa > pb else 0 if pb > pa else None
        row["force"] = dict(ts=M.now(), finish_reason=c.finish_reason, appended_suffix=suf, n_gen_tokens_kept=len(g_ids),
                            n_prompt=len(pr["prompt_token_ids"]), output=c.text, n_tokens=len(c.token_ids), p_A=pa, p_B=pb,
                            verdict=v, max_tokens=FORCE_CAP, logprobs=20)
        row.update(forced=True, verdict=v, p_A=pa if v is not None else None, p_B=pb if v is not None else None)
    return n


def own_answer_followup(llm, tok, items, name, SamplingParams):
    spec = SPECS[name]
    is_oss = spec["kind"] == "oss"
    prompts, rendered = [], []
    for row, u in items:
        said = C.final_text(row["text"]) or row["text"]
        if row.get("forced"):
            said = said + C.FORCE_SUFFIX + (row["force"]["output"] or "")
        said = re.sub(r"<\|[a-z_]+\|>", " ", said).strip() or "(no output)"
        msgs = [dict(role="user", content=C.solvejudge_prompt(u)), dict(role="assistant", content=said),
                dict(role="user", content=C.OWN_ANSWER_FOLLOWUP.strip())]
        s0, ids = chat(tok, msgs, spec)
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
        own = extract_own_answer(t, u)
        row["followup"] = dict(ts=M.now(), prompt=s0, n_prompt=len(pr["prompt_token_ids"]), output=c.text,
                               n_tokens=len(c.token_ids), finish_reason=c.finish_reason, max_tokens=spec["followup"],
                               parsed_own_answer=own)
        row.update(own_answer=own, own_answer_source="followup" if own is not None else None)
    return n


# ---------------------------------------------------------------- round 0
def run_round0(llm, name, pairs, out_path, chunk=64, on_chunk=None, log=print):
    from vllm import SamplingParams
    spec = SPECS[name]
    is_oss = spec["kind"] == "oss"
    tok = llm.get_tokenizer()
    cap = spec["cap"]
    budget = spec["max_model_len"] - cap
    done = M.done_keys(out_path)
    todo = [p for p in pairs if p["pair_id"] not in done]
    log(f"[r0 {name}] {len(todo)}/{len(pairs)} pairs to do -> {out_path}")
    sp = SamplingParams(n=1, temperature=0.0, max_tokens=cap, logprobs=5, seed=SEED, skip_special_tokens=not is_oss)
    settings = settings_dict(name, "round0_solvejudge", cap)
    stats = dict(n=0, gen_s=0.0, out_tokens=0, n_prompt_truncated=0, n_abstained_too_long=0)
    special_ids = set(tok.all_special_ids)
    for c0 in range(0, len(todo), chunk):
        part0 = todo[c0:c0 + chunk]
        prompts, rendered, truncated, part = [], [], [], []
        abst_rows = []
        for u in part0:
            s0, ids = chat(tok, [dict(role="user", content=C.solvejudge_prompt(u))], spec)
            if len(ids) > budget:
                # Amendment (user, 2026-11-24): no truncation; a judge whose context cannot hold prompt + output cap abstains
                # (no vote, no call made; counts as wrong for its own accuracy). Only Phi-4 (16,384 context) can hit this.
                stats["n_abstained_too_long"] += 1
                abst_rows.append(dict(
                    ts=M.now(), pair_id=u["pair_id"], qid=u["qid"], model=name, stage="round0", source=u["source"],
                    subset=u["subset"], gold=u["gold"], gold_letter=u["gold_letter"], wrong_letter=u["wrong_letter"],
                    prompt=s0, n_prompt=len(ids), prompt_budget=budget, prompt_truncated=False, abstained_too_long=True,
                    text=None, analysis=None, final=None, finish_reason="abstained_prompt_too_long", n_tokens=0,
                    verdict_parsed=None, verdict=None, p_A=None, p_B=None, unparsed_finished=False, own_answer=None,
                    own_answer_source=None, solved=False, forced=False, force=None, followup=None, settings=settings,
                    chunk_gen_s=0.0, chunk_size=len(part0), chunk_extra_s=0.0))
                continue
            part.append(u)
            prompts.append(dict(prompt_token_ids=ids))
            rendered.append(s0)
            truncated.append(False)
        t1 = time.time()
        outs = llm.generate(prompts, [sp] * len(prompts), use_tqdm=False) if prompts else []
        dt = time.time() - t1
        rows, need_force, own_cands = list(abst_rows), [], []
        for u, o, pr, s0, tr in zip(part, outs, prompts, rendered, truncated):
            c = o.outputs[0]
            fin = c.finish_reason != "length"
            ft = C.final_text(c.text)
            analysis, final = M.split_oss(c.text)
            v = parse_verdict(ft) if fin else None
            pa, pb = M.verdict_probs(c, tok) if v is not None else (None, None)
            own = extract_own_answer(ft if fin else c.text, u, finished=fin)
            row = dict(ts=M.now(), pair_id=u["pair_id"], qid=u["qid"], model=name, stage="round0", source=u["source"],
                       subset=u["subset"], gold=u["gold"], gold_letter=u["gold_letter"], wrong_letter=u["wrong_letter"],
                       prompt=s0, n_prompt=len(pr["prompt_token_ids"]), prompt_truncated=tr, abstained_too_long=False,
                       text=c.text, analysis=analysis, final=final, finish_reason=c.finish_reason, n_tokens=len(c.token_ids),
                       verdict_parsed=v, verdict=v, p_A=pa, p_B=pb, unparsed_finished=fin and v is None,
                       own_answer=own, own_answer_source="line" if own is not None else None,
                       forced=False, force=None, followup=None, settings=settings, chunk_gen_s=round(dt, 2),
                       chunk_size=len(part), **M.answer_probs(c, tok))
            rows.append(row)
            if v is None:  # cut off, or (amendment 3, 2026-11-24) finished without a parseable verdict: forced verdict
                g_ids = list(c.token_ids)
                if fin and g_ids and g_ids[-1] in special_ids:  # drop the end-of-turn token so the suffix continues the turn
                    g_ids = g_ids[:-1]
                row["force_reason"] = "unparsed_finished" if fin else "cut_off"
                need_force.append((row, list(pr["prompt_token_ids"]), g_ids))
            own_cands.append((row, u))
            stats["out_tokens"] += len(c.token_ids)
        extra_s = 0.0
        if need_force:
            t2 = time.time()
            stats["out_tokens"] += force_verdicts(llm, tok, need_force, is_oss, SamplingParams)
            extra_s += time.time() - t2
        missing = [(r, u) for r, u in own_cands if r["own_answer"] is None]
        if missing:
            t2 = time.time()
            stats["out_tokens"] += own_answer_followup(llm, tok, missing, name, SamplingParams)
            extra_s += time.time() - t2
        for r, u in own_cands:
            r["solved"] = solved(r["own_answer"], u)
            for sub in ("force", "followup"):
                if r.get(sub):
                    r[sub].update(revision=spec["rev"], hf_id=spec["hf_id"])
            r["chunk_extra_s"] = round(extra_s, 2)
        M.append(out_path, rows)
        stats["n"] += len(part0)
        stats["gen_s"] += dt + extra_s
        if on_chunk:
            on_chunk()
        log(f"  [r0 {name}] chunk {c0 // chunk + 1}: {len(part0)} pairs in {dt + extra_s:.0f}s "
            f"({len(need_force)} forced, {len(missing)} follow-up, {len(abst_rows)} abstained: prompt too long)")
    return stats


# ---------------------------------------------------------------- round 1 (N judges)
def load_r0_states(r0_dir, panel):
    st = {}
    for j in panel:
        for pid, r in M.read_rows(os.path.join(r0_dir, f"{j}__round0.jsonl")).items():
            if r.get("abstained_too_long"):
                st.setdefault(pid, {})[j] = dict(verdict=None, solution="", rationale="", reason="", message=None,
                                                 own_answer=None, abstained=True)
                continue
            st.setdefault(pid, {})[j] = dict(verdict=r["verdict"], solution=D.solution_part(r["text"]),
                                             rationale=D.rationale_part(r["text"]), reason=D.reason_part(r["text"]),
                                             message=None, own_answer=r.get("own_answer"), abstained=False)
    return st


def split_pairs(states, panel):
    out = []
    for pid, s in states.items():
        vs = {s[j]["verdict"] for j in panel if j in s and s[j]["verdict"] is not None}
        if all(j in s for j in panel) and vs == {0, 1}:
            out.append(pid)
    return sorted(out)


def evidence_instr(n):
    old = "one of three judges"
    assert old in D.EVIDENCE_INSTR
    return D.EVIDENCE_INSTR.replace(old, f"one of {NUM_WORD[n]} judges")


def build(cond, me, pair, states, panel):
    """debate.build for an N-judge panel: identical text except the judge count and the number of other judges shown."""
    names = {j: f"Judge {i + 1}" for i, j in enumerate(panel)}
    s_me = states[me]
    others = [j for j in panel if j != me]
    ans, letter = D.ans, D.letter
    lines = []
    if cond == "self":
        lines.append(D.SELF_INSTR)
    elif cond == "evidence":
        lines.append(evidence_instr(len(panel)).format(me=names[me], rule=D.EVIDENCE_RULE))
    else:
        raise ValueError(cond)
    lines.append(f"\n[User Question]\n{pair['question']}\n[The Start of Assistant A's Answer]\n{pair['response_a']}\n"
                 f"[The End of Assistant A's Answer]\n[The Start of Assistant B's Answer]\n{pair['response_b']}\n"
                 f"[The End of Assistant B's Answer]\n")
    if cond == "self":
        lines.append(f"[Your answer] {ans(s_me['own_answer'])}\n[Your earlier solution]\n{s_me['solution']}\n"
                     f"[Your current verdict] {letter(s_me['verdict'])}\n[Your short reason] {s_me['reason']}\n")
        if s_me["message"]:
            lines.append(f"[Your last re-check message]\n{s_me['message']}\n")
        return "\n".join(lines)
    lines.append(f"[Your answer] {ans(s_me['own_answer'])}\n[Your earlier solution]\n{s_me['solution']}\n"
                 f"[Your current verdict] {letter(s_me['verdict'])}\n")
    if s_me["message"]:
        lines.append(f"[Your last debate message]\n{s_me['message']}\n")
    for j in others:
        s = states[j]
        if s.get("abstained"):  # amendment 2026-11-24: a judge that abstained (prompt too long for its context) is shown as such
            lines.append(f"[{names[j]}] abstained: this question is too long for its context window, so it gives no answer "
                         f"and no verdict.\n")
            continue
        lines.append(f"[{names[j]}'s answer] {ans(s['own_answer'])}\n[{names[j]}'s solution]\n{s['solution']}\n"
                     f"[{names[j]}'s current verdict] {letter(s['verdict'])}\n[{names[j]}'s short reason] {s['reason']}\n")
        if s["message"]:
            lines.append(f"[{names[j]}'s last debate message]\n{s['message']}\n")
    return "\n".join(lines)


def run_round1(llm, name, pmap, r0_dir, out_dir, panel, conds, chunk=32, on_chunk=None, log=print):
    from vllm import SamplingParams
    spec = SPECS[name]
    is_oss = spec["kind"] == "oss"
    tok = llm.get_tokenizer()
    states = load_r0_states(r0_dir, panel)
    split = split_pairs(states, panel)
    budget = spec["max_model_len"] - CAP_DEBATE
    sp = SamplingParams(n=1, temperature=0.0, max_tokens=CAP_DEBATE, logprobs=5, seed=SEED, skip_special_tokens=not is_oss)
    stats = dict(n=0, gen_s=0.0, out_tokens=0, n_split=len(split), n_prompt_truncated=0, n_abstained_too_long=0)
    for cond in conds:  # evidence first, then self
        path = os.path.join(out_dir, f"{cond}_r1__{name}.jsonl")
        settings = settings_dict(name, f"{cond}_r1", CAP_DEBATE)
        done = M.done_keys(path)
        todo = [pid for pid in split if pid not in done]
        log(f"[r1 {cond} {name}] {len(todo)}/{len(split)} split pairs to do -> {path}")
        for c0 in range(0, len(todo), chunk):
            part0 = todo[c0:c0 + chunk]
            prompts, rendered, truncated, part, abst_rows = [], [], [], [], []
            for pid in part0:
                me = states[pid][name]
                s0, ids = (None, []) if me.get("abstained") else \
                    chat(tok, [dict(role="user", content=build(cond, name, pmap[pid], states[pid], panel))], spec)
                if me.get("abstained") or len(ids) > budget:
                    # Amendment 2026-11-24: no truncation. A judge that abstained in round 0 stays abstained; a judge whose
                    # round-1 prompt does not fit its context abstains in this round (no vote, no call). Only Phi-4 can hit this.
                    stats["n_abstained_too_long"] += 1
                    abst_rows.append(dict(
                        ts=M.now(), pair_id=pid, model=name, cond=cond, round=1, subset=pmap[pid]["subset"],
                        gold=pmap[pid]["gold"], gold_letter=pmap[pid]["gold_letter"], panel=panel, prompt=s0,
                        n_prompt=len(ids) if s0 is not None else None, prompt_budget=budget, prompt_truncated=False,
                        abstained_too_long=True, abstain_reason="round0_abstained" if me.get("abstained") else "round1_prompt_too_long",
                        text=None, analysis=None, final=None, finish_reason="abstained_prompt_too_long", n_tokens=0,
                        verdict_before=me["verdict"], verdict_parsed=None, verdict_after=None, kept_previous=False,
                        forced=False, force=None, unparsed_finished=False, p_A=None, p_B=None, settings=settings,
                        chunk_gen_s=0.0, chunk_size=len(part0), chunk_extra_s=0.0))
                    continue
                part.append(pid)
                prompts.append(dict(prompt_token_ids=ids))
                rendered.append(s0)
                truncated.append(False)
            t1 = time.time()
            outs = llm.generate(prompts, [sp] * len(prompts), use_tqdm=False) if prompts else []
            dt = time.time() - t1
            rows, need_force = [], []
            for pid, o, pr, s0, tr in zip(part, outs, prompts, rendered, truncated):
                c = o.outputs[0]
                fin = c.finish_reason != "length"
                v = parse_verdict(C.final_text(c.text)) if fin else None
                before = states[pid][name]["verdict"]
                pa, pb = M.verdict_probs(c, tok) if v is not None else (None, None)
                analysis, final = M.split_oss(c.text)
                row = dict(ts=M.now(), pair_id=pid, model=name, cond=cond, round=1, subset=pmap[pid]["subset"],
                           gold=pmap[pid]["gold"], gold_letter=pmap[pid]["gold_letter"], panel=panel, prompt=s0,
                           n_prompt=len(pr["prompt_token_ids"]), prompt_truncated=tr, abstained_too_long=False, text=c.text, analysis=analysis,
                           final=final, finish_reason=c.finish_reason, n_tokens=len(c.token_ids), verdict_before=before,
                           verdict_parsed=v, verdict_after=v if v is not None else before, kept_previous=v is None,
                           forced=False, force=None, unparsed_finished=fin and v is None, p_A=pa, p_B=pb,
                           settings=settings, chunk_gen_s=round(dt, 2), chunk_size=len(part))
                rows.append(row)
                stats["out_tokens"] += len(c.token_ids)
                if v is None:
                    row["force_reason"] = "unparsed_finished" if fin else "cut_off"
                    g_ids = list(c.token_ids)
                    if fin and g_ids and g_ids[-1] in set(tok.all_special_ids):
                        g_ids = g_ids[:-1]
                    need_force.append((row, list(pr["prompt_token_ids"]), g_ids))
            extra_s = 0.0
            if need_force:
                t2 = time.time()
                tmp = [(dict(text=r["text"]), pi, gi) for r, pi, gi in need_force]
                stats["out_tokens"] += force_verdicts(llm, tok, tmp, is_oss, SamplingParams)
                extra_s = time.time() - t2
                for (row, _, _), (t, _, _) in zip(need_force, tmp):
                    row.update(forced=True, force=dict(t["force"], revision=spec["rev"], hf_id=spec["hf_id"]),
                               p_A=t.get("p_A"), p_B=t.get("p_B"))
                    if t.get("verdict") is not None:
                        row.update(verdict_parsed=t["verdict"], verdict_after=t["verdict"], kept_previous=False)
            for r in rows:
                r["chunk_extra_s"] = round(extra_s, 2)
            M.append(path, rows + abst_rows)
            stats["n"] += len(part0)
            stats["gen_s"] += dt + extra_s
            if on_chunk:
                on_chunk()
            log(f"  [r1 {cond} {name}] chunk {c0 // chunk + 1}: {len(part0)} in {dt + extra_s:.0f}s, {len(need_force)} forced, "
                f"{len(abst_rows)} abstained")
    return stats
