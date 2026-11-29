## Experiment 1 vs Experiment 2 on the same 1,049 MMLU-Pro pairs (descriptive)

Exp 1 panel: qwen3.5-4b, qwen3.5-9b, gpt-oss-20b (split pairs 382). Exp 2 panel: gpt-oss-20b, gemma-3-12b, mistral-small-3.2-24b, llama-3.1-8b, phi-4 (split MMLU-Pro pairs 640).

| condition | Exp 1 acc [95% CI] | Exp 2 acc [95% CI] |
|---|---|---|
| MV | 70.3 [67.5, 72.8] | 62.4 [59.3, 65.4] |
| D1 | 72.9 [70.2, 75.5] | 61.3 [58.3, 64.2] |
| S | 72.4 [69.7, 75.1] | 62.6 [59.8, 65.5] |

| | Exp 1 | Exp 2 |
|---|---|---|
| D1 − MV, pp (McNemar b / c, p) | +2.7 (51 / 23, p = 0.00152) | -1.1 (48 / 60, p = 0.29) |
| D1 − S, pp (McNemar b / c, p) | +0.6 (43 / 37, p = 0.576) | -1.3 (62 / 76, p = 0.268) |
| S − MV, pp (McNemar b / c, p) | +2.1 (42 / 20, p = 0.00715) | +0.2 (46 / 44, p = 0.916) |

| single judge | experiment | acc |
|---|---|---|
| qwen3.5-4b | Exp 1 | 67.3 |
| qwen3.5-9b | Exp 1 | 69.5 |
| gpt-oss-20b | Exp 1 | 67.4 |
| gpt-oss-20b | Exp 2 | 67.8 |
| gemma-3-12b | Exp 2 | 58.0 |
| mistral-small-3.2-24b | Exp 2 | 60.8 |
| llama-3.1-8b | Exp 2 | 54.8 |
| phi-4 | Exp 2 | 60.4 |

## Judge error correlation on the 1,049 MMLU-Pro pairs (descriptive)

Pearson correlation of the judges' round-0 error indicators (no verdict = wrong). Higher = the judges tend to be wrong on the same pairs, which leaves fewer pairs where a minority of right judges can win the debate.

### Experiment 1 panel

| judge pair | error correlation | both wrong % | either wrong % |
|---|---|---|---|
| qwen3.5-4b – qwen3.5-9b | 0.505 | 20.9 | 42.3 |
| qwen3.5-4b – gpt-oss-20b | 0.430 | 20.1 | 45.2 |
| qwen3.5-9b – gpt-oss-20b | 0.392 | 18.4 | 44.7 |
| **mean over 3 pairs** | **0.442** | | |

### Experiment 2 panel

| judge pair | error correlation | both wrong % | either wrong % |
|---|---|---|---|
| gpt-oss-20b – gemma-3-12b | 0.380 | 22.3 | 52.0 |
| gpt-oss-20b – mistral-small-3.2-24b | 0.424 | 22.3 | 49.1 |
| gpt-oss-20b – llama-3.1-8b | 0.206 | 19.4 | 58.1 |
| gpt-oss-20b – phi-4 | 0.410 | 22.1 | 49.7 |
| gemma-3-12b – mistral-small-3.2-24b | 0.484 | 28.1 | 53.1 |
| gemma-3-12b – llama-3.1-8b | 0.340 | 27.4 | 59.9 |
| gemma-3-12b – phi-4 | 0.464 | 27.8 | 53.8 |
| mistral-small-3.2-24b – llama-3.1-8b | 0.319 | 25.5 | 58.9 |
| mistral-small-3.2-24b – phi-4 | 0.477 | 26.9 | 51.9 |
| llama-3.1-8b – phi-4 | 0.335 | 26.0 | 58.7 |
| **mean over 10 pairs** | **0.384** | | |

Mean pairwise error correlation: **Exp 1 0.442**, **Exp 2 0.384**.
