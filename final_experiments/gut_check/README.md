# Gut Check: trusting a judge by whether it agrees with itself

Each juror grades an answer twice with no answer key: a gut read (a one-token verdict) and a reasoned read (a verdict after reasoning). A juror agrees with itself when the two give the same verdict. We compare trusting those grades with self-solve from No Free Labels, which trusts a juror only on questions it can solve itself.

## Results

| Result | Where it is computed |
|---|---|
| Self-agreement picks which grades to trust better than self-solve for all 4 jurors, by +0.07 to +0.15 in Cohen's κ, with the 95% interval above 0 for 3 | `lib/gut_check.py` (`_analyze`) |
| Inside a jury the two signals tie, and no jury beats the best single judge | `lib/gut_check.py` (`_decisions`) |
| The grader behind self-solve, qwen3.5-397b, reached κ 0.70, short of its 0.80 bar | `lib/gut_check.py` (`screening`) |

The setup: four jurors (gpt-oss-20b, gpt-oss-120b, qwen3.6-35b, nemotron-3-super) graded 544 answers, 316 BFF-Bench finance and 228 from Kensho's corrected MT-Bench math and reasoning. Three experts labelled each answer, and every result is agreement with their majority label.

## Files

- `notebook/gut_check.ipynb`: the experiment, end to end. It checks every model output is present, scores every juror and jury and writes the result tables and charts. Outputs are cleared.
- `lib/gut_check.py` computes every number and `lib/figures.py` draws the charts.
- `lib/run_stages.py`, `lib/tinker_client.py` and `lib/modal_safeguard.py` make the model calls (Tinker, plus Modal for the add-on juror gpt-oss-safeguard-20b).
- `prompts/` holds every instruction and message the models got, word for word, and `lib/prompts.py` builds them.
- `page/findings.py` is the marimo findings page. `lib/charts.py` and `lib/nbkit.py` draw it.

## Data

Not in the repo. The code expects the model outputs in `runs/` and Kensho's VERDICTS, BFF-Bench and CMTBench data in `data/`, next to `lib/`. The models ran on Oct 24, 2026. With `runs/` present the notebook makes no API calls. To fill missing rows, copy `.env.example` to `.env` and add a `TINKER_API_KEY`. Environment: `requirements.txt`.
