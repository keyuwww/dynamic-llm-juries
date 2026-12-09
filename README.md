# When Do LLM Judges Fail and How Can We Improve Them?

AC297r capstone (Harvard SEAS, Fall 2026), Team 10, with Kensho.

Each folder has its own README or report. Raw model outputs (grades, generations, activations) are not included.

## Code

- [`experiments/tinker_pool/`](experiments/tinker_pool/): runs the shared pool of 8 judges and saves their grades.
- [`experiments/oracle_analysis.py`](experiments/oracle_analysis.py), [`experiments/learned_routing/`](experiments/learned_routing/): how well picking a judge per item could do, and learned routers that try.
- [`experiments/debate/`](experiments/debate/): a short debate among judges vs. their majority vote.
- [`experiments/anchoring_early_answer/`](experiments/anchoring_early_answer/): judges approve wrong answers they would give themselves.
- [`experiments/cross_benchmark/`](experiments/cross_benchmark/): weak judges' confidence flags a strong judge's errors; also the cross-benchmark qualitative analysis and order flips.
- [`experiments/calibrating_judges/`](experiments/calibrating_judges/): sending a grade to a stronger judge when it contradicts the judge's own answer.
- [`experiments/trust_read_think/`](experiments/trust_read_think/): reading the judge's hidden state, and a router that decides when to reason.
- [`experiments/common/`](experiments/common/): shared helpers.

Earlier and side experiments (fast judges as routers, juries, prompt evolution, review allocation, self-agreement, interpretability and more) are grouped in [`exploratory/`](exploratory/). Older plans and write-ups are in [`docs/`](docs/).

Environment: `pyproject.toml` (`uv sync`).
