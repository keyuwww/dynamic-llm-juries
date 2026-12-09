# Track J: Jev in the Gut Check (BFF-Bench, saved reads, $0)

Nov 29, 2026. Agent JANA, team FR. Brief: `overturn/freshroute/BRIEF43.md`, Track J. Jev predictions are Keyu's Jev runs
(jev-1.13.0, `overturn/pivot/team/repo/experiments/jev_bff/jev_bff_results/items.csv`).

**Every number in this file is EXPLORATORY.** BFF is seen data, and routing by BFF type came from OX02 on these same items (R1 and R10
fail by construction). Nothing here is a confirmed result.

## Answer

- **Jev behaves like a gut, not like reasoning.** It ranks BFF answers the same way our 1-token gut reads do: AUROC 0.844 vs 0.841
  without the reference (difference +0.003 [−0.024, +0.030]) and 0.984 vs 0.975 with it. Its Spearman correlation with each juror's gut
  margin is 0.77 to 0.93, as high as our three guts agree with each other (0.78 to 0.85). Exploratory.
- **Without the reference, Jev is the weakest read.** 75.4% vs tuned gut 80.2% and reasoning 82.8% on 399 test answers (Jev − reasoning
  −7.3 [−12.3, −2.7], Jev − gut −4.8 [−9.2, −0.3]), worse than reasoning in all 3 jurors. The gap to our gut is the cut-off, not the
  ranking: Jev says "correct" too often (false accepts 35% vs 27%). Exploratory.
- **Conceptual strong, computational weak: in accuracy yes, in ranking no.** Jev is 80.2% on conceptual and 68.9% on computational, a
  gut-like gap (+11.2 [−5.5, +28.0]; gut +13.8, reasoning −5.4; Jev gap − reasoning gap +16.6 [+3.3, +31.1]). But its AUROC is 0.90
  on conceptual and 0.91 on computational. Computational answers are 64% wrong and Jev accepts 44% of the wrong ones, so the
  accuracy gap is calibration plus base rate. Exploratory.
- **The reference helps Jev like it helps the gut, and a bit more.** +19.6 [+14.3, +24.9] points vs gut +14.9 and reasoning +8.9 (Jev
  − gut +4.7 [+1.0, +8.2]). With the reference Jev is 100% on computational and 95.0% overall. Exploratory.
- **Routing.** Jev on conceptual with reasoning on the rest gives +0.4 [−1.5, +2.3] vs always reasoning and saves 18% of reasoning
  tokens, so it fails the BRIEF33 bar (needs 30%). Our tuned gut in the same slot gives +3.6 [+1.2, +6.3], but only because it says
  "correct" to every conceptual answer and 92% of them are correct: a constant "correct" gives +3.9 [+1.3, +6.8]. Exploratory.
- **Jev with the reference everywhere is the best cheap policy.** 95.0%, +3.3 [+1.4, +5.1] vs always reasoning with the reference,
  +2.0 [+0.3, +3.7] vs a majority of 3 reasoned judges and vs the best single juror (oss120). Cost: $0.027 vs $0.49 for 399 answers,
  p50 latency 0.21 s. Our tuned gut with the reference does the same (95.1%, Jev − gut −0.1 [−3.1, +2.8]) at $0.18. Exploratory.

**Takeaway for the Gut Check split:** Jev is a cheaper, faster drop-in for our gut read (about 6 times cheaper per answer than our gut,
25 times cheaper than reasoning), not a better one. With an expert reference, any fast read is enough on BFF. Without one, Jev does not
earn a place in the split. Whether this holds on fresh items needs the Jev reads below.

## Setup

- **Items:** OX02 BFF test split (`frozen_b.ox02_frame()`, `overturn/scale/OX02/pairs.csv`) joined to Jev on item id. 456 of Jev's
  459 unanimous items join (the 3 others have no reference). Gold equals Jev's `human` label on all 456. Test: 399 answers in 72
  question clusters (conceptual 116, mixed 180, computational 103, OX02 coder types). Cal: 57.
- **Our reads:** oss20, oss120, q36. Tuned gut = frozen OX02 cut-offs per juror × type × arm (fit on 99 cal items, 30 to 35 per type).
  Reasoned verdict as saved. Arm A = no reference, arm B = expert reference. Juror results are averaged per answer.
- **Jev cut-off:** 0.5, and a cut-off tuned on 30 cal labels per condition (10 per type, by sha256 rank, `K.fit_thr`): 0.548 without,
  0.335 with the reference. Over 200 random 30-label draws, test accuracy is 75.5% (72.9 to 76.9) without and 94.7% (93.2 to 95.5) with.
  A per-type cut-off (16 to 22 labels each) is degenerate: conceptual cal is 15 of 16 correct, so it accepts everything, and mixed and
  computational reject everything (overall 66.9% and 86.5%). Not used.
- **Intervals:** 95% question-cluster bootstrap, B = 2,000, seed 0. κ is computed per juror and averaged.
- **Code and outputs:** `J/code/j_analysis.py` → `J/out/all.json`, `j1*.csv`, `j3.csv`, `cost.json`, `frame.csv`;
  `J/code/tables.py` → `J/out/tables.md`. Runs in 3 s.

## J1: accuracy and κ by type and condition (EXPLORATORY)

Accuracy, %, 399 test answers.

| type | ref | items (q) | always "correct" | Jev 0.5 | Jev tuned | tuned gut | reasoned | Jev tuned − gut | Jev tuned − reasoned |
|---|---|---|---|---|---|---|---|---|---|
| conceptual | no | 116 (39) | 92.2 | 81.0 [72.4, 89.0] | 80.2 [71.4, 88.4] | 91.1 [84.8, 96.1] | 78.7 [71.5, 85.3] | −10.9 [−21.0, −1.1] | +1.4 [−5.6, +8.0] |
| conceptual | yes | 116 (39) | 92.2 | 84.5 [76.4, 91.6] | 89.7 [82.3, 95.7] | 92.8 [86.7, 97.3] | 87.6 [81.2, 93.3] | −3.2 [−12.5, +5.9] | +2.0 [−1.7, +6.2] |
| mixed | no | 180 (47) | 47.8 | 75.6 [68.4, 82.6] | 76.1 [69.5, 82.1] | 74.8 [66.3, 82.5] | 84.6 [78.4, 89.8] | +1.3 [−4.8, +7.9] | −8.5 [−15.0, −2.6] |
| mixed | yes | 180 (47) | 47.8 | 95.6 [92.7, 98.2] | 95.6 [92.0, 98.4] | 93.7 [90.5, 96.6] | 90.9 [86.9, 94.5] | +1.9 [−1.6, +4.8] | +4.6 [+2.0, +7.8] |
| computational | no | 103 (20) | 35.9 | 68.9 [56.3, 81.2] | 68.9 [56.4, 81.1] | 77.3 [63.1, 89.3] | 84.1 [76.2, 92.4] | −8.4 [−15.8, −0.3] | −15.2 [−27.1, −4.0] |
| computational | yes | 103 (20) | 35.9 | 100.0 | 100.0 | 100.0 | 97.7 [95.6, 99.6] | 0.0 | +2.3 [+0.4, +4.4] |
| all | no | 399 (72) | 57.6 | 75.4 [69.4, 80.9] | 75.4 [69.9, 80.6] | 80.2 [74.6, 85.4] | 82.8 [78.5, 86.8] | −4.8 [−9.2, −0.3] | −7.3 [−12.3, −2.7] |
| all | yes | 399 (72) | 57.6 | 93.5 [90.3, 96.2] | 95.0 [92.3, 97.4] | 95.1 [92.7, 97.0] | 91.7 [88.9, 94.3] | −0.1 [−3.1, +2.8] | +3.3 [+1.4, +5.1] |

κ and AUROC. On conceptual, accuracy mostly measures the 92% base rate, so κ and AUROC are the fairer view there.

| type | ref | κ Jev 0.5 | κ Jev tuned | κ tuned gut | κ reasoned | AUROC Jev | AUROC gut | AUROC Jev − gut |
|---|---|---|---|---|---|---|---|---|
| conceptual | no | 0.34 [0.16, 0.54] | 0.33 [0.15, 0.53] | −0.02 [−0.03, 0.00] | 0.26 [0.12, 0.41] | 0.90 [0.83, 0.96] | 0.90 [0.83, 0.96] | +0.001 [−0.041, +0.043] |
| conceptual | yes | 0.43 [0.20, 0.67] | 0.55 [0.27, 0.79] | 0.14 [0.00, 0.27] | 0.50 [0.26, 0.72] | 0.99 [0.96, 1.00] | 0.97 [0.94, 0.99] | +0.020 [−0.002, +0.050] |
| mixed | no | 0.52 [0.39, 0.65] | 0.53 [0.39, 0.64] | 0.49 [0.32, 0.64] | 0.69 [0.57, 0.79] | 0.85 [0.78, 0.92] | 0.83 [0.74, 0.90] | +0.021 [−0.024, +0.069] |
| mixed | yes | 0.91 [0.85, 0.96] | 0.91 [0.84, 0.97] | 0.87 [0.81, 0.93] | 0.82 [0.73, 0.89] | 0.98 [0.94, 1.00] | 0.97 [0.94, 0.99] | +0.005 [−0.017, +0.024] |
| computational | no | 0.42 [0.22, 0.62] | 0.42 [0.21, 0.62] | 0.53 [0.24, 0.78] | 0.68 [0.48, 0.84] | 0.91 [0.81, 0.97] | 0.86 [0.72, 0.95] | +0.052 [+0.011, +0.111] |
| computational | yes | 1.00 | 1.00 | 1.00 | 0.95 [0.90, 0.99] | 1.00 | 1.00 | 0.000 |
| all | no | 0.48 [0.37, 0.59] | 0.49 [0.38, 0.58] | 0.59 [0.48, 0.70] | 0.65 [0.56, 0.73] | 0.84 [0.79, 0.89] | 0.84 [0.79, 0.89] | +0.003 [−0.024, +0.030] |
| all | yes | 0.87 [0.80, 0.92] | 0.90 [0.84, 0.95] | 0.90 [0.85, 0.94] | 0.83 [0.77, 0.88] | 0.98 [0.97, 1.00] | 0.98 [0.96, 0.99] | +0.009 [−0.002, +0.020] |

Per juror, all types (R4: gpt-oss and Qwen families). The sign of Jev − reasoning matches in all 3 jurors in both conditions.

| juror | ref | tuned gut | reasoned | Jev tuned − gut | Jev tuned − reasoned |
|---|---|---|---|---|---|
| oss20 | no | 77.9 [71.0, 84.2] | 81.7 [76.6, 86.6] | −2.5 [−7.3, +2.0] | −6.3 [−11.7, −1.0] |
| oss120 | no | 79.2 [73.8, 84.4] | 84.0 [79.5, 87.9] | −3.8 [−8.8, +1.5] | −8.5 [−13.5, −3.5] |
| q36 | no | 83.5 [78.2, 88.3] | 82.7 [77.7, 87.1] | −8.0 [−12.6, −3.5] | −7.3 [−12.8, −2.0] |
| oss20 | yes | 96.2 [93.9, 98.1] | 92.0 [89.0, 94.7] | −1.2 [−4.2, +1.6] | +3.0 [+0.5, +5.4] |
| oss120 | yes | 94.7 [92.2, 97.0] | 93.0 [90.1, 95.6] | +0.2 [−3.0, +3.4] | +2.0 [+0.3, +3.7] |
| q36 | yes | 94.2 [91.7, 96.5] | 90.2 [85.9, 93.8] | +0.8 [−2.4, +4.0] | +4.8 [+1.8, +8.6] |

Other System One models in Keyu's runs, same 399 answers, same 30-label cut-off rule (all types; per-type rows in `J/out/j1_sys1.csv`).
Only Jev is competitive. clm-latest ranks below chance. clm-raw has only 80 items and is skipped.

| model | AUROC no ref | acc tuned, no ref | AUROC ref | acc tuned, ref |
|---|---|---|---|---|
| Jev | 0.844 | 75.4 [69.9, 80.6] | 0.984 | 95.0 [92.3, 97.4] |
| jeff (Qwen3.5 0.8B) | 0.752 | 68.4 [62.8, 74.0] | 0.899 | 83.0 [77.5, 88.0] |
| laya | 0.659 | 59.4 [51.2, 68.0] | 0.653 | 60.1 [51.8, 68.6] |
| clm-latest | 0.394 | 40.9 [35.1, 47.1] | 0.444 | 45.6 [39.4, 51.8] |

## J2: gut or reasoning? (EXPLORATORY)

**Ranking.** Jev's AUROC matches the gut's in every type and condition (table above). Spearman of Jev's p with each gut margin: 0.82,
0.77, 0.93 without the reference (oss20, oss120, q36) and 0.90, 0.87, 0.94 with it. Gut vs gut across jurors: 0.78 to 0.85 and 0.85 to
0.89. Within each type the picture is the same (Jev vs gut 0.82 to 0.87, gut vs gut 0.73 to 0.86). Reasoning has no score, so it is not
in this comparison.

**Type profile.** Conceptual minus computational accuracy, points.

| ref | Jev tuned | tuned gut | reasoned | Jev − gut | Jev − reasoned |
|---|---|---|---|---|---|
| no | +11.2 [−5.5, +28.0] | +13.8 [+0.1, +29.9] | −5.4 [−16.8, +5.8] | −2.5 [−15.9, +9.9] | +16.6 [+3.3, +31.1] |
| yes | −10.3 [−17.7, −4.5] | −7.2 [−13.5, −2.4] | −10.1 [−17.1, −3.9] | −3.2 [−13.2, +5.9] | −0.2 [−4.6, +4.5] |

**Reference effect.** With minus without, points.

| type | Jev tuned | Jev 0.5 | tuned gut | reasoned | Jev − gut | Jev − reasoned |
|---|---|---|---|---|---|---|
| conceptual | +9.5 [+3.4, +16.3] | +3.5 [+0.8, +6.8] | +1.7 [+0.3, +3.3] | +8.9 [+4.8, +13.3] | +7.8 [+2.0, +14.2] | +0.6 [−5.6, +7.1] |
| mixed | +19.4 [+13.2, +26.6] | +20.0 [+12.1, +28.4] | +18.9 [+12.3, +26.1] | +6.3 [+2.8, +10.5] | +0.6 [−5.7, +6.6] | +13.2 [+7.1, +19.7] |
| computational | +31.1 [+18.5, +44.7] | +31.1 [+18.7, +44.7] | +22.6 [+10.2, +37.7] | +13.6 [+6.5, +20.4] | +8.4 [+0.3, +15.5] | +17.5 [+7.0, +29.4] |
| all | +19.6 [+14.3, +24.9] | +18.1 [+12.1, +24.1] | +14.9 [+10.0, +20.0] | +8.9 [+5.8, +12.1] | +4.7 [+1.0, +8.2] | +10.6 [+6.0, +15.3] |

The gut gains little on conceptual only because it already accepts every conceptual answer. On mixed and computational, where there
is room, Jev and the gut gain alike (+0.6 and +8.4 apart) and both gain much more than reasoning.

**Error direction** (false accept FA = says "correct" on a wrong answer; false reject FR). Without the reference Jev over-accepts on
mixed and computational, where most answers are wrong. The tuned gut accepts every wrong conceptual answer (FA 1.00, 9 answers).

| ref | type | wrong / right | Jev FA, FR | gut FA, FR | reasoned FA, FR |
|---|---|---|---|---|---|
| no | conceptual | 9 / 107 | 0.11, 0.21 | 1.00, 0.01 | 0.26, 0.21 |
| no | mixed | 94 / 86 | 0.32, 0.15 | 0.21, 0.30 | 0.19, 0.11 |
| no | computational | 66 / 37 | 0.44, 0.08 | 0.25, 0.19 | 0.21, 0.06 |
| yes | conceptual | 9 / 107 | 0.00, 0.11 | 0.89, 0.00 | 0.00, 0.13 |
| yes | mixed | 94 / 86 | 0.03, 0.06 | 0.01, 0.12 | 0.09, 0.09 |
| yes | computational | 66 / 37 | 0.00, 0.00 | 0.00, 0.00 | 0.03, 0.01 |

**Error overlap** (phi between error indicators, averaged over jurors). Without the reference Jev's errors overlap the gut's and
reasoning's equally (0.42 vs 0.43). With the reference they overlap reasoning more (0.61 vs 0.25, difference −0.36 [−0.56, −0.12]).
I read this as a cut-off artifact, not mechanism: with the reference the gut accepts all conceptual answers while Jev and reasoning
reject 11% and 13% of correct ones. The ranking evidence above is the cleaner test.

**Verdict on J2 (exploratory):** gut. Same ranking as our gut, the same gut-shaped type profile without the reference, and the same
large reference gain. Its weak computational accuracy is over-acceptance, not weak ranking (AUROC 0.91).

## J3: routing (EXPLORATORY)

399 test answers. "Δ" is against always reasoning in the same reference world. Bar = BRIEF33 (lower bound ≥ −1.0 and ≥ 30% of
reasoning tokens saved). Cost uses saved per-read costs (OX02 `cost`, juror mean) and Jev input tokens at $0.042 per 1M.

| world | policy | accuracy | Δ vs always reasoning | routed | tokens saved | cost | bar |
|---|---|---|---|---|---|---|---|
| no ref | always reasoning | 82.8 [78.5, 86.8] | 0 | 0% | 0% | $0.587 | n/a |
| no ref | majority of 3 reasoned (3× cost not counted) | 85.2 [80.5, 89.2] | +2.4 [+0.9, +4.1] | 0% | 0% | $0.587 | n/a |
| no ref | tuned gut on conceptual, reasoning on rest | 86.4 [81.8, 90.1] | +3.6 [+1.2, +6.3] | 29% | 18% | $0.505 | fails |
| no ref | constant "correct" on conceptual, reasoning on rest | 86.7 [82.3, 90.5] | +3.9 [+1.3, +6.8] | 29% | 18% | $0.473 | fails |
| no ref | **Jev tuned on conceptual, reasoning on rest** | 83.2 [78.5, 87.4] | +0.4 [−1.5, +2.3] | 29% | 18% | $0.478 | fails |
| no ref | Jev 0.5 on conceptual, reasoning on rest | 83.5 [78.8, 87.7] | +0.7 [−1.2, +2.5] | 29% | 18% | $0.478 | fails |
| no ref | Jev tuned on random answers, same share (500 draws, spread) | 80.7 (78.9 to 82.4) | −2.1 | 29% | | | |
| no ref | Jev tuned on Claude HOLISTIC or MIXED, reasoning on rest | 82.2 [77.6, 86.5] | −0.6 [−2.1, +0.8] | 15% | 10% | $0.527 | fails |
| no ref | tuned gut everywhere | 80.2 [74.6, 85.4] | −2.6 [−8.3, +3.0] | 100% | 100% | $0.147 | unresolved |
| no ref | Jev tuned everywhere | 75.4 [69.9, 80.6] | −7.3 [−12.3, −2.7] | 100% | 100% | $0.023 | fails |
| ref | always reasoning | 91.7 [88.9, 94.3] | 0 | 0% | 0% | $0.492 | n/a |
| ref | majority of 3 reasoned (3× cost not counted) | 93.0 [90.2, 95.5] | +1.2 [−0.1, +2.8] | 0% | 0% | $0.492 | n/a |
| ref | tuned gut on conceptual, reasoning on rest | 93.2 [90.7, 95.5] | +1.5 [−1.1, +4.1] | 29% | 21% | $0.429 | fails |
| ref | **Jev tuned on conceptual, reasoning on rest** | 92.3 [89.3, 94.9] | +0.6 [−0.5, +1.8] | 29% | 21% | $0.396 | fails |
| ref | Jev tuned on random answers, same share (500 draws, spread) | 92.7 (92.0 to 93.4) | +0.9 | 29% | | | |
| ref | tuned gut everywhere | 95.1 [92.7, 97.0] | +3.3 [+0.2, +6.5] | 100% | 100% | $0.180 | holds |
| ref | **Jev tuned everywhere** | 95.0 [92.3, 97.4] | +3.3 [+1.4, +5.1] | 100% | 100% | $0.027 | holds |
| ref | Jev 0.5 everywhere | 93.5 [90.3, 96.2] | +1.8 [−0.7, +4.4] | 100% | 100% | $0.027 | holds |
| ref vs no ref | Jev tuned with ref everywhere, vs reasoning without ref | 95.0 [92.3, 97.4] | +12.2 [+8.6, +16.3] | 100% | 100% | $0.027 | holds |

Paired contrasts:
- **Jev split − gut split:** −3.2 [−6.5, −0.3] without the reference, −0.9 [−3.6, +1.6] with it.
- **Jev with ref everywhere − strongest baselines:** +2.0 [+0.3, +3.7] vs majority of 3 reasoned with ref, +2.0 [+0.3, +3.7] vs the
  best single reasoned juror (oss120), −0.1 [−3.1, +2.8] vs tuned gut with ref everywhere.
- **Without the reference** Jev everywhere loses to every baseline: −9.8 [−14.7, −5.0] vs majority of 3, −8.5 [−13.5, −3.5] vs oss120.

Why the conceptual split saves only 18%: conceptual answers are 29% of the test set but reasoning writes fewer tokens on them (626 vs
1,199 mixed and 1,133 computational, no reference).

## Cost and latency (EXPLORATORY, saved fields)

| read | input tokens / answer | output tokens / answer | $ per 1,000 answers | latency |
|---|---|---|---|---|
| Jev, no ref | 1,382 | 0 | 0.058 | p50 0.22 s, p95 12.3 s, mean 1.9 s |
| Jev, ref | 1,661 | 0 | 0.070 | p50 0.21 s, p95 13.0 s, mean 2.2 s |
| our tuned gut, no ref / ref (3-juror mean) | 1,044 / 1,272 | 1 | 0.37 / 0.45 | not saved; batch of 100: median 2 s |
| our reasoning, no ref (3-juror mean) | 1,034 | 1,015 | 1.47 (oss20 0.45, oss120 0.72, q36 3.24) | not saved; batch of 100: median 13 to 18 s (gpt-oss), 58.5 s (q36) |
| our reasoning, ref | 1,262 | 693 | 1.23 | batch of 100: median 9 to 10 s (gpt-oss), 53.5 s (q36) |

Token counts for our reads are on the 399 test answers. Jev counts its own wrapper with its own tokenizer. Jev latency is per call from
Keyu's `items.csv` (915 calls, includes network and retries, so the p95 tail is long). Our reads saved no
per-call latency. OX02 logs only give the wall time of each chunk of 100 parallel requests, which bounds the slowest call in the chunk.
Cost per BFF answer: Jev about 6 times cheaper than our gut read and 25 times cheaper than reasoning.

## Robustness (BRIEF27, where relevant)

- **R1, R10 fail by design:** seen data, and the type split came from OX02 on these items. Everything is exploratory.
- **R3 holds:** gold is unanimous expert labels (456 items, matches Jev's `human` on all of them).
- **R4:** gpt-oss (oss20, oss120) and Qwen (q36) give the same sign for Jev − reasoning in both conditions (J1 per-juror table).
- **R5 not done:** no duplicate Jev reads and no OX02 duplicates on these arms, so no noise floor. Cut-off noise is shown instead
  (200 draws of 30 labels).
- **R7:** strongest baselines included: majority of 3 reasoned judges, best single juror, constant "correct", random routing.
- **R8:** about 70 intervals across J1 to J3. At 95%, about 3 or 4 would exclude 0 by chance; read single borderline intervals
  (for example Jev split − gut split, upper bound −0.3) with that in mind.
- **R2, R6, R9, R11, R12:** not applicable to a $0 exploratory read.

## Fresh Jev reads (not run, no key)

`J/code/run_jev_fresh.py` runs Jev on all 1,380 Track R items (C1 840 and C3 540, cal and test), absolute items as a yes/no Noul and
pairwise items as an A/B Choice, no reference, pinned to jev-1.13.0, cached per item. The mock run passes offline (1,380 items, 0 errors,
`J/fresh/predictions_mock.jsonl`), and without a key it exits with "Set TYPESAFE_API_KEY first". Once a key exists:

```bash
cd ~/Downloads/llm-juries-research/interp_oct17
export TYPESAFE_API_KEY=...        # console.typesafe.ai
../.venv/bin/python overturn/freshroute/J/code/run_jev_fresh.py --limit 40     # pilot, about $0.002
../.venv/bin/python overturn/freshroute/J/code/run_jev_fresh.py                # full, under $0.10, about 6 minutes at 8 workers
```

Output: `overturn/freshroute/J/fresh/predictions.jsonl` (set, id, format, split, gold, p, latency, in_tok, jev_model). Next step: tune
the cut-off on the cal rows per benchmark (as C1 and C3 do for the gut) and rerun the J3 policies with Track R's blind labels in place of
BFF types. That would be the first non-exploratory Jev number.

## Cost of this track

$0. No API or Modal calls. About 1 hour of agent time.

<!-- done -->
