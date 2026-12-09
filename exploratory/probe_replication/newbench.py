#!/usr/bin/env python
"""Belief rule on three new benchmarks with a single right answer: FinQA (dreamerdeo/finqa, test), BBEH (BBEH/bbeh), OlympiadBench
(Hothan/OlympiadBench, OE_TO_maths_en_COMP, single numerical/expression answer). Greedy judges, thinking off.
  --stage cands  : N questions per benchmark (seed 0). Candidate answers from 2 models that are NOT the judges (Qwen2.5-7B-Instruct,
                   Phi-3.5-mini-instruct), 2 samples each at temperature 0.7 -> 4 candidates per question. Label = candidate's final answer
                   matches the known answer (match() below). Writes <out>/items.json.
  --stage judge  : the judge grades every candidate (single-response prompt, as BFF/PPE; verdict-word probability saved) and, unless
                   --no-solve, answers each question once ('FINAL ANSWER: ...'). Writes <out>/<model>__grades.jsonl, <model>__solves.jsonl.
Matching (labels and own-vs-candidate): numbers equal within 1% relative (also x100 / /100 for percent vs fraction); otherwise normalised
string equality (lower case, no spaces/$/\\boxed/trailing punctuation)."""
import argparse, json, math, os, re
import numpy as np
from prompts import SINGLE_HEAD, SINGLE_TAIL
from generate_judge import parse
TASK = ("The conversation is a question with a single correct final answer. The final response is correct if its final answer is correct; "
        "the quality of the explanation does not matter, but a wrong or missing final answer makes it incorrect.")
ASK = "\n\nThink step by step, then end with one line of the form 'FINAL ANSWER: <your answer>'."
CAND_MODELS = ["Qwen/Qwen2.5-7B-Instruct", "openai/gpt-oss-20b"]   # a weaker and a stronger model, so candidates are a mix of right and wrong


def norm(s):
    if s is None: return None
    s = str(s).strip(); m = re.findall(r"\\boxed\{(.*)\}", s); s = m[-1] if m else s
    for a, b in [("\\left", ""), ("\\right", ""), ("\\!", ""), ("dfrac", "frac"), ("tfrac", "frac"), ("$", ""), ("\\%", "%"), ("^\\circ", ""), ("^{\\circ}", ""), ("**", "")]: s = s.replace(a, b)
    return re.sub(r"\s+", "", s).rstrip(".").lower()


def num(s):
    if s is None: return None
    t = norm(s).replace(",", "").replace("%", "")
    m = re.fullmatch(r"-?(\d+(\.\d*)?|\.\d+)(e-?\d+)?", t)
    if m: return float(t)
    m = re.fullmatch(r"\\frac\{(-?\d+)\}\{(-?\d+)\}", t)
    return float(m.group(1)) / float(m.group(2)) if m and float(m.group(2)) != 0 else None


def first_num(s):
    m = re.search(r"-?\d[\d,]*\.?\d*|-?\.\d+", str(s)); return m.group(0) if m else None


def match(a, b):
    if a is None or b is None: return None
    x, y = num(a), num(b)
    if y is not None and x is None and first_num(a) is not None: x = num(first_num(a))      # gold is a number: compare the first number in the answer
    if x is not None and y is not None:
        gs = norm(b).replace(",", "").replace("%", ""); dec = len(gs.split(".")[1]) if "." in gs else 0                   # gold may be rounded
        close = lambda p, q: abs(p - q) <= max(0.01 * abs(q), 0.5 * 10 ** -dec + 1e-12) or (abs(q) < 1e-9 and abs(p) < 1e-6)
        return close(x, y) or close(x * 100, y) or close(x, y * 100)
    return norm(a) == norm(b)


def final(t): return (re.findall(r"FINAL ANSWER:\s*(.+)", t or "", flags=re.I) or [None])[-1]


def visible(t):
    """gpt-oss writes its reasoning channel first; keep only the final channel as the candidate response"""
    return t.split("assistantfinal", 1)[1] if "assistantfinal" in t else t


def questions(n):
    from datasets import load_dataset
    out = []
    d = load_dataset("parquet", data_files="https://huggingface.co/datasets/dreamerdeo/finqa/resolve/refs%2Fconvert%2Fparquet/default/test/0000.parquet", split="train"); rng = np.random.default_rng(0)   # the repo's loading script is unsupported; use its parquet conversion
    for r in rng.permutation(len(d))[:n]:
        x = d[int(r)]; tab = "\n".join(" | ".join(c for c in row) for row in x["table"])
        ctx = " ".join(x["pre_text"])[-3000:] + "\n\n[Table]\n" + tab + "\n\n" + " ".join(x["post_text"])[:2000]
        out.append(dict(bench="finqa", qid=f"finqa-{x['id']}", question=f"{ctx}\n\nQuestion: {x['question']}", gold=str(x["answer"])))
    d = load_dataset("BBEH/bbeh", split="train"); rng = np.random.default_rng(0); idx = rng.permutation(len(d))
    tasks = {}; [tasks.setdefault(d[int(i)]["task"], []).append(int(i)) for i in idx]
    pick, k = [], 0
    while len(pick) < n:                                     # round-robin over the tasks
        for t in sorted(tasks):
            if k < len(tasks[t]) and len(pick) < n: pick.append(tasks[t][k])
        k += 1
    for i in pick:
        x = d[i]; out.append(dict(bench="bbeh", qid=f"bbeh-{i}", question=x["input"][-8000:], gold=str(x["target"])))
    d = load_dataset("Hothan/OlympiadBench", "OE_TO_maths_en_COMP", split="train"); rng = np.random.default_rng(0)
    ok = [i for i in range(len(d)) if not d[i]["is_multiple_answer"] and d[i]["answer_type"] in ("Numerical", "Expression")]
    for i in [ok[j] for j in rng.permutation(len(ok))[:n]]:
        x = d[i]; out.append(dict(bench="olympiad", qid=f"oly-{x['id']}", question=x["question"], gold=str(x["final_answer"][0])))
    return out


def make_llm(model, tp=1):
    from vllm import LLM
    kw = dict(model=model, trust_remote_code=True, dtype="bfloat16", max_model_len=16384, gpu_memory_utilization=0.9, enable_prefix_caching=True, seed=0, generation_config="vllm", tensor_parallel_size=tp)
    try: return LLM(gdn_prefill_backend="triton", **kw)
    except TypeError: return LLM(**kw)


def templ(tok, t):
    try: return tok.apply_chat_template([dict(role="user", content=t)], tokenize=False, add_generation_prompt=True, enable_thinking=False)
    except TypeError: return tok.apply_chat_template([dict(role="user", content=t)], tokenize=False, add_generation_prompt=True)


def verdict_prob(tok, ids, lps):
    tail0 = max(0, len(ids) - 120); pieces = [tok.decode([t]) for t in ids[tail0:]]; s = "".join(pieces)
    m = list(re.finditer(r"<answer>\s*(INCORRECT|CORRECT)", s, flags=re.I))
    if not m or lps is None: return None
    pos = m[-1].start(1); acc = 0
    for i, p in enumerate(pieces):
        if acc + len(p) > pos: return math.exp(lps[tail0 + i][ids[tail0 + i]].logprob)
        acc += len(p)
    return None


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--stage", choices=["cands", "judge"], required=True); ap.add_argument("--model"); ap.add_argument("--n", type=int, default=300)
    ap.add_argument("--benches", default="finqa,bbeh,olympiad"); ap.add_argument("--limit", type=int, default=0); ap.add_argument("--no-solve", action="store_true"); ap.add_argument("--out", required=True); a = ap.parse_args()
    from vllm import SamplingParams
    import gc, torch
    os.makedirs(a.out, exist_ok=True)
    if a.stage == "cands":
        BL = a.benches.split(","); Q = [q for q in questions(a.n) if q["bench"] in BL]; Q = [q for b in BL for q in [x for x in Q if x["bench"] == b][:a.limit or None]]
        items = []
        for cm in CAND_MODELS:
            llm = make_llm(cm); tok = llm.get_tokenizer()
            outs = llm.generate([templ(tok, q["question"] + ASK) for q in Q], SamplingParams(n=2, temperature=0.7, top_p=0.95, max_tokens=6144, seed=0))
            for q, o in zip(Q, outs):
                for s, c in enumerate(o.outputs):
                    txt = visible(c.text); fa = final(txt); items.append(dict(item_id=f"{q['qid']}-{cm.split('/')[-1]}-s{s}", qid=q["qid"], bench=q["bench"], question=q["question"],
                                                         response=txt, cand=fa, gold=q["gold"], label=int(bool(match(fa, q["gold"])))))
            del llm; gc.collect(); torch.cuda.empty_cache()
        json.dump(items, open(os.path.join(a.out, "items.json"), "w"))
        for b in BL:
            L = [x["label"] for x in items if x["bench"] == b]; print(f"{b}: {len(L)} candidates, {np.mean(L) * 100:.0f}% correct, {np.mean([x['cand'] is not None for x in items if x['bench'] == b]) * 100:.0f}% with a final answer", flush=True)
        return
    items = json.load(open(os.path.join(a.out, "items.json")))
    if a.limit: items = [x for b in ["finqa", "bbeh", "olympiad"] for x in [y for y in items if y["bench"] == b][:a.limit]]
    llm = make_llm(a.model); tok = llm.get_tokenizer(); tag = a.model.split("/")[-1]
    def clip(t, n): ids = tok(t, add_special_tokens=False)["input_ids"]; return t if len(ids) <= n else tok.decode(ids[-n:])
    outs = llm.generate([templ(tok, SINGLE_HEAD.format(task=TASK) + SINGLE_TAIL.format(input=clip(x["question"], 4000), response=clip(x["response"], 4000))) for x in items],
                        SamplingParams(temperature=0.0, max_tokens=4096, seed=0, logprobs=1))
    with open(os.path.join(a.out, f"{tag}__grades.jsonl"), "w") as f:
        for x, o in zip(items, outs):
            c = o.outputs[0]; v, _ = parse(c.text, "bff", "uncertainty")
            f.write(json.dumps(dict(item_id=x["item_id"], qid=x["qid"], bench=x["bench"], label=x["label"], cand=x["cand"], verdict=v,
                                    verdict_prob=verdict_prob(tok, list(c.token_ids), c.logprobs), finish=c.finish_reason)) + "\n")
    print(f"{tag} grades: {len(items)}, parsed {np.mean([parse(o.outputs[0].text, 'bff', 'uncertainty')[0] is not None for o in outs]):.3f}", flush=True)
    if not a.no_solve:
        qs = {x["qid"]: x for x in items}; ql = list(qs)
        so = llm.generate([templ(tok, clip(qs[q]["question"], 6000) + ASK) for q in ql], SamplingParams(temperature=0.0, max_tokens=3072, seed=0))
        with open(os.path.join(a.out, f"{tag}__solves.jsonl"), "w") as f:
            for q, o in zip(ql, so): f.write(json.dumps(dict(qid=q, bench=qs[q]["bench"], final=final(o.outputs[0].text), finish=o.outputs[0].finish_reason)) + "\n")
        print(f"{tag} solves: {len(ql)}, with a final answer {np.mean([final(o.outputs[0].text) is not None for o in so]):.3f}", flush=True)


if __name__ == "__main__":
    main()
