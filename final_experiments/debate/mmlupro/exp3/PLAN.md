# Experiment 3 plan (draft, 2026-11-24): a diverse 5-judge panel matched in strength to Experiment 1

Status: **plan only; nothing run, nothing downloaded, $0 spent.** Waiting for the user's OK on the calibration (cost estimate below).

## Goal
Exp 2's five-judge panel was more diverse (mean error correlation 0.384 vs 0.442) but weaker (judges 54–68% vs Exp 1's 67–70% on the 1,049 MMLU-Pro pairs), and D1 < MV. Exp 3 keeps diversity (no Qwen, Nemotron or Kimi; one model per family) but matches Exp 1's strength, to separate the two explanations.

## Candidates (checked on Hugging Face 2026-11-24, anonymous metadata only; all architectures are in our vLLM 0.33 registry)

| # | model (pinned revision) | family | type | licence / gated | params, bf16 weights | GPU | published MMLU-Pro (model card) |
|---|---|---|---|---|---|---|---|
| anchor | openai/gpt-oss-20b `6cee5e8` | OpenAI | reasoning (effort low) | Apache-2.0 / no | 21B MoE, 14 GB | A100-80GB | – (Exp 1: 67.4% judge acc. on Pro pairs; Exp 2: 62.8% on Redux pairs) |
| 1 | mistralai/Magistral-Small-2509 `a31cc96` | Mistral AI | reasoning ([THINK] via its own system prompt) | Apache-2.0 / no | 24B dense, 48 GB | A100-80GB | not stated (base = Mistral-Small-3.2: 60.8% judge acc. in Exp 2) |
| 2 | microsoft/Phi-4-reasoning-plus `69baf85` | Microsoft | reasoning (<think>, built-in system prompt) | MIT / no | 14.7B dense, 29 GB; 32k context | A100-80GB (L40S possible, slower) | ~76 |
| 3 | google/gemma-4-12B-it `43c9d01` | Google | hybrid, thinking ON | **Apache-2.0 / no** (Gemma 4 is not gated) | 12B dense, 24 GB | L40S | 77.2 |
| 4 | google/gemma-3-27b-it `005ad34` (user's suggestion) | Google | non-reasoning | Gemma licence / **gated: hf-andrew must accept it on this repo** | 27B dense, 55 GB | A100-80GB | 67.6 (no thinking) |
| 5 | zai-org/GLM-4.7-Flash `7dd2089` | Zhipu (Z.ai) | hybrid, thinking ON | MIT / no | 31B MoE (MLA, small KV cache), 62 GB | A100-80GB | not stated |
| 6 | LGAI-EXAONE/EXAONE-4.0.1-32B `a6b0bd4` | LG AI Research | hybrid, reasoning ON | EXAONE licence (research / non-commercial) / no | 32B dense, 64 GB | A100-80GB (only ~8 GB KV left: slow) | 81.8 (reasoning) |
| 7 | allenai/Olmo-3.1-32B-Think `97ade57` | AI2 | reasoning | Apache-2.0 / no | 32B dense, 64 GB | A100-80GB (tight KV: slow) | not stated (MMLU 86.4) |
| 8 | baidu/ERNIE-4.5-21B-A3B-Thinking `4341bb4` | Baidu | reasoning | Apache-2.0 / no | 21B MoE (3B active), ~44 GB | A100-80GB | not stated |

Considered and not proposed: Gemma-4-31B / 26B-A4B (published 85.2 / 82.6, probably too strong; the 31B is slow on one 80 GB GPU), GLM-Z1-9B/32B (older, Apr 2025), EXAONE-4.5-33B (vision model), EXAONE-Deep-7.8B (older, weaker), Granite-4.1-8B/30B (non-reasoning; published MMLU-Pro ~50–56, too weak), DeepSeek-R1-Distill-Llama-8B (weak; Llama base), Seed-OSS-36B (72 GB: no room for a KV cache on 80 GB), Mistral-Small-4-119B, GLM-5.x, K-EXAONE (too large for one GPU). Already measured in Exp 2 on all Redux pairs (free fallbacks, same families as #1/#2): Mistral-Small-3.2 65.2%, Phi-4 64.5% (Redux).

## Calibration (needs the user's OK; ~$6–9)
- 100 MMLU-Redux pairs, random with a fixed seed (seed 0), drawn once and saved; **round 0 only**; Exp 2 code and settings (prompt v3 solve-then-judge, greedy, forced verdict on cut-off or unparsed, own-answer follow-up, amendment-3 parser, full traces).
- gpt-oss-20b is NOT re-run: its Exp 2 round-0 traces cover all 830 Redux pairs with the same settings.
- Reasoning text is stored separately (`analysis`, as for gpt-oss); the verdict and own answer are parsed from the text after the model's end-of-thinking marker (`</think>`, `[/THINK]`, Gemma 4's thought channel). A forced verdict on an output cut off inside its reasoning first closes the reasoning section, then appends the usual "Time's up… VERDICT:" suffix.
- Weights go to a NEW volume `mmlupro-exp3-hf` (existing volumes untouched), downloaded with `hf-andrew`.
- Outputs to `mmlupro/exp3/calibration/` (traces as in Exp 1/2).

### Decisions needed before calibration
1. **Output cap for reasoning models.** Exp 1 used 4,096 (Qwen, thinking off) and 2,048 (gpt-oss, effort low). Thinking models often need more. Proposal: generate with cap **8,192**. Because decoding is greedy, the first 4,096 tokens are exactly what a 4,096-cap run would produce, so the same run also gives the 4,096-cap result (one extra 4-token forced-verdict call for outputs longer than 4,096). Calibration then reports accuracy and cut-off rate at both caps.
2. **Reasoning mode.** Thinking ON for the hybrid models (Gemma 4, GLM-4.7-Flash, EXAONE); Magistral and Phi-4-reasoning use their own required reasoning system prompts (their reasoning depends on them; Exp 2 used no system prompts). Greedy decoding kept for comparability, although these model cards recommend sampling (repetition loops would show up as cut-offs).
3. **Gemma-3-27B:** include only if hf-andrew accepts its licence (gated); otherwise 7 candidates.
4. **Sample size.** 100 pairs give ±9–10 points (95% CI) per judge, which cannot separate 65% from 70%; 200 pairs give ±6.5 for about +$3–4. Proposal: 100 as specified, unless the user prefers 200.

### Caveat on the 65–70% target
The target comes from Exp 1 on **MMLU-Pro** pairs, but calibration is on **Redux** pairs, and the Pro→Redux shift differs by model (Exp 2: gpt-oss 67.8 → 62.8, Mistral 60.8 → 65.2, Phi-4 60.4 → 64.5). So calibration accuracies will be compared with gpt-oss-20b on the same 100 Redux pairs (the anchor, in Exp 1's range on Pro), not with 65–70 directly.

### Calibration cost estimate
| item | estimate |
|---|---|
| weight downloads (~400 GB, CPU containers) | ~$0.3 |
| GPU time, 100 pairs at cap 8,192 (reasoning outputs ~3–5k tokens): MoE models and the 12–24B models ~$0.3–0.5 each; the two 32B dense models ~$1.5–2 each (little KV room on 80 GB); Gemma-3-27B ~$0.2 | ~$5–6.5 |
| new volume storage (~400 GB for ~2 days; candidates not selected can be deleted after selection, with the user's OK) | ~$2 |
| **total calibration** | **~$6–9** (ceiling $10) |

### Full-run outlook (for selection; firm estimate after calibration)
Reasoning judges are much more expensive than Exp 1's: ~1,049 × 3–5k tokens in round 0 per judge, plus debate. Rough per-judge full-run cost: MoE models ~$1.5–3, 12–24B dense ~$3–5, 32B dense ~$8–12. With ~$26–29 left after calibration, a panel can include at most one 32B dense model. The calibration measures tokens per item and throughput, so the post-calibration estimate will be firm.

### Open design questions for the pre-registration (after calibration)
- Debate cap: Exp 1's 1,536 tokens would cut off most thinking models mid-reasoning. Options: keep 1,536 (most debate verdicts forced); raise it for reasoning judges (e.g. 4,096; more cost); or thinking off in round 1 for hybrid models (not possible for Magistral, Phi-4-reasoning, Olmo-Think, ERNIE-Thinking).
- The debate prompt's verdict format `<answer> [[A]] </answer>` invites option letters (Exp 2 exploratory E1/E2). Fixing the prompt would change Exp 1's protocol; to decide in the pre-registration.
