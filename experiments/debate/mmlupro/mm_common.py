"""Experiment 1 (MMLU-Pro, LABEL_OK) helpers: items, judge settings, traced vLLM calls.

Prompts, answer extraction and verdict parsing are IMPORTED unchanged from the JudgeBench pipeline
(`../judgebench/jb_common.py`, `../judgebench/debate.py`; read-only, not modified). The generation logic below is a port of
`run_generate.py` (round 0: solve-then-judge, forced verdict on cut-off, own-answer follow-up) and `debate.py`
(round 1: evidence debate and self-revision), with the same caps and sampling, extended to keep a full trace of every call.

Works both locally (paths relative to this file) and in the Modal container (code mounted under /root/code).
"""
import hashlib
import json
import math
import os
import re
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
JB_DIR = os.environ.get("JB_DIR", os.path.join(HERE, "..", "judgebench"))
sys.path.insert(0, JB_DIR)
import jb_common as C  # noqa: E402  (sets VLLM_USE_FLASHINFER_SAMPLER=0, as on JudgeBench)
import debate as D  # noqa: E402  (EVIDENCE_INSTR, SELF_INSTR, build(), solution/reason parts)

DATA = os.environ.get("MM_DATA", os.path.join(HERE, "..", "..", "external", "judgebench_ext.jsonl"))

# Same three judges, same order as JudgeBench (debate.NAMES: Judge 1 = 4B, Judge 2 = 9B, Judge 3 = gpt-oss).
JUDGES = list(C.MODELS)
assert JUDGES == ["qwen3.5-4b", "qwen3.5-9b", "gpt-oss-20b"], JUDGES
# Revisions = the snapshots used for the JudgeBench run (~/hf_home), pinned so the weights are identical.
REVISIONS = {"Qwen/Qwen3.5-4B": "851bf6e806efd8d0a36b00ddf55e13ccb7b8cd0a",
             "Qwen/Qwen3.5-9B": "c202236235762e1c871ad0ccb60c8ee5ba337b9a",
             "openai/gpt-oss-20b": "6cee5e81ee83917806bbde320786a8fb61efebee"}
# JudgeBench caps: round 0 4,096 (Qwen) / 2,048 (gpt-oss) (sbatch_round0.sh); debate 1,536 (debate.MAX_DEBATE_TOKENS).
CAP_R0 = {"qwen3.5-4b": 4096, "qwen3.5-9b": 4096, "gpt-oss-20b": 2048}
CAP_DEBATE = D.MAX_DEBATE_TOKENS
FOLLOWUP_CAP = {"qwen3.5-4b": 64, "qwen3.5-9b": 64, "gpt-oss-20b": 256}  # as in run_generate.own_answer_followup
FORCE_CAP = 4
SEED = 0


# ---------------------------------------------------------------- items
def qid_of(question):
    return hashlib.sha1(question.encode()).hexdigest()[:12]


def load_items(subset="exp1"):
    """exp1: MMLU-Pro rows with audit == LABEL_OK (1,049). Pair dicts in the JudgeBench format used by the prompts."""
    out = []
    for line in open(DATA):
        r = json.loads(line)
        if subset == "exp1" and not (r["source"].startswith("mmlu-pro") and r["audit"] == "LABEL_OK"):
            continue
        assert r["label"] in ("A>B", "B>A"), r["pair_id"]
        out.append(dict(pair_id=r["pair_id"], qid=qid_of(r["question"]), question=r["question"],
                        response_a=r["response_A"], response_b=r["response_B"], gold=1 if r["label"] == "A>B" else 0,
                        gold_letter=r["gold"], wrong_letter=r["wrong_letter"], source=r["source"],
                        response_model=r["response_model"]))
    out.sort(key=lambda p: p["pair_id"])
    return out


def solved(own, pair):
    """Pre-registered: the judge's own answer letter equals gold."""
    return own is not None and own == pair["gold_letter"]


# ---------------------------------------------------------------- files (append-only, resumable)
def done_keys(path, key="pair_id"):
    s = set()
    if os.path.exists(path):
        for line in open(path):
            try:
                s.add(json.loads(line)[key])
            except (json.JSONDecodeError, KeyError):
                pass  # half-written last line from a killed container: ignored and redone
    return s


def read_rows(path):
    """Last complete row per pair_id (append-only file; a resumed run never rewrites a finished pair)."""
    rows = {}
    for line in open(path):
        try:
            r = json.loads(line)
        except json.JSONDecodeError:
            continue
        rows[r["pair_id"]] = r
    return rows


def append(path, rows):
    with open(path, "a") as f:
        for r in rows:
            f.write(json.dumps(r) + "\n")
        f.flush()
        os.fsync(f.fileno())


# ---------------------------------------------------------------- trace helpers
def now():
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())


def split_oss(text):
    """gpt-oss raw output -> (analysis channel, final channel). Qwen: (None, text)."""
    if "<|channel|>" not in text:
        return None, text
    m = re.search(r"<\|channel\|>analysis<\|message\|>(.*?)(?:<\|end\|>|<\|start\|>|$)", text, re.S)
    return (m.group(1) if m else None), C.final_text(text)


def ab_probs(logprob_dict, tok):
    pa = pb = 0.0
    for tid, lp in (logprob_dict or {}).items():
        s = (lp.decoded_token if lp.decoded_token is not None else tok.decode([tid])).strip()
        if s == "A":
            pa += math.exp(lp.logprob)
        elif s == "B":
            pb += math.exp(lp.logprob)
    return pa, pb


def verdict_probs(out, tok):
    """Port of run_generate.verdict_probs: p(A), p(B) at the last verdict letter, from the top-5 logprobs."""
    if not out.logprobs:
        return None, None
    ids = list(out.token_ids)
    pieces = [tok.decode([t]) for t in ids]
    text_so_far, pos = "", None
    for i, p in enumerate(pieces):
        tail = text_so_far.rstrip()
        if p.strip() in ("A", "B") and (tail.endswith("[[") or tail.upper().endswith("VERDICT:")):
            pos = i
        text_so_far += p
    if pos is None:
        return None, None
    return ab_probs(out.logprobs[pos], tok)


def answer_probs(out, tok):
    """Port of run_generate.answer_probs (log P of the judge's own MY ANSWER string)."""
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
    lps = [out.logprobs[i][ids[i]].logprob for i in span if ids[i] in out.logprobs[i]]
    if not lps:
        return empty
    return dict(ans_logprob_sum=sum(lps), ans_first_p=math.exp(lps[0]), ans_min_p=math.exp(min(lps)), ans_n_tokens=len(lps))


# ---------------------------------------------------------------- engine
def make_llm(model_short, model_path, max_model_len, gpu_mem=0.90):
    """Same engine settings as jb_common.make_llm (bf16 for Qwen, auto/MXFP4 for gpt-oss, text-only Qwen, triton GDN
    prefill, prefix caching, generation_config='vllm', seed 0), loading from the pinned local snapshot.
    jb_common.LOW_MEM (9B batch limits for the 22 GB L4) is NOT applied: it was a memory workaround for the L4 and is
    not needed on an 80 GB A100."""
    from vllm import LLM
    is_oss = model_short.startswith("gpt-oss")
    kw = dict(model=model_path, tokenizer=model_path, dtype="auto" if is_oss else "bfloat16", generation_config="vllm",
              max_model_len=max_model_len, gpu_memory_utilization=gpu_mem, enable_prefix_caching=True, seed=SEED)
    if not is_oss:
        kw["limit_mm_per_prompt"] = {"image": 0, "video": 0}
        try:
            return LLM(gdn_prefill_backend="triton", **kw)
        except TypeError:
            pass
    return LLM(**kw)


def encode_chat(tok, msgs, tmpl_kw):
    s = tok.apply_chat_template(msgs, tokenize=False, add_generation_prompt=True, **tmpl_kw)
    return s, tok(s, add_special_tokens=False)["input_ids"]


def settings_dict(model_short, hf_id, stage, max_tokens, max_model_len, extra=None):
    import vllm
    d = dict(hf_id=hf_id, revision=REVISIONS[hf_id], stage=stage, temperature=0.0, max_tokens=max_tokens, logprobs=5,
             seed=SEED, max_model_len=max_model_len, chat_template_kwargs=C.MODELS[model_short][1],
             vllm=vllm.__version__, gpu=os.popen("nvidia-smi --query-gpu=name --format=csv,noheader").read().strip(),
             prompt_version=C.SOLVEJUDGE_VERSION)
    d.update(extra or {})
    return d


# ---------------------------------------------------------------- forced verdict / own-answer follow-up (traced)
def force_verdicts(llm, tok, items, is_oss, SamplingParams):
    """Port of run_generate.force_verdicts. items: (row, prompt_ids, gen_ids). Writes the forcing prompt tail, the forced
    output and p(A)/p(B) into the row's `force` trace."""
    prompts, suffixes = [], []
    for row, p_ids, g_ids in items:
        suffix = C.FORCE_SUFFIX
        if is_oss and "<|channel|>final<|message|>" not in row["text"]:
            suffix = "<|end|><|start|>assistant<|channel|>final<|message|>" + C.FORCE_SUFFIX.lstrip()
        suffixes.append(suffix)
        prompts.append(dict(prompt_token_ids=p_ids + g_ids + tok(suffix, add_special_tokens=False)["input_ids"]))
    sp = SamplingParams(n=1, temperature=0.0, max_tokens=FORCE_CAP, logprobs=20, skip_special_tokens=not is_oss)
    outs = llm.generate(prompts, [sp] * len(prompts), use_tqdm=False)
    n = 0
    for (row, _, g_ids), o, suf, pr in zip(items, outs, suffixes, prompts):
        c = o.outputs[0]
        n += len(c.token_ids)
        pa, pb = ab_probs(c.logprobs[0] if c.logprobs else None, tok)
        v = 1 if pa > pb else 0 if pb > pa else None
        row["force"] = dict(ts=now(), finish_reason=c.finish_reason, appended_suffix=suf, n_gen_tokens_kept=len(g_ids), n_prompt=len(pr["prompt_token_ids"]),
                            output=c.text, n_tokens=len(c.token_ids), p_A=pa, p_B=pb, verdict=v, max_tokens=FORCE_CAP,
                            logprobs=20)
        row.update(forced=True, verdict=v, p_A=pa if v is not None else None, p_B=pb if v is not None else None)
    return n


def own_answer_followup(llm, tok, items, is_oss, tmpl_kw, SamplingParams, model_short):
    """Port of run_generate.own_answer_followup: no usable MY ANSWER line -> second turn asking for the judge's own answer."""
    prompts, rendered = [], []
    for row, u in items:
        said = C.final_text(row["text"]) or row["text"]
        if row.get("forced"):
            said = said + C.FORCE_SUFFIX + (row["force"]["output"] or "")
        said = re.sub(r"<\|[a-z_]+\|>", " ", said).strip() or "(no output)"
        msgs = [dict(role="user", content=C.solvejudge_prompt(u)), dict(role="assistant", content=said),
                dict(role="user", content=C.OWN_ANSWER_FOLLOWUP.strip())]
        s0, ids = encode_chat(tok, msgs, tmpl_kw)
        rendered.append(s0)
        prompts.append(dict(prompt_token_ids=ids))
    sp = SamplingParams(n=1, temperature=0.0, max_tokens=FOLLOWUP_CAP[model_short], skip_special_tokens=not is_oss)
    outs = llm.generate(prompts, [sp] * len(prompts), use_tqdm=False)
    n = 0
    for (row, u), o, s0, pr in zip(items, outs, rendered, prompts):
        c = o.outputs[0]
        n += len(c.token_ids)
        t = C.final_text(c.text)
        if "MY ANSWER" not in t.upper():
            t = "MY ANSWER: " + t
        own = C.extract_own_answer(t, u["question"], u["source"])
        row["followup"] = dict(ts=now(), prompt=s0, n_prompt=len(pr["prompt_token_ids"]), output=c.text, n_tokens=len(c.token_ids),
                               finish_reason=c.finish_reason, max_tokens=FOLLOWUP_CAP[model_short], parsed_own_answer=own)
        row.update(own_answer=own, own_answer_source="followup" if own is not None else None)
    return n


# ---------------------------------------------------------------- round 0: solve-then-judge
def run_round0(llm, model_short, pairs, out_path, max_model_len, chunk=64, on_chunk=None, log=print):
    from vllm import SamplingParams
    hf_id, tmpl_kw = C.MODELS[model_short]
    is_oss = model_short.startswith("gpt-oss")
    tok = llm.get_tokenizer()
    cap = CAP_R0[model_short]
    budget = max_model_len - cap
    done = done_keys(out_path)
    todo = [p for p in pairs if p["pair_id"] not in done]
    log(f"[r0 {model_short}] {len(todo)}/{len(pairs)} pairs to do -> {out_path}")
    sp = SamplingParams(n=1, temperature=0.0, max_tokens=cap, logprobs=5, seed=SEED, skip_special_tokens=not is_oss)
    settings = settings_dict(model_short, hf_id, "round0_solvejudge", cap, max_model_len)
    stats = dict(n=0, gen_s=0.0, out_tokens=0)
    for c0 in range(0, len(todo), chunk):
        part = todo[c0:c0 + chunk]
        prompts, rendered, truncated = [], [], []
        for u in part:
            s0, ids = encode_chat(tok, [dict(role="user", content=C.solvejudge_prompt(u))], tmpl_kw)
            tr = len(ids) > budget
            if tr:
                ids = ids[-budget:]  # left-truncate, as in run_generate.py (should not happen: max_model_len chosen to fit)
                s0 = tok.decode(ids)
            prompts.append(dict(prompt_token_ids=ids))
            rendered.append(s0)
            truncated.append(tr)
        t1 = time.time()
        outs = llm.generate(prompts, [sp] * len(prompts), use_tqdm=False)
        dt = time.time() - t1
        rows, need_force, own_cands = [], [], []
        for u, o, pr, s0, tr in zip(part, outs, prompts, rendered, truncated):
            c = o.outputs[0]
            fin = c.finish_reason != "length"
            ft = C.final_text(c.text)
            analysis, final = split_oss(c.text)
            v = C.parse_verdict(ft) if fin else None
            pa, pb = verdict_probs(c, tok) if v is not None else (None, None)
            own = C.extract_own_answer(ft if fin else c.text, u["question"], u["source"], finished=fin)
            row = dict(ts=now(), pair_id=u["pair_id"], qid=u["qid"], model=model_short, stage="round0", source=u["source"],
                       gold=u["gold"], gold_letter=u["gold_letter"],
                       prompt=s0, n_prompt=len(pr["prompt_token_ids"]), prompt_truncated=tr,
                       text=c.text, analysis=analysis, final=final, finish_reason=c.finish_reason, n_tokens=len(c.token_ids),
                       verdict_parsed=v, verdict=v, p_A=pa, p_B=pb, unparsed_finished=fin and v is None,
                       own_answer=own, own_answer_source="line" if own is not None else None,
                       forced=False, force=None, followup=None, settings=settings, chunk_gen_s=round(dt, 2),
                       chunk_size=len(part), **answer_probs(c, tok))
            rows.append(row)
            if not fin:  # JudgeBench round 0 forces a verdict on cut-off outputs only
                need_force.append((row, list(pr["prompt_token_ids"]), list(c.token_ids)))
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
            stats["out_tokens"] += own_answer_followup(llm, tok, missing, is_oss, tmpl_kw, SamplingParams, model_short)
            extra_s += time.time() - t2
        for r, u in own_cands:
            r["solved"] = solved(r["own_answer"], u)
            for sub in ("force", "followup"):
                if r.get(sub):
                    r[sub].update(revision=settings["revision"], hf_id=hf_id)
            r["chunk_extra_s"] = round(extra_s, 2)
        append(out_path, rows)
        stats["n"] += len(part)
        stats["gen_s"] += dt + extra_s
        if on_chunk:
            on_chunk()
        log(f"  [r0 {model_short}] chunk {c0 // chunk + 1}: {len(part)} pairs in {dt + extra_s:.0f}s "
            f"({len(need_force)} forced, {len(missing)} follow-up)")
    return stats


# ---------------------------------------------------------------- round 1: evidence debate and self-revision
def load_r0_states(r0_dir):
    """State of every judge on every pair after round 0, as debate.load_states builds it."""
    st = {}
    for j in JUDGES:
        for pid, r in read_rows(os.path.join(r0_dir, f"{j}__round0.jsonl")).items():
            st.setdefault(pid, {})[j] = dict(verdict=r["verdict"], solution=D.solution_part(r["text"]),
                                             rationale=D.rationale_part(r["text"]), reason=D.reason_part(r["text"]),
                                             message=None, own_answer=r.get("own_answer"))
    return st


def split_pairs(states):
    """debate.split_pairs: all three judges have a row and the non-missing verdicts include both A and B."""
    out = []
    for pid, s in states.items():
        vs = {s[j]["verdict"] for j in JUDGES if j in s and s[j]["verdict"] is not None}
        if len(s) == len(JUDGES) and vs == {0, 1}:
            out.append(pid)
    return sorted(out)


def run_round1(llm, model_short, pmap, r0_dir, out_dir, conds, max_model_len, chunk=32, on_chunk=None, log=print):
    """One round of `evidence` debate and/or `self` revision for one judge (debate.py --round 1), traced."""
    from vllm import SamplingParams
    hf_id, tmpl_kw = C.MODELS[model_short]
    is_oss = model_short.startswith("gpt-oss")
    tok = llm.get_tokenizer()
    states = load_r0_states(r0_dir)
    split = split_pairs(states)
    budget = max_model_len - CAP_DEBATE
    sp = SamplingParams(n=1, temperature=0.0, max_tokens=CAP_DEBATE, logprobs=5, seed=SEED, skip_special_tokens=not is_oss)
    stats = dict(n=0, gen_s=0.0, out_tokens=0, n_split=len(split))
    for cond in conds:  # evidence first, then self (pre-registered order: debate, then self-revision)
        path = os.path.join(out_dir, f"{cond}_r1__{model_short}.jsonl")
        settings = settings_dict(model_short, hf_id, f"{cond}_r1", CAP_DEBATE, max_model_len)
        done = done_keys(path)
        todo = [pid for pid in split if pid not in done]
        log(f"[r1 {cond} {model_short}] {len(todo)}/{len(split)} split pairs to do -> {path}")
        for c0 in range(0, len(todo), chunk):
            part = todo[c0:c0 + chunk]
            prompts, rendered, truncated = [], [], []
            for pid in part:
                s0, ids = encode_chat(tok, [dict(role="user", content=D.build(cond, model_short, pmap[pid], states[pid]))],
                                      tmpl_kw)
                tr = len(ids) > budget
                if tr:
                    ids = ids[-budget:]
                    s0 = tok.decode(ids)
                prompts.append(dict(prompt_token_ids=ids))
                rendered.append(s0)
                truncated.append(tr)
            t1 = time.time()
            outs = llm.generate(prompts, [sp] * len(prompts), use_tqdm=False)
            dt = time.time() - t1
            rows, need_force = [], []
            for pid, o, pr, s0, tr in zip(part, outs, prompts, rendered, truncated):
                c = o.outputs[0]
                fin = c.finish_reason != "length"
                v = C.parse_verdict(C.final_text(c.text)) if fin else None
                before = states[pid][model_short]["verdict"]
                pa, pb = verdict_probs(c, tok) if v is not None else (None, None)
                analysis, final = split_oss(c.text)
                row = dict(ts=now(), pair_id=pid, model=model_short, cond=cond, round=1, gold=pmap[pid]["gold"],
                           gold_letter=pmap[pid]["gold_letter"], prompt=s0, n_prompt=len(pr["prompt_token_ids"]),
                           prompt_truncated=tr, text=c.text, analysis=analysis, final=final, finish_reason=c.finish_reason,
                           n_tokens=len(c.token_ids), verdict_before=before, verdict_parsed=v,
                           verdict_after=v if v is not None else before, kept_previous=v is None, forced=False,
                           force=None, unparsed_finished=fin and v is None, p_A=pa, p_B=pb, settings=settings,
                           chunk_gen_s=round(dt, 2), chunk_size=len(part))
                rows.append(row)
                stats["out_tokens"] += len(c.token_ids)
                if v is None:  # cut off, or finished without an A/B verdict -> forced verdict (debate.py)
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
                    row.update(forced=True, force=dict(t["force"], revision=settings["revision"], hf_id=hf_id),
                               p_A=t.get("p_A"), p_B=t.get("p_B"))
                    if t.get("verdict") is not None:
                        row.update(verdict_parsed=t["verdict"], verdict_after=t["verdict"], kept_previous=False)
            for r in rows:
                r["chunk_extra_s"] = round(extra_s, 2)
            append(path, rows)
            stats["n"] += len(part)
            stats["gen_s"] += dt + extra_s
            if on_chunk:
                on_chunk()
            log(f"  [r1 {cond} {model_short}] chunk {c0 // chunk + 1}: {len(part)} in {dt + extra_s:.0f}s, {len(need_force)} forced")
    return stats
