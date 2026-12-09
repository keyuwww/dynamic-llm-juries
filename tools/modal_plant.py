"""
BRIEF46 X3 plant: LoRA rank 8 on gpt-oss-20b, trained and served on Modal (Tinker is disabled). Built by INF, Nov 29, 2026.
J09's recipe ported: rank 8, alpha 32, attention plus MLP (here the fused expert weights, via PEFT `target_parameters`), no unembed,
Adam lr 3e-4 (beta 0.9, 0.95, eps 1e-8), batch 32. Loss on the completion tokens only.

    modal deploy tools/modal_plant.py                 # app `juries-plant`: train (H100) and serve (H100, vLLM + LoRA adapters)
    from tools.modal_plant import train_remote, register
    log = train_remote("x3p-judge", rows, epochs=3, evals=evals)    # blocks; adapters saved per epoch as x3p-judge-e1, -e2, -e3
    register()                                                    # adds every adapter name to tools/modal_serve_urls.json
    # then read with the normal client: tools.tinker_llm.sample_raw / verdict_margin("openai/gpt-oss-20b-plant-x3p-judge-e1", ...)

rows:  [{"key", "prompt", "completion"}]. `prompt` is fully rendered text (kit `K.prompt("oss20", item, "gut")` for the judge format,
       or "" for the raw-row format, in which case every completion token after the first is trained).
evals: [{"key", "prompt", "pos", "neg"}]. Margin = log P(neg) - log P(pos) at the end of the prompt (kit sign), base and every epoch.
Served names: "openai/gpt-oss-20b-plant-base" (the base, same server) and "openai/gpt-oss-20b-plant-<adapter>". The server reads the
adapter list at startup, so stop its container after training new adapters (`modal app stop juries-plant` when nothing is running).
"""
import json, os, subprocess, time
import modal

app = modal.App("juries-plant")
# identical definition to tools/modal_serve.py, so Modal reuses the cached image (vLLM 0.34.0, torch 2.14.0, transformers 5.22.2)
image = (modal.Image.debian_slim(python_version="3.12")
         .pip_install("vllm", "huggingface_hub[hf_transfer]")
         .env({"HF_HUB_ENABLE_HF_TRANSFER": "1", "VLLM_USE_V1": "1"}))
timage = image.pip_install("peft==0.22.0", "accelerate==1.16.0")
weights = modal.Volume.from_name("hf-weights", create_if_missing=True)
vcache = modal.Volume.from_name("vllm-cache", create_if_missing=True)
plant = modal.Volume.from_name("juries-plant", create_if_missing=True)
VOLS = {"/root/.cache/huggingface": weights, "/root/.cache/vllm": vcache, "/plant": plant}
BASE, PREFIX = "openai/gpt-oss-20b", "openai/gpt-oss-20b-plant-"
LORA = dict(r=8, lora_alpha=32, lora_dropout=0.0)
TRAIN = dict(lr=3e-4, beta1=0.9, beta2=0.95, eps=1e-8, batch=32)
TARGETS = {"attn": (["q_proj", "k_proj", "v_proj", "o_proj"], []),
           "attn+mlp": (["q_proj", "k_proj", "v_proj", "o_proj"], ["mlp.experts.gate_up_proj", "mlp.experts.down_proj"])}
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def _load(attn=None):
    import torch
    from transformers import AutoModelForCausalLM, AutoTokenizer, Mxfp4Config
    tok = AutoTokenizer.from_pretrained(BASE)
    kw = {"attn_implementation": attn} if attn else {}   # X3P (Nov 30): "flex_attention" for long rows; eager needs L^2 per head
    model = AutoModelForCausalLM.from_pretrained(BASE, dtype=torch.bfloat16, device_map="cuda",
                                                 quantization_config=Mxfp4Config(dequantize=True), **kw)
    model.config.use_cache = False
    return tok, model


def _margins(model, tok, evals, max_tokens=24000, bucket=0):
    """Kit-sign verdict margin log P(neg) - log P(pos) after each prompt (fp32 log-softmax at the last prompt position)."""
    import torch
    if not evals: return {}
    enc = [tok.encode(e["prompt"], add_special_tokens=False) for e in evals]
    ids = [(tok.encode(e["pos"], add_special_tokens=False), tok.encode(e["neg"], add_special_tokens=False)) for e in evals]
    assert all(len(a) == 1 and len(b) == 1 for a, b in ids), "pos and neg must be single tokens"
    order = sorted(range(len(evals)), key=lambda i: len(enc[i])); out = {}; model.eval()
    i = 0
    with torch.no_grad():
        while i < len(order):
            L = len(enc[order[i]]); grp = [order[i]]; i += 1
            while not bucket and i < len(order) and (len(grp) + 1) * len(enc[order[i]]) <= max_tokens: grp.append(order[i]); i += 1
            L = max(len(enc[g]) for g in grp)
            if bucket: L = -(-L // bucket) * bucket   # X3P: one row, length padded to a bucket (few flex-attention shapes)
            x = torch.full((len(grp), L), tok.pad_token_id or 0, dtype=torch.long); m = torch.zeros((len(grp), L), dtype=torch.long)
            for r, g in enumerate(grp): x[r, L - len(enc[g]):] = torch.tensor(enc[g]); m[r, L - len(enc[g]):] = 1   # left pad
            pos = (m.cumsum(1) - 1).clamp(min=0)
            lg = model(input_ids=x.cuda(), attention_mask=m.cuda(), position_ids=pos.cuda(), logits_to_keep=1).logits[:, -1].float()
            lp = torch.log_softmax(lg, -1).cpu()
            for r, g in enumerate(grp):
                a, b = ids[g][0][0], ids[g][1][0]
                out[evals[g]["key"]] = dict(margin=float(lp[r, b] - lp[r, a]), lp_pos=float(lp[r, a]), lp_neg=float(lp[r, b]),
                                            top=tok.decode([int(lp[r].argmax())]))
    return out


@app.function(image=timage, gpu="H100", volumes=VOLS, timeout=3 * 3600, memory=65536)
def train(run: str, rows: list, epochs: int = 3, targets: str = "attn+mlp", seed: int = 0, data_seed: int = 0, evals: list = None,
          batch: int = TRAIN["batch"], lr: float = TRAIN["lr"], micro_tokens: int = 12000, eval_epochs: list = None,
          attn: str = None, ce_chunk: int = 0, bucket: int = 0) -> dict:
    """Train one LoRA, save the adapter after every epoch as /plant/adapters/<run>-e<k>, and read `evals` on the base (epoch 0) and
    after each epoch in `eval_epochs` (default all). Returns the log (also saved as /plant/logs/<run>.json)."""
    os.environ["HF_HUB_OFFLINE"] = "1"
    import numpy as np, torch
    from peft import LoraConfig, get_peft_model
    t0 = time.time(); log = dict(run=run, targets=targets, lora=LORA, train=dict(TRAIN, lr=lr, batch=batch), epochs=epochs, seed=seed,
                                 data_seed=data_seed, n_rows=len(rows), steps=[], evals={}, times={})
    if bucket:   # X3P: flex attention recompiles per shape; past the default limit dynamo falls back to dense math attention (OOM)
        import torch._dynamo
        torch._dynamo.config.cache_size_limit = 512
        if hasattr(torch._dynamo.config, "recompile_limit"): torch._dynamo.config.recompile_limit = 512
        if hasattr(torch._dynamo.config, "accumulated_cache_size_limit"): torch._dynamo.config.accumulated_cache_size_limit = 4096
    tok, model = _load(attn); log["times"]["load"] = round(time.time() - t0, 1); log["attn"] = attn; log["ce_chunk"] = ce_chunk
    eval_epochs = list(range(1, epochs + 1)) if eval_epochs is None else eval_epochs
    tm, tp = TARGETS[targets]
    torch.manual_seed(seed)
    model = get_peft_model(model, LoraConfig(**LORA, target_modules=tm, target_parameters=tp or None, bias="none", task_type="CAUSAL_LM"))
    log["trainable"] = int(sum(p.numel() for p in model.parameters() if p.requires_grad))
    model.gradient_checkpointing_enable(gradient_checkpointing_kwargs={"use_reentrant": False}); model.enable_input_require_grads()
    if evals: t1 = time.time(); log["evals"]["e0"] = _margins(model, tok, evals, bucket=bucket); log["times"]["eval_e0"] = round(time.time() - t1, 1)
    data = []
    for r in rows:
        p = tok.encode(r["prompt"], add_special_tokens=False) if r["prompt"] else []
        c = tok.encode(r["completion"], add_special_tokens=False)
        lab = [-100] * len(p) + c
        if not p: lab[0] = -100
        data.append((p + c, lab, r["key"]))
    log["tokens"] = dict(total=int(sum(len(d[0]) for d in data)), trained=int(sum(sum(l != -100 for l in d[1]) for d in data)),
                         max_len=int(max(len(d[0]) for d in data)))
    opt = torch.optim.AdamW([p for p in model.parameters() if p.requires_grad], lr=lr, betas=(TRAIN["beta1"], TRAIN["beta2"]),
                            eps=TRAIN["eps"], weight_decay=0.0)
    pad = tok.pad_token_id or 0; step = 0
    for e in range(epochs):
        model.train(); te = time.time()
        perm = np.random.default_rng(data_seed + e).permutation(len(data)).tolist()   # J09 schedule(): seed + epoch
        for b in range(0, len(perm), batch):
            bi = perm[b:b + batch]; ntr = sum(sum(l != -100 for l in data[i][1]) for i in bi)
            bi_sorted = sorted(bi, key=lambda i: len(data[i][0])); mbs, cur = [], []
            for i in bi_sorted:
                if cur and (bucket or (len(cur) + 1) * len(data[i][0]) > micro_tokens): mbs.append(cur); cur = []
                cur.append(i)
            mbs.append(cur); tot = 0.0; vtot = 0.0
            for mb in mbs:   # left pad, so trained tokens sit at the end and only their logits are computed
                L = max(len(data[i][0]) for i in mb)
                if bucket: L = -(-L // bucket) * bucket
                K = max(len(data[i][1]) - next(j for j, l in enumerate(data[i][1]) if l != -100) for i in mb)
                x = torch.full((len(mb), L), pad, dtype=torch.long); y = torch.full((len(mb), L), -100, dtype=torch.long)
                m = torch.zeros((len(mb), L), dtype=torch.long)
                for r, i in enumerate(mb):
                    n = len(data[i][0]); x[r, L - n:] = torch.tensor(data[i][0]); y[r, L - n:] = torch.tensor(data[i][1]); m[r, L - n:] = 1
                pos = (m.cumsum(1) - 1).clamp(min=0)
                tgt = y[:, L - K:].cuda()
                if ce_chunk and K > ce_chunk:   # X3P: long completions, lm_head + CE per chunk under checkpoint (same sum)
                    from torch.utils.checkpoint import checkpoint
                    inner = model.get_base_model()
                    h = inner.model(input_ids=x.cuda(), attention_mask=m.cuda(), position_ids=pos.cuda()).last_hidden_state[:, L - K - 1:-1]
                    ce = lambda hc, tc: torch.nn.functional.cross_entropy(inner.lm_head(hc).float().reshape(-1, inner.config.vocab_size),
                                                                          tc.reshape(-1), ignore_index=-100, reduction="sum")
                    loss = sum(checkpoint(ce, h[:, s:s + ce_chunk], tgt[:, s:s + ce_chunk], use_reentrant=False) for s in range(0, K, ce_chunk))
                    (loss / ntr).backward(); tot += float(loss); del h, loss
                else:
                    lg = model(input_ids=x.cuda(), attention_mask=m.cuda(), position_ids=pos.cuda(), logits_to_keep=K + 1).logits[:, :-1].float()
                    loss = torch.nn.functional.cross_entropy(lg.reshape(-1, lg.shape[-1]), tgt.reshape(-1), ignore_index=-100, reduction="sum")
                    (loss / ntr).backward(); tot += float(loss)
                    del lg, loss
            opt.step(); opt.zero_grad(set_to_none=True)
            log["steps"].append(dict(step=step, epoch=e + 1, n=len(bi), n_tok=int(ntr), ce=tot / ntr)); step += 1
        name = f"{run}-e{e + 1}"; model.save_pretrained(f"/plant/adapters/{name}")
        json.dump(dict(run=run, epoch=e + 1, targets=targets, keys=[d[2] for d in data]), open(f"/plant/adapters/{name}/plant_meta.json", "w"))
        log["times"][f"train_e{e + 1}"] = round(time.time() - te, 1)
        if evals and (e + 1) in eval_epochs:
            t1 = time.time(); log["evals"][f"e{e + 1}"] = _margins(model, tok, evals, bucket=bucket); log["times"][f"eval_e{e + 1}"] = round(time.time() - t1, 1)
        os.makedirs("/plant/logs", exist_ok=True); json.dump(log, open(f"/plant/logs/{run}.json", "w")); plant.commit()
    log["times"]["total"] = round(time.time() - t0, 1); log["peak_mem_gb"] = round(torch.cuda.max_memory_allocated() / 2 ** 30, 1)
    json.dump(log, open(f"/plant/logs/{run}.json", "w")); plant.commit()
    return log


def _adapters():
    d = "/plant/adapters"
    return sorted(a for a in (os.listdir(d) if os.path.isdir(d) else []) if os.path.exists(f"{d}/{a}/adapter_config.json"))


@app.function(image=image, gpu="H100", volumes=VOLS, scaledown_window=300, timeout=24 * 3600, max_containers=1)
@modal.concurrent(max_inputs=256)
@modal.web_server(port=8000, startup_timeout=30 * 60)
def serve():
    """Base gpt-oss-20b (MXFP4, as in juries-serve) with every saved adapter loaded as a LoRA module (read once at startup)."""
    mods = []
    for a in _adapters():
        cfg = json.load(open(f"/plant/adapters/{a}/adapter_config.json"))
        mods.append(json.dumps(dict(name=PREFIX + a, path=f"/plant/adapters/{a}", base_model_name=PREFIX + "base",
                                    is_3d_lora_weight=bool(cfg.get("target_parameters")))))
    lm = " ".join(f"'{m}'" for m in mods)
    cmd = (f"HF_HUB_OFFLINE=1 vllm serve {BASE} --served-model-name {PREFIX}base --host 0.0.0.0 --port 8000 --max-model-len 32768 "
           f"--gpu-memory-utilization 0.92 --max-num-seqs 128 --disable-log-requests --enable-lora --max-lora-rank 8 --max-loras 4 "
           f"--max-cpu-loras {max(4, len(mods))} " + (f"--lora-modules {lm}" if mods else ""))
    print("plant serve:", len(mods), "adapters:", [json.loads(m)["name"] for m in mods], flush=True)
    subprocess.Popen(cmd, shell=True)


@app.function(image=image, volumes={"/plant": plant}, cpu=1, memory=1024, timeout=300)
def list_adapters():
    return _adapters()


# ------------------------------------------------------------------------------------------- local helpers (no GPU)
def train_remote(run, rows, **kw):
    """Call the deployed trainer and block until it returns (run it from a nohup'd script: a training call takes 10 to 40 minutes)."""
    return modal.Function.from_name("juries-plant", "train").remote(run, rows, **kw)


def url():
    return modal.Function.from_name("juries-plant", "serve").get_web_url()


def register():
    """Add the plant base and every saved adapter to tools/modal_serve_urls.json (other entries untouched). Returns the names."""
    names = [PREFIX + "base"] + [PREFIX + a for a in modal.Function.from_name("juries-plant", "list_adapters").remote()]
    p = os.path.join(ROOT, "tools", "modal_serve_urls.json"); u = json.load(open(p)); w = url()
    for n in names: u[n] = w
    tmp = p + ".tmp"; json.dump(u, open(tmp, "w"), indent=1); os.replace(tmp, p)
    return names
