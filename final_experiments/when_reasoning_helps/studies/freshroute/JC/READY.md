# READY: Jev question classifier (BRIEF45 JBUILD)

Nov 30, 2026. Agent JBUILD, team FR, $0, mock only. The client, the frozen analysis and the inputs are built, tested end to end on
mock output and frozen (`JC/FREEZE.json`, 122 files hashed, `JC/jev/` held mock output only). All 10 self-tests pass. No Jev call was
made and no key was read or printed. Estimated real cost: **$0.44** for everything (2x margin $0.89), against the $5 cap.

Credit: Keyu's Jev client and runs (`overturn/pivot/team/repo/experiments/common/backends.py`, call shape from `jev_router/run_jev_router.py`).
The BRIEF43 Track J judge results (`overturn/freshroute/J/`) are untouched: "Jev as a judge, not the design".

## What was built

| file | what it does |
|---|---|
| `code/build_questions.py` | `data/questions.parquet` (7,908 shown texts: 6,684 checkroute, 1,224 fresh; flags `pilot` 40, `retest` 200, `para` 100) and `data/qmap.parquet` (qkey to items, never read by the client) |
| `code/run_jev_classify.py` | the client: `--classifier choice,noul`, `--mock`, `--limit`, `--pilot`, `--retest`, `--para`, `--workers 8`, `--model jev-1.13.0`, `--cap 5`, `--wiretest`. Frozen texts of PROTOCOL section 1. Cached per (classifier, qkey), resumable, model pin stops the run, spend cap stops the run |
| `code/analyze.py` | the frozen analysis of PROTOCOL sections 2 to 4: `--mock`, `--selftest`, real run writes `JC/out/`. Optional `--model <string>` changes the pin only for a logged deviation |
| `code/cost_estimate.py` | token count of the real requests, calibrated on Keyu's real Jev BFF run, writes `data/cost_estimate.json` |
| `code/freeze.py` | writes `FREEZE.json`; `--check` verifies every hash and that `JC/jev/` has no real output |
| `data/paraphrase.parquet` | the 100 paraphrases for the exposure check (section 4.7), built by `para_work/assemble.py` |

**Key:** `TYPESAFE_API_KEY` from the environment or `~/Downloads/llm-juries-research/.env`, never printed. Error messages pass through
`scrub()`, which masks the key and any `Bearer` token. A grep of `JC/` for key patterns finds nothing.

**Blinding:** the client reads only `questions.parquet` (`qkey`, `text`, flags) or, with `--para`, only `paraphrase.parquet`. The state
sent is `{"question": <shown text>}`. Self-test 10 checks the client source never reads `qmap`.

## How to run (Phase 2)

From `interp_oct17/`, with `PY=../.venv/bin/python` and `C=overturn/freshroute/JC/code`:

1. **Freeze check:** `$PY $C/freeze.py --check` must report `mismatched: []` and `real_jev_outputs_now: []`. Put that first in RESULTS.md.
2. **Pilot:** `$PY -W ignore $C/run_jev_classify.py --pilot`. It prints answered counts, label counts, `probs_sum_ok`, `p_check_in_range`,
   the model strings and `projected_full_usd`. Pass if 40 of 40 for both classifiers, sums ok, model `jev-1.13.0`, projection under $1.
   Pilot answers land in the main cache and are reused.
3. **Full run:** `$PY -W ignore $C/run_jev_classify.py` (both classifiers, all 7,908 questions, 8 workers). Rerun the same command to
   retry failures; cached questions are skipped. Exit code 2 means the model pin or the spend cap stopped it.
4. **Retest and paraphrase:** `... --retest`, then `... --para`. These write `choice_retest.jsonl`, `noul_retest.jsonl`,
   `choice_para.jsonl`, `noul_para.jsonl` in `JC/jev/`.
5. **Analysis:** `$PY -W ignore $C/analyze.py` once, unchanged. Outputs go to `JC/out/`. Then the hand check: a reader labels
   `out/handcheck_blind.csv` (100 units, question text only) into `out/handcheck_reader.csv` (`hc_id`, `label`), and `analyze.py` is run
   again unchanged to score it.

Wall time: about 15,800 calls. At 0.2 s to 0.5 s per call and 8 workers, roughly 7 to 17 minutes. Detach with `nohup` and poll.

**OpenRouter route (from `run_driver_jc.py`, Nov 30).** There is no TypeSafe key. JRUN is told to add `--via openrouter` to the client
(OpenRouter key read at runtime, `ledger.check` and `ledger.charge` around each call, $2 cap, served snapshot recorded). Two things to
know before doing that:
- **Hashes:** `freeze.py --check` already expects `run_jev_classify.py` to change and lists it under `changed_expected_deviation`.
  Any other mismatch is a failure.
- **Model pin:** the client stops if `jev_model != --model`, and non-mock runs refuse any `--model` other than `jev-1.13.0`. The
  OpenRouter edit has to set the pin to the served string. `analyze.py` also refuses answers from another model; run it as
  `analyze.py --model <served string>` and log it in `JC/DEVIATIONS.md`. No other part of the analysis changes.

## Mock check

The mock answers come from the question text only (surface cues plus a seeded hash). They exercise every code path and mean nothing
about Jev. No mock number is a result.

- **Client:** 7,908 of 7,908 answered for each classifier, 0 failures. Rerun: "7908 cached, 0 to run". Retest 200 of 200, paraphrase
  100 of 100, pilot 40 of 40. The mock builds the real SDK `Choice` and `Noul` objects from the frozen texts, so a schema break
  would fail here.
- **Wiretest** (`--wiretest`, no request sent): runs the real `Backend("jev", "jev-1.13.0")` path with the network call replaced by a
  fake. PASS: the state holds only `question`, the instructions and criteria are the frozen ones, answers parse to three
  probabilities and one `p_check`.
- **Guards:** no key exits with "TYPESAFE_API_KEY not set"; `--model jev-1.12` exits with "the protocol pins jev-1.13.0".
- **Analysis on mock output** (`analyze.py --mock`, `JC/out_mock/`): every table is written (`routing.csv`, `dollars.csv`, `agreement.csv`,
  `agreement.json`, `mechanism.csv`, `curve.csv`, `figs/curve.png`, `stability.json`, `exposure.json`, `para_flips.csv`, `cost.json`,
  `sens.csv`, `explore.csv`, `handcheck_blind.csv`, `handcheck_key.csv`, `summary.json`). All 26,197 checkroute and 1,770 fresh test
  rows get a label; 0 unclassified. Every bar gets a verdict. The retest flag fires on mock noise (82.5% agreement), which shows the
  "below 90%" path works.
- **Self-tests** (`code/selftest.txt`), all PASS:

| test | check | result |
|---|---|---|
| 1 | Claude's labels as Jev's reproduce BRIEF33 and Track R | checkroute −0.32 [−0.58, −0.09] at 13.23%, fresh +0.06 [−1.07, +1.18] at 27.94%, CLAUDE − RANDOM +0.89 [+0.12, +1.67]; matches `K.boot` exactly |
| 2 | metadata labels give METADATA | equal on all 26,197 and 1,770 rows |
| 3 | all REASONING, all HOLISTIC | ALWAYS-R with 0 saved; TUNED-GUT |
| 4 | matching | RANDOM and META-MATCHED tokens equal X's in every cell; LENGTH overshoot at most 0.905 of one row |
| 5 | NOUL at 0.5 with Claude's p_check | equals CLAUDE-ROUTE on every row |
| 6 | tuned gut and `r` | equal both frozen frames on every row |
| 7 | random labels | every table runs; JEV − RANDOM covers 0 (checkroute −0.17 [−0.55, +0.23], fresh +0.52 [−0.70, +1.68]) |
| 8 | mock end to end | runs |
| 9 | positive-control table, section 3 | all 7 rows match JCRIT to 0.01; D-cr has 20,775 rows. LENGTH rows with shown length: +0.23 [−0.05, +0.53] and −0.56 [−0.86, −0.29] vs JCRIT's +0.23 [−0.06, +0.52] and −0.55 [−0.86, −0.27] (expected, JCRIT used raw length) |
| 10 | blinding | client never reads `qmap`; paraphrase answers never reach a routing table |

## Paraphrases (section 4.7)

Written by JBUILD (a Claude model) from `data/para_select.jsonl` only (qkey and text), with no label, benchmark or outcome in view.
96 rewritten by hand in `para_work/p01.txt` to `p05.txt`. The 4 longest data texts are scripted in `para_work/special.py`: two 10-K
pages (`054`, `089`: tables verbatim, framing and question reworded) and two long counting puzzles (`056`, `074`: every number verbatim,
repeated narrative phrases and the question reworded). Length ratio median 0.95 (range 0.67 to 1.41). Every number is kept except three
wording changes ("1-year" to "one-year", "2 months" to "Two months", one fewer mention of "IFRS 16"); see `para_work/report.csv`.
Truncation markers are kept. A paraphraser from Claude's family could carry Claude's reading into the text; this matters only for the
paraphrase check, which is not a bar.

## Cost estimate

From a token count of the real requests (`data/cost_estimate.json`), not the mock's character count:

- **Counted** (tiktoken o200k, state plus instruction plus criteria): Choice 3.17M tokens (401 per call), Noul 2.24M (283 per call).
  Question text alone is 1.49M tokens (188 per question).
- **Calibration:** Keyu's real Jev BFF run billed more than the same requests count: billed = 273 + 1.084 × counted over 915 calls
  (r² 0.975). This adds a fixed overhead of about 270 tokens per call.
- **Estimate at $0.042 per 1M input:** Choice $0.235, Noul $0.193, main run **$0.43** (10.2M billed tokens, about 640 per call). Retest
  $0.011, paraphrase $0.006. **Total $0.44**, with a 2x margin $0.89. Pilot 40: about $0.002.
- **Per 1,000 calls:** about $0.027, under the brief's $0.07 figure.
- **OpenRouter at $0.05 per 1M** (the driver's fallback rate): about $0.53, under the $2 cap.

The pilot's `projected_full_usd` uses measured tokens and replaces this estimate. If it lands above $1, stop and check before the
full run.

## Open items for JRUN

- **Training data ask:** record in RESULTS.md whether Keyu or TypeSafe can say if jev-1.13.0 saw any of the 20 benchmarks. "Unknown" is valid.
- **Hand check reader:** labels into `JC/out/handcheck_reader.csv`, then rerun `analyze.py` unchanged.
- **No changes after real output:** only the OpenRouter client edit and the `--model` pin are pre-cleared, both logged as deviations.

<!-- done -->
