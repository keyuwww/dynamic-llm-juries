# Experiment 3 pilot: 50 MMLU-Pro pairs (from the 849 test pairs, seed 0)

Format: Response 1 / Response 2, `VERDICT: 1|2`, one re-ask restricted to 1 or 2 (E3-2). **Gate: every judge < 5% unreadable verdicts (own output, before the re-ask) in every round.**

| judge | round | n | unreadable % (no VERDICT line / cut off) | re-ask failed = no vote | abstained | median out tokens | p90 out tokens | gate |
|---|---|---|---|---|---|---|---|---|
| qwen3.5-4b | round 0 | 50 | 4.0 (0 / 2) | 0 | 0 | 250 | 1859 | pass |
| qwen3.5-4b | evidence r1 | 30 | 0.0 (0 / 0) | 0 | 0 | 229 | 430 | pass |
| qwen3.5-4b | self r1 | 30 | 3.3 (0 / 1) | 0 | 0 | 250 | 768 | pass |
| qwen3.5-9b | round 0 | 50 | 0.0 (0 / 0) | 0 | 0 | 279 | 486 | pass |
| qwen3.5-9b | evidence r1 | 30 | 3.3 (0 / 1) | 0 | 0 | 235 | 319 | pass |
| qwen3.5-9b | self r1 | 30 | 0.0 (0 / 0) | 0 | 0 | 225 | 347 | pass |
| gpt-oss-20b | round 0 | 50 | 0.0 (0 / 0) | 0 | 0 | 155 | 391 | pass |
| gpt-oss-20b | evidence r1 | 30 | 3.3 (0 / 1) | 0 | 0 | 198 | 326 | pass |
| gpt-oss-20b | self r1 | 30 | 0.0 (0 / 0) | 0 | 0 | 205 | 405 | pass |
| glm-4.7-flash | round 0 | 50 | 0.0 (0 / 0) | 0 | 0 | 152 | 244 | pass |
| glm-4.7-flash | evidence r1 | 30 | 0.0 (0 / 0) | 0 | 0 | 112 | 200 | pass |
| glm-4.7-flash | self r1 | 30 | 0.0 (0 / 0) | 0 | 0 | 92 | 125 | pass |
| llama-3.3-70b | round 0 | 50 | 0.0 (0 / 0) | 0 | 0 | 219 | 349 | pass |
| llama-3.3-70b | evidence r1 | 30 | 0.0 (0 / 0) | 0 | 0 | 203 | 318 | pass |
| llama-3.3-70b | self r1 | 30 | 0.0 (0 / 0) | 0 | 0 | 115 | 158 | pass |

**Gate: PASSED**

## Descriptive (not a test; 50 pairs, 30 split)

| judge | round-0 acc % | evidence r1 changed verdict (of split) | self r1 changed |
|---|---|---|---|
| qwen3.5-4b | 66.0 | 8 | 3 |
| qwen3.5-9b | 60.0 | 7 | 1 |
| gpt-oss-20b | 64.0 | 8 | 2 |
| glm-4.7-flash | 52.0 | 12 | 1 |
| llama-3.3-70b | 52.0 | 6 | 1 |

| condition | acc % |
|---|---|
| MV (round 0) | 64.0 |
| D1 evidence debate | 60.0 |
| S self-revision | 66.0 |
