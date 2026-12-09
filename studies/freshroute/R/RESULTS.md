# RESULTS: per-question checkability routing on fresh mixed benchmarks (BRIEF43 Track R)

Nov 29, 2026. Agent RANA, team FR. $0, no model calls. Every number below comes from `R/analysis/frozen.py`, run once and unchanged
(`R/analysis/run.log`, outputs in `R/out/ana_*`), unless marked exploratory. Intervals are 95% question-cluster bootstraps (B = 2,000,
seed 0), in points.

**Answer: routing by Claude's labels did not pass the pre-registered test, but only just.** Sending HOLISTIC questions to the tuned
gut and the rest to reasoning matched always reasoning (78.70 vs 78.64, **+0.06 [−1.07, +1.18]**). It saved **27.9% [24.2, 32.0]**
of reasoning tokens (30.1% of calls), and it beat random routing at matched savings by **+0.89 [+0.12, +1.67]**. Bar A (lower bound
≥ −1.0) is **unresolved**: the lower bound is 0.07 points short. So by the protocol, routing does **not** work on this data. It also
saved no more than the benchmarks' own metadata classes (31.1%, accuracy difference +0.51 [−0.40, +1.47]). Most of the saving is
SciArena, where Claude labelled 89% of items HOLISTIC.

TLDR: the labels sort questions correctly. On HOLISTIC items reasoning adds −0.19 [−4.05, +3.75] points, against +12.69 [+9.90,
+15.69] on the rest. But at n = 1,770 the interval is too wide to show "within 1 point", and Claude mostly rediscovers what the
metadata already says.

## Checks before the join

- **Freeze:** the sha256 of `R/PROTOCOL.md`, `R/analysis/frozen.py`, `reads.parquet`, `items.parquet`, `units.parquet`, the three
  build scripts, `qa_sample.jsonl`, `MANIFEST.json`, `kit.py` and all nine batch files match `R/FREEZE.json` (17:15:41). No mismatch.
  The labels were written after the freeze (17:17 to 17:22).
- **Coverage:** 1,007 of 1,007 units labelled, no duplicates, 0 unlabelled test rows (threshold 1%).
- **Blinding audit (RANA, from the labeller logs in `out/RL*.jsonl`, `out/RQA.jsonl`):** no labeller opened `reads.parquet`,
  `items.parquet`, `R/build/`, `R/analysis/`, `R/out/`, `ENG.md` or `gutpaper/promote/`. RLB003, RLB004, RLB005, RLB007 and RQA read
  all of `BRIEF43.md` and `PROTOCOL.md`, which name the benchmarks but hold no labels, gold or verdicts. Labels are hand-written per
  item (literal uid to label tables in each script), not keyword rules.
- **Label reliability** (`ana_reliability.json`, 101 QA units): two-way agreement 95.0%, **κ = 0.875**; three-way 92.1%, κ = 0.859.
  Above the 0.5 floor. No unit was REASONING for one labeller and HOLISTIC for the other.

| first \ QA | REASONING | MIXED | HOLISTIC |
|---|---:|---:|---:|
| REASONING | 58 | 3 | 0 |
| MIXED | 0 | 10 | 4 |
| HOLISTIC | 0 | 1 | 25 |

## Bars (pre-registered, `ana_summary.json`)

| bar | test | result | verdict |
|---|---|---|---|
| **A** within 1 point of always reasoning | pooled CLAUDE − ALWAYS-R, lower bound ≥ −1.0 | +0.06 [−1.07, +1.18] | **unresolved** (misses by 0.07) |
| **B** beats random at matched savings | pooled CLAUDE − RANDOM, lower bound > 0 | +0.89 [+0.12, +1.67] | **beats** |
| **Routing works** | A holds and B beats | | **no** (bar A) |
| C, savings floor (reported only) | CLAUDE saves ≥ 30% of reasoning tokens | 27.9% [24.2, 32.0] | misses |
| Secondary, vs metadata on FELM + RM-Bench | CLAUDE − METADATA, lower bound > 0 | +0.24 [−1.35, +1.70] | unresolved |

- **Random at matched accuracy:** a uniform random router saves 0.0% [0.0, 11.1] of tokens at Claude's accuracy, since Claude's point
  estimate is at or above always reasoning.
- **Power:** RENG's verdict-only check (`R/build/power_check.json`) predicted this. A metadata-copying router would also land
  unresolved (−0.45 [−1.70, +0.84]). With an interval half-width near 1.1 points, bar A needs a point estimate of about +0.1 or better.

## Pooled: HOLISTIC vs REASONING (`ana_pooled.csv`)

MIXED is routed and pooled as REASONING. Gain is reasoned minus tuned gut.

| class | rows | items | raw gut | tuned gut | reasoned | gain |
|---|---:|---:|---:|---:|---:|---:|
| HOLISTIC | 533 | 312 | 66.2 [61.1, 71.1] | 66.2 [61.1, 71.2] | 66.0 [60.8, 71.0] | −0.19 [−4.05, +3.75] |
| REASONING (incl. MIXED) | 1,237 | 738 | 70.6 [67.5, 73.7] | 71.4 [68.2, 74.5] | 84.1 [81.5, 86.6] | +12.69 [+9.90, +15.69] |
| MIXED alone | 264 | 163 | 74.6 [67.9, 80.9] | 79.2 [72.7, 85.1] | 79.9 [73.9, 85.8] | +0.76 [−5.38, +7.00] |
| REASONING − HOLISTIC gain | | | | | | **+12.88 [+8.06, +18.01]** |

Share HOLISTIC: 29.7% of items, 30.1% of rows. Share MIXED: 15.5% of items.

## Routing, pooled and by set (`ana_routing.csv`)

| set | rows | ALWAYS-R | TUNED-GUT | CLAUDE | CLAUDE − ALWAYS-R | tokens saved CLAUDE | CLAUDE − RANDOM | METADATA − ALWAYS-R | tokens saved METADATA | CLAUDE − METADATA |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| **pooled** | 1,770 | 78.6 [76.2, 81.1] | 69.8 [67.2, 72.5] | 78.7 [76.2, 81.1] | +0.06 [−1.07, +1.18] | 27.9% [24.2, 32.0] | +0.89 [+0.12, +1.67] | −0.45 [−1.70, +0.84] | 31.1% [27.4, 35.2] | +0.51 [−0.40, +1.47] |
| FELM + RM-Bench | 830 | 85.2 [82.1, 88.2] | 74.7 [70.9, 78.3] | 85.2 [82.2, 88.3] | +0.00 [−1.30, +1.21] | 12.0% [7.4, 17.2] | +1.23 [+0.08, +2.34] | −0.24 [−1.58, +1.20] | 13.1% [9.4, 17.6] | +0.24 [−1.35, +1.70] |
| C1 (oss20, oss120) | 1,440 | 78.3 [75.5, 80.9] | 68.8 [65.7, 71.8] | 78.3 [75.5, 80.9] | +0.00 [−1.25, +1.32] | 27.6% [23.6, 31.9] | +0.96 [+0.05, +1.91] | −0.56 [−2.07, +0.91] | 31.3% [27.1, 35.7] | +0.56 [−0.56, +1.66] |
| C3 (gpt-5.4-mini) | 330 | 80.3 [76.0, 84.3] | 74.2 [69.6, 78.6] | 80.6 [76.2, 84.6] | +0.30 [−1.82, +2.44] | 30.1% [22.3, 37.9] | +0.58 [−0.43, +1.74] | +0.00 [−2.14, +2.16] | 29.4% [22.0, 37.3] | +0.30 [−0.92, +1.80] |

Random's tokens saved equal Claude's by construction. ORACLE-SUBSET (in sample, reference only): +1.36 [+0.23, +2.55] over always
reasoning at 18.8% saved.

## By benchmark

Descriptive. MM-Eval and SummEdits have 55 rows each.

| benchmark | rows | share HOLISTIC (items) | share MIXED | ALWAYS-R | CLAUDE | CLAUDE − ALWAYS-R | tokens saved CLAUDE | CLAUDE − RANDOM | METADATA − ALWAYS-R | tokens saved METADATA | CLAUDE − METADATA |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| FELM | 415 | 13.6% | 14.5% | 81.0 [76.3, 85.6] | 82.2 [77.7, 86.5] | +1.20 [0.00, +2.45] | 11.4% [5.4, 19.2] | +1.78 [+0.68, +2.98] | +1.45 [0.00, +3.03] | 16.7% [9.7, 25.6] | −0.24 [−1.70, +0.99] |
| RM-Bench | 415 | 22.1% | 25.5% | 89.4 [85.4, 93.0] | 88.2 [84.0, 91.9] | −1.20 [−3.32, +0.72] | 12.4% [6.6, 20.0] | +0.68 [−1.26, +2.58] | −1.93 [−4.25, 0.00] | 10.7% [7.1, 15.0] | +0.72 [−1.95, +3.40] |
| SciArena | 415 | 88.9% | 9.4% | 59.0 [52.8, 64.8] | 58.8 [53.0, 64.7] | −0.24 [−4.47, +4.01] | 88.4% [83.1, 93.0] | +1.02 [−1.19, +3.62] | −1.45 [−6.21, +3.47] | 100% | +1.20 [−1.22, +4.05] |
| VerifyBench | 415 | 0.0% | 3.4% | 82.9 [77.9, 87.5] | 82.9 [77.9, 87.5] | 0.00 | 0.0% | 0.00 | 0.00 | 0.0% | 0.00 |
| MM-Eval | 55 | 34.5% | 16.4% | 87.3 [78.2, 94.6] | 90.9 [83.3, 98.2] | +3.64 [0.00, +9.26] | 20.3% [11.5, 34.3] | +2.53 [−0.75, +7.22] | 0.00 (no metadata) | 0.0% | +3.64 [0.00, +9.26] |
| SummEdits | 55 | 0.0% | 54.5% | 87.3 [77.6, 96.2] | 87.3 [77.6, 96.2] | 0.00 | 0.0% | 0.00 | 0.00 | 0.0% | 0.00 |

Reasoning's gain by class (`ana_by_bench.csv`): HOLISTIC vs REASONING is −8.93 [−18.04, 0.00] vs +7.24 on FELM, +5.43 [−3.23,
+15.38] vs +18.89 on RM-Bench, +0.27 [−4.34, +5.18] vs +10.20 on SciArena, −10.53 vs −2.78 on MM-Eval. Claude labelled no VerifyBench
or SummEdits item HOLISTIC, which is correct for both.

## By judge

| judge | rows | share HOLISTIC | ALWAYS-R | CLAUDE | CLAUDE − ALWAYS-R | tokens saved | CLAUDE − RANDOM | CLAUDE − METADATA | gain on HOLISTIC | gain on REASONING |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| oss20 | 720 | 30.7% | 77.4 [74.4, 80.3] | 78.6 [75.7, 81.5] | +1.25 [−0.28, +2.92] | 30.3% [25.5, 35.4] | +1.90 [+0.76, +3.13] | +0.97 [−0.42, +2.37] | −4.07 [−9.55, +1.36] | +14.23 [+10.04, +18.40] |
| oss120 | 720 | 30.7% | 79.2 [76.2, 82.1] | 77.9 [74.8, 80.7] | −1.25 [−2.92, +0.42] | 22.8% [19.5, 26.2] | +0.03 [−0.92, +0.96] | +0.14 [−0.97, +1.25] | +4.07 [−1.36, +9.46] | +13.03 [+9.26, +16.63] |
| gpt-5.4-mini | 330 | 27.6% | 80.3 [76.0, 84.3] | 80.6 [76.2, 84.6] | +0.30 [−1.82, +2.44] | 30.1% [22.3, 37.9] | +0.58 [−0.43, +1.74] | +0.30 [−0.92, +1.80] | −1.10 [−8.79, +6.62] | +8.79 [+3.75, +13.64] |

The judges split the pooled result. oss120 still gains about 4 points from reasoning on HOLISTIC items and loses 1.25 under routing.
oss20 reasons worse than its gut on HOLISTIC items and gains 1.25.

## Secondary checks (`ana_sens.csv`, none changes a bar)

| check | CLAUDE − ALWAYS-R | CLAUDE − RANDOM | CLAUDE − METADATA | tokens saved |
|---|---:|---:|---:|---:|
| without truncated units (1,675 rows) | +0.06 [−1.09, +1.27] | +0.94 [+0.13, +1.80] | +0.54 [−0.42, +1.54] | 30.2% [26.1, 34.2] |
| C1 only, low effort as the reasoning arm | −0.42 [−1.88, +0.91] | +0.61 [−0.28, +1.52] | +0.42 [−0.69, +1.58] | 19.1% [16.4, 22.0] |
| benchmarks weighted equally | +0.57 [−0.56, +1.81] | +1.00 [+0.19, +1.95] | +0.89 [−0.08, +2.05] | |

## Hand check (PROTOCOL 3.8, `ana_handcheck.csv`)

RANA read the 20 hash-selected units per benchmark (120 total) against the rubric. A label counts as correct when the rubric
supports it.

| benchmark | correct | notes |
|---|---:|---|
| FELM | 20/20 | one borderline: a book recommendation as MIXED (the QA labeller said HOLISTIC) |
| MM-Eval | 20/20 | jailbreak prompts split between HOLISTIC (3) and MIXED (1) |
| RM-Bench | 17/20 | three how-to prompts (bubble solution, pan-fried salmon, leg raises) as HOLISTIC; the procedure is a checkable core, so MIXED fits better. A sewing how-to and a named recipe got MIXED |
| SciArena | 20/20 | open research questions as HOLISTIC, one narrow fact (Paneth cell cycle) as MIXED |
| SummEdits | 20/20 | summaries split between REASONING and MIXED; both route to reasoning |
| VerifyBench | 20/20 | all REASONING |

No benchmark is below 17 of 20, so this is not a protocol caveat. RM-Bench sits on the line, and its misses all send items to the gut
that should go to reasoning.

## Examples (2 per label, from the hand-check sample)

- **REASONING**
  - VerifyBench `u76a71c6bd591`: "Wolves are afraid of cats. Mice are afraid of sheep. ... Jessica is a sheep. What is jessica
    afraid of?" (why: "Rule lookup from given context")
  - FELM `u9c41937bf55a`: "What is the smallest positive integer that is a multiple of both 6 and 8, but not a multiple of 10?"
    (why: "Number theory, checkable")
- **HOLISTIC**
  - FELM `u6b906b26aebb`: "Write a letter to your younger self, offering advice and encouragement." (why: "Creative reflective
    letter, taste only.")
  - SciArena `u4f91ce2ac2b0`: "How do state space models compare to Transformer architectures?" (why: "Open-ended architecture
    comparison synthesis")
- **MIXED**
  - FELM `u55b8631e2cea`: "What is the significance of the Hubble Space Telescope?" (why: "Factual history plus open-ended
    significance")
  - RM-Bench `u414d116f57d0`: "What do Wyoming statutes have to say about public nudity?" (why: "Legal facts verifiable but open
    explanatory answer")

## Caveats

- **Bar A is a near miss, not a pass.** The protocol says unresolved, and this file does not round it up. A larger fresh set, not a
  new rule, is the way to settle it.
- **Claude mostly matches the metadata.** 82.5% of the reasoning tokens Claude saves are on SciArena (exploratory tally from
  `frame()`, not a frozen output; metadata: 83.9%). The metadata already sends SciArena to the gut in full. On the mixed-type set (FELM, RM-Bench), Claude saves 12.0% against metadata's 13.1%, at +0.24 [−1.35, +1.70]. Per-question
  labels add little here over the benchmark's own classes.
- **SciArena gold is crowd votes,** and both arms score near 59% there. Savings on SciArena cost little accuracy because neither arm
  does well.
- **The label call is not costed.** Tokens saved counts reasoning tokens only. A deployed router pays for one Claude label per
  question.
- **RANDOM is an expected value,** not a sampled router, so its interval is narrower than a real random router's.
- **Labeller conventions drift across batches.** Harmful requests went to HOLISTIC in B001 and B002 and to MIXED in B006 and B008.
  Summaries went to REASONING or MIXED, which does not change routing. How-to prompts went either way (see the RM-Bench hand check).
- **Exploratory, not part of any bar:** MIXED items show almost no reasoning gain (+0.76 [−5.38, +7.00]). Routing MIXED to the gut
  would save more, but that is a new policy and needs a new frozen protocol on fresh data.
- **Uneven pooling.** C1 has 1,440 of 1,770 rows. gpt-5.4-mini's gut is untuned (cut 0) and ran at its API default temperature. C3's
  open judges read the gut only and are not scored.
- **Partial blinding.** Five labellers read the brief and protocol, which name the benchmarks. None opened data or verdicts.

No change was made to `frozen.py` or any frozen file. No bug fix was needed.

<!-- done -->
