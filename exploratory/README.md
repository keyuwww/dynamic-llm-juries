# Earlier and side experiments

Work that shaped the project but is not part of the main results. Folders marked *(appendix)* back rows of the paper's appendix tables (replications and negative results). Code, notes and small result summaries only; paths inside the scripts may point to their old locations.

**Fast judges** ([`fast_judges/`](fast_judges/))
- `jev_bff/` *(appendix)*: TypeSafe Jev as a correctness judge on BFF-Bench.
- `jev_router/`: Jev and CLM as a router that predicts which models will answer a question correctly.
- `calibration.py`: is Jev's confidence honest (reliability table).
- `clm_modal.py`, `jeff_modal.py`, `laya_modal.py`: serving CLM, jeff and Laya on Modal; `safety_judge.py`, `safety_results/`: all four on RewardBench 2 Safety *(appendix: small grading models)*; `compare_backends.py`, `backend_comparison.md`: side by side.

**Juries and routing** ([`juries_and_routing/`](juries_and_routing/))
- `jury_on_demand/` *(appendix)*: lite reproduction of Jury-on-Demand (reliability-weighted top-K voting).
- `trust_or_escalate/` *(appendix)*: lite reproduction of Trust-or-Escalate (cheap → strong cascade).
- `certifier/`: per-item judge router, error-overlap and calibration checks over 11 judges.
- `jury_agreement/`: agreement-aware vs family-aware juries on BBEH.
- `role_conditioned_panels/` *(appendix)*: judge panels built from judge roles, with controls.
- `embedllm/`: EmbedLLM-style judge embeddings to route each question.
- `no_answer_needed/` *(appendix)*: predicting from activations whether a judge will be right.
- `aspect_certificates/`, `aspect_strengths/`, `judge_router/`, `judge_weighting/`: routing and weighting judges by the BFF question aspects; `domain_headroom/`, `certification_prelim/`: oracle headroom by domain and oracle certification; `judge_decisions/`: every judge's verdict in one table; `llm_mediated_router/`: an LLM that picks the judge.

**Judge behaviour**
- [`self_agreement/`](self_agreement/) *(appendix)*: a juror's agreement with itself vs whether it can solve the question.
- [`grading_like_experts/`](grading_like_experts/) *(appendix)*: grading with Kensho's expert rules vs a standard prompt.
- [`solve_then_judge/`](solve_then_judge/): judging with no reference, the judge's own answer, or the human reference.
- [`judge_confidence/`](judge_confidence/): judge confidence and injected numeric errors.

**Prompt and workflow evolution** ([`prompt_evolution/`](prompt_evolution/)) *(appendix)*
- `judge_evolution/`, `judge_evolution_published/`: evolving the judge prompt with an optimizer model, with tests; `judge_initialization_screen/`, `judge_initialization_evolution/`: starting prompts and their evolution.
- `e10_rubric_search/`, `python_calibration_pilots/`, `e12_repair_groups/`, `subdomain_evolution/`, `e29_llama_finance_evolution/`: rubric search, Python-rubric calibration, repairs, per-subdomain and Llama finance runs; `analysis/`, `notes/`: clustering replays and the experiment plan.

**Review allocation** ([`review_allocation/`](review_allocation/))
- `e19`–`e28`: which items a human reviewer should check: benchmark scorecard, transfer, allocation, confirmation, evidence audits, no-execution budget, disagreement generalization, and two pattern screens.

**Other**
- [`small_judge_sprint/`](small_judge_sprint/): panels of small judges and adapters.
- [`bff_annotation/`](bff_annotation/): visual report of the BFF-Bench annotations.

**Leftovers from the final folders**
- [`cross_benchmark_extra/`](cross_benchmark_extra/), [`trust_read_think_extra/`](trust_read_think_extra/), [`anchoring_extra/`](anchoring_extra/): scripts moved out of `final_experiments/` because no paper result uses them.

**Inside the model**
- [`interp/`](interp/): activation patching and logit attribution on judge verdicts; `llama_bbeh/` builds the Llama runs.
- [`weight_space/`](weight_space/) *(appendix)*: probing and editing the judge's weights layer by layer.
- [`probe_replication/`](probe_replication/) *(appendix)*: replication of linear-probe uncertainty for judges, the all-layer probe, and early versions of the self-contradiction rule.

Older plans and findings write-ups are in [`../docs/`](../docs/).
