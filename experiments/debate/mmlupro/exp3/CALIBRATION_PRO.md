# Experiment 3 calibration: 200 MMLU-Pro LABEL_OK (calibration part of the seed-0 200/849 split, amendment E3-1) pairs, round 0

Same prompt (v3, A/B labels) and settings as Experiments 1–2: greedy, cap 4,096 (gpt-oss 2,048, reasoning low), thinking off, forced verdict on cut-off or unparsed, own-answer follow-up. New candidates were run for this calibration; the other judges' rows are their Exp 2 round-0 traces on the same pairs. These 200 pairs are excluded from all Exp 3 analysis, which uses only the other 849 Pro pairs.

## Accuracy and paired comparison with gpt-oss-20b

| judge | family | source | acc % [95% CI] | Δ vs gpt-oss, pp [95% CI] | b / c | McNemar p | |gap| |
|---|---|---|---|---|---|---|---|
| gpt-oss-20b | OpenAI | Exp 2 traces | 68.0 [61.5, 74.0] | anchor | | | |
| mistral-small-3.2-24b | Mistral AI | Exp 2 traces | 61.0 [54.0, 67.5] | -7.0 [-14.0, +0.5] | 20 / 34 | 0.0759 | 7.0 |
| phi-4 | Microsoft | Exp 2 traces | 62.5 [55.5, 69.0] | -5.5 [-13.5, +2.0] | 27 / 38 | 0.215 | 5.5 |
| gemma-3-12b | Google | Exp 2 traces | 59.5 [52.5, 66.0] | -8.5 [-16.0, -1.0] | 23 / 40 | 0.043 | 8.5 |
| gemma-4-12b | Google | calibration run | 80.5 [75.0, 86.0] | +12.5 [+6.0, +19.5] | 39 / 14 | 0.000802 | 12.5 |
| glm-4.7-flash | Zhipu | calibration run | 64.0 [57.0, 70.5] | -4.0 [-11.5, +3.5] | 25 / 33 | 0.358 | 4.0 |
| gemma-3-27b | Google | calibration run | 62.5 [55.5, 69.0] | -5.5 [-13.5, +3.0] | 31 / 42 | 0.242 | 5.5 |
| llama-3.3-70b | Meta | calibration run | 66.0 [59.0, 72.5] | -2.0 [-10.0, +5.5] | 31 / 35 | 0.712 | 2.0 |

## Health (round 0, before forcing)

| judge | cut off % | finished but unparsed % | **cut off or unparsed %** | no verdict after forcing | own answer via follow-up % | abstained (prompt too long) | median out tokens |
|---|---|---|---|---|---|---|---|
| gpt-oss-20b | 0.0 | 0.0 | **0.0** | 0 | 0.0 | 0 | 148 |
| mistral-small-3.2-24b | 0.0 | 0.0 | **0.0** | 0 | 0.5 | 0 | 171 |
| phi-4 | 0.0 | 0.0 | **0.0** | 0 | 0.0 | 0 | 224 |
| gemma-3-12b | 0.0 | 3.5 | **3.5** | 0 | 0.0 | 0 | 159 |
| gemma-4-12b | 0.0 | 0.0 | **0.0** | 0 | 0.0 | 0 | 382 |
| glm-4.7-flash | 1.5 | 1.0 | **2.5** | 2 | 1.0 | 0 | 137 |
| gemma-3-27b | 0.0 | 0.5 | **0.5** | 0 | 0.0 | 0 | 139 |
| llama-3.3-70b | 0.0 | 0.0 | **0.0** | 0 | 0.0 | 0 | 216 |

## Panel under the pre-set rule (PROGRESS.md, fixed before calibration)

1. gpt-oss-20b is the anchor. 2. Exclude candidates cut off or unparsed on > 20% of the 200 pairs. 3. At most one judge per family (Google = Gemma 3 + Gemma 4). 4. Among admissible sets of four, minimise the largest |gap| to gpt-oss; ties → smaller sum of gaps → lower estimated cost.

Excluded by the health gate: none.

| rank | set of four (+ gpt-oss) | largest gap | sum of gaps |
|---|---|---|---|
| 1 | phi-4, glm-4.7-flash, gemma-3-27b, llama-3.3-70b | 5.5 | 17.0 |
| 2 | mistral-small-3.2-24b, phi-4, glm-4.7-flash, llama-3.3-70b | 7.0 | 18.5 |
| 3 | mistral-small-3.2-24b, glm-4.7-flash, gemma-3-27b, llama-3.3-70b | 7.0 | 18.5 |
| 4 | mistral-small-3.2-24b, phi-4, gemma-3-27b, llama-3.3-70b | 7.0 | 20.0 |
| 5 | mistral-small-3.2-24b, phi-4, glm-4.7-flash, gemma-3-27b | 7.0 | 22.0 |
| 6 | phi-4, gemma-3-12b, glm-4.7-flash, llama-3.3-70b | 8.5 | 20.0 |

**Proposed panel (pre-set rule): gpt-oss-20b, phi-4, glm-4.7-flash, gemma-3-27b, llama-3.3-70b**.
Accuracy range of the proposed panel: 62.5–68.0% (gpt-oss 68.0%).

**Strength floor (amendment E3-1): passed: no selected judge is more than 6 points below gpt-oss.**

For information only (NOT the pre-set rule): without the one-per-family limit the closest four would be phi-4, glm-4.7-flash, gemma-3-27b, llama-3.3-70b (largest gap 5.5).
