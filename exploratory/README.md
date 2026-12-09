# Earlier and side experiments

Work that shaped the project but is not part of the final results. Code, notes and small result summaries only; paths inside the scripts may point to their old locations.

**Fast judges** ([`fast_judges/`](fast_judges/))
- `jev_bff/`: TypeSafe Jev as a correctness judge on BFF-Bench.
- `jev_router/`: Jev and CLM as a router that predicts which models will answer a question correctly.
- `clm_modal.py`, `jeff_modal.py`, `laya_modal.py`: serving CLM, jeff and Laya on Modal; `safety_judge.py`, `safety_results/`: all four on RewardBench 2 Safety; `compare_backends.py`, `backend_comparison.md`: side by side.

**Juries and routing** ([`juries_and_routing/`](juries_and_routing/))
- `jury_on_demand/`: lite reproduction of Jury-on-Demand (reliability-weighted top-K voting).
- `trust_or_escalate/`: lite reproduction of Trust-or-Escalate (cheap → strong cascade).
- `certifier/`: per-item judge router, error-overlap and calibration checks over 11 judges.
- `jury_agreement/`: agreement-aware vs family-aware juries on BBEH.
- `role_conditioned_panels/`: judge panels built from judge roles, with controls.
- `embedllm/`: EmbedLLM-style judge embeddings to route each question.
- `no_answer_needed/`: predicting from activations whether a judge will be right.

**Judge behaviour**
- [`self_agreement/`](self_agreement/): a juror's agreement with itself vs whether it can solve the question.
- [`grading_like_experts/`](grading_like_experts/): grading with Kensho's expert rules vs a standard prompt.
- [`solve_then_judge/`](solve_then_judge/): judging with no reference, the judge's own answer, or the human reference.
- [`beyond_capability/`](beyond_capability/): judging questions the judge cannot solve (see `REPORT.md`).
- [`cross_benchmark/`](cross_benchmark/): qualitative and judge-level analyses on every benchmark, order flips.
- [`judge_confidence/`](judge_confidence/): judge confidence and injected numeric errors.

**Inside the model**
- [`interp/`](interp/): activation patching and logit attribution on judge verdicts; `llama_bbeh/` builds the Llama runs.
- [`weight_space/`](weight_space/): probing and editing the judge's weights layer by layer.
- [`probe_replication/`](probe_replication/): replication of linear-probe uncertainty for judges, the all-layer probe, and early versions of the self-contradiction rule.

Older plans and findings write-ups are in [`../docs/`](../docs/).
