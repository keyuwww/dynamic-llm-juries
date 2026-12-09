# Experiment 3: power of the primary test (D1 vs MV, exact two-sided McNemar, α = 0.05)

Computed exactly (binomial model, no simulation) from the discordance rate pd = share of pairs on which exactly one of D1 and MV is correct. A true effect Δ means that among discordant pairs a share (pd + Δ) / (2 pd) favours D1. Script: `exp3/power_exp3.py`. Not a model run; no cost.

## Experiment 1's observed D1 vs MV

| pairs | n | D1 % | MV % | Δ pp | D1 only / MV only | pd % | McNemar p |
|---|---|---|---|---|---|---|---|
| all 1,049 | 1049 | 72.9 | 70.3 | +2.7 | 51 / 23 | 7.1 | 0.00152 |
| 849 test pairs | 849 | 73.0 | 70.2 | +2.8 | 39 / 15 | 6.4 | 0.0015 |
| 200 calibration pairs | 200 | 72.5 | 70.5 | +2.0 | 12 / 8 | 10.0 | 0.503 |

## Power

| discordance assumed | n | Δ = +1.5 | Δ = +2.0 | Δ = +2.7 | Δ for 80% power |
|---|---|---|---|---|---|
| Exp 1, pd = 7.1% (main) | 849 | 33% | 55% | 82% | +2.6 pp |
| Exp 1, pd = 7.1% (main) | 1,049 | 40% | 65% | 90% | +2.4 pp |
| Exp 2 MMLU-Pro (5 judges), pd = 10.3% (sensitivity) | 849 | 24% | 40% | 66% | +3.2 pp |
| Exp 2 MMLU-Pro (5 judges), pd = 10.3% (sensitivity) | 1,049 | 29% | 49% | 75% | +2.8 pp |

Notes: (1) Exp 1 had three judges; with five judges the share of split pairs, and so pd, may differ. The higher pd is, the lower the power for a given Δ. (2) +2.7 pp is about Exp 1's observed gain (+2.6 pp on 1,049). (3) If the primary uses all 1,049 pairs, the 200 calibration pairs are in it; those pairs were used only to decide whether Llama-3.3-70B joins (and, before that, to compare other candidates), not to tune prompts or the test.
