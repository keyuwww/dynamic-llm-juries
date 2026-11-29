# Experiment 3 calibration: 200 MMLU-Redux pairs (seed 0), round 0

Same prompt (v3, A/B labels) and settings as Experiments 1–2: greedy, cap 4,096 (gpt-oss 2,048, reasoning low), thinking off, forced verdict on cut-off or unparsed, own-answer follow-up. New candidates were run for this calibration; the other judges' rows are their Exp 2 round-0 traces on the same pairs. These 200 pairs are not part of the main analysis (1,049 MMLU-Pro pairs).

## Accuracy and paired comparison with gpt-oss-20b

| judge | family | source | acc % [95% CI] | Δ vs gpt-oss, pp [95% CI] | b / c | McNemar p | |gap| |
|---|---|---|---|---|---|---|---|
| gpt-oss-20b | OpenAI | Exp 2 traces | 61.0 [54.0, 68.0] | anchor | | | |
| mistral-small-3.2-24b | Mistral AI | Exp 2 traces | 65.5 [59.0, 72.0] | +4.5 [-4.0, +12.5] | 40 / 31 | 0.342 | 4.5 |
| phi-4 | Microsoft | Exp 2 traces | 67.0 [60.5, 73.0] | +6.0 [-2.0, +14.0] | 41 / 29 | 0.188 | 6.0 |
| gemma-3-12b | Google | Exp 2 traces | 58.0 [50.5, 65.0] | -3.0 [-12.0, +6.5] | 39 / 45 | 0.586 | 3.0 |
| gemma-4-12b | Google | calibration run | 63.0 [56.5, 69.5] | +2.0 [-5.5, +9.0] | 32 / 28 | 0.699 | 2.0 |
| glm-4.7-flash | Zhipu | calibration run | 60.5 [54.0, 67.0] | -0.5 [-9.0, +7.5] | 37 / 38 | 1 | 0.5 |
| gemma-3-27b | Google | calibration run | 61.5 [54.5, 68.0] | +0.5 [-9.0, +10.0] | 43 / 42 | 1 | 0.5 |

## Health (round 0, before forcing)

| judge | cut off % | finished but unparsed % | **cut off or unparsed %** | no verdict after forcing | own answer via follow-up % | abstained (prompt too long) | median out tokens |
|---|---|---|---|---|---|---|---|
| gpt-oss-20b | 0.0 | 0.0 | **0.0** | 0 | 0.0 | 0 | 107 |
| mistral-small-3.2-24b | 0.0 | 0.0 | **0.0** | 0 | 0.0 | 0 | 144 |
| phi-4 | 0.0 | 0.0 | **0.0** | 3 | 1.0 | 3 | 189 |
| gemma-3-12b | 0.0 | 10.0 | **10.0** | 0 | 0.0 | 0 | 137 |
| gemma-4-12b | 0.0 | 0.0 | **0.0** | 0 | 0.0 | 0 | 319 |
| glm-4.7-flash | 0.0 | 0.0 | **0.0** | 0 | 0.0 | 0 | 155 |
| gemma-3-27b | 0.0 | 0.0 | **0.0** | 0 | 0.0 | 0 | 127 |

## Panel under the pre-set rule (PROGRESS.md, fixed before calibration)

1. gpt-oss-20b is the anchor. 2. Exclude candidates cut off or unparsed on > 20% of the 200 pairs. 3. At most one judge per family (Google = Gemma 3 + Gemma 4). 4. Among admissible sets of four, minimise the largest |gap| to gpt-oss; ties → smaller sum of gaps → lower estimated cost.

Excluded by the health gate: none.

| rank | set of four (+ gpt-oss) | largest gap | sum of gaps |
|---|---|---|---|
| 1 | mistral-small-3.2-24b, phi-4, glm-4.7-flash, gemma-3-27b | 6.0 | 11.5 |
| 2 | mistral-small-3.2-24b, phi-4, gemma-4-12b, glm-4.7-flash | 6.0 | 13.0 |
| 3 | mistral-small-3.2-24b, phi-4, gemma-3-12b, glm-4.7-flash | 6.0 | 14.0 |

**Proposed panel (pre-set rule): gpt-oss-20b, mistral-small-3.2-24b, phi-4, glm-4.7-flash, gemma-3-27b**.
Accuracy range of the proposed panel: 60.5–67.0% (gpt-oss 61.0%).

For information only (NOT the pre-set rule): without the one-per-family limit the closest four would be gemma-3-12b, gemma-4-12b, glm-4.7-flash, gemma-3-27b (largest gap 3.0).

## Caveat: Redux calibration vs strength on the MMLU-Pro target pairs
On the 1,049 MMLU-Pro pairs (Exp 2, round 0), the reused judges rank differently from Redux: gpt-oss-20b 67.8%, Mistral-Small-3.2 60.8%, Phi-4 60.4%, Gemma-3-12B 58.0%, while on these 200 Redux pairs Mistral and Phi-4 are above gpt-oss. So matching on Redux does not guarantee matching Exp 1's 67–70% on the Pro pairs. All candidates are within ±6 points of gpt-oss on Redux, and no difference is significant (200 pairs: 95% CI about ±7 points per judge).

## Cost (actual and estimated)
- Calibration actual (billing report): **$1.14** (downloads $0.10; GPU runs $1.04).
- Pilot estimate (20 pairs, 5 judges, round 0 + debate + self-revision; mostly model loading): **~$2.0** (gpt-oss, Mistral, GLM-4.7-Flash, Gemma-3-27B on A100-80GB, Phi-4 on L40S; two loads per judge).
- Full-run estimate (1,049 MMLU-Pro pairs; per-item GPU times from Exp 2's full run for gpt-oss, Mistral, Phi-4, and from calibration for GLM-4.7-Flash and Gemma-3-27B scaled ×1.5 for MMLU-Pro's longer outputs; ~70% split pairs; Response-1/2 re-ask included): round 0 ~$4.1, debate + self-revision ~$4.8, re-asks and orchestrator ~$0.3 → **~$9.2, ceiling $13**.
- Weights storage: `mmlupro-hf-cache` now ~290 GB ≈ $0.87/day (≈ $26/month) until unused weights are deleted (user's decision).
- **Exp 3 total projected: ~$14–15 including ~3 days of storage; ceiling ~$19 (hard cap $25).**
