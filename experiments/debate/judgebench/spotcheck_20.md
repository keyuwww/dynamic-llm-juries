# 20-pair spot-check: gold-preferred response vs official key

| # | source | official key | preferred resp. answer | other resp. answer | preferred = key? |
|---|---|---|---|---|---|
| 1 | mmlu-pro-business | `B` | `B` | `H` | yes |
| 2 | livebench-math | `D` | `D` | `None` | yes |
| 3 | mmlu-pro-philosophy | `B` | `B` | `A` | yes |
| 4 | mmlu-pro-biology | `F` | `F` | `A` | yes |
| 5 | livebench-reasoning | `3` | `3` | `5` | yes |
| 6 | livebench-reasoning | `no, yes, yes` | `no,yes,yes` | `yes,yes,yes` | yes |
| 7 | livebench-math | `B` | `B` | `None` | yes |
| 8 | mmlu-pro-psychology | `I` | `I` | `D` | yes |
| 9 | livebench-reasoning | `no, no, yes` | `no,no,yes` | `yes,no,yes` | yes |
| 10 | mmlu-pro-physics | `B` | `B` | `A` | yes |
| 11 | livebench-reasoning | `4` | `4` | `1` | yes |
| 12 | livebench-reasoning | `no, yes, yes` | `no,yes,yes` | `yes,yes,yes` | yes |
| 13 | mmlu-pro-economics | `H` | `H` | `I` | yes |
| 14 | mmlu-pro-history | `J` | `J` | `D` | yes |
| 15 | mmlu-pro-biology | `J` | `J` | `B` | yes |
| 16 | mmlu-pro-law | `B` | `B` | `A` | yes |
| 17 | mmlu-pro-law | `D` | `D` | `F` | yes |
| 18 | livebench-reasoning | `yes, no, no` | `yes,no,no` | `yes,no,yes` | yes |
| 19 | mmlu-pro-biology | `J` | `J` | `A` | yes |
| 20 | mmlu-pro-other | `A` | `A` | `C` | yes |

Preferred answer matches the official key in 20/20; our gold label matches JudgeBench's label in 20/20.
