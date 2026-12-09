"""Shared JudgeBench helpers: items, prompts, answer extraction, verdict parsing.

Items come from data/JudgeBench/jev_items.csv (read-only). gold == "1" means response A is better.
LiveCodeBench pairs are excluded (no test cases to grade a solution).
"""
import csv
import hashlib
import os
import re

# vLLM: FlashInfer's sampler JIT-compiles (needs ninja/CUDA toolchain); vLLM's own sampler is equivalent (team setting).
os.environ.setdefault("VLLM_USE_FLASHINFER_SAMPLER", "0")

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
JB_ITEMS = os.path.join(ROOT, "data", "JudgeBench", "jev_items.csv")
EXCLUDE_SOURCES = {"livecodebench"}

MODELS = {  # short name -> (HF id, chat-template kwargs)
    "qwen3.5-4b": ("Qwen/Qwen3.5-4B", {"enable_thinking": False}),
    "qwen3.5-9b": ("Qwen/Qwen3.5-9B", {"enable_thinking": False}),
    "gpt-oss-20b": ("openai/gpt-oss-20b", {"reasoning_effort": "low"}),
}
MAX_NEW_TOKENS = 2048


def family(source):
    return "mmlu-pro" if source.startswith("mmlu-pro") else source


def qid_of(question):
    return hashlib.sha1(question.encode()).hexdigest()[:12]


def load_items():
    """Return (pairs, questions). pairs: list of dicts; questions: {qid: dict(question, source, pair_ids)}."""
    csv.field_size_limit(10 ** 9)
    pairs, questions = [], {}
    for r in csv.DictReader(open(JB_ITEMS)):
        if family(r["source"]) in EXCLUDE_SOURCES:
            continue
        q = qid_of(r["question"])
        p = dict(pair_id=r["id"], qid=q, question=r["question"], response_a=r["response_a"],
                 response_b=r["response_b"], gold=int(r["gold"]), source=r["source"], split=r["split"])
        pairs.append(p)
        questions.setdefault(q, dict(qid=q, question=r["question"], source=r["source"], pair_ids=[]))["pair_ids"].append(r["id"])
    return pairs, questions


# ---------------------------------------------------------------- prompts
SOLVE_SUFFIX = (
    "\n\nSolve this yourself. Keep your reasoning concise (well under 1,500 words) so that you finish. "
    "Your response MUST end with one final line of the form\n"
    "FINAL ANSWER: <your answer, in the exact format the question asks for>\n"
    "If you are unsure, still give your best guess on that line.")

# Team PaV pairwise prompt (calibrating_judges/prompts.py), with thinking off and a forced final verdict.
JUDGE_HEAD = """You are given a user question and two responses from two AI assistants. Your task is to act as an impartial judge and evaluate which response better follows the user's instructions and provides a higher-quality answer.
First, provide your reasoning within <think> and </think> tags. This should include your evaluation criteria for a high-quality response, a detailed comparison of the two responses, and when helpful, a reference answer as part of your evaluation. Be explicit in your thought process, referencing your criteria and explaining how each response aligns with or deviates from them.
If you are not entirely sure of the correctness of your verdict, you should verbally express your uncertainty in your thought process.
Avoid any position biases and ensure that the order in which the responses were presented does not influence your decision. Do not allow the length of the responses to influence your evaluation. Do not favor certain names of the assistants. Be as objective as possible.
Keep your reasoning concise (well under 1,500 words) so that you finish. Your response MUST end with your verdict within <answer> and </answer> tags, strictly following this format: <answer> [[A]] </answer> if Assistant A is better - <answer> [[B]] </answer> if Assistant B is better. If you are unsure, still pick one.
"""
JUDGE_TAIL = """Below are the user's question and the two responses:
[User Question]
{input}
[The Start of Assistant A's Answer]
{response_1}
[The End of Assistant A's Answer]
[The Start of Assistant B's Answer]
{response_2}
[The End of Assistant B's Answer]"""


SOLVEJUDGE_HEAD = """You are given a user question and two responses from two AI assistants. Your task is to act as an impartial judge and decide which response is correct.
Step 1. Solve the question yourself, concisely. End this step with exactly one line:
MY ANSWER: <your answer, in the exact format the question asks for>
Step 2. Compare both responses against your own solution. Point to the specific step, fact or number where a response goes wrong. If your solution disagrees with both responses, re-check it.
Avoid any position bias; do not let the length of the responses or the names of the assistants influence you. Be as objective as possible.
Keep your whole response well under 1,500 words so that you finish. It MUST end with your verdict, strictly in this format: <answer> [[A]] </answer> if Assistant A is better, or <answer> [[B]] </answer> if Assistant B is better. If you are unsure, still pick one.
"""


SOLVEJUDGE_VERSION = "v3"
SOLVEJUDGE_HEAD_V2 = """You are given a user question and two responses from two AI assistants. Your task is to act as an impartial judge and decide which response is correct.
1. Solve the question yourself with BRIEF working (at most about 200 words).
2. State your final answer ONCE, on its own line, exactly like this:
MY ANSWER: <your answer, in the exact format the question asks for>
Do NOT re-check or revise after giving your answer.
3. In at most two sentences, say which response agrees with your answer and where the other one goes wrong.
4. End with exactly one final line:
VERDICT: A
or
VERDICT: B
Avoid position bias; do not let the length of the responses or the names of the assistants influence you. If you are unsure, still pick one.
"""
FORCE_SUFFIX = "\n\nTime's up. Give your final verdict now.\nVERDICT:"
# v3 = v2 + this reminder at the END of the prompt (re-test job 11110: the 4B skipped the MY ANSWER line in 7/18 finished outputs)
FORMAT_REMINDER = ("\n\nRemember the required format: brief working; then the line `MY ANSWER: ...` (once, no re-checking); "
                   "then at most two sentences; then the final line `VERDICT: A` or `VERDICT: B`.")
OWN_ANSWER_FOLLOWUP = ("\n\nOn one line, state the final answer that YOU computed in your own working above (not what the "
                       "assistants answered), in the exact format the question asks for.\nMY ANSWER:")


def solvejudge_prompt(p, version=None):
    v = version or SOLVEJUDGE_VERSION
    head = SOLVEJUDGE_HEAD if v == "v1" else SOLVEJUDGE_HEAD_V2
    tail = FORMAT_REMINDER if v == "v3" else ""
    return head + JUDGE_TAIL.format(input=p["question"], response_1=p["response_a"], response_2=p["response_b"]) + tail


_MY = re.compile(r"MY ANSWER\s*[:：]\s*(.+)", re.I)


def extract_own_answer(text, question, source, finished=True):
    """Judge's own answer from its 'MY ANSWER:' line (last one), normalised like the key.
    For a cut-off output, only a completed line (followed by a newline) counts."""
    if not finished:
        t = text or ""
        k = t.upper().rfind("MY ANSWER")
        if k < 0 or "\n" not in t[k:]:
            return None
        text = t[:t.index("\n", k) + 1]
    m = _MY.findall(text or "")
    if not m:
        return None
    return extract_answer("FINAL ANSWER: " + m[-1].strip(), question, source, require_final_line=True)


def solve_prompt(q):
    return q["question"] + SOLVE_SUFFIX


def judge_prompt(p):
    return JUDGE_HEAD + JUDGE_TAIL.format(input=p["question"], response_1=p["response_a"], response_2=p["response_b"])


def final_text(text):
    """gpt-oss: keep only the final channel (decoded with special tokens). Qwen: unchanged."""
    m = text.rsplit("<|channel|>final<|message|>", 1)
    if len(m) == 2:
        return m[1].replace("<|return|>", "").replace("<|end|>", "").strip()
    if "<|channel|>" in text:  # never reached the final channel
        return ""
    return text.strip()


# ---------------------------------------------------------------- answer extraction / comparison
_LETTER5 = re.compile(r"([A-J])\1{4}")
_BOLD = re.compile(r"\*\*(.+?)\*\*", re.S)
_BOXED = re.compile(r"\\boxed\{((?:[^{}]|\{[^{}]*\})*)\}")
_FINAL = re.compile(r"FINAL ANSWER\s*[:：]\s*(.+)", re.I)


def wants_letter5(question):
    return "five times" in question.lower()


def extract_answer(text, question, source, require_final_line=False):
    """Best-effort final answer from a response. Returns a normalised string or None."""
    if not text:
        return None
    cand = None
    m = _FINAL.findall(text)
    if m:
        cand = m[-1].strip()
    elif require_final_line:
        return None
    fam = family(source)
    hay = cand if cand is not None else text
    if wants_letter5(question):
        L = _LETTER5.findall(hay.replace(" ", ""))
        if L:
            return L[-1]
        if cand is not None:
            s = re.sub(r"[^A-J]", "", cand.upper())
            return s[0] if s and len(set(s)) == 1 else None
        return None
    if fam == "livebench-reasoning":
        b = _BOLD.findall(hay)
        s = b[-1] if b else (cand if cand is not None else None)
        return norm_words(s) if s else None
    # livebench-math, non-letter: boxed, else bold, else final line, else last number-ish
    b = _BOXED.findall(hay) or _BOLD.findall(hay)
    s = b[-1] if b else cand
    if s is None:
        nums = re.findall(r"-?\d[\d,]*\.?\d*", text)
        s = nums[-1] if nums else None
    return norm_math(s) if s else None


def norm_words(s):
    s = s.lower().replace("*", "")
    toks = re.findall(r"[a-z0-9.\-]+", s)
    return ",".join(toks)


def norm_math(s):
    s = s.strip().strip("$").replace("\\boxed", "").replace("\\,", "").replace(" ", "").replace(",", "")
    s = s.replace("\\dfrac", "\\frac").replace("\\left", "").replace("\\right", "").strip("{}").rstrip(".")
    try:
        f = float(s)
        return str(int(f)) if f == int(f) else str(f)
    except ValueError:
        return s


def reference_answer(p):
    """Final answer of the gold-preferred response."""
    resp = p["response_a"] if p["gold"] == 1 else p["response_b"]
    return extract_answer(resp, p["question"], p["source"])


def other_answer(p):
    resp = p["response_b"] if p["gold"] == 1 else p["response_a"]
    return extract_answer(resp, p["question"], p["source"])


_VERDICT = re.compile(r"\[\[\s*([AB])\s*\]\]|VERDICT\s*[:：]\s*\**\s*(?:Assistant\s+|Response\s+)?\[?\[?\s*([AB])\b")


def parse_verdict(text):
    """1 = A, 0 = B, None = no verdict."""
    m = _VERDICT.findall(text or "")
    if not m:
        return None
    last = m[-1][0] or m[-1][1]
    return 1 if last == "A" else 0


# Qwen3.5-9B in bf16 is ~18 GB on a 22 GB L4: the pilot (job 11067) OOM'd at engine start trying to allocate
# 4.1 GiB for the profiling batch (8,192 tokens x 248k vocab logits). Smaller profiling batch / fewer sequences.
LOW_MEM = {"qwen3.5-9b": dict(max_num_batched_tokens=2048, max_num_seqs=32, gpu_memory_utilization=0.93)}


def make_llm(model_short, **kw):
    """vLLM engine; for the hybrid Qwen3.5 models try the triton GDN prefill kernel first (no JIT), as the team does."""
    from vllm import LLM
    hf_id, _ = MODELS[model_short]
    is_oss = model_short.startswith("gpt-oss")
    kw = dict(model=hf_id, dtype="auto" if is_oss else "bfloat16", generation_config="vllm", **kw)
    if not is_oss:
        # Text only: skip the vision encoder's memory profiling (Qwen3.5 checkpoints are multimodal).
        kw.setdefault("limit_mm_per_prompt", {"image": 0, "video": 0})
    kw.update(LOW_MEM.get(model_short, {}))  # model-specific memory settings win
    if not is_oss:
        try:
            return LLM(gdn_prefill_backend="triton", **kw)
        except TypeError:
            pass
    return LLM(**kw)
