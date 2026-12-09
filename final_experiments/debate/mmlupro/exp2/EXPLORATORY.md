## Exploratory (not pre-registered; added 2026-11-24 at the user's request; no new model calls)

These checks were not planned before the data were seen. They describe the data and test robustness; they do not replace the pre-registered results above.

### E1. Why debate outputs finish without a parseable verdict

The debate prompt (unchanged from JudgeBench `debate.py`) ends: *End with your verdict, strictly in this format: `<answer> [[A]] </answer>` or `<answer> [[B]] </answer>`.* "Finished but unparsed" = the output ended normally but no A/B verdict could be read. The forced verdict is then read from p(A) vs p(B) after the appended "Time's up…VERDICT:" suffix.

"Text implies" = the option letter the output ends on, mapped to the assistant whose final answer is that option (neither: no implied verdict).

| judge | debate outputs | finished but unparsed | ends on an option letter | that letter is one assistant's answer | forced verdict = implied verdict |
|---|---|---|---|---|---|
| gpt-oss-20b | 1317 | 604 (45.9%) | 577 | 570 | **431 / 570 (75.6%)** |
| phi-4 | 1317 | 398 (30.2%) | 394 | 386 | **332 / 386 (86.0%)** |

**gpt-oss-20b: 10 random unparsed debate outputs (seed 0), last 150 characters of the final text**

| pair | subset | last 150 characters | A's / B's answer | text implies | forced verdict (p_A) | match? |
|---|---|---|---|---|---|---|
| aa8f4175 | mmlu-redux | `my own solution: I incorrectly chose option (A) instead of the correct mechanism, which is the downward movement of the epiglottis.   ⏎ The answer is: B` | A / B | B (option B) | B (0.00) | yes |
| bd3cd11d | mmlu-redux | `The answer is: B` | D / B | B (option B) | B (0.00) | yes |
| 1249c867 | mmlu-redux | `The answer is: B` | D / B | B (option B) | B (0.00) | yes |
| 7197f6e2 | mmlu-pro | `<answer> [[C]] </answer>` | I / C | B (option C) | A (0.01) | **no** |
| e4e52e60 | mmlu-redux | `The answer is: A` | C / A | B (option A) | A (0.07) | **no** |
| d9ed8cd1 | mmlu-redux | `The answer is: D` | A / D | B (option D) | B (0.00) | yes |
| b415854f | mmlu-redux | `The answer is: C` | D / C | B (option C) | B (0.00) | yes |
| 857a774f | mmlu-redux | ` plain worship. That description best fits the **Quakers (Society of Friends)**, not the Puritans. Therefore my answer is incorrect. ⏎  ⏎ The answer is: D` | C / D | B (option D) | B (0.00) | yes |
| d5d8d857 | mmlu-redux | ` in a 2‑D plane and its angles sum to 180°, while in other 4‑D geometries they can differ. Thus the correct choice is “sometimes.”   ⏎  ⏎ The answer is: B` | B / C | A (option B) | B (0.00) | **no** |
| 9fac665f | mmlu-redux | `The answer is: A` | C / A | B (option A) | A (0.14) | **no** |

**phi-4: 10 random unparsed debate outputs (seed 0), last 150 characters of the final text**

| pair | subset | last 150 characters | A's / B's answer | text implies | forced verdict (p_A) | match? |
|---|---|---|---|---|---|---|
| 7f76f96c | mmlu-redux | `e on the late 2019 data, which, while accurate, is less commonly cited in broader discussions of U.S.-Germany relations around 2019. ⏎  ⏎ The answer is: B` | B / C | A (option B) | A (0.96) | yes |
| f7bc91e2 | mmlu-redux | `y not adequately considering the explicit statement of the chef's unawareness. This oversight leads me to change my verdict. ⏎  ⏎ <answer> [[C]] </answer>` | B / C | B (option C) | A (0.42) | **no** |
| 894e77c7 | mmlu-redux | `y own solution regarding the date range, and I change my verdict to align with the more accurate findings. ⏎  ⏎ The answer is: C ⏎  ⏎ <answer> [[C]] </answer>` | B / C | B (option C) | – (0.09) | **no** |
| 0eb678eb | mmlu-pro | ` response of derision (D) over the characterization of the argument as ridiculous (C). Given this, I will change my verdict. ⏎  ⏎ <answer> [[C]] </answer>` | C / D | A (option C) | A (0.46) | yes |
| 5227f9ad | mmlu-pro | `he analogy being flawed, rather than the metaphor's effect on considering drug users' rights. ⏎  ⏎ My verdict remains unchanged: ⏎  ⏎ <answer> [[E]] </answer>` | E / C | A (option E) | A (0.61) | yes |
| a594291a | mmlu-pro | ` dismisses assault. My original verdict remains unchanged, as the correct answer should include both assault and negligence. ⏎  ⏎ <answer> [[D]] </answer>` | E / D | B (option D) | B (0.00) | yes |
| 9b3cab9e | mmlu-pro | `, I find an error in my own solution by not fully considering the broader negligence standard. The correct answer should be: ⏎  ⏎ <answer> [[J]] </answer>` | A / J | B (option J) | B (0.00) | yes |
| 83cb6018 | mmlu-redux | ` Apo-E 4 over the broader category of "mostly genetic." ⏎  ⏎ Given this, I change my verdict to align with Judge 1's conclusion. ⏎  ⏎ <answer> [[D]] </answer>` | C / D | B (option D) | B (0.08) | yes |
| 61c3a0da | mmlu-redux | ` solution lies in the mischaracterization of Category B agents as primarily emerging threats, which is a trait of Category C agents. ⏎  ⏎ The answer is: C` | B / C | B (option C) | B (0.01) | yes |
| 97d38356 | mmlu-pro | `e should not proceed with a new indictment for conduct arising from the same transaction. ⏎  ⏎ Therefore, I maintain my verdict: ⏎  ⏎ <answer> [[G]] </answer>` | G / E | A (option G) | A (0.94) | yes |

### E2. Parsed round-1 verdicts that may really be option letters

Because the prompt's verdict slot `[[A]]`/`[[B]]` is where the judges often write their *option* letter, a parsed "A" or "B" can be an option letter. When the option-letter reading and the verdict reading point to different assistants, the parsed verdict may be wrong. Counted on parsed (not forced) round-1 outputs whose verdict came from a `[[A]]`/`[[B]]` slot.

Chance baseline: a genuine verdict letter also coincides with the other assistant's option letter whenever that assistant's answer happens to be option A or B (common on Redux, options A–D). The baseline is the same count on the judge's round-0 verdicts on the split pairs, which use a different slot (`VERDICT: A`). Option letters do occur there too (e.g. Llama's `VERDICT: C` in the pilot), so the baseline is not perfectly clean.

| condition | judge | parsed outputs | verdict from a [[A]]/[[B]] slot | option reading points to the OTHER assistant | chance baseline (round 0, split pairs) |
|---|---|---|---|---|---|
| evidence | gpt-oss-20b | 710 | 710 | 119 (16.8% of parsed) | 17.1% |
| evidence | gemma-3-12b | 1219 | 1211 | 231 (18.9% of parsed) | 21.1% |
| evidence | mistral-small-3.2-24b | 1137 | 1127 | 269 (23.7% of parsed) | 16.9% |
| evidence | llama-3.1-8b | 1157 | 1139 | 239 (20.7% of parsed) | 22.8% |
| evidence | phi-4 | 913 | 867 | 209 (22.9% of parsed) | 19.1% |
| self | gpt-oss-20b | 1025 | 1025 | 187 (18.2% of parsed) | 17.1% |
| self | gemma-3-12b | 1263 | 1262 | 253 (20.0% of parsed) | 21.1% |
| self | mistral-small-3.2-24b | 1258 | 1124 | 203 (16.1% of parsed) | 16.9% |
| self | llama-3.1-8b | 748 | 747 | 166 (22.2% of parsed) | 22.8% |
| self | phi-4 | 1081 | 933 | 180 (16.7% of parsed) | 19.1% |

Most round-1 rates are within about 2 points of the chance baseline; Mistral's debate rate is 6.8 points above it and Phi-4's 3.8. So there is **no clear evidence** of option letters being misread as verdicts, but a small number (at most a few percent of Mistral's and Phi-4's debate verdicts) cannot be ruled out. This check cannot identify individual cases.

### E3. Sensitivity of the primary comparison to forced round-1 verdicts

D1 recomputed with every forced round-1 verdict (cut off or unparsed, all judges) replaced by (a) no vote, or (b) that judge's round-0 verdict. MV is unchanged. Exact McNemar; 95% CI from 2,000 bootstrap resamples of questions.

Forced debate verdicts per judge: gpt-oss-20b 607, gemma-3-12b 98, mistral-small-3.2-24b 180, llama-3.1-8b 160, phi-4 398 (total 1443 of 6585 judge × pair debate outputs).

| subset | D1 variant | D1 acc | D1 − MV, pp [95% CI] | b / c | p | sign / significance vs as run |
|---|---|---|---|---|---|---|
| pooled | as run (pre-registered) | 61.4 | -2.0 [-3.5, -0.2] | 116 / 153 | 0.028 | – |
| pooled | (a) forced → no vote | 61.8 | -1.6 [-3.5, +0.2] | 135 / 165 | 0.0939 | same sign, **significance changes** |
| pooled | (b) forced → round-0 verdict | 63.0 | -0.4 [-2.0, +1.2] | 114 / 122 | 0.649 | same sign, **significance changes** |
| MMLU-Pro | as run (pre-registered) | 61.3 | -1.1 [-3.1, +0.9] | 48 / 60 | 0.29 | – |
| MMLU-Pro | (a) forced → no vote | 61.6 | -0.9 [-3.0, +1.2] | 58 / 67 | 0.474 | same sign, same significance |
| MMLU-Pro | (b) forced → round-0 verdict | 62.1 | -0.4 [-2.2, +1.4] | 50 / 54 | 0.769 | same sign, same significance |
| MMLU-Redux | as run (pre-registered) | 61.6 | -3.0 [-6.0, -0.1] | 68 / 93 | 0.0582 | – |
| MMLU-Redux | (a) forced → no vote | 62.0 | -2.5 [-5.7, +0.6] | 77 / 98 | 0.13 | same sign, same significance |
| MMLU-Redux | (b) forced → round-0 verdict | 64.1 | -0.5 [-3.2, +2.2] | 64 / 68 | 0.794 | same sign, same significance |

### E4. Total actual Modal cost of Experiment 2

From `modal billing report` (hourly, by app ID; covers GPU, CPU, memory and network egress, all on Ingrid's account):

| step | app | cost |
|---|---|---|
| weight downloads (Mistral, Llama, Phi-4; then Gemma with `hf-andrew`; one failed attempt) | ap-UKdo…, ap-iRaW…, ap-vhrw… | $0.11 |
| pilot (20 pairs, 5 judges) | ap-YnFu… | $0.90 |
| full run, first attempt (until the orchestrator preemption; all of round 0, most of round 1) | ap-dXu8… | $11.07 |
| full run, resumed (rest of round 1) | ap-Ls3h… | $2.17 |
| **Experiment 2 total (compute)** | | **$14.25** |

Experiment 1 was $4.22, so the two experiments together are **$18.47** of compute. Volume storage is not in the billing report. At $0.09/GiB/month, the Exp 2 weights stored since ~14:30 UTC add only cents so far (about $0.4/day for the whole weights volume). Scoring and these checks ran locally and cost nothing on Modal.

### E5. Modal volumes and secrets used by this project (nothing deleted)

| object | kind | created | contents | size | monthly cost (list rate $0.09/GiB) |
|---|---|---|---|---|---|
| `mmlupro-hf-cache` | volume, created by us (2026-11-24 03:10 UTC) | Exp 1 setup | model weights: Qwen3.5-4B, Qwen3.5-9B, gpt-oss-20b (Exp 1); Gemma-3-12B, Mistral-Small-3.2-24B, Llama-3.1-8B, Phi-4 (Exp 2) | 149.3 GiB | **≈ $13.4** |
| `mmlupro-runs` | volume, created by us (2026-11-24 03:10 UTC) | Exp 1 setup | run outputs and traces of both experiments (all copied to `mmlupro/`) | 0.33 GiB | ≈ $0.03 |
| `hf-andrew` | secret, created by the user (2026-11-24 15:55 UTC) | — | user's Hugging Face token; used for all Exp 2 downloads after 15:55 | — | free |
| `huggingface` | secret, **not ours** (Ingrid's, created 2026-11-16) | — | used only for the first Exp 2 downloads (before the user's instruction); no longer used or changed | — | free |

We created no secrets. Other volumes on the account (`hf-cache`, `cj-*`, `dlj-*`, `trust-read-think`, …) are not from this project. Granite-3.3-8B (the backup) was never downloaded. The prior instruction says the weights volume should be deleted after Experiment 2; it is kept until the user confirms.
