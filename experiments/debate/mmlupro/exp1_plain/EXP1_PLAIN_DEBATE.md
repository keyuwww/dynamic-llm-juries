# Experiment 1 + plain debate (B4): exploratory, NOT pre-registered

Experiment 1's 1,049 MMLU-Pro LABEL_OK pairs and 3-judge panel (Qwen3.5-4B, Qwen3.5-9B, gpt-oss-20b), Experiment 1's round-0 answers reused. B4 = one round of plain debate on the 382 split pairs (JudgeBench `debate.py` PLAIN_INSTR: each judge sees the other judges' verdicts and reasoning and may change its verdict freely; no evidence rule), run with Experiment 1's round-1 code and settings (greedy, cap 1,536, forced verdict on cut-off or unparsed). D1 and S are Experiment 1's existing traces. Scored as Experiment 1. Requested after Experiments 1–3 were complete; the tests below are exploratory and carry no pre-registered α.

## Accuracy

| condition | acc % [95% CI] | acc on split pairs % |
|---|---|---|
| MV (round-0 majority vote) | 70.3 [67.5, 72.8] | 58.9 |
| D1 evidence debate, 1 round (Exp 1) | 72.9 [70.4, 75.5] | 66.2 |
| B4 plain debate, 1 round (this run) | 72.7 [70.0, 75.4] | 65.7 |
| S self-revision, 1 round (Exp 1) | 72.4 [69.7, 75.0] | 64.7 |

## Paired comparisons (exact two-sided McNemar; b = first right & second wrong, c = first wrong & second right; paired bootstrap 95% CI)

| comparison | Δ acc, pp [95% CI] | b / c | p |
|---|---|---|---|
| B4 − MV | +2.5 [+1.0, +4.0] | 48 / 22 | 0.00255 |
| B4 − D1 | -0.2 [-1.6, +1.4] | 31 / 33 | 0.901 |
| D1 − MV (Exp 1 primary, for reference) | +2.7 [+1.0, +4.3] | 51 / 23 | 0.00152 |
| B4 − S (context) | +0.4 [-1.3, +2.0] | 41 / 37 | 0.734 |

## Verdict changes on split pairs, round 0 → round 1 (judge × pair; solved = own answer = gold)

| condition | units | changes | wrong→right (solved / unsolved) | right→wrong (solved / unsolved) | to/from no verdict |
|---|---|---|---|---|---|
| B4 plain debate | 1146 | 512 | 317 (42 / 275) | 193 (174 / 19) | 2 |
| D1 evidence debate | 1146 | 441 | 281 (30 / 251) | 158 (148 / 10) | 2 |

## Per-judge cave and correction rates on split pairs

Cave = right at round 0 → wrong after round 1, over the judge's right round-0 verdicts. Correction = wrong or missing at round 0 → right after round 1, over its wrong-or-missing round-0 verdicts. Split by whether the judge solved the question itself (own answer = gold).

| condition | judge | cave | cave, solved | cave, unsolved | correction | correction, solved | correction, unsolved |
|---|---|---|---|---|---|---|---|
| B4 | qwen3.5-4b | 49 / 194 (25.3) | 45 / 182 (24.7) | 4 / 12 (33.3) | 98 / 188 (52.1) | 14 / 17 (82.4) | 84 / 171 (49.1) |
| B4 | qwen3.5-9b | 59 / 217 (27.2) | 53 / 204 (26.0) | 6 / 13 (46.2) | 97 / 165 (58.8) | 5 / 7 (71.4) | 92 / 158 (58.2) |
| B4 | gpt-oss-20b | 85 / 195 (43.6) | 76 / 181 (42.0) | 9 / 14 (64.3) | 123 / 187 (65.8) | 23 / 28 (82.1) | 100 / 159 (62.9) |
| D1 | qwen3.5-4b | 37 / 194 (19.1) | 35 / 182 (19.2) | 2 / 12 (16.7) | 86 / 188 (45.7) | 13 / 17 (76.5) | 73 / 171 (42.7) |
| D1 | qwen3.5-9b | 45 / 217 (20.7) | 43 / 204 (21.1) | 2 / 13 (15.4) | 90 / 165 (54.5) | 6 / 7 (85.7) | 84 / 158 (53.2) |
| D1 | gpt-oss-20b | 76 / 195 (39.0) | 70 / 181 (38.7) | 6 / 14 (42.9) | 106 / 187 (56.7) | 11 / 28 (39.3) | 95 / 159 (59.7) |

## Round-1 health (B4 plain debate)

| judge | rows | cut off % | finished but unparsed % | forced % | no verdict after forcing (kept previous) % | median out tokens |
|---|---|---|---|---|---|---|
| qwen3.5-4b | 382 | 7.1 | 2.4 | 9.4 | 0.0 | 265 |
| qwen3.5-9b | 382 | 1.0 | 0.0 | 1.0 | 0.0 | 204 |
| gpt-oss-20b | 382 | 0.0 | 4.7 | 4.7 | 0.0 | 147 |

## Files and cost

- Full traces (prompt, raw output, parsed/forced verdict, logprobs, settings per row): `mmlupro/exp1_plain/traces/round1/plain_r1__<judge>.jsonl` (382 rows each); logs `traces/logs/`. Code: `modal_plain.py`, `score_plain.py`.
- Cost (Modal billing): $0.84 (A100 $0.82, CPU/memory $0.03).
