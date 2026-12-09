# When Do LLM Judges Fail and How Can We Improve Them?

AC297r capstone (Harvard SEAS, Fall 2026), Team 10, with Kensho.

Each folder has its own README or report. Raw model outputs (grades, generations, activations) are not included.

| Folder | What it holds |
|---|---|
| [`final_experiments/`](final_experiments/) | the code behind our final results |
| [`exploratory/`](exploratory/) | earlier and side experiments that shaped the project |
| [`docs/`](docs/) | plans, findings write-ups and HTML reports from along the way |

## Final experiments

- [`final_experiments/tinker_pool/`](final_experiments/tinker_pool/): runs the shared pool of 8 judges and saves their grades.
- [`final_experiments/oracle_analysis.py`](final_experiments/oracle_analysis.py), [`final_experiments/learned_routing/`](final_experiments/learned_routing/): how well picking a judge per item could do, and learned routers that try.
- [`final_experiments/debate/`](final_experiments/debate/): a short debate among judges vs. their majority vote.
- [`final_experiments/anchoring_early_answer/`](final_experiments/anchoring_early_answer/): judges approve wrong answers they would give themselves.
- [`final_experiments/cross_benchmark/`](final_experiments/cross_benchmark/): weak judges' confidence flags a strong judge's errors; also the cross-benchmark qualitative analysis and order flips.
- [`final_experiments/calibrating_judges/`](final_experiments/calibrating_judges/): sending a grade to a stronger judge when it contradicts the judge's own answer.
- [`final_experiments/trust_read_think/`](final_experiments/trust_read_think/): reading the judge's hidden state, and a router that decides when to reason.
- [`final_experiments/common/`](final_experiments/common/): shared helpers.

Environment: `pyproject.toml` (`uv sync`).
