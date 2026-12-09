#!/usr/bin/env python3
"""
Step 22 of Trust / Read / Think: does the judge know the answer? On the JudgeBench knowledge extension the probe was at
chance. Hypothesis: the probe reads what the judge knows, and on these questions the judge does not know the answer.

Test: ask each judge the multiple-choice question itself (thinking off, one forward pass, same setup as the gut verdict),
read its probability for every option letter, and call the question "known" if the most likely letter is the answer key.
Then, locally, split the Step 21 test results by known / unknown questions: if the hypothesis holds, the probe (and the
gut) should be far better on questions the judge knows.

  modal run experiments/trust_read_think/step22_knows.py::main --model Qwen/Qwen3.5-4B [--limit 5]
  .venv/bin/python experiments/trust_read_think/step22_knows.py analyze
"""
import gzip
import json
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import step1  # noqa: E402  (judge specs, chat messages, Modal image and cache)
from step1 import OUT, SPECS, judge, messages  # noqa: E402

LETTERS = "ABCDEFGHIJ"


def clean_question(q):
    """The bare question and options, without the answer-format instructions written for the answering model."""
    q = re.sub(r"^Answer the following multiple-choice question\.\s*", "", q)
    q = q.split("\nIf you cannot determine")[0].split("\n\nThink step by step")[0]
    return q.strip()


def questions(limit=0):
    """One row per JudgeBench question used in items_jbext.jsonl: id, bench, cleaned prompt, options, answer key."""
    rows = {r["pair_id"]: r for r in (json.loads(l) for l in gzip.open(step1.JB_FILE, "rt"))}
    out, seen = [], set()
    for l in open(OUT / "items_jbext.jsonl"):
        it = json.loads(l)
        if it["group"] in seen:
            continue
        seen.add(it["group"])
        r = rows[it["group"].split("|", 1)[1]]
        q = clean_question(r["question"])
        opts = sorted(set(re.findall(r"^\(([A-J])\)", q, re.M)))
        out.append(dict(group=it["group"], bench=it["bench"], gold=r["gold"], opts="".join(opts),
                        text=q + "\n\nAnswer with the letter of the correct option only."))
    if limit:
        out = [x for b in ("jb_stem", "jb_knowledge", "jb_redux") for x in [y for y in out if y["bench"] == b][:limit]]
    return out


def knows_remote(texts: list, opts: list, model_name: str) -> list:
    """Thinking off: P(letter) over each question's options at the answer position."""
    import torch
    from transformers import AutoModelForCausalLM, AutoModelForImageTextToText, AutoTokenizer
    spec = SPECS[judge(model_name)]
    tok = AutoTokenizer.from_pretrained(model_name)
    cls = AutoModelForImageTextToText if spec["cls"] == "image" else AutoModelForCausalLM
    if ":" in spec["gpu"]:        # several GPUs: spread the layers over them
        model = cls.from_pretrained(model_name, dtype=torch.bfloat16, device_map="auto").eval()
    else:
        model = cls.from_pretrained(model_name, dtype=torch.bfloat16).to("cuda").eval()
    suffix = spec["gut_suffix"].replace("VERDICT:", "Answer: (")
    ids_of = {L: sorted({tok.encode(L, add_special_tokens=False)[0], tok.encode(" " + L, add_special_tokens=False)[0]})
              for L in LETTERS}
    out = []
    for text, op in zip(texts, opts):
        prompt = tok.apply_chat_template(messages(spec, text, "gut"), tokenize=False, add_generation_prompt=True,
                                         **spec["gut_kw"]) + suffix
        ids = tok(prompt, add_special_tokens=False)["input_ids"]
        with torch.no_grad():
            lp = torch.log_softmax(model(input_ids=torch.tensor([ids], device="cuda"), logits_to_keep=1).logits[0, -1].float(), -1)
        s = torch.stack([torch.logsumexp(lp[ids_of[L]], 0) for L in op])
        mass = float(s.exp().sum())
        p = torch.softmax(s, 0).tolist()
        out.append(dict(probs=dict(zip(op, p)), mass=mass))
    return out


def knows_vllm_remote(texts: list, opts: list, model_name: str, n_gpu: int) -> list:
    """The same test with vLLM (tensor parallel over n_gpu GPUs): for large judges, where transformers loads too slowly.
    Letter probabilities come from the top-20 next-token log-probs (the answer letters are always among them)."""
    import math
    from vllm import LLM, SamplingParams
    spec = SPECS[judge(model_name)]
    llm = LLM(model=model_name, **spec["llm_kw"], dtype="bfloat16", tensor_parallel_size=n_gpu, max_model_len=6144,
              gpu_memory_utilization=0.9, enforce_eager=True, seed=0)
    tok = llm.get_tokenizer()
    suffix = spec["gut_suffix"].replace("VERDICT:", "Answer: (")
    ids_of = {L: sorted({tok.encode(L, add_special_tokens=False)[0], tok.encode(" " + L, add_special_tokens=False)[0]})
              for L in LETTERS}
    prompts = [dict(prompt_token_ids=tok(tok.apply_chat_template(messages(spec, t, "gut"), tokenize=False,
                    add_generation_prompt=True, **spec["gut_kw"]) + suffix, add_special_tokens=False)["input_ids"])
               for t in texts]
    outs = llm.generate(prompts, SamplingParams(max_tokens=1, temperature=0.0, logprobs=20))
    res = []
    for o, op in zip(outs, opts):
        lp = o.outputs[0].logprobs[0]
        s = [sum(math.exp(lp[i].logprob) for i in ids_of[L] if i in lp) for L in op]
        mass = sum(s)
        res.append(dict(probs={L: v / mass if mass else 0.0 for L, v in zip(op, s)}, mass=mass))
    return res


def download_remote(model_name: str):
    """Fill the shared Hugging Face cache on a CPU container, so the GPUs do not wait for a large download."""
    from huggingface_hub import snapshot_download
    print(snapshot_download(model_name), flush=True)
    step1.hf_cache.commit()


def download(model: str):
    download_fn.remote(model)


def main(model: str = step1.MODEL, limit: int = 0):
    qs = questions(limit)
    print(f"{len(qs)} questions -> Modal ({model})", flush=True)
    gpu = SPECS[judge(model)]["gpu"]
    args = ([q["text"] for q in qs], [q["opts"] for q in qs], model)
    if ":" in gpu:      # multi-GPU judge: vLLM, tensor parallel
        res = knows_vllm_fn.with_options(gpu=gpu).remote(*args, int(gpu.split(":")[1]))
    else:
        res = knows_fn.with_options(gpu=gpu).remote(*args)
    dest = OUT / judge(model) / f"{'smoke_' if limit else ''}jb_knows.jsonl"
    dest.parent.mkdir(parents=True, exist_ok=True)
    with open(dest, "w") as fh:
        for q, r in zip(qs, res):
            pick = max(r["probs"], key=r["probs"].get)
            fh.write(json.dumps(dict(group=q["group"], bench=q["bench"], gold=q["gold"], pick=pick, knows=pick == q["gold"],
                                     p_gold=r["probs"].get(q["gold"], 0.0), mass=r["mass"])) + "\n")
    rows = [json.loads(l) for l in open(dest)]
    for b in ("jb_stem", "jb_knowledge", "jb_redux"):
        rr = [r for r in rows if r["bench"] == b]
        if rr:
            print(f"{b:13s} knows {sum(r['knows'] for r in rr) / len(rr):.2f}  letter mass {min(r['mass'] for r in rr):.2f}"
                  f"-{max(r['mass'] for r in rr):.2f}  (n={len(rr)})", flush=True)
    print("saved", dest)


def analyze():
    """Split Step 21's per-item test results (probe alone, gut alone, policy at 20%) by known / unknown questions."""
    import numpy as np
    out = {}
    for j in ("qwen3.5-4b", "gpt-oss-20b", "nvidia-nemotron-nano-9b-v2"):
        kn = {r["group"]: r["knows"] for r in (json.loads(l) for l in open(OUT / j / "jb_knows.jsonl"))}
        A = np.load(HERE / "results" / j / "step21_cost_jbext_items.npz", allow_pickle=True)
        out[j] = {}
        for b in ("jb_stem", "jb_knowledge", "jb_redux"):
            g = A[f"{b}|group"]
            k = np.array([kn[x] for x in g])
            res = dict(knows=float(np.mean([kn[x] for x in set(g)])))
            for name, (pol, qi) in dict(probe=("probe_think", 0), gut=("gut_think", 0), policy=("cascade_cal", 4),
                                        think=("cascade_cal", 20)).items():
                c = A[f"{b}|{pol}"][qi]
                res[name] = {"known": float(np.nanmean(c[k])), "unknown": float(np.nanmean(c[~k]))}
            out[j][b] = res
            print(f"{j:27s} {b:13s} knows {res['knows']:.2f} | probe known {res['probe']['known']:.3f} unknown "
                  f"{res['probe']['unknown']:.3f} | gut {res['gut']['known']:.3f} / {res['gut']['unknown']:.3f} | think "
                  f"{res['think']['known']:.3f} / {res['think']['unknown']:.3f}")
    (HERE / "results" / "step22_knows.json").write_text(json.dumps(out, indent=1))


if step1.modal is not None:
    app = step1.modal.App("trust-read-think-step22")
    knows_fn = app.function(image=step1.hf_image.add_local_python_source("step1"), gpu=["L40S", "A100-40GB"], timeout=3600,
                            volumes={"/root/.cache/huggingface": step1.hf_cache})(knows_remote)
    knows_vllm_fn = app.function(image=step1.vllm_image.add_local_python_source("step1"), gpu="H100:4", timeout=3600,
                                 volumes={"/root/.cache/huggingface": step1.hf_cache})(knows_vllm_remote)
    download_fn = app.function(image=step1.hf_image.add_local_python_source("step1"), cpu=4, memory=16384, timeout=4 * 3600,
                               volumes={"/root/.cache/huggingface": step1.hf_cache})(download_remote)
    main = app.local_entrypoint()(main)
    download = app.local_entrypoint()(download)

if __name__ == "__main__" and len(sys.argv) > 1 and sys.argv[1] == "analyze":
    analyze()
