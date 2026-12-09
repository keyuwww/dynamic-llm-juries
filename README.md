# When Do LLM Judges Fail and How Can We Improve Them?

AC297r capstone (Harvard SEAS, Fall 2026), Team 10, with Kensho (Seth Ebner, Chris Tanner, Arijit Sehanobish).
Team: Keyu Wang, Janys Li, Ingrid Chien, Minh Tran, Isaac Chang, Andrew Tang.

This repo holds the code behind the final paper. Each folder has its own README or report. Raw model outputs (grades, generations, activations) are not included; folders keep code, notes and small result summaries.

## Paper section → code

| Paper section | Folder | Who |
|---|---|---|
| §3 Setup: the shared 8-judge pool | [`experiments/tinker_pool/`](experiments/tinker_pool/) | Keyu |
| §4 Judges make the same mistakes: oracle and learned per-item routing | [`experiments/oracle_analysis.py`](experiments/oracle_analysis.py), [`experiments/learned_routing/`](experiments/learned_routing/) | Andrew |
| §4.1 One round of debate | [`experiments/debate/`](experiments/debate/) | Andrew |
| §5 Judges approve the wrong answers they believe | [`experiments/anchoring_early_answer/`](experiments/anchoring_early_answer/) (see `REPORT.md`) | Keyu |
| §6.1–6.3 Confidence transfer, combining signals, overconfidence | *TBD* | Janys |
| §6.4 Escalating when the judge contradicts its own answer | [`experiments/calibrating_judges/`](experiments/calibrating_judges/) | Minh |
| §7.1 Reasoning pays on checkable items (gut check) | *TBD* | Isaac |
| §7.2–7.4 Reading the hidden state, Gut + Read → Think router | [`experiments/trust_read_think/`](experiments/trust_read_think/) | Ingrid |

Shared helpers: `experiments/common/`. Environment: `pyproject.toml` (`uv sync`).
