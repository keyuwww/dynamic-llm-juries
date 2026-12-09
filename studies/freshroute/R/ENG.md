# RENG: Track R data and protocol (BRIEF43)

Nov 29, 2026. Agent RENG, team FR. $0, no model calls. Everything below was built and frozen before any Claude label existed
(`R/labels/` was empty at freeze, `R/FREEZE.json` 17:15:41).

TLDR: 1,770 fresh test rows from three routable judges are ready to label in 9 blinded batches (1,007 units). The protocol is frozen,
and the self-test passes. One caveat before any label: on verdicts alone, bar A (lower bound ≥ −1.0) looks hard to meet at this
sample size, even for a labeller that routes well.

## What was built

- **`R/reads.parquet`** (3,660 rows) and **`R/items.parquet`** (1,380 items, texts and `uid`), from `R/build/build_tables.py`.
  - **C1:** oss20 and oss120, gut plus medium-effort reasoned reads, 720 test and 120 cal items. Low-effort reads are kept as
    `r_low` and `low_tokens`.
  - **C3:** gpt-5.4-mini gut plus reasoned reads on 330 scored items from six benchmarks. C3's open judges (oss20, oss120, q36) read
    the gut only, so they are in the table with `routable` false and are not scored.
  - **Source check:** the build asserts that verdicts, g, the tuned gut and tokens equal C1 `out/rows.csv` (1,440 rows) and C3
    `out/frame.csv` (330 rows). Both pass.
- **Scored rows:** 1,770, of which C1 oss20 has 720, C1 oss120 720 and C3 gpt-5.4-mini 330. They cover 1,050 items and 980 question
  clusters.
  - **By benchmark:** FELM, RM-Bench, SciArena and VerifyBench have 415 rows each. MM-Eval and SummEdits have 55 each.
  - **Unparsed reasoned verdicts:** 22, all oss20 medium. They take C1's forced margin.
- **Blinded batches:** `R/batches/B001.jsonl` to `B009.jsonl`, 111 or 112 units each, 1,007 units in total.
  - **Fields:** `uid`, `question` and, for the 508 pointwise units, `answer`. No benchmark, subset, gold, judge or verdict.
  - **Truncation:** checkroute caps, so 17 questions and 43 answers are cut.
  - **Order:** `sha256("BRIEF43:order:<uid>")`.
  - **Scope:** only scored test units are labelled, not cal or pilot items.
- **QA sample:** `R/qa_sample.jsonl`, 101 units (10%, salt `BRIEF43:QA`). It is also listed in `R/MANIFEST.json` as `"qa"`.
- **Manifest:** `R/MANIFEST.json` = `{"batches": ["B001", ..., "B009"], "qa": ...}`.
- **Protocol:** `R/PROTOCOL.md`, with the rubric copied verbatim from `overturn/checkroute/PROTOCOL.md`, the bars, the code paths and
  the differences from BRIEF33.
- **Analysis:** `R/analysis/frozen.py`, adapted from `overturn/checkroute/analysis/frozen.py`.
  - **Self-test:** `--selftest` passes all 6 checks (`R/analysis/selftest.txt`).
  - **Freeze:** `R/FREEZE.json` holds the sha256 of the protocol, the code, the tables and every batch.

## Design choices (fixed before labels)

- **Reasoning arm:** medium effort, the saved ALWAYS-R protocol. C1's low-effort arm is a secondary check only.
- **Tuned gut:** fit per source × judge × benchmark on the 30 cal rows, as C1 froze it. A per-subset fit would rest on 3 to 8
  labels.
- **gpt-5.4-mini gut:** cut 0. C3 made no frontier reads on cal items. This is C3's own frozen gut rule.
- **RANDOM:** an expected value at matched tokens, computed per source × judge × benchmark cell, so its expected tokens saved equal
  CLAUDE-ROUTE's in every cell. Bar B tests CLAUDE − RANDOM at matched tokens. This is equivalent to "more saved at matched
  accuracy" whenever the gut trails reasoning. The matched-accuracy saving s* is reported beside it.
- **METADATA:** replaces BRIEF33's TOPIC. The tuned gut handles the benchmarks' HOL class (SciArena, FELM writing_rec, RM-Bench
  chat), and everything else is reasoned. MM-Eval has no metadata classes.
- **Mixed-type set:** FELM and RM-Bench, frozen, following the brief's "prefer benchmarks that mix item types". CLAUDE − METADATA
  there is a reported secondary bar.
- **Clusters:** a cluster is the union of a source question id and the question text within a benchmark. This merges VerifyBench
  completions of one question, SummEdits summaries of one document, and the 40 units read in both C1 and C3.

## Power reference, verdicts only (`R/build/power_check.json`, no labels read)

A labeller who simply reproduced the metadata classes would score as follows (95% cluster intervals):

| set | rows | ALWAYS-R | TUNED-GUT | METADATA − ALWAYS-R | tokens saved by METADATA |
|---|---:|---:|---:|---:|---:|
| pooled | 1,770 | 78.6 [76.2, 81.1] | 69.8 [67.2, 72.5] | −0.45 [−1.70, +0.84] | 31.1% [27.4, 35.2] |
| FELM + RM-Bench | 830 | 85.2 [82.1, 88.2] | 74.7 [70.9, 78.3] | −0.24 [−1.58, +1.20] | 13.1% [9.4, 17.6] |

- **Bar A at this n:** the pooled interval is about ±1.3 points wide. A router with METADATA's accuracy would leave bar A
  **unresolved** (lower bound −1.70). Bar A holds only if Claude's routing loses less than METADATA does, or saves less.
- **Where the gut is close to reasoning:** SciArena (59.0 vs 57.6) and MM-Eval (87.3 vs 92.7, where the gut is ahead). On
  VerifyBench, RM-Bench and SummEdits, reasoning leads by 13 to 16 points.
- **Random labels** (self-test 6): CLAUDE − ALWAYS-R is −3.79 [−5.36, −2.34] at 37% saved, and CLAUDE − RANDOM is −0.74
  [−2.02, +0.45]. This is the null for bar B.

## Caveats

- **Pooling is uneven.** C1 contributes 1,440 of the 1,770 rows and two gpt-oss judges. MM-Eval and SummEdits have only 55 rows each,
  so their per-benchmark rows are descriptive.
- **SciArena is 23% of rows, and its gold is crowd votes.** Reasoning there is near the gut, so SciArena labels will drive much of
  the saving.
- **gpt-5.4-mini ran at its API default temperature, not 0** (C3 STATUS). Its gut is untuned.

## Next

RL batches label B001 to B009, RQA labels the QA sample, then RANA runs `R/analysis/frozen.py` unchanged after checking `R/FREEZE.json`.

<!-- done -->
