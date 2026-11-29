# Round-0 gate

## Round-0 headroom (547 pairs × 3 judges)

| category | n | % |
|---|---|---|
| unanimous_correct | 304 | 55.6 |
| majority_correct | 137 | 25.0 |
| minority_correct | 64 | 11.7 |
| tie_some_right | 1 | 0.2 |
| all_wrong | 41 | 7.5 |

**Competence-backed headroom** (majority wrong or tied, and at least one right judge certified): **9.9%** [7.4, 12.5] (54 pairs). Gate: >= 5%.
Sensitivity, certified from the `MY ANSWER:` line only (no follow-up answers): 9.5% [7.3, 12.1] (52 pairs).

Split pairs (judges disagree, will be debated): 202 (36.9%)

| judge | acc | acc, not forced | abstain % | cut off (forced) % | certified % | certified, line only % | own answer via follow-up % | median tokens |
|---|---|---|---|---|---|---|---|---|
| qwen3.5-4b | 0.781 | 0.799 | 0.0 | 8.2 | 70.0 | 64.5 | 10.1 | 602 |
| qwen3.5-9b | 0.810 | 0.823 | 0.2 | 6.0 | 74.0 | 70.7 | 5.7 | 457 |
| gpt-oss-20b | 0.697 | 0.700 | 0.0 | 2.6 | 65.3 | 64.5 | 1.8 | 200 |
