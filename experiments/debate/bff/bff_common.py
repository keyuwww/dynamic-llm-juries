"""BFF-Bench helpers: items, prompts, own-answer extraction, verdict parsing. Reuses the JudgeBench engine settings.

Items: kensho/VERDICTS (debate_experiment/external/kensho_VERDICTS/verdicts.parquet, read-only), dataset == "bffbench",
3 unanimous human labels, minus conversation fc9858ab -> 456 items. gold 1 = Correct, 0 = Incorrect.
References: bff/data/bffbench.parquet (copied from Isaac's branch origin/isaac/self_agreement:data/bffbench.parquet).
"""
import ast
import collections
import json
import os
import random
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "judgebench"))
import jb_common as JB  # noqa: E402  (sets VLLM_USE_FLASHINFER_SAMPLER=0)

MODELS = JB.MODELS
make_llm = JB.make_llm
final_text = JB.final_text
VERDICTS = os.path.join(HERE, "..", "external", "kensho_VERDICTS", "verdicts.parquet")
REFS = os.path.join(HERE, "data", "bffbench.parquet")
EXCLUDE_QIDS = {"fc9858ab"}  # VERDICTS stores the turn-1 reference where the question should be
BEST_SINGLE = "gpt-oss-20b"  # pre-registered (PROGRESS.md, 2026-11-22)


def _as_list(x):
    if isinstance(x, str):
        try:
            return json.loads(x)
        except json.JSONDecodeError:
            return ast.literal_eval(x)
    return list(x)


ITEMS_CACHE = os.path.join(HERE, "data", "items.json")


def load_items():
    """{item_id: dict(item_id, qid, cid, turn, examinee, gold, conv, ref, question)} for the 456 unanimous items.
    The vLLM venv has no pyarrow, so the items are built once with the system python and cached in data/items.json."""
    if os.path.exists(ITEMS_CACHE):
        return json.load(open(ITEMS_CACHE))
    import pyarrow.parquet as pq
    refs = {str(r["uid"]): _as_list(r["references"]) for r in pq.read_table(REFS).to_pylist()}
    rows = [r for r in pq.read_table(VERDICTS).to_pylist() if r["dataset"] == "bffbench"]
    votes = collections.defaultdict(list)
    first = {}
    for r in rows:
        k = (r["cid"], str(r["turn"]))
        votes[k].append(r["label"])
        first.setdefault(k, r)
    out = {}
    for k, labs in votes.items():
        r = first[k]
        c = collections.Counter(labs)
        if r["qid"] in EXCLUDE_QIDS or not (c["Correct"] == 3 or c["Incorrect"] == 3):
            continue
        turn = int(r["turn"])
        conv = [dict(role=m["role"], content=m["content"]) for m in _as_list(r["conv"])]
        assert conv[-1]["role"] == "assistant" and sum(m["role"] == "user" for m in conv) == turn, k
        iid = f"{r['cid']}-t{turn}"
        out[iid] = dict(item_id=iid, qid=r["qid"], cid=r["cid"], turn=turn, examinee=r["model"],
                        gold=int(c["Correct"] == 3), conv=conv, ref=refs[str(r["qid"])][turn - 1],
                        question=conv[-2]["content"])
    json.dump(out, open(ITEMS_CACHE, "w"))
    return out


def pilot_ids(items, n=20, seed=0):
    """20 items from 20 different questions: 10 turn-1 and 10 turn-2, each half Correct / half Incorrect where possible."""
    path = os.path.join(HERE, "pilot_items.json")
    if os.path.exists(path):
        return json.load(open(path))
    rng = random.Random(seed)
    ids = sorted(items)
    rng.shuffle(ids)
    quota = {(1, 1): 5, (1, 0): 5, (2, 1): 5, (2, 0): 5}
    used_q, out = set(), []
    for i in ids:
        x = items[i]
        k = (x["turn"], x["gold"])
        if quota.get(k, 0) > 0 and x["qid"] not in used_q:
            out.append(i)
            used_q.add(x["qid"])
            quota[k] -= 1
    assert len(out) == n, len(out)
    json.dump(out, open(path, "w"), indent=1)
    return out


# ---------------------------------------------------------------- prompts
def render_conv(conv, upto_final_question=False):
    msgs = conv[:-1] if upto_final_question else conv
    parts = []
    for m in msgs:
        parts.append(f"[{'User' if m['role'] == 'user' else 'Assistant'}]\n{m['content'].strip()}")
    return "\n\n".join(parts)


# JudgeBench solvejudge v3, adapted to one response and CORRECT/INCORRECT (Isaac's finance grading criteria).
SOLVEJUDGE_HEAD = """You are given a conversation between a user and an AI assistant. Your task is to act as an impartial judge and decide whether the assistant's FINAL response correctly answers the user's final question. Key facts, calculations, numbers and conclusions must be correct; wording and formatting do not matter.
1. Answer the user's final question yourself with BRIEF working (at most about 200 words).
2. State your final answer ONCE, on its own line, exactly like this:
MY ANSWER: <the final number(s) if the question asks for a calculation; otherwise the key conclusion in at most three sentences>
The MY ANSWER line states only YOUR OWN answer to the question; do not mention the assistant on that line. Do NOT re-check or revise after giving your answer.
3. On a new line, in at most two sentences, say whether the assistant's final response agrees with your answer and, if not, where it goes wrong.
4. End with exactly one final line:
VERDICT: CORRECT
or
VERDICT: INCORRECT
Do not let the length or style of the response influence you. If you are unsure, still pick one.
"""
SOLVEJUDGE_TAIL = """
[The Start of the Conversation]
{conv}
[The End of the Conversation]"""
FORMAT_REMINDER = ("\n\nRemember the required format: brief working; then the line `MY ANSWER: ...` (once, on one line, no "
                   "re-checking); then at most two sentences; then the final line `VERDICT: CORRECT` or `VERDICT: INCORRECT`.")
FORCE_SUFFIX = "\n\nTime's up. Give your final verdict now.\nVERDICT:"
OWN_ANSWER_FOLLOWUP = ("\n\nOn one line, state the answer to the user's final question that YOU worked out yourself above (not "
                       "what the assistant answered): the final number(s), or the key conclusion in at most three sentences.\nMY ANSWER:")


def solvejudge_prompt(x):
    return SOLVEJUDGE_HEAD + SOLVEJUDGE_TAIL.format(conv=render_conv(x["conv"])) + FORMAT_REMINDER


# Grader: Isaac's finance instruction + grader message, adapted to grade a short own answer against the reference.
GRADER_PROMPT = """You are an expert finance and accounting grader. Decide whether a CANDIDATE ANSWER to the user's final question is equivalent to the EXPERT REFERENCE ANSWER (treat the reference as ground truth). Key facts, calculations, numbers and conclusions must agree with the reference; wording, formatting and length do not matter, and a short answer that states the reference's key result or conclusion counts as equivalent. An answer that contradicts the reference, gets a key number wrong, or misses the main point is not equivalent.

[The Start of the Conversation]
{conv}
[The End of the Conversation]

[EXPERT REFERENCE ANSWER to the final question]
{ref}

[CANDIDATE ANSWER]
{own}

Think it through briefly (at most about 150 words), then end with exactly one line: VERDICT: CORRECT or VERDICT: INCORRECT."""


def grader_prompt(x, own):
    return GRADER_PROMPT.format(conv=render_conv(x["conv"], upto_final_question=True), ref=x["ref"].strip(), own=own.strip())


# ---------------------------------------------------------------- parsing
_VERDICT = re.compile(r"VERDICT\s*[:：]\s*\**\s*\[*\s*(INCORRECT|CORRECT)\b", re.I)


def parse_verdict(text):
    """1 = CORRECT, 0 = INCORRECT, None = no verdict (last VERDICT line wins)."""
    m = _VERDICT.findall(text or "")
    if not m:
        return None
    return 1 if m[-1].upper() == "CORRECT" else 0


_MY = re.compile(r"MY ANSWER\s*\**\s*[:：]\s*\**\s*(.*)", re.I)


_JUDGE_TALK = re.compile(r"(?:^|(?<=[.;:!?)\s]))\s*(?:The|This|Their|Its)\s+(?:assistant|AI|response|answer given|final response)\b.*$", re.I)


def extract_own_answer(text, finished=True):
    """The judge's own answer: the text of the last 'MY ANSWER:' line only (one line, as on JudgeBench), with any
    trailing comparison ("The assistant's response ...") cut off, max 600 chars. None if nothing is left (the runner
    then asks the follow-up). For a cut-off output only a completed line (followed by a newline) counts."""
    t = text or ""
    k = t.upper().rfind("MY ANSWER")
    if k < 0:
        return None
    rest = t[k:]
    if not finished and "\n" not in rest:
        return None
    m = _MY.match(rest.split("\n", 1)[0])
    if not m:
        return None
    ans = _JUDGE_TALK.sub("", m.group(1)).strip().strip("*").strip()
    return ans[:600] or None
