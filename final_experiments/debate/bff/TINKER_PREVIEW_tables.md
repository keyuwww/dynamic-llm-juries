# ROUGH PREVIEW: BFF headroom from the team's 8-judge Tinker run (condition 'none')

Different prompts/settings from our pipeline (one verdict per judge, no solve step). Items: 456 (unanimous labels, minus fc9858ab); gold mismatches between the file and VERDICTS: 0.

## Per judge

| judge | family | fits L4 | accuracy, unparsed = wrong | accuracy, unparsed = INCORRECT (team rule) | unparsed |
|---|---|---|---|---|---|
| gpt-oss-120b | gpt-oss |  | 71.3 | 85.5 | 75 |
| gpt-oss-20b | gpt-oss | ✓ | 61.4 | 82.5 | 127 |
| deepseek-v3.1 | DeepSeek |  | 80.0 | 80.5 | 3 |
| qwen3.6-35b-a3b | Qwen |  | 62.7 | 76.3 | 91 |
| qwen3.5-4b | Qwen | ✓ | 67.5 | 74.3 | 49 |
| nemotron3-super-120b | Nemotron |  | 69.5 | 73.9 | 26 |
| qwen3.5-9b | Qwen | ✓ | 68.0 | 73.7 | 51 |
| nemotron3-nano-30b | Nemotron |  | 66.7 | 66.7 | 0 |

## Our panel: Qwen3.5-4B, Qwen3.5-9B, gpt-oss-20b

| policy | unanimous correct | majority correct | minority correct [95% CI] | split (tie, half right) | all wrong | no verdict | judges disagree | MV accuracy |
|---|---|---|---|---|---|---|---|---|
| abstain | 65.6 | 7.2 | **6.6** [4.3, 9.2] | 3.5 | 14.0 | 3.1 | 17.3 | 76.8 |
| unparsed = INCORRECT | 60.7 | 16.9 | **14.5** [11.1, 18.2] | 0.0 | 7.9 | 0.0 | 31.4 | 77.6 |

Items where all three of our judges parsed: 301 of 456.

## All 56 3-judge panels (policy: abstain), sorted by minority-correct share

| rank | panel | families | fits L4 | MV acc | best judge (acc) | MV − best | minority correct | split | disagree | mean pairwise error corr. |
|---|---|---|---|---|---|---|---|---|---|---|
| 1 | nemotron3-nano-30b, nemotron3-super-120b, qwen3.5-9b | 2 |  | 73.0 | nemotron3-super-120b (69.5) | +3.5 | 14.7 | 4.8 | 38.6 | 0.29 |
| 2 | deepseek-v3.1, nemotron3-nano-30b, nemotron3-super-120b | 2 |  | 77.2 | deepseek-v3.1 (80.0) | -2.9 | 14.0 | 2.4 | 39.9 | 0.30 |
| 3 | deepseek-v3.1, nemotron3-nano-30b, qwen3.5-4b | 3 ✓ |  | 77.0 | deepseek-v3.1 (80.0) | -3.1 | 12.7 | 6.4 | 38.6 | 0.32 |
| 4 | nemotron3-nano-30b, nemotron3-super-120b, qwen3.5-4b | 2 |  | 74.3 | nemotron3-super-120b (69.5) | +4.8 | 12.7 | 6.1 | 37.9 | 0.33 |
| 5 | nemotron3-nano-30b, nemotron3-super-120b, qwen3.6-35b-a3b | 2 |  | 75.9 | nemotron3-super-120b (69.5) | +6.4 | 12.5 | 7.7 | 41.0 | 0.23 |
| 6 | deepseek-v3.1, nemotron3-nano-30b, qwen3.5-9b | 3 ✓ |  | 77.0 | deepseek-v3.1 (80.0) | -3.1 | 11.6 | 4.8 | 39.3 | 0.29 |
| 7 | nemotron3-nano-30b, qwen3.5-4b, qwen3.5-9b | 2 |  | 73.7 | qwen3.5-9b (68.0) | +5.7 | 11.4 | 7.5 | 35.5 | 0.36 |
| 8 | gpt-oss-120b, nemotron3-nano-30b, nemotron3-super-120b | 2 |  | 79.8 | gpt-oss-120b (71.3) | +8.6 | 11.2 | 5.3 | 38.8 | 0.22 |
| 9 | nemotron3-nano-30b, qwen3.5-4b, qwen3.6-35b-a3b | 2 |  | 75.7 | qwen3.5-4b (67.5) | +8.1 | 10.5 | 8.1 | 37.3 | 0.29 |
| 10 | deepseek-v3.1, nemotron3-nano-30b, qwen3.6-35b-a3b | 3 ✓ |  | 79.8 | deepseek-v3.1 (80.0) | -0.2 | 10.1 | 9.6 | 40.6 | 0.24 |
| 11 | deepseek-v3.1, qwen3.5-4b, qwen3.5-9b | 2 |  | 77.0 | deepseek-v3.1 (80.0) | -3.1 | 9.4 | 3.7 | 19.1 | 0.51 |
| 12 | gpt-oss-120b, nemotron3-nano-30b, qwen3.5-4b | 3 ✓ |  | 79.4 | gpt-oss-120b (71.3) | +8.1 | 9.2 | 6.8 | 36.6 | 0.27 |
| 13 | gpt-oss-120b, nemotron3-nano-30b, qwen3.5-9b | 3 ✓ |  | 79.6 | gpt-oss-120b (71.3) | +8.3 | 9.2 | 7.5 | 37.3 | 0.24 |
| 14 | nemotron3-nano-30b, qwen3.5-9b, qwen3.6-35b-a3b | 2 |  | 76.5 | qwen3.5-9b (68.0) | +8.6 | 9.2 | 9.4 | 38.2 | 0.28 |
| 15 | deepseek-v3.1, gpt-oss-120b, nemotron3-nano-30b | 3 ✓ |  | 83.1 | deepseek-v3.1 (80.0) | +3.1 | 9.0 | 5.9 | 38.2 | 0.23 |
| 16 | gpt-oss-20b, nemotron3-nano-30b, nemotron3-super-120b | 2 |  | 78.1 | nemotron3-super-120b (69.5) | +8.6 | 8.8 | 10.1 | 37.5 | 0.25 |
| 17 | deepseek-v3.1, gpt-oss-20b, nemotron3-nano-30b | 3 ✓ |  | 81.1 | deepseek-v3.1 (80.0) | +1.1 | 8.3 | 12.1 | 38.8 | 0.22 |
| 18 | deepseek-v3.1, gpt-oss-120b, nemotron3-super-120b | 3 ✓ |  | 81.1 | deepseek-v3.1 (80.0) | +1.1 | 8.1 | 3.9 | 22.1 | 0.42 |
| 19 | gpt-oss-20b, nemotron3-nano-30b, qwen3.5-9b | 3 ✓ |  | 78.3 | qwen3.5-9b (68.0) | +10.3 | 8.1 | 10.1 | 36.2 | 0.24 |
| 20 | deepseek-v3.1, nemotron3-super-120b, qwen3.5-4b | 3 ✓ |  | 78.7 | deepseek-v3.1 (80.0) | -1.3 | 7.9 | 3.5 | 21.1 | 0.51 |
| 21 | gpt-oss-20b, nemotron3-nano-30b, qwen3.5-4b | 3 ✓ |  | 77.4 | qwen3.5-4b (67.5) | +9.9 | 7.9 | 9.6 | 36.0 | 0.28 |
| 22 | gpt-oss-120b, nemotron3-nano-30b, qwen3.6-35b-a3b | 3 ✓ |  | 80.7 | gpt-oss-120b (71.3) | +9.4 | 7.7 | 7.9 | 37.1 | 0.22 |
| 23 | gpt-oss-120b, nemotron3-super-120b, qwen3.5-9b | 3 ✓ |  | 79.2 | gpt-oss-120b (71.3) | +7.9 | 7.7 | 3.1 | 21.7 | 0.41 |
| 24 | gpt-oss-20b, nemotron3-nano-30b, qwen3.6-35b-a3b | 3 ✓ |  | 77.6 | nemotron3-nano-30b (66.7) | +11.0 | 7.7 | 9.4 | 35.3 | 0.24 |
| 25 | deepseek-v3.1, nemotron3-super-120b, qwen3.5-9b | 3 ✓ |  | 79.4 | deepseek-v3.1 (80.0) | -0.7 | 7.5 | 3.7 | 23.0 | 0.47 |
| 26 | deepseek-v3.1, nemotron3-super-120b, qwen3.6-35b-a3b | 3 ✓ |  | 80.5 | deepseek-v3.1 (80.0) | +0.4 | 7.5 | 4.8 | 23.9 | 0.40 |
| 27 | gpt-oss-120b, nemotron3-super-120b, qwen3.5-4b | 3 ✓ |  | 78.7 | gpt-oss-120b (71.3) | +7.5 | 7.2 | 3.3 | 21.1 | 0.45 |
| 28 | gpt-oss-120b, nemotron3-super-120b, qwen3.6-35b-a3b | 3 ✓ |  | 81.1 | gpt-oss-120b (71.3) | +9.9 | 7.2 | 5.5 | 23.9 | 0.39 |
| 29 | nemotron3-super-120b, qwen3.5-9b, qwen3.6-35b-a3b | 2 |  | 76.8 | nemotron3-super-120b (69.5) | +7.2 | 7.2 | 4.8 | 23.2 | 0.42 |
| 30 | gpt-oss-120b, qwen3.5-4b, qwen3.5-9b | 2 |  | 78.5 | gpt-oss-120b (71.3) | +7.2 | 7.0 | 3.7 | 18.4 | 0.48 |
| 31 | deepseek-v3.1, gpt-oss-20b, qwen3.5-9b | 3 ✓ |  | 81.1 | deepseek-v3.1 (80.0) | +1.1 | 6.8 | 5.9 | 20.2 | 0.39 |
| 32 | nemotron3-super-120b, qwen3.5-4b, qwen3.6-35b-a3b | 2 |  | 77.2 | nemotron3-super-120b (69.5) | +7.7 | 6.8 | 3.5 | 21.9 | 0.44 |
| 33 | gpt-oss-20b, qwen3.5-4b, qwen3.5-9b **(ours)** | 2 | ✓ | 76.8 | qwen3.5-9b (68.0) | +8.8 | 6.6 | 3.5 | 17.3 | 0.48 |
| 34 | gpt-oss-20b, qwen3.5-4b, qwen3.6-35b-a3b | 2 |  | 78.5 | qwen3.5-4b (67.5) | +11.0 | 6.4 | 5.3 | 19.5 | 0.45 |
| 35 | nemotron3-super-120b, qwen3.5-4b, qwen3.5-9b | 2 |  | 76.5 | nemotron3-super-120b (69.5) | +7.0 | 6.4 | 4.4 | 19.5 | 0.53 |
| 36 | deepseek-v3.1, gpt-oss-120b, qwen3.5-9b | 3 ✓ |  | 82.7 | deepseek-v3.1 (80.0) | +2.6 | 6.1 | 4.2 | 20.6 | 0.40 |
| 37 | gpt-oss-20b, nemotron3-super-120b, qwen3.5-9b | 3 ✓ |  | 78.3 | nemotron3-super-120b (69.5) | +8.8 | 6.1 | 4.8 | 20.0 | 0.43 |
| 38 | deepseek-v3.1, gpt-oss-120b, qwen3.5-4b | 3 ✓ |  | 82.2 | deepseek-v3.1 (80.0) | +2.2 | 5.9 | 3.3 | 19.3 | 0.43 |
| 39 | deepseek-v3.1, qwen3.5-4b, qwen3.6-35b-a3b | 2 |  | 80.3 | deepseek-v3.1 (80.0) | +0.2 | 5.9 | 3.5 | 19.7 | 0.43 |
| 40 | gpt-oss-120b, qwen3.5-4b, qwen3.6-35b-a3b | 2 |  | 80.9 | gpt-oss-120b (71.3) | +9.6 | 5.9 | 4.8 | 20.4 | 0.44 |
| 41 | deepseek-v3.1, qwen3.5-9b, qwen3.6-35b-a3b | 2 |  | 80.5 | deepseek-v3.1 (80.0) | +0.4 | 5.7 | 5.5 | 21.5 | 0.42 |
| 42 | deepseek-v3.1, gpt-oss-20b, nemotron3-super-120b | 3 ✓ |  | 81.6 | deepseek-v3.1 (80.0) | +1.5 | 5.5 | 6.1 | 20.6 | 0.43 |
| 43 | deepseek-v3.1, gpt-oss-120b, qwen3.6-35b-a3b | 3 ✓ |  | 83.3 | deepseek-v3.1 (80.0) | +3.3 | 5.3 | 2.4 | 18.6 | 0.39 |
| 44 | gpt-oss-120b, qwen3.5-9b, qwen3.6-35b-a3b | 2 |  | 80.3 | gpt-oss-120b (71.3) | +9.0 | 5.3 | 5.5 | 20.4 | 0.43 |
| 45 | gpt-oss-20b, nemotron3-super-120b, qwen3.6-35b-a3b | 3 ✓ |  | 79.6 | nemotron3-super-120b (69.5) | +10.1 | 5.3 | 6.1 | 21.5 | 0.41 |
| 46 | qwen3.5-4b, qwen3.5-9b, qwen3.6-35b-a3b | 1 |  | 76.5 | qwen3.5-9b (68.0) | +8.6 | 5.3 | 4.4 | 18.4 | 0.50 |
| 47 | deepseek-v3.1, gpt-oss-20b, qwen3.5-4b | 3 ✓ |  | 82.0 | deepseek-v3.1 (80.0) | +2.0 | 5.0 | 4.8 | 19.1 | 0.43 |
| 48 | gpt-oss-120b, gpt-oss-20b, nemotron3-nano-30b | 2 |  | 81.8 | gpt-oss-120b (71.3) | +10.5 | 5.0 | 7.7 | 32.5 | 0.26 |
| 49 | gpt-oss-20b, nemotron3-super-120b, qwen3.5-4b | 3 ✓ |  | 78.5 | nemotron3-super-120b (69.5) | +9.0 | 5.0 | 4.8 | 19.5 | 0.48 |
| 50 | deepseek-v3.1, gpt-oss-20b, qwen3.6-35b-a3b | 3 ✓ |  | 82.5 | deepseek-v3.1 (80.0) | +2.4 | 4.6 | 5.7 | 18.9 | 0.39 |
| 51 | gpt-oss-20b, qwen3.5-9b, qwen3.6-35b-a3b | 2 |  | 78.9 | qwen3.5-9b (68.0) | +11.0 | 4.6 | 5.3 | 18.9 | 0.43 |
| 52 | gpt-oss-120b, gpt-oss-20b, qwen3.5-9b | 2 |  | 82.9 | gpt-oss-120b (71.3) | +11.6 | 4.4 | 4.6 | 16.9 | 0.45 |
| 53 | gpt-oss-120b, gpt-oss-20b, nemotron3-super-120b | 2 |  | 83.1 | gpt-oss-120b (71.3) | +11.8 | 3.5 | 4.6 | 18.0 | 0.47 |
| 54 | deepseek-v3.1, gpt-oss-120b, gpt-oss-20b | 2 |  | 85.3 | deepseek-v3.1 (80.0) | +5.3 | 3.3 | 3.7 | 15.6 | 0.43 |
| 55 | gpt-oss-120b, gpt-oss-20b, qwen3.5-4b | 2 |  | 82.9 | gpt-oss-120b (71.3) | +11.6 | 3.3 | 3.5 | 16.9 | 0.49 |
| 56 | gpt-oss-120b, gpt-oss-20b, qwen3.6-35b-a3b | 2 |  | 84.4 | gpt-oss-120b (71.3) | +13.2 | 3.3 | 4.4 | 16.2 | 0.48 |

Our panel ranks 33 of 56 triples on minority-correct share (abstain).

## All 56 5-judge panels (policy: abstain), sorted by minority-correct share

| rank | panel | families | fits L4 | MV acc | best judge (acc) | MV − best | minority correct | split | disagree | mean pairwise error corr. |
|---|---|---|---|---|---|---|---|---|---|---|
| 1 | deepseek-v3.1, nemotron3-nano-30b, nemotron3-super-120b, qwen3.5-4b, qwen3.5-9b | 3 ✓ |  | 77.2 | deepseek-v3.1 (80.0) | -2.9 | 16.7 | 3.1 | 46.7 | 0.39 |
| 2 | deepseek-v3.1, nemotron3-nano-30b, nemotron3-super-120b, qwen3.5-4b, qwen3.6-35b-a3b | 3 ✓ |  | 77.9 | deepseek-v3.1 (80.0) | -2.2 | 15.8 | 3.3 | 48.0 | 0.35 |
| 3 | deepseek-v3.1, nemotron3-nano-30b, nemotron3-super-120b, qwen3.5-9b, qwen3.6-35b-a3b | 3 ✓ |  | 78.7 | deepseek-v3.1 (80.0) | -1.3 | 15.6 | 3.3 | 49.1 | 0.33 |
| 4 | gpt-oss-120b, nemotron3-nano-30b, nemotron3-super-120b, qwen3.5-4b, qwen3.5-9b | 3 ✓ |  | 77.9 | gpt-oss-120b (71.3) | +6.6 | 15.6 | 3.1 | 45.4 | 0.36 |
| 5 | gpt-oss-20b, nemotron3-nano-30b, nemotron3-super-120b, qwen3.5-4b, qwen3.5-9b | 3 ✓ |  | 76.5 | nemotron3-super-120b (69.5) | +7.0 | 15.6 | 3.5 | 45.6 | 0.37 |
| 6 | nemotron3-nano-30b, nemotron3-super-120b, qwen3.5-4b, qwen3.5-9b, qwen3.6-35b-a3b | 2 |  | 75.9 | nemotron3-super-120b (69.5) | +6.4 | 15.6 | 4.6 | 46.9 | 0.37 |
| 7 | deepseek-v3.1, gpt-oss-20b, nemotron3-nano-30b, nemotron3-super-120b, qwen3.5-9b | 4 ✓ |  | 78.7 | deepseek-v3.1 (80.0) | -1.3 | 15.4 | 3.3 | 47.4 | 0.33 |
| 8 | deepseek-v3.1, nemotron3-nano-30b, qwen3.5-4b, qwen3.5-9b, qwen3.6-35b-a3b | 3 ✓ |  | 77.0 | deepseek-v3.1 (80.0) | -3.1 | 15.4 | 4.8 | 46.7 | 0.37 |
| 9 | deepseek-v3.1, gpt-oss-120b, nemotron3-nano-30b, nemotron3-super-120b, qwen3.5-4b | 4 ✓ |  | 78.9 | deepseek-v3.1 (80.0) | -1.1 | 15.1 | 2.2 | 46.1 | 0.35 |
| 10 | deepseek-v3.1, gpt-oss-20b, nemotron3-nano-30b, qwen3.5-4b, qwen3.5-9b | 4 ✓ |  | 78.5 | deepseek-v3.1 (80.0) | -1.5 | 15.1 | 4.8 | 46.3 | 0.35 |
| 11 | deepseek-v3.1, gpt-oss-20b, nemotron3-nano-30b, nemotron3-super-120b, qwen3.5-4b | 4 ✓ |  | 78.9 | deepseek-v3.1 (80.0) | -1.1 | 14.9 | 3.3 | 46.9 | 0.35 |
| 12 | deepseek-v3.1, gpt-oss-20b, nemotron3-nano-30b, nemotron3-super-120b, qwen3.6-35b-a3b | 4 ✓ |  | 79.8 | deepseek-v3.1 (80.0) | -0.2 | 14.7 | 4.4 | 48.9 | 0.31 |
| 13 | deepseek-v3.1, gpt-oss-120b, nemotron3-nano-30b, nemotron3-super-120b, qwen3.5-9b | 4 ✓ |  | 80.0 | deepseek-v3.1 (80.0) | +0.0 | 14.5 | 2.2 | 46.9 | 0.33 |
| 14 | deepseek-v3.1, gpt-oss-120b, nemotron3-nano-30b, qwen3.5-4b, qwen3.5-9b | 4 ✓ |  | 79.8 | deepseek-v3.1 (80.0) | -0.2 | 14.3 | 3.7 | 45.2 | 0.35 |
| 15 | gpt-oss-20b, nemotron3-nano-30b, nemotron3-super-120b, qwen3.5-9b, qwen3.6-35b-a3b | 3 ✓ |  | 78.3 | nemotron3-super-120b (69.5) | +8.8 | 14.3 | 5.3 | 46.9 | 0.32 |
| 16 | deepseek-v3.1, gpt-oss-120b, nemotron3-nano-30b, nemotron3-super-120b, qwen3.6-35b-a3b | 4 ✓ |  | 80.9 | deepseek-v3.1 (80.0) | +0.9 | 13.8 | 4.6 | 48.2 | 0.30 |
| 17 | deepseek-v3.1, gpt-oss-20b, nemotron3-nano-30b, qwen3.5-9b, qwen3.6-35b-a3b | 4 ✓ |  | 80.7 | deepseek-v3.1 (80.0) | +0.7 | 13.4 | 5.3 | 47.6 | 0.31 |
| 18 | gpt-oss-20b, nemotron3-nano-30b, nemotron3-super-120b, qwen3.5-4b, qwen3.6-35b-a3b | 3 ✓ |  | 78.5 | nemotron3-super-120b (69.5) | +9.0 | 13.4 | 5.7 | 47.1 | 0.34 |
| 19 | gpt-oss-120b, nemotron3-nano-30b, nemotron3-super-120b, qwen3.5-9b, qwen3.6-35b-a3b | 3 ✓ |  | 79.6 | gpt-oss-120b (71.3) | +8.3 | 12.9 | 6.6 | 47.1 | 0.31 |
| 20 | deepseek-v3.1, gpt-oss-20b, nemotron3-nano-30b, qwen3.5-4b, qwen3.6-35b-a3b | 4 ✓ |  | 80.7 | deepseek-v3.1 (80.0) | +0.7 | 12.7 | 6.8 | 47.1 | 0.33 |
| 21 | gpt-oss-120b, nemotron3-nano-30b, nemotron3-super-120b, qwen3.5-4b, qwen3.6-35b-a3b | 3 ✓ |  | 79.6 | gpt-oss-120b (71.3) | +8.3 | 12.5 | 6.1 | 46.9 | 0.33 |
| 22 | gpt-oss-120b, nemotron3-nano-30b, qwen3.5-4b, qwen3.5-9b, qwen3.6-35b-a3b | 3 ✓ |  | 78.9 | gpt-oss-120b (71.3) | +7.7 | 12.5 | 5.7 | 45.4 | 0.35 |
| 23 | gpt-oss-20b, nemotron3-nano-30b, qwen3.5-4b, qwen3.5-9b, qwen3.6-35b-a3b | 3 ✓ |  | 78.5 | qwen3.5-9b (68.0) | +10.5 | 12.3 | 6.1 | 44.7 | 0.36 |
| 24 | deepseek-v3.1, gpt-oss-120b, gpt-oss-20b, nemotron3-nano-30b, nemotron3-super-120b | 3 ✓ |  | 82.7 | deepseek-v3.1 (80.0) | +2.6 | 12.1 | 3.3 | 45.8 | 0.32 |
| 25 | deepseek-v3.1, gpt-oss-120b, nemotron3-super-120b, qwen3.5-4b, qwen3.5-9b | 4 ✓ |  | 79.2 | deepseek-v3.1 (80.0) | -0.9 | 11.8 | 3.3 | 30.7 | 0.46 |
| 26 | deepseek-v3.1, gpt-oss-120b, nemotron3-nano-30b, qwen3.5-4b, qwen3.6-35b-a3b | 4 ✓ |  | 81.6 | deepseek-v3.1 (80.0) | +1.5 | 11.2 | 5.3 | 46.1 | 0.33 |
| 27 | gpt-oss-120b, gpt-oss-20b, nemotron3-nano-30b, qwen3.5-4b, qwen3.5-9b | 3 ✓ |  | 80.9 | gpt-oss-120b (71.3) | +9.6 | 11.2 | 5.3 | 43.6 | 0.35 |
| 28 | deepseek-v3.1, gpt-oss-120b, nemotron3-nano-30b, qwen3.5-9b, qwen3.6-35b-a3b | 4 ✓ |  | 81.8 | deepseek-v3.1 (80.0) | +1.8 | 11.0 | 5.9 | 46.7 | 0.31 |
| 29 | gpt-oss-120b, gpt-oss-20b, nemotron3-nano-30b, nemotron3-super-120b, qwen3.5-9b | 3 ✓ |  | 81.6 | gpt-oss-120b (71.3) | +10.3 | 11.0 | 5.9 | 44.5 | 0.33 |
| 30 | deepseek-v3.1, gpt-oss-20b, nemotron3-super-120b, qwen3.5-4b, qwen3.5-9b | 4 ✓ |  | 78.9 | deepseek-v3.1 (80.0) | -1.1 | 10.7 | 4.2 | 30.0 | 0.47 |
| 31 | deepseek-v3.1, nemotron3-super-120b, qwen3.5-4b, qwen3.5-9b, qwen3.6-35b-a3b | 3 ✓ |  | 78.1 | deepseek-v3.1 (80.0) | -2.0 | 10.7 | 3.7 | 31.4 | 0.46 |
| 32 | gpt-oss-120b, gpt-oss-20b, nemotron3-nano-30b, nemotron3-super-120b, qwen3.6-35b-a3b | 3 ✓ |  | 82.0 | gpt-oss-120b (71.3) | +10.7 | 10.7 | 6.1 | 46.3 | 0.32 |
| 33 | deepseek-v3.1, gpt-oss-120b, gpt-oss-20b, nemotron3-nano-30b, qwen3.5-9b | 4 ✓ |  | 82.7 | deepseek-v3.1 (80.0) | +2.6 | 10.5 | 5.9 | 45.2 | 0.32 |
| 34 | deepseek-v3.1, gpt-oss-20b, nemotron3-super-120b, qwen3.5-9b, qwen3.6-35b-a3b | 4 ✓ |  | 79.8 | deepseek-v3.1 (80.0) | -0.2 | 10.5 | 4.2 | 32.7 | 0.42 |
| 35 | gpt-oss-120b, gpt-oss-20b, nemotron3-nano-30b, nemotron3-super-120b, qwen3.5-4b | 3 ✓ |  | 81.4 | gpt-oss-120b (71.3) | +10.1 | 10.3 | 6.1 | 44.3 | 0.35 |
| 36 | gpt-oss-120b, gpt-oss-20b, nemotron3-nano-30b, qwen3.5-4b, qwen3.6-35b-a3b | 3 ✓ |  | 81.8 | gpt-oss-120b (71.3) | +10.5 | 10.1 | 5.7 | 44.5 | 0.34 |
| 37 | deepseek-v3.1, gpt-oss-120b, gpt-oss-20b, nemotron3-nano-30b, qwen3.5-4b | 4 ✓ |  | 83.6 | deepseek-v3.1 (80.0) | +3.5 | 9.9 | 5.5 | 44.5 | 0.34 |
| 38 | deepseek-v3.1, gpt-oss-120b, nemotron3-super-120b, qwen3.5-9b, qwen3.6-35b-a3b | 4 ✓ |  | 81.4 | deepseek-v3.1 (80.0) | +1.3 | 9.9 | 5.0 | 32.7 | 0.42 |
| 39 | deepseek-v3.1, gpt-oss-20b, qwen3.5-4b, qwen3.5-9b, qwen3.6-35b-a3b | 3 ✓ |  | 79.4 | deepseek-v3.1 (80.0) | -0.7 | 9.9 | 4.8 | 28.9 | 0.45 |
| 40 | gpt-oss-120b, gpt-oss-20b, nemotron3-nano-30b, qwen3.5-9b, qwen3.6-35b-a3b | 3 ✓ |  | 82.5 | gpt-oss-120b (71.3) | +11.2 | 9.9 | 5.5 | 45.0 | 0.33 |
| 41 | gpt-oss-120b, nemotron3-super-120b, qwen3.5-4b, qwen3.5-9b, qwen3.6-35b-a3b | 3 ✓ |  | 78.7 | gpt-oss-120b (71.3) | +7.5 | 9.9 | 3.1 | 30.7 | 0.45 |
| 42 | deepseek-v3.1, gpt-oss-120b, gpt-oss-20b, nemotron3-super-120b, qwen3.5-9b | 4 ✓ |  | 81.1 | deepseek-v3.1 (80.0) | +1.1 | 9.6 | 5.5 | 30.5 | 0.43 |
| 43 | deepseek-v3.1, gpt-oss-120b, nemotron3-super-120b, qwen3.5-4b, qwen3.6-35b-a3b | 4 ✓ |  | 81.4 | deepseek-v3.1 (80.0) | +1.3 | 9.6 | 3.3 | 31.4 | 0.43 |
| 44 | deepseek-v3.1, gpt-oss-20b, nemotron3-super-120b, qwen3.5-4b, qwen3.6-35b-a3b | 4 ✓ |  | 80.7 | deepseek-v3.1 (80.0) | +0.7 | 9.6 | 3.7 | 31.4 | 0.44 |
| 45 | gpt-oss-120b, gpt-oss-20b, nemotron3-super-120b, qwen3.5-4b, qwen3.6-35b-a3b | 3 ✓ |  | 80.3 | gpt-oss-120b (71.3) | +9.0 | 9.4 | 2.4 | 30.3 | 0.45 |
| 46 | deepseek-v3.1, gpt-oss-120b, gpt-oss-20b, nemotron3-nano-30b, qwen3.6-35b-a3b | 4 ✓ |  | 84.2 | deepseek-v3.1 (80.0) | +4.2 | 9.2 | 6.6 | 46.1 | 0.31 |
| 47 | deepseek-v3.1, gpt-oss-120b, qwen3.5-4b, qwen3.5-9b, qwen3.6-35b-a3b | 3 ✓ |  | 80.3 | deepseek-v3.1 (80.0) | +0.2 | 9.2 | 4.2 | 28.9 | 0.44 |
| 48 | gpt-oss-20b, nemotron3-super-120b, qwen3.5-4b, qwen3.5-9b, qwen3.6-35b-a3b | 3 ✓ |  | 77.6 | nemotron3-super-120b (69.5) | +8.1 | 9.2 | 5.0 | 29.8 | 0.46 |
| 49 | deepseek-v3.1, gpt-oss-120b, gpt-oss-20b, nemotron3-super-120b, qwen3.5-4b | 4 ✓ |  | 81.1 | deepseek-v3.1 (80.0) | +1.1 | 8.8 | 4.2 | 28.9 | 0.45 |
| 50 | deepseek-v3.1, gpt-oss-120b, gpt-oss-20b, qwen3.5-4b, qwen3.5-9b | 3 ✓ |  | 82.2 | deepseek-v3.1 (80.0) | +2.2 | 8.6 | 4.8 | 27.2 | 0.45 |
| 51 | gpt-oss-120b, gpt-oss-20b, nemotron3-super-120b, qwen3.5-4b, qwen3.5-9b | 3 ✓ |  | 79.8 | gpt-oss-120b (71.3) | +8.6 | 8.6 | 3.7 | 28.1 | 0.47 |
| 52 | gpt-oss-120b, gpt-oss-20b, nemotron3-super-120b, qwen3.5-9b, qwen3.6-35b-a3b | 3 ✓ |  | 80.7 | gpt-oss-120b (71.3) | +9.4 | 8.6 | 3.1 | 30.0 | 0.43 |
| 53 | gpt-oss-120b, gpt-oss-20b, qwen3.5-4b, qwen3.5-9b, qwen3.6-35b-a3b | 2 |  | 80.0 | gpt-oss-120b (71.3) | +8.8 | 8.6 | 3.3 | 27.9 | 0.46 |
| 54 | deepseek-v3.1, gpt-oss-120b, gpt-oss-20b, nemotron3-super-120b, qwen3.6-35b-a3b | 4 ✓ |  | 83.3 | deepseek-v3.1 (80.0) | +3.3 | 7.9 | 4.8 | 30.7 | 0.42 |
| 55 | deepseek-v3.1, gpt-oss-120b, gpt-oss-20b, qwen3.5-9b, qwen3.6-35b-a3b | 3 ✓ |  | 83.8 | deepseek-v3.1 (80.0) | +3.7 | 7.2 | 3.9 | 28.5 | 0.42 |
| 56 | deepseek-v3.1, gpt-oss-120b, gpt-oss-20b, qwen3.5-4b, qwen3.6-35b-a3b | 3 ✓ |  | 83.3 | deepseek-v3.1 (80.0) | +3.3 | 7.0 | 2.4 | 27.9 | 0.44 |

## All 56 3-judge panels (policy: unparsed = INCORRECT), sorted by minority-correct share

| rank | panel | families | fits L4 | MV acc | best judge (acc) | MV − best | minority correct | split | disagree | mean pairwise error corr. |
|---|---|---|---|---|---|---|---|---|---|---|
| 1 | nemotron3-nano-30b, nemotron3-super-120b, qwen3.5-9b | 2 |  | 72.4 | nemotron3-super-120b (73.9) | -1.5 | 20.2 | 0.0 | 43.2 | 0.30 |
| 2 | nemotron3-nano-30b, nemotron3-super-120b, qwen3.6-35b-a3b | 2 |  | 75.9 | qwen3.6-35b-a3b (76.3) | -0.4 | 18.9 | 0.0 | 48.5 | 0.20 |
| 3 | gpt-oss-20b, nemotron3-nano-30b, nemotron3-super-120b | 2 |  | 78.1 | gpt-oss-20b (82.5) | -4.4 | 17.1 | 0.0 | 45.4 | 0.23 |
| 4 | nemotron3-nano-30b, qwen3.5-4b, qwen3.5-9b | 2 |  | 73.5 | qwen3.5-4b (74.3) | -0.9 | 17.1 | 0.0 | 39.9 | 0.36 |
| 5 | nemotron3-nano-30b, nemotron3-super-120b, qwen3.5-4b | 2 |  | 74.3 | qwen3.5-4b (74.3) | -0.0 | 16.7 | 0.0 | 41.4 | 0.33 |
| 6 | nemotron3-nano-30b, qwen3.5-4b, qwen3.6-35b-a3b | 2 |  | 76.5 | qwen3.6-35b-a3b (76.3) | +0.2 | 16.7 | 0.0 | 45.6 | 0.25 |
| 7 | nemotron3-nano-30b, qwen3.5-9b, qwen3.6-35b-a3b | 2 |  | 76.3 | qwen3.6-35b-a3b (76.3) | -0.0 | 16.7 | 0.0 | 45.6 | 0.25 |
| 8 | gpt-oss-20b, nemotron3-nano-30b, qwen3.5-9b | 3 ✓ |  | 78.1 | gpt-oss-20b (82.5) | -4.4 | 16.2 | 0.0 | 43.9 | 0.26 |
| 9 | gpt-oss-20b, nemotron3-nano-30b, qwen3.5-4b | 3 ✓ |  | 78.7 | gpt-oss-20b (82.5) | -3.7 | 15.8 | 0.0 | 44.3 | 0.24 |
| 10 | deepseek-v3.1, nemotron3-nano-30b, qwen3.5-9b | 3 ✓ |  | 77.2 | deepseek-v3.1 (80.5) | -3.3 | 15.6 | 0.0 | 41.9 | 0.30 |
| 11 | gpt-oss-120b, nemotron3-nano-30b, nemotron3-super-120b | 2 |  | 79.6 | gpt-oss-120b (85.5) | -5.9 | 15.4 | 0.0 | 43.4 | 0.25 |
| 12 | deepseek-v3.1, nemotron3-nano-30b, nemotron3-super-120b | 2 |  | 77.2 | deepseek-v3.1 (80.5) | -3.3 | 15.1 | 0.0 | 40.8 | 0.32 |
| 13 | deepseek-v3.1, nemotron3-nano-30b, qwen3.5-4b | 3 ✓ |  | 77.0 | deepseek-v3.1 (80.5) | -3.5 | 15.1 | 0.0 | 39.7 | 0.34 |
| 14 | nemotron3-super-120b, qwen3.5-9b, qwen3.6-35b-a3b | 2 |  | 76.8 | qwen3.6-35b-a3b (76.3) | +0.4 | 15.1 | 0.0 | 36.6 | 0.36 |
| 15 | gpt-oss-20b, nemotron3-nano-30b, qwen3.6-35b-a3b | 3 ✓ |  | 80.0 | gpt-oss-20b (82.5) | -2.4 | 14.9 | 0.0 | 44.5 | 0.23 |
| 16 | deepseek-v3.1, gpt-oss-20b, nemotron3-nano-30b | 3 ✓ |  | 81.1 | gpt-oss-20b (82.5) | -1.3 | 14.7 | 0.0 | 43.2 | 0.23 |
| 17 | gpt-oss-120b, nemotron3-nano-30b, qwen3.5-9b | 3 ✓ |  | 79.6 | gpt-oss-120b (85.5) | -5.9 | 14.7 | 0.0 | 42.3 | 0.28 |
| 18 | deepseek-v3.1, nemotron3-nano-30b, qwen3.6-35b-a3b | 3 ✓ |  | 79.8 | deepseek-v3.1 (80.5) | -0.7 | 14.5 | 0.0 | 45.0 | 0.23 |
| 19 | gpt-oss-120b, nemotron3-nano-30b, qwen3.5-4b | 3 ✓ |  | 80.0 | gpt-oss-120b (85.5) | -5.5 | 14.5 | 0.0 | 42.5 | 0.27 |
| 20 | gpt-oss-20b, qwen3.5-4b, qwen3.5-9b **(ours)** | 2 | ✓ | 77.6 | gpt-oss-20b (82.5) | -4.8 | 14.5 | 0.0 | 31.4 | 0.42 |
| 21 | gpt-oss-20b, nemotron3-super-120b, qwen3.5-4b | 3 ✓ |  | 78.9 | gpt-oss-20b (82.5) | -3.5 | 14.0 | 0.0 | 34.2 | 0.36 |
| 22 | deepseek-v3.1, gpt-oss-20b, qwen3.5-9b | 3 ✓ |  | 80.3 | gpt-oss-20b (82.5) | -2.2 | 13.6 | 0.0 | 31.4 | 0.38 |
| 23 | deepseek-v3.1, qwen3.5-4b, qwen3.5-9b | 2 |  | 75.9 | deepseek-v3.1 (80.5) | -4.6 | 13.4 | 0.0 | 25.9 | 0.53 |
| 24 | gpt-oss-120b, nemotron3-nano-30b, qwen3.6-35b-a3b | 3 ✓ |  | 82.0 | gpt-oss-120b (85.5) | -3.5 | 13.4 | 0.0 | 44.3 | 0.23 |
| 25 | gpt-oss-20b, nemotron3-super-120b, qwen3.5-9b | 3 ✓ |  | 79.4 | gpt-oss-20b (82.5) | -3.1 | 13.4 | 0.0 | 34.9 | 0.36 |
| 26 | nemotron3-super-120b, qwen3.5-4b, qwen3.6-35b-a3b | 2 |  | 78.1 | qwen3.6-35b-a3b (76.3) | +1.8 | 12.9 | 0.0 | 35.5 | 0.37 |
| 27 | gpt-oss-120b, nemotron3-super-120b, qwen3.5-9b | 3 ✓ |  | 79.8 | gpt-oss-120b (85.5) | -5.7 | 12.7 | 0.0 | 31.8 | 0.41 |
| 28 | gpt-oss-20b, nemotron3-super-120b, qwen3.6-35b-a3b | 3 ✓ |  | 81.4 | gpt-oss-20b (82.5) | -1.1 | 12.5 | 0.0 | 36.4 | 0.31 |
| 29 | gpt-oss-20b, qwen3.5-4b, qwen3.6-35b-a3b | 2 |  | 80.5 | gpt-oss-20b (82.5) | -2.0 | 12.5 | 0.0 | 33.3 | 0.37 |
| 30 | gpt-oss-120b, nemotron3-super-120b, qwen3.5-4b | 3 ✓ |  | 80.0 | gpt-oss-120b (85.5) | -5.5 | 12.3 | 0.0 | 30.9 | 0.42 |
| 31 | gpt-oss-120b, qwen3.5-4b, qwen3.5-9b | 2 |  | 79.2 | gpt-oss-120b (85.5) | -6.4 | 12.3 | 0.0 | 28.5 | 0.46 |
| 32 | nemotron3-super-120b, qwen3.5-4b, qwen3.5-9b | 2 |  | 75.4 | qwen3.5-4b (74.3) | +1.1 | 12.3 | 0.0 | 28.9 | 0.50 |
| 33 | deepseek-v3.1, gpt-oss-20b, qwen3.5-4b | 3 ✓ |  | 81.1 | gpt-oss-20b (82.5) | -1.3 | 12.1 | 0.0 | 30.3 | 0.39 |
| 34 | qwen3.5-4b, qwen3.5-9b, qwen3.6-35b-a3b | 1 |  | 77.2 | qwen3.6-35b-a3b (76.3) | +0.9 | 12.1 | 0.0 | 31.4 | 0.45 |
| 35 | deepseek-v3.1, gpt-oss-20b, nemotron3-super-120b | 3 ✓ |  | 81.6 | gpt-oss-20b (82.5) | -0.9 | 11.8 | 0.0 | 31.6 | 0.37 |
| 36 | deepseek-v3.1, gpt-oss-120b, nemotron3-nano-30b | 3 ✓ |  | 83.3 | gpt-oss-120b (85.5) | -2.2 | 11.6 | 0.0 | 40.6 | 0.27 |
| 37 | deepseek-v3.1, gpt-oss-120b, nemotron3-super-120b | 3 ✓ |  | 81.4 | gpt-oss-120b (85.5) | -4.2 | 11.6 | 0.0 | 27.4 | 0.44 |
| 38 | gpt-oss-120b, gpt-oss-20b, nemotron3-nano-30b | 2 |  | 83.8 | gpt-oss-120b (85.5) | -1.8 | 11.6 | 0.0 | 39.9 | 0.27 |
| 39 | deepseek-v3.1, qwen3.5-9b, qwen3.6-35b-a3b | 2 |  | 79.8 | deepseek-v3.1 (80.5) | -0.7 | 11.4 | 0.0 | 31.8 | 0.41 |
| 40 | gpt-oss-120b, nemotron3-super-120b, qwen3.6-35b-a3b | 3 ✓ |  | 82.7 | gpt-oss-120b (85.5) | -2.9 | 11.2 | 0.0 | 34.6 | 0.34 |
| 41 | deepseek-v3.1, nemotron3-super-120b, qwen3.6-35b-a3b | 3 ✓ |  | 80.7 | deepseek-v3.1 (80.5) | +0.2 | 11.0 | 0.0 | 33.3 | 0.38 |
| 42 | gpt-oss-20b, qwen3.5-9b, qwen3.6-35b-a3b | 2 |  | 80.9 | gpt-oss-20b (82.5) | -1.5 | 11.0 | 0.0 | 32.2 | 0.39 |
| 43 | gpt-oss-120b, qwen3.5-9b, qwen3.6-35b-a3b | 2 |  | 81.8 | gpt-oss-120b (85.5) | -3.7 | 10.5 | 0.0 | 30.9 | 0.41 |
| 44 | deepseek-v3.1, gpt-oss-20b, qwen3.6-35b-a3b | 3 ✓ |  | 83.1 | gpt-oss-20b (82.5) | +0.7 | 10.3 | 0.0 | 30.7 | 0.37 |
| 45 | deepseek-v3.1, nemotron3-super-120b, qwen3.5-9b | 3 ✓ |  | 78.9 | deepseek-v3.1 (80.5) | -1.5 | 10.3 | 0.0 | 29.4 | 0.47 |
| 46 | deepseek-v3.1, qwen3.5-4b, qwen3.6-35b-a3b | 2 |  | 80.3 | deepseek-v3.1 (80.5) | -0.2 | 10.3 | 0.0 | 30.3 | 0.44 |
| 47 | gpt-oss-120b, qwen3.5-4b, qwen3.6-35b-a3b | 2 |  | 82.5 | gpt-oss-120b (85.5) | -3.1 | 10.3 | 0.0 | 31.8 | 0.39 |
| 48 | deepseek-v3.1, gpt-oss-120b, qwen3.5-4b | 3 ✓ |  | 82.5 | gpt-oss-120b (85.5) | -3.1 | 9.6 | 0.0 | 26.3 | 0.46 |
| 49 | deepseek-v3.1, gpt-oss-120b, qwen3.5-9b | 3 ✓ |  | 82.7 | gpt-oss-120b (85.5) | -2.9 | 9.6 | 0.0 | 27.6 | 0.45 |
| 50 | deepseek-v3.1, nemotron3-super-120b, qwen3.5-4b | 3 ✓ |  | 78.5 | deepseek-v3.1 (80.5) | -2.0 | 9.6 | 0.0 | 26.1 | 0.53 |
| 51 | deepseek-v3.1, gpt-oss-120b, qwen3.6-35b-a3b | 3 ✓ |  | 84.6 | gpt-oss-120b (85.5) | -0.9 | 8.3 | 0.0 | 28.3 | 0.41 |
| 52 | gpt-oss-120b, gpt-oss-20b, nemotron3-super-120b | 2 |  | 85.3 | gpt-oss-120b (85.5) | -0.2 | 8.1 | 0.0 | 30.3 | 0.38 |
| 53 | gpt-oss-120b, gpt-oss-20b, qwen3.5-9b | 2 |  | 84.4 | gpt-oss-120b (85.5) | -1.1 | 8.1 | 0.0 | 27.9 | 0.43 |
| 54 | gpt-oss-120b, gpt-oss-20b, qwen3.6-35b-a3b | 2 |  | 85.3 | gpt-oss-120b (85.5) | -0.2 | 7.2 | 0.0 | 26.1 | 0.44 |
| 55 | gpt-oss-120b, gpt-oss-20b, qwen3.5-4b | 2 |  | 86.0 | gpt-oss-120b (85.5) | +0.4 | 6.8 | 0.0 | 29.2 | 0.40 |
| 56 | deepseek-v3.1, gpt-oss-120b, gpt-oss-20b | 2 |  | 87.3 | gpt-oss-120b (85.5) | +1.8 | 5.9 | 0.0 | 25.2 | 0.42 |

Our panel ranks 20 of 56 triples on minority-correct share (unparsed = INCORRECT).

## All 56 5-judge panels (policy: unparsed = INCORRECT), sorted by minority-correct share

| rank | panel | families | fits L4 | MV acc | best judge (acc) | MV − best | minority correct | split | disagree | mean pairwise error corr. |
|---|---|---|---|---|---|---|---|---|---|---|
| 1 | nemotron3-nano-30b, nemotron3-super-120b, qwen3.5-4b, qwen3.5-9b, qwen3.6-35b-a3b | 2 |  | 76.8 | qwen3.6-35b-a3b (76.3) | +0.4 | 19.5 | 0.0 | 54.2 | 0.34 |
| 2 | gpt-oss-20b, nemotron3-nano-30b, nemotron3-super-120b, qwen3.5-4b, qwen3.5-9b | 3 ✓ |  | 77.6 | gpt-oss-20b (82.5) | -4.8 | 19.1 | 0.0 | 52.0 | 0.33 |
| 3 | deepseek-v3.1, gpt-oss-20b, nemotron3-nano-30b, qwen3.5-4b, qwen3.5-9b | 4 ✓ |  | 78.5 | gpt-oss-20b (82.5) | -3.9 | 18.4 | 0.0 | 50.2 | 0.34 |
| 4 | deepseek-v3.1, nemotron3-nano-30b, nemotron3-super-120b, qwen3.5-4b, qwen3.5-9b | 3 ✓ |  | 76.8 | deepseek-v3.1 (80.5) | -3.7 | 18.4 | 0.0 | 49.1 | 0.40 |
| 5 | gpt-oss-20b, nemotron3-nano-30b, nemotron3-super-120b, qwen3.5-9b, qwen3.6-35b-a3b | 3 ✓ |  | 78.5 | gpt-oss-20b (82.5) | -3.9 | 18.4 | 0.0 | 54.4 | 0.29 |
| 6 | deepseek-v3.1, gpt-oss-20b, nemotron3-nano-30b, nemotron3-super-120b, qwen3.5-9b | 4 ✓ |  | 78.9 | gpt-oss-20b (82.5) | -3.5 | 18.2 | 0.0 | 52.2 | 0.32 |
| 7 | deepseek-v3.1, nemotron3-nano-30b, qwen3.5-4b, qwen3.5-9b, qwen3.6-35b-a3b | 3 ✓ |  | 77.4 | deepseek-v3.1 (80.5) | -3.1 | 18.2 | 0.0 | 51.8 | 0.36 |
| 8 | gpt-oss-120b, nemotron3-nano-30b, nemotron3-super-120b, qwen3.5-4b, qwen3.5-9b | 3 ✓ |  | 77.9 | gpt-oss-120b (85.5) | -7.7 | 18.2 | 0.0 | 50.0 | 0.36 |
| 9 | gpt-oss-20b, nemotron3-nano-30b, nemotron3-super-120b, qwen3.5-4b, qwen3.6-35b-a3b | 3 ✓ |  | 79.2 | gpt-oss-20b (82.5) | -3.3 | 18.0 | 0.0 | 55.0 | 0.29 |
| 10 | deepseek-v3.1, gpt-oss-20b, nemotron3-nano-30b, nemotron3-super-120b, qwen3.5-4b | 4 ✓ |  | 78.7 | gpt-oss-20b (82.5) | -3.7 | 17.8 | 0.0 | 51.1 | 0.33 |
| 11 | deepseek-v3.1, nemotron3-nano-30b, nemotron3-super-120b, qwen3.5-4b, qwen3.6-35b-a3b | 3 ✓ |  | 78.3 | deepseek-v3.1 (80.5) | -2.2 | 17.5 | 0.0 | 53.3 | 0.34 |
| 12 | deepseek-v3.1, nemotron3-nano-30b, nemotron3-super-120b, qwen3.5-9b, qwen3.6-35b-a3b | 3 ✓ |  | 78.9 | deepseek-v3.1 (80.5) | -1.5 | 17.5 | 0.0 | 53.9 | 0.32 |
| 13 | gpt-oss-20b, nemotron3-nano-30b, qwen3.5-4b, qwen3.5-9b, qwen3.6-35b-a3b | 3 ✓ |  | 78.7 | gpt-oss-20b (82.5) | -3.7 | 17.5 | 0.0 | 52.6 | 0.32 |
| 14 | gpt-oss-120b, nemotron3-nano-30b, nemotron3-super-120b, qwen3.5-9b, qwen3.6-35b-a3b | 3 ✓ |  | 79.6 | gpt-oss-120b (85.5) | -5.9 | 17.3 | 0.0 | 53.5 | 0.30 |
| 15 | gpt-oss-120b, nemotron3-nano-30b, qwen3.5-4b, qwen3.5-9b, qwen3.6-35b-a3b | 3 ✓ |  | 79.4 | gpt-oss-120b (85.5) | -6.1 | 16.9 | 0.0 | 52.4 | 0.33 |
| 16 | gpt-oss-120b, nemotron3-nano-30b, nemotron3-super-120b, qwen3.5-4b, qwen3.6-35b-a3b | 3 ✓ |  | 80.5 | gpt-oss-120b (85.5) | -5.0 | 16.4 | 0.0 | 54.2 | 0.30 |
| 17 | deepseek-v3.1, gpt-oss-120b, nemotron3-nano-30b, nemotron3-super-120b, qwen3.5-9b | 4 ✓ |  | 80.3 | gpt-oss-120b (85.5) | -5.3 | 16.2 | 0.0 | 50.0 | 0.35 |
| 18 | deepseek-v3.1, gpt-oss-120b, nemotron3-nano-30b, qwen3.5-4b, qwen3.5-9b | 4 ✓ |  | 79.6 | gpt-oss-120b (85.5) | -5.9 | 16.2 | 0.0 | 48.0 | 0.37 |
| 19 | deepseek-v3.1, gpt-oss-20b, nemotron3-nano-30b, nemotron3-super-120b, qwen3.6-35b-a3b | 4 ✓ |  | 81.1 | gpt-oss-20b (82.5) | -1.3 | 16.2 | 0.0 | 54.2 | 0.29 |
| 20 | deepseek-v3.1, gpt-oss-120b, nemotron3-nano-30b, nemotron3-super-120b, qwen3.5-4b | 4 ✓ |  | 80.0 | gpt-oss-120b (85.5) | -5.5 | 16.0 | 0.0 | 49.1 | 0.36 |
| 21 | gpt-oss-20b, nemotron3-super-120b, qwen3.5-4b, qwen3.5-9b, qwen3.6-35b-a3b | 3 ✓ |  | 78.9 | gpt-oss-20b (82.5) | -3.5 | 16.0 | 0.0 | 45.0 | 0.39 |
| 22 | deepseek-v3.1, gpt-oss-20b, nemotron3-super-120b, qwen3.5-4b, qwen3.5-9b | 4 ✓ |  | 79.2 | gpt-oss-20b (82.5) | -3.3 | 15.8 | 0.0 | 41.2 | 0.43 |
| 23 | deepseek-v3.1, gpt-oss-20b, nemotron3-nano-30b, qwen3.5-4b, qwen3.6-35b-a3b | 4 ✓ |  | 81.8 | gpt-oss-20b (82.5) | -0.7 | 15.4 | 0.0 | 52.9 | 0.31 |
| 24 | deepseek-v3.1, gpt-oss-20b, nemotron3-nano-30b, qwen3.5-9b, qwen3.6-35b-a3b | 4 ✓ |  | 81.6 | gpt-oss-20b (82.5) | -0.9 | 15.4 | 0.0 | 52.6 | 0.31 |
| 25 | deepseek-v3.1, gpt-oss-20b, nemotron3-super-120b, qwen3.5-9b, qwen3.6-35b-a3b | 4 ✓ |  | 79.8 | gpt-oss-20b (82.5) | -2.6 | 15.4 | 0.0 | 44.5 | 0.38 |
| 26 | deepseek-v3.1, nemotron3-super-120b, qwen3.5-4b, qwen3.5-9b, qwen3.6-35b-a3b | 3 ✓ |  | 78.3 | deepseek-v3.1 (80.5) | -2.2 | 15.1 | 0.0 | 42.5 | 0.44 |
| 27 | deepseek-v3.1, gpt-oss-120b, nemotron3-nano-30b, nemotron3-super-120b, qwen3.6-35b-a3b | 4 ✓ |  | 82.2 | gpt-oss-120b (85.5) | -3.3 | 14.9 | 0.0 | 53.1 | 0.31 |
| 28 | gpt-oss-120b, gpt-oss-20b, nemotron3-nano-30b, nemotron3-super-120b, qwen3.5-9b | 3 ✓ |  | 82.0 | gpt-oss-120b (85.5) | -3.5 | 14.7 | 0.0 | 50.7 | 0.32 |
| 29 | deepseek-v3.1, gpt-oss-20b, qwen3.5-4b, qwen3.5-9b, qwen3.6-35b-a3b | 3 ✓ |  | 80.3 | gpt-oss-20b (82.5) | -2.2 | 14.5 | 0.0 | 41.0 | 0.41 |
| 30 | gpt-oss-120b, gpt-oss-20b, nemotron3-nano-30b, nemotron3-super-120b, qwen3.5-4b | 3 ✓ |  | 81.8 | gpt-oss-120b (85.5) | -3.7 | 14.5 | 0.0 | 50.7 | 0.31 |
| 31 | gpt-oss-120b, gpt-oss-20b, nemotron3-nano-30b, qwen3.5-4b, qwen3.5-9b | 3 ✓ |  | 81.8 | gpt-oss-120b (85.5) | -3.7 | 14.5 | 0.0 | 49.6 | 0.34 |
| 32 | deepseek-v3.1, gpt-oss-120b, nemotron3-nano-30b, qwen3.5-4b, qwen3.6-35b-a3b | 4 ✓ |  | 82.2 | gpt-oss-120b (85.5) | -3.3 | 14.3 | 0.0 | 51.8 | 0.33 |
| 33 | gpt-oss-120b, nemotron3-super-120b, qwen3.5-4b, qwen3.5-9b, qwen3.6-35b-a3b | 3 ✓ |  | 80.3 | gpt-oss-120b (85.5) | -5.3 | 14.3 | 0.0 | 43.0 | 0.41 |
| 34 | deepseek-v3.1, gpt-oss-120b, nemotron3-nano-30b, qwen3.5-9b, qwen3.6-35b-a3b | 4 ✓ |  | 82.2 | gpt-oss-120b (85.5) | -3.3 | 14.0 | 0.0 | 51.5 | 0.32 |
| 35 | gpt-oss-120b, gpt-oss-20b, nemotron3-nano-30b, nemotron3-super-120b, qwen3.6-35b-a3b | 3 ✓ |  | 83.1 | gpt-oss-120b (85.5) | -2.4 | 14.0 | 0.0 | 53.1 | 0.29 |
| 36 | deepseek-v3.1, gpt-oss-120b, nemotron3-super-120b, qwen3.5-4b, qwen3.5-9b | 4 ✓ |  | 80.5 | gpt-oss-120b (85.5) | -5.0 | 13.8 | 0.0 | 38.6 | 0.47 |
| 37 | deepseek-v3.1, gpt-oss-20b, nemotron3-super-120b, qwen3.5-4b, qwen3.6-35b-a3b | 4 ✓ |  | 81.8 | gpt-oss-20b (82.5) | -0.7 | 13.6 | 0.0 | 44.1 | 0.39 |
| 38 | deepseek-v3.1, gpt-oss-120b, nemotron3-super-120b, qwen3.5-9b, qwen3.6-35b-a3b | 4 ✓ |  | 81.6 | gpt-oss-120b (85.5) | -3.9 | 13.4 | 0.0 | 42.5 | 0.41 |
| 39 | gpt-oss-120b, gpt-oss-20b, nemotron3-nano-30b, qwen3.5-9b, qwen3.6-35b-a3b | 3 ✓ |  | 83.3 | gpt-oss-120b (85.5) | -2.2 | 13.4 | 0.0 | 51.8 | 0.32 |
| 40 | deepseek-v3.1, gpt-oss-120b, gpt-oss-20b, nemotron3-nano-30b, qwen3.5-9b | 4 ✓ |  | 83.6 | gpt-oss-120b (85.5) | -2.0 | 13.2 | 0.0 | 49.3 | 0.33 |
| 41 | deepseek-v3.1, gpt-oss-120b, gpt-oss-20b, nemotron3-nano-30b, qwen3.6-35b-a3b | 4 ✓ |  | 83.8 | gpt-oss-120b (85.5) | -1.8 | 13.2 | 0.0 | 51.3 | 0.31 |
| 42 | gpt-oss-120b, gpt-oss-20b, nemotron3-nano-30b, qwen3.5-4b, qwen3.6-35b-a3b | 3 ✓ |  | 83.8 | gpt-oss-120b (85.5) | -1.8 | 13.2 | 0.0 | 52.4 | 0.31 |
| 43 | deepseek-v3.1, gpt-oss-120b, gpt-oss-20b, nemotron3-nano-30b, nemotron3-super-120b | 3 ✓ |  | 83.8 | gpt-oss-120b (85.5) | -1.8 | 12.9 | 0.0 | 49.3 | 0.32 |
| 44 | deepseek-v3.1, gpt-oss-120b, gpt-oss-20b, nemotron3-super-120b, qwen3.5-9b | 4 ✓ |  | 82.2 | gpt-oss-120b (85.5) | -3.3 | 12.9 | 0.0 | 40.6 | 0.41 |
| 45 | gpt-oss-120b, gpt-oss-20b, nemotron3-super-120b, qwen3.5-4b, qwen3.5-9b | 3 ✓ |  | 81.8 | gpt-oss-120b (85.5) | -3.7 | 12.9 | 0.0 | 41.0 | 0.41 |
| 46 | deepseek-v3.1, gpt-oss-120b, qwen3.5-4b, qwen3.5-9b, qwen3.6-35b-a3b | 3 ✓ |  | 81.4 | gpt-oss-120b (85.5) | -4.2 | 12.7 | 0.0 | 39.5 | 0.44 |
| 47 | gpt-oss-120b, gpt-oss-20b, nemotron3-super-120b, qwen3.5-4b, qwen3.6-35b-a3b | 3 ✓ |  | 82.5 | gpt-oss-120b (85.5) | -3.1 | 12.7 | 0.0 | 43.9 | 0.38 |
| 48 | deepseek-v3.1, gpt-oss-120b, nemotron3-super-120b, qwen3.5-4b, qwen3.6-35b-a3b | 4 ✓ |  | 82.9 | gpt-oss-120b (85.5) | -2.6 | 12.1 | 0.0 | 42.1 | 0.42 |
| 49 | gpt-oss-120b, gpt-oss-20b, nemotron3-super-120b, qwen3.5-9b, qwen3.6-35b-a3b | 3 ✓ |  | 82.9 | gpt-oss-120b (85.5) | -2.6 | 12.1 | 0.0 | 43.0 | 0.38 |
| 50 | deepseek-v3.1, gpt-oss-120b, gpt-oss-20b, nemotron3-nano-30b, qwen3.5-4b | 4 ✓ |  | 84.6 | gpt-oss-120b (85.5) | -0.9 | 11.8 | 0.0 | 48.9 | 0.33 |
| 51 | deepseek-v3.1, gpt-oss-120b, gpt-oss-20b, nemotron3-super-120b, qwen3.5-4b | 4 ✓ |  | 83.1 | gpt-oss-120b (85.5) | -2.4 | 11.6 | 0.0 | 39.3 | 0.42 |
| 52 | deepseek-v3.1, gpt-oss-120b, gpt-oss-20b, qwen3.5-4b, qwen3.5-9b | 3 ✓ |  | 83.3 | gpt-oss-120b (85.5) | -2.2 | 11.4 | 0.0 | 37.5 | 0.43 |
| 53 | gpt-oss-120b, gpt-oss-20b, qwen3.5-4b, qwen3.5-9b, qwen3.6-35b-a3b | 2 |  | 83.1 | gpt-oss-120b (85.5) | -2.4 | 11.2 | 0.0 | 40.4 | 0.42 |
| 54 | deepseek-v3.1, gpt-oss-120b, gpt-oss-20b, nemotron3-super-120b, qwen3.6-35b-a3b | 4 ✓ |  | 84.6 | gpt-oss-120b (85.5) | -0.9 | 10.7 | 0.0 | 41.7 | 0.39 |
| 55 | deepseek-v3.1, gpt-oss-120b, gpt-oss-20b, qwen3.5-4b, qwen3.6-35b-a3b | 3 ✓ |  | 84.4 | gpt-oss-120b (85.5) | -1.1 | 10.3 | 0.0 | 39.9 | 0.41 |
| 56 | deepseek-v3.1, gpt-oss-120b, gpt-oss-20b, qwen3.5-9b, qwen3.6-35b-a3b | 3 ✓ |  | 84.2 | gpt-oss-120b (85.5) | -1.3 | 10.3 | 0.0 | 39.3 | 0.41 |
