# Escalating when the judge contradicts its own answer (Minh, paper §6.4)

A cheap judge grades every answer and also solves the question on its own, without seeing the candidate. A grade is sent to a stronger judge when it contradicts the judge's own answer ("correct" although its answer differs, or "incorrect" although it matches), or when the judge did not finish. No labels, no training, no fixed budget.

## Results and the script behind each

| Result (paper §6.4) | Script |
|---|---|
| Rule vs. confidence at the same number sent, BFF-Bench and RewardBench 2 Math (Table) | `prod_ci.py`, `prod_curves.py` |
| Same, on PPE: MMLU-Pro, GPQA, MATH (Table) | `ppe_belief.py` (grades and own answers), `ppe_eval.py` |
| Accuracy against cost (Figure) | `balance_cost.py` (prices, grades, own answers), `cost_curve.py` |
| Thinking Qwen3.6-35B as the stronger judge: same accuracy at about half the cost (poster, slides) | `think_big.py`, `cost_curve_think.py`, `figures_src/poster_plot.py` |
| A cheaper jury: call the jury only on contradictions | `jury_gate.py` |
| Limits: no gain on JudgeBench and RewardBench 2 Safety at a fixed 20% | `belief_solve.py` (own answers), `belief_jb_safety_eval.py` |
| Fixed-20% version of the rule against other signals | `belief_combo.py` (uses `cascade_eval.py`, `combo_probe.py`) |

Generation: `modal_generate.py` (Modal entrypoints), `vllm_generate.py`, `generate_judge.py`, with `judge_data.py` and `prompts.py`.

Thinking-35B result (Qwen3.5-4B cheap judge, every contradiction sent):

| Benchmark | Ours | 35B (thinking) on everything | Difference [95% CI] | Cheaper | Sent |
|---|---|---|---|---|---|
| BFF | 83.2% | 81.7% | +1.5 [−0.9, 4.0] | 52% | 22% |
| RB2 Math | 94.3% | 93.3% | +1.0 [−0.2, 2.3] | 45% | 26% |
| MMLU-Pro | 89.1% | 89.5% | −0.4 [−2.2, 1.4] | 50% | 22% |

## Data

Not in the repo. Own answers and answer matching for BFF-Bench and RewardBench 2 Math come from `../anchoring_early_answer/` (§5); cheap-judge grades come from our Modal runs; prices and the stronger judges' grades come from the shared 8-judge pool (`../tinker_pool/`).
