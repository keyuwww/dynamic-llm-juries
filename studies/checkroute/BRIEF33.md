# BRIEF33: route the judge's reasoning by per-item checkability (Claude labels), across benchmarks

Nov 23, 2026. Root `overturn/checkroute/`. Isaac asked for this. $0 on Modal: every judge read is already saved. Claude agents do the
labelling.

## Question

The topic rule failed to transfer: −4.2 points pooled over six new benchmarks (`overturn/sweep/final/RESULTS.md`). Many benchmarks have no
categories at all. Does **per-item** labelling fix that? A strong model (Claude, the agents of this program) reads each question and labels
it **REASONING** (the answer can be checked: math, code, a rule, a count, a fact the judge can derive or verify from the item) or
**HOLISTIC** (taste, style, open-ended quality, judgement with no checkable core). **MIXED** is allowed and is routed as REASONING.

The labeller sees only the question text, plus the answer text when the item has one. It never sees the gold, any verdict, or the benchmark
or subset name.

## Data (saved reads, no new judge calls)

Every benchmark with saved gut and reasoned reads:
- the 15 subsets of `share/when_reasoning_helps/` (`runs/reads.csv` and `results/by_subset.csv`): BFF-Bench, RewardBench 2, JudgeBench,
  MT-Bench math, BBEH;
- MT-Bench and PPE (`overturn/bench/B1`, `B2`; B3 ProcessBench if usable);
- the six sweep benchmarks (`overturn/sweep/SW1` to `SW6`, `pairs.parquet` or `run/raw`).

For each (item, judge) we need:
- the benchmark, subset and question id;
- the question text;
- the gold label;
- the gut margin g;
- the reasoned verdict r;
- the calibration or test split (the kit rule: 30 calibration labels per judge × subset);
- the reasoning tokens.

The kit (`overturn/sweep/kit/kit.py`, `pairs`, `finish_pairs`, `analyze`) already builds most of this.

## Frozen analysis (write `PROTOCOL.md` before the labels are joined to any verdict)

- **The tuned gut, as before:** a cut-off on g fit on that judge × subset's 30 calibration labels. Scored on test items only.
- **Policies on test items:**
  - **ALWAYS-R:** reason on everything.
  - **TOPIC:** the old subset-type rule, where the type exists.
  - **CLAUDE-ROUTE:** the tuned gut on HOLISTIC items, reasoning on REASONING and MIXED items.
  - **ORACLE-SUBSET:** the post hoc best per subset, for reference only.
- **Outputs:**
  1. **Pooled HOLISTIC vs REASONING items:** gut accuracy, tuned-gut accuracy, reasoned accuracy, and reasoning's gain over the tuned gut.
     Use 95% cluster bootstrap by question and pool across judges.
  2. **By benchmark:** the same split per benchmark, plus the share of items labelled HOLISTIC.
  3. **Routing:** CLAUDE-ROUTE − ALWAYS-R accuracy and the reasoning tokens saved, pooled and per benchmark, compared with TOPIC.
- **Bars, pre-registered:**
  - The routing **holds** if the pooled CLAUDE-ROUTE − ALWAYS-R lower 95% bound is ≥ −1.0 point while saving ≥ 30% of reasoning tokens.
  - It **beats topic** if CLAUDE-ROUTE − TOPIC > 0 with the interval above 0 on the benchmarks where TOPIC failed.
- **Label reliability:** a second, independent Claude labeller relabels a 10% random sample. Report agreement and kappa. If kappa < 0.5, say
  so first.

## Rules

- **Blinding:** labellers never see gold, verdicts, benchmark names or subset names.
- **Freezing:** PROTOCOL.md is written before any join.
- **Hand checks:** read 20 labels per benchmark by hand.
- **Folders:** do not touch `notebooks/`, `exports/` or `share/` (read-only use of `share/` data is fine). Do not open Chrome.
- **Lanes:** learned routers are Minh's lane. This uses no training, only an LLM labeller, and is fine.
- **Writing:** Isaac's style, plain words, no dashes as punctuation, numbers with 95% intervals. Every deliverable ends with
  `<!-- done -->`.
