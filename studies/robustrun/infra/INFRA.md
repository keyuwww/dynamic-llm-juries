# INFRA: Modal plant, Nemotron generator and frontier clients (BRIEF46 item 5)

Nov 30, 2026. Agent INF, team RB. **Spent: Modal $1.04 real (billing report), proxy $0.046 on RBX4P.** Both Modal smokes are under
their $3 caps and the proxy checks are under $1. All three paths work. Work files are in `infra/work/`.

**TLDR:** gpt-oss-20b LoRA rank 8 trains and serves on Modal, so the X3 plant stays on gpt-oss-20b (no Qwen3-8B fallback). Nemotron 3
Nano 30B serves on Modal as `juries-serve::nemo3`. The proxy clients (`tools/frontier.py`) reach Terra, Sonnet 5.5, Opus 5.5 and Gemini 4
Neon, and the ledger sees every call. Four findings need FRZ or the X4 runner before any test read:

1. **Claude fails the 20-token gut gate on correct format.** "VERDICT: INCORRECT\nP: 0.99" bills 21 output tokens on Sonnet and Opus,
   so the gate as written drops every pointwise INCORRECT read. That exclusion depends on the verdict.
2. **Terra's verdict logprob moves between calls.** On 12 close items, 3 of 12 fresh draws flipped the verdict, each at P ≥ 0.73.
3. **The proxy caches byte-identical requests.** Noise-floor and repeat reads must pass `sample=i`.
4. **Trainer and server read different precisions.** The plant trainer uses dequantized BF16 and the server uses MXFP4. Read gate 1
   and r on the served path.

## 1. X3 plant: gpt-oss-20b LoRA on Modal (`tools/modal_plant.py`, app `juries-plant`)

**Recipe:** J09's, ported. LoRA rank 8, alpha 32, no dropout, on attention (`q_proj`, `k_proj`, `v_proj`, `o_proj`) plus the fused MoE
expert weights (`mlp.experts.gate_up_proj`, `mlp.experts.down_proj`, through PEFT `target_parameters`), no unembed. AdamW lr 3e-4,
betas 0.9 and 0.95, eps 1e-8, no weight decay, batch 32, J09's per-epoch shuffle (seed + epoch). The loss covers completion tokens
only. Trainable parameters: 92.5M.

**Stack:** vLLM 0.34.0, torch 2.14.0, transformers 5.22.2, peft 0.22.0 (the `juries-serve` image plus peft). Weights come from the
`hf-weights` volume, and adapters and logs go to the `juries-plant` volume.

**How to call** (from ROOT after `source env.sh`; the app is deployed):

```python
from tools import modal_plant as MP, tinker_llm as T
# rows: [{"key", "prompt", "completion"}]; prompt = K.prompt("oss20", item, "gut") for judge format, "" for raw-row format
# evals: [{"key", "prompt", "pos", "neg"}] (single-token pos/neg); margins on the base (e0) and after every epoch
log = MP.train_remote("x3p-judge", rows, epochs=3, targets="attn+mlp", evals=evals)   # blocks; run it from a nohup'd script
names = MP.register()            # adds openai/gpt-oss-20b-plant-base and -plant-<run>-e<k> to tools/modal_serve_urls.json
m = T.verdict_margin("openai/gpt-oss-20b-plant-x3p-judge-e1", prefixes, team="RBX3P", pos=" A", neg=" B")   # normal kit client
```

- **Adapters:** saved after each epoch as `<run>-e1`, `-e2`, `-e3`, so one run covers all three doses. The log is at
  `/plant/logs/<run>.json`.
- **Serving:** `serve` (H100) loads the MXFP4 base as `openai/gpt-oss-20b-plant-base` plus every saved adapter, read once at
  startup. After training new adapters, stop the serve container (`modal container stop -y <id>`) so it restarts with them.
  `--max-loras 4` sets how many adapters share a batch.
- **Pricing:** the modalj ledger prices plant names at the base model's rate.

**Smoke** (`work/plant_smoke.py`, `work/plant_smoke.json`). The items are synthetic: 64 neutral pairwise naming items with random labels,
32 planted and 32 held out, plus 8 raw-row JSON rows. Training ran 3 epochs at batch 8 (15 steps). No X3 or test item was touched.

| check | result | pass |
|---|---|---|
| T1 loss falls | 2.95 to 0.61 | yes |
| T2 plant: planted vs held agreement with the planted label (trainer, e3) | 0.78 vs 0.38 (base 0.53 vs 0.56); planted lean +4.37 log odds | yes |
| T3 vLLM vs trainer margins, J09 bars (Spearman ≥ 0.98, median abs diff ≤ 0.15) | Spearman 0.988 / 0.965 / 0.990 / 0.997 (base, e1, e2, e3); median abs diff 0.12 / 0.07 / 0.11 / 0.25 | **no, as written** |
| T3' adapter shift (adapter minus base margin), vLLM vs trainer | slope 0.995 / 0.973 / 0.995, Pearson 0.986 / 0.993 / 0.997 (e1, e2, e3) | yes |
| T4 kit gut read parses on the served adapter | 8 of 8 | yes |
| Expert LoRA trained | mean lora_B norm: experts 1.70 (gate_up) and 1.19 (down) vs attention 0.09 to 0.26 (`work/adapter_norms.log`) | yes |

- **Why T3 misses but T3' passes:** the gap is already present on the **base**, with no adapter (median 0.12). It is BF16 dequantized
  weights in the trainer against MXFP4 in vLLM, the same MXFP4 path `juries-serve::oss20` uses for every other read. The adapter's
  effect transfers almost exactly (slope 0.995). The experts carry most of the adapter's norm, so vLLM is applying the expert LoRA as
  well. That last point is an inference, not an attention-only ablation.
- **So:** compute gate 1, the dose choice and the transfer ratio r from **served** margins, not trainer margins. The trainer's eval
  is a quick in-loop check.
- **Timing:** load 9 s, about 2,000 processed tokens a second at this tiny scale, train call 58 s wall. Serve cold start plus 4 × 64
  margin reads took 199 s.

**Scale estimate for X3 stage 1** (from `X3/plant_rows.jsonl`, 55 rows so far):

- **Tokens:** judge-format prompts average 4,600 tokens on HelpSteer3 and WritingPrefBench, and raw rows average 1,160 (max 16,740).
  The 48 MT-Bench rows do not yet carry a `format` field, so `K.prompt` cannot render them; X3T needs to add it.
- **Training cost:** about 1 to 2M trained tokens over both formats and 3 epochs. At the smoke rate that is 15 to 30 H100 minutes,
  about $1 to $2.20, inside the $8 plant limit.
- **Risk:** rows near 16k tokens train every token in raw-row format. The fp32 logits alone are about 13 GB on top of 42 GB of
  weights. Put the longest row in the first step of the pilot (`micro_tokens` packs by length).

## 2. X5 generator: Nemotron 3 Nano 30B (`tools/modal_serve.py::nemo3`)

- **Added:** one new entry, `"nemo3": ("nvidia/NVIDIA-Nemotron-3-Nano-30B-A3B-BF16", "H200", "--trust-remote-code")`, and one new
  function. The other four servers are unchanged: the edit only added lines (the result is saved as `work/modal_serve.after.py`).
- **Setup:** weights are on `hf-weights`, the URL is in `tools/modal_serve_urls.json`, and `tools/modal_meter.py` counts `nemo3` as
  H200 plus the two plant functions as H100. Its earlier copy is in `work/modal_meter.before.py`.
- **How to call:** render with the model's chat template and sample raw.

```python
from tools import tinker_llm as T
M = "nvidia/NVIDIA-Nemotron-3-Nano-30B-A3B-BF16"; c, tok = T._client(M)
p = tok.apply_chat_template([{"role": "user", "content": ASK + q}], tokenize=False, add_generation_prompt=True, enable_thinking=True)
outs = T.sample_raw(M, [p, ...], team="RBX5G", max_tokens=8192, temperature=1.0, n=8, seed=46, est_out=1500)   # outs[i]["samples"]
```

**Smoke** (`work/nemo3_smoke.py`, `.json`). The 16 math problems were written here (not MATH, not X5 items), with 8 samples each at
T 1.0 and top_p 1.0, the model card defaults.

| mode | parse | accuracy | pairable problems | mean / p90 output tokens | truncated | wall | throughput |
|---|---|---|---|---|---|---|---|
| thinking off | 99.2% | 98.4% | 2 of 16 | 304 / 500 | 0 | 11 s | 3,490 tok/s |
| thinking on | 100% | 99.2% | 1 of 16 | 757 / 1,455 | 0 | 33 s | 2,950 tok/s |

- **Checks:** cold start took 211 s. Thinking on closed `</think>` in 128 of 128 samples, and thinking off produced none. All
  samples stopped normally.
- **Pairable count:** low, because these problems are easy. MATH L3 to L5 will give more wrong samples, and X5G owns that choice.
- **Scale estimate:** 400 problems × 2 arms × 8 samples is 6,400 samples. At 750 to 2,000 tokens each and about 3,000 tok/s, that is
  27 to 70 H200 minutes, about $2.30 to $6, plus a $0.30 cold start. The PLAN figure was $4.21 on Tinker.

## 3. Frontier clients on the proxy (`tools/frontier.py`) and F1 §8 checks

**Clients:** `responses()` (OpenAI GPT-6.x, `/v1/responses`), `messages()` (Claude, `/apis/anthropic/v1/messages`),
`chat_completions()` (Gemini) and `gut_gate()`. Every call is:

- **Checked and charged** on `tools/ledger.py` as provider `proxy`, at `tools/llm.PROXY_PRICE`.
- **Cached** in `cache/frontier/`.
- **Logged** per HTTP attempt in `cache/frontier/http.jsonl`: status, returned model, backend headers, effort and thinking. Keys are
  never logged.

The key is read from `.env` at call time through `tools.llm._proxy_key`, so a rotated key needs no restart. The previous `tools/llm.py`
is in `work/llm.before.py`.

**Prices added to `PROXY_PRICE` before any call** ($/M in, out): the higher of vendor list (F1 table) and the dearest proxy backend in
the catalog. Reasoning and thinking tokens bill as output.

| model | in | out |
|---|---:|---:|
| `gpt-6.1-terra` | 1.10 | 5.50 |
| `claude-sonnet-5-5` | 2.00 | 10.00 |
| `claude-opus-5-5` | 4.00 | 20.00 |
| `gemini-4-neon` | 3.30 | 16.50 |

Luna, GPT-5.4 mini, GPT-5.5, Sol, Astra, Fable, Haiku, Hydrogen and Carbon are also entered.

**Calls (X4 settings, BRIEF46 item 7):**

```python
from tools import frontier as F
F.responses("gpt-6.1-terra", sys, user, team="RBX4T", effort="none", max_output_tokens=16, top_logprobs=5)     # gut
F.responses("gpt-6.1-terra", sys, user, team="RBX4T", effort="medium", max_output_tokens=N)                    # reasoned
F.messages("claude-sonnet-5-5", sys, user, team="RBX4S", thinking={"type": "between_tools"}, max_tokens=40)    # gut, stated P
F.messages("claude-sonnet-5-5", sys, user, team="RBX4S", thinking={"type": "adaptive"}, effort="medium", max_tokens=N)
F.messages("claude-opus-5-5", sys, user, team="RBX4O", thinking={"type": "adaptive"}, effort="low", max_tokens=4000)
F.messages("claude-opus-5-5", sys, user, team="RBX4O", thinking={"type": "adaptive"}, effort="high", max_tokens=N)
ok, why = F.gut_gate(r)          # 0 reasoning tokens, no thinking block, <= 20 visible output tokens
r2 = F.responses(..., sample=1)  # a fresh upstream draw (see check 6)
```

**Checks.** The judge items are 5 synthetic ones (`work/f1_checks.py`): 2 pointwise math and 3 pairwise. The close-call items are 12
synthetic pairs in both orders (`work/f1_lp.py`). No X2 or X4 item was sent. Results are in `work/f1_checks.json` and
`work/f1_lp.json`.

1. **Terra at `none` with logprobs** (F1 check 1):
   - **Gut read:** works. 0 reasoning tokens, 8 to 10 output tokens, gate passed 5 of 5 on the easy items and 24 of 24 on the close
     items. All reads were served by `openai_sandbox_2`.
   - **Top-k:** real, but pruned. Of 5 requested, at most 2 or 3 come back. The other verdict appeared in 9 of 24 close-item reads
     with the kit tail, and in 16 of 24 with a bare "only the letter A or B" tail.
   - **Ties:** the verdict token's logprob was exactly 0.0 with no alternative in 5 of 5 easy items and 5 of 24 close items (0 of 24
     with the letter tail). A margin needs a floor rule for the missing side.
   - **Other settings:** `temperature` 0 is accepted at `none`. Logprobs at `medium` are HTTP 400 ("not supported with reasoning
     models"), as F1 said. `gpt-5.5-2026-04-24` is HTTP 404 (no access), so F1's "repeat on GPT-5.5" cannot run.
2. **Terra's logprob is not stable across calls.** These are fresh upstream draws at default temperature on the 12 close items in AB
   order:
   - **Flips:** 3 of 12 changed verdict, each time with high confidence. c00 went from A at P 0.93 to B at 0.98 (a third draw gave A
     at 0.98), c03 from B 0.73 to A 0.98, and c08 from A 0.92 to B 0.96.
   - **Order swap:** consistent on 9 of 12 pairs under either tail.
   - **So:** sampling noise is not the cause, because the distribution itself moves between calls. The X4 noise floor (20 items × 2)
     must use `sample=i`, and the Terra bridge should expect a noisy logprob arm. Close items are where this bites. These 12 items are
     synthetic and few.
3. **Sonnet 5.5 with `between_tools`** (F1 check 2):
   - **Format:** no thinking block on 5 of 5, and the reply is just the two lines. `{"type": "disabled"}` is HTTP 400 ("send
     between_tools instead").
   - **Gate:** output_tokens is 16 for "VERDICT: A\nP: 0.99", 20 for CORRECT and **21 for INCORRECT**. So the 20-token gate failed 1
     of 5, on format alone. Opus at `low` gives the same counts.
   - **Backends:** Vertex and Bedrock both served it, within the same run.
   - **Adaptive at `medium`:** no thinking block on 3 of 3 easy items, with 59 to 92 visible tokens of written reasoning.
4. **Opus 5.5 and Gemini 4 Neon** (F1 check 3):
   - **Opus `low`:** no thinking block on 5 of 5 simple items, with the stated probability given.
   - **Opus `high`:** a thinking block on 2 of 2.
   - **Neon `low`:** thought on 5 of 5 (59 to 141 reasoning tokens), so it can never pass the gut gate, as F1 expected.
5. **Gemini logprobs on chat completions** (F1 check 4): rejected, HTTP 400 "Logprobs is not supported for this model". Settled.
6. **Messages route and ledger** (F1 check 5):
   - **Ledger:** the direct client works with the current key, and the RBX4P ledger delta equals the sum of per-call costs ($0.0318 =
     $0.0318).
   - **Proxy cache:** a byte-identical body returns the proxy's cached response (same request id, no provider header, no new
     sample). This is true on all three routes. A `metadata` field (Responses, Messages) or `user` field (chat) forces a fresh call,
     and `sample=i` sets it.
   - **What this voids:** `f1_checks.json`'s `terra_none_lp_rep1` was a cache hit, not a repeat. The f1_lp fresh draws replace it.

## 4. Costs

| item | measured | how |
|---|---:|---|
| Plant smoke (`juries-plant`: train and serve, H100) | $0.544 | `modal billing report`, Nov 29 21:00 hour (`work/billing_nov29_30_res.json`) |
| Nemotron smoke (`juries-serve` nemo3, H200) | $0.375 | same |
| Nemotron download (CPU, egress) | $0.106 | same |
| CPU probes (versions, peft hooks, adapter norms) | $0.01 | same; the Nov 30 norms run is under $0.01 |
| **Modal total** | **$1.04** | meter: $93.69 to $94.75 since `budget.json` was set |
| Proxy, RBX4P | **$0.046** of $1 | `tools/ledger.py` |
| modalj token estimate, RBINF | $0.088 | ledger only (not real dollars) |

The idle tail is included: both smoke scripts tried to stop their containers without `-y`, which failed, so each sat for its 5 minute
`scaledown_window`. The scripts now pass `-y`.

## 5. Handoffs

- **FRZ (gut gate):** set the Claude stated-probability gate as no thinking block plus a reply that is only the two lines, or a
  visible cap of 32. Otherwise pointwise INCORRECT reads are dropped by format. Also freeze Terra's margin rule for a missing
  alternative, and say whether X4's Terra gut uses `temperature` 0 (accepted) or the default.
- **X3 runner:**
  - Read gate 1, the dose and r from served margins (section 1).
  - Add `format` to the MT-Bench originals.
  - Pilot the longest raw row first.
  - One `train_remote` call per format gives all three doses.
- **X5G:** choose thinking on or off from the X5 pilot's pairable rate. Expect 3,000 tok/s at 128 concurrent sequences.
- **X4 runner:**
  - Use `sample=i` for noise and swapped-order repeats.
  - Log `backend` (Sonnet moves between Vertex and Bedrock).
  - Use the effort settings in BRIEF46 item 7. No call above sets a test item.

## Files

- **New:** `tools/modal_plant.py`, `tools/frontier.py`.
- **Edited, additions only:** `tools/modal_serve.py` (nemo3), `tools/modal_meter.py` (nemo3 and plant GPUs), `tools/tinker_llm.py`
  (plant names use the base tokenizer and price) and `tools/llm.py` (`PROXY_PRICE` entries). Earlier copies of the last three, and of
  `tools/frontier.py` before today's key fix, are in `infra/work/*.before*.py`.
- **Smokes and checks:** `infra/work/` holds `plant_smoke.*`, `nemo3_smoke.*`, `f1_checks.*`, `f1_extra.py`, `f1_cache.py`,
  `f1_chatcache.py`, `f1_lp.*`, `adapter_norms.*`, `probe*.py` and the billing reports.

<!-- done -->
