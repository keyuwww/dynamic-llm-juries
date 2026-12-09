#!/usr/bin/env python3
"""
Fetch only what a two-way logit lens needs: the unembedding rows for " A" and " B" and the final norm.

For each judge model in probe_states_modal.MODELS, read the safetensors header with an HTTP range request, then
download just the final-norm vector and the two output-matrix rows (rows are contiguous in a [vocab, hidden]
tensor). Uses ~/models/<name> when the weights are already on disk. curl is used because the Hugging Face Python
client hangs on this machine.
Output: experiments/judge_confidence/results/lens_weights/<model>.npz (w_a, w_b, norm, eps, norm_offset)
Usage: python experiments/judge_confidence/fetch_lens_weights.py
"""
import json, struct, subprocess
from pathlib import Path

import numpy as np
from tokenizers import Tokenizer

HERE = Path(__file__).resolve().parent
OUT = HERE / "results" / "lens_weights"
MODELS = {"qwen3.5-4b": "Qwen/Qwen3.5-4B", "qwen3.5-9b": "Qwen/Qwen3.5-9B",
          "gpt-oss-20b": "openai/gpt-oss-20b", "gpt-oss-120b": "openai/gpt-oss-120b"}
DT = {"BF16": (2, "bf16"), "F16": (2, np.float16), "F32": (4, np.float32)}


def url(repo, f):
    return f"https://huggingface.co/{repo}/resolve/main/{f}"


def get(repo, f, rng=None, local=None):
    if local and (local / f).exists():
        with open(local / f, "rb") as fh:
            if rng is None:
                return fh.read()
            fh.seek(rng[0])
            return fh.read(rng[1] - rng[0] + 1)
    cmd = ["curl", "-sfL", "--max-time", "300", url(repo, f)] + (["-r", f"{rng[0]}-{rng[1]}"] if rng else [])
    return subprocess.run(cmd, check=True, capture_output=True).stdout


def decode(buf, dtype):
    if dtype == "bf16":
        return (np.frombuffer(buf, np.uint16).astype(np.uint32) << 16).view(np.float32)
    return np.frombuffer(buf, dtype).astype(np.float32)


def tensor(repo, shard, name, rows=None, local=None):
    n = struct.unpack("<Q", get(repo, shard, (0, 7), local))[0]
    head = json.loads(get(repo, shard, (8, 8 + n - 1), local))
    t = head[name]
    size, dt = DT[t["dtype"]]
    base = 8 + n + t["data_offsets"][0]
    if rows is None:
        return decode(get(repo, shard, (base, base + t["data_offsets"][1] - t["data_offsets"][0] - 1), local), dt)
    h = t["shape"][1]
    return [decode(get(repo, shard, (base + r * h * size, base + (r + 1) * h * size - 1), local), dt) for r in rows]


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    for m, repo in MODELS.items():
        local = Path.home() / "models" / repo.split("/")[1]
        local = local if local.exists() else None
        cfg = json.loads(get(repo, "config.json", local=local))
        tc = cfg.get("text_config", cfg)
        idx = json.loads(get(repo, "model.safetensors.index.json", local=local))["weight_map"]
        tok = Tokenizer.from_str(get(repo, "tokenizer.json", local=local).decode())
        ids = [tok.encode(w, add_special_tokens=False).ids[-1] for w in (" A", " B")]
        tied = cfg.get("tie_word_embeddings", tc.get("tie_word_embeddings", False))
        head = next(k for k in idx if (k.endswith("embed_tokens.weight") if tied else k.endswith("lm_head.weight")))
        norm = next(k for k in idx if k.endswith("model.norm.weight") or k.endswith("language_model.norm.weight"))
        w_a, w_b = tensor(repo, idx[head], head, ids, local)
        nv = tensor(repo, idx[norm], norm, None, local)
        # Qwen3.5's final RMSNorm scales by (1 + weight); gpt-oss scales by weight
        off = 1.0 if "qwen" in m else 0.0
        np.savez(OUT / f"{m}.npz", w_a=w_a, w_b=w_b, norm=nv, eps=tc.get("rms_norm_eps", 1e-6), norm_offset=off,
                 ids=np.array(ids))
        print(m, "ids", ids, "head", head, "tied", tied, "hidden", len(nv), flush=True)


if __name__ == "__main__":
    main()
