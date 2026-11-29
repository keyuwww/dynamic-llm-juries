# Debate among LLM judges (Andrew)

Does a short debate among small judges beat their majority vote, especially when only a minority of
judges is right? All tests except those labelled exploratory were pre-registered before any GPU run. The
pre-registrations (v1, v2, Amendment 1 and the per-experiment plans) are dated sections of
[`PROGRESS.md`](PROGRESS.md), which is also the full step-by-step log. The original brief is
[`debate_experiment_brief.md`](debate_experiment_brief.md).

**Headline.** One round of evidence debate beat majority vote with three judges on MMLU-Pro
(+2.7 pp [+1.0, +4.3], p = 0.002, pre-registered) and on JudgeBench (+2.4, exploratory: the one-round
cut was chosen after seeing the data). It was not significant on BFF-Bench (+2.2, p = 0.17,
pre-registered) or with the five-judge panel (+1.3, p = 0.14). Plain debate did as well as evidence
debate (+2.5, p = 0.003; exploratory). A second round did not help.

## Experiments

| # | folder | experiment | question | results |
|---|---|---|---|---|
| 1 | `step0/` | Headroom check (CPU) | How often is the majority wrong while some judge is right? (BBEH, JudgeBench, RB2 Safety, team judge-pool verdicts) | [`step0/SUMMARY.md`](step0/SUMMARY.md) |
| 2 | `judgebench/` | JudgeBench debate | Evidence debate vs majority vote, 3 judges (Qwen3.5-4B/9B, gpt-oss-20b), 547 pairs, 2 rounds, Slurm/L4 | [`judgebench/runs/debate/RESULTS.md`](judgebench/runs/debate/RESULTS.md), [`RESULTS_TABLES.md`](judgebench/runs/debate/RESULTS_TABLES.md) |
| 3 | `bff/` | BFF-Bench confirmation | Same test on 456 BFF-Bench responses (finance, open-ended, cross-graded); run under a disclosed deviation from the stop rule | [`bff/RESULTS.md`](bff/RESULTS.md), [`bff/DEVIATION.md`](bff/DEVIATION.md), [`bff/runs/full/RESULTS_stop_rule_record.md`](bff/runs/full/RESULTS_stop_rule_record.md) |
| 4 | `mmlupro/` | MMLU-Pro Exp 1: three-judge panel | Same 3 judges, 1,049 MMLU-Pro pairs, on Modal (A100) | [`mmlupro/RESULTS.md`](mmlupro/RESULTS.md) |
| 5 | `mmlupro/exp2/` | MMLU-Pro Exp 2: first five-judge panel | **Not in the report.** The judges were weaker and uneven, and many debate verdicts were unreadable because judges answered with option letters. Superseded by Experiment 3. MMLU-Pro + MMLU-Redux, 1,879 pairs. Result: D1 − MV −2.0 pp, p = 0.03. Sensitivity checks on the forced round-1 verdicts: −1.6, p = 0.09 (forced → no vote); −0.4, p = 0.65 (forced → round-0 verdict). | [`mmlupro/exp2/RESULTS.md`](mmlupro/exp2/RESULTS.md), [`EXPLORATORY.md`](mmlupro/exp2/EXPLORATORY.md), [`COMPARE_EXP1_EXP2.md`](mmlupro/exp2/COMPARE_EXP1_EXP2.md) |
| 6 | `mmlupro/exp3/` | MMLU-Pro Exp 3: five-judge panel (matched strength) | Mixed 5-judge panel matched in strength (calibration run first), 1,049 MMLU-Pro pairs | [`mmlupro/exp3/RESULTS.md`](mmlupro/exp3/RESULTS.md); plan and power: [`PLAN.md`](mmlupro/exp3/PLAN.md), [`POWER.md`](mmlupro/exp3/POWER.md), [`CALIBRATION.md`](mmlupro/exp3/CALIBRATION.md), [`CALIBRATION_PRO.md`](mmlupro/exp3/CALIBRATION_PRO.md) |
| 7 | `mmlupro/exp1_plain/` | Plain debate (B4), **exploratory** | One round of plain debate on Experiment 1's pairs and panel, reusing its round-0 answers. Code: `modal_plain.py`, `score_plain.py` | [`mmlupro/exp1_plain/EXP1_PLAIN_DEBATE.md`](mmlupro/exp1_plain/EXP1_PLAIN_DEBATE.md) |

The evidence rule reduced right-to-wrong changes by 18% but also reduced corrections, so accuracy matched plain debate.

Each run folder also has a `PILOT_REPORT.md` for its pilot.

## How this maps to the report

| report row | results file | numbers used | status |
|---|---|---|---|
| JudgeBench | [`judgebench/runs/debate/RESULTS.md`](judgebench/runs/debate/RESULTS.md), section "Round 1 (exploratory)" | D1 after 1 round 83.0 vs majority vote 80.6 (+2.4; 22 fixed / 9 broken, p = 0.029) | Exploratory. **This file's headline is the pre-planned two-round result (81.9, p = 0.34).** The report uses the one-round cut from the file's "Round 1" section, which was chosen after seeing the data. |
| BFF-Bench | [`bff/RESULTS.md`](bff/RESULTS.md) | D1 after 1 round 82.5 vs majority vote 80.3 (+2.2 [−1.2, +5.2], p = 0.17) | Pre-registered, with the disclosed stop-rule deviation ([`bff/DEVIATION.md`](bff/DEVIATION.md)) |
| MMLU-Pro, three judges | Experiment 1, [`mmlupro/RESULTS.md`](mmlupro/RESULTS.md) | D1 72.9 vs majority vote 70.3 (+2.7 [+1.0, +4.3], p = 0.002) | Pre-registered |
| Five-judge sentence | Experiment 3, [`mmlupro/exp3/RESULTS.md`](mmlupro/exp3/RESULTS.md) | D1 70.7 vs majority vote 69.4 (+1.3 [−0.4, +3.0], p = 0.14) | Pre-registered |

## Rerunning

The code expects this folder to sit at `~/experiment/debate_experiment/`, with commands run from
`~/experiment` (or from `debate_experiment/` for Exp 3, as noted in each script's docstring). Exact commands
are in the docstring at the top of each entry script, and for JudgeBench in
[`judgebench/README.md`](judgebench/README.md).

- **Environment:** vLLM 0.33 venv at `~/envs/debate-vllm`, `HF_HOME=~/hf_home`, greedy decoding.
- **JudgeBench and BFF** (Slurm, one L4 per judge): `judgebench/sbatch_*.sh` and `bff/sbatch_*.sh`; score with `judgebench/score.py` and `bff/score_bff.py`.
- **MMLU-Pro Exp 1–3** (Modal): `modal run debate_experiment/mmlupro/modal_app.py::{download,pilot,full}`, `mmlupro/exp2/modal_exp2.py::…`, `mmlupro/exp3/modal_exp3.py::calibrate` then `modal_exp3_run.py::{pilot,full}`, and `mmlupro/exp1_plain/modal_plain.py::plain`. Weights use a Modal volume (`mmlupro-hf-cache`) and a Modal secret holding a Hugging Face token. Create your own; no tokens are in this repo. Score with `score_exp1.py`, `exp2/score_exp2.py`, `exp3/score_exp3.py` and `exp1_plain/score_plain.py`.

## Data (not committed; download it first)

| expected path | source |
|---|---|
| `external/kensho_VERDICTS/verdicts.parquet` | [`kensho/VERDICTS`](https://huggingface.co/datasets/kensho/VERDICTS) (Kensho; human labels, BFF-Bench items) |
| `bff/data/bffbench.parquet` | [`kensho/BFFBench`](https://huggingface.co/datasets/kensho/BFFBench) (Kensho; also on branch `isaac/self_agreement` as `data/bffbench.parquet`). `bff/data/items.json` is rebuilt from these two by `bff_common.py`. |
| `external/judgebench_sources/` | [`ScalerLab/JudgeBench`](https://huggingface.co/datasets/ScalerLab/JudgeBench) (gpt and claude splits), plus official answer keys from MMLU-Pro and LiveBench (math, reasoning) |
| `~/experiment/external/judgebench_ext.jsonl` | JudgeBench-format MMLU-Pro / MMLU-Redux pairs built by Keyu (ask the team) |
| `~/experiment/data/` (step 0 only) | Team judge-pool verdicts (`judge_pool_benchmarks` archive on the team Drive) |

## Not in the repo

- **Raw traces:** available on request or in the team Drive, one archive per MMLU-Pro experiment: `mmlupro_exp1_traces.tar.gz`, `mmlupro_exp1_plain_traces.tar.gz`, `mmlupro_exp2_traces.tar.gz` and `mmlupro_exp3_traces.tar.gz` (Exp 3 includes the calibration runs). Their scores and summaries (`RESULTS.md`, `pairs.json`, `panel.json`) are committed.
- **Run logs:** `*.log`, `slurm-*.out` and the trace `log.txt` / `logs/` files.
- **BFF-Bench content:** the BFF grader spot-check, because it quotes BFF-Bench questions and references.

JudgeBench and BFF round-0 and debate outputs (`runs/**/*.jsonl`) are committed.
