# X0: saved-read audit

Nov 30, 2026. Agent X0, team RB. **$0:** no model calls. Inputs: saved primary reads (`overturn/checkroute/data`), the free infini-gram
mini API (Isaac approved it Nov 29) and DSM's SmallMath files. Work in `X0/work/`.

**TLDR:** nothing in the saved reads looks like memory, but only the checkable side gets a real bound.
- **Judge × era:** +1.4 [−1.0, +3.7] checkable, +2.8 [−1.7, +7.3] holistic. Dated by question origin, the checkable value is
  −0.1 [−2.5, +2.1], so solution recall specific to gpt-oss is under about 2.5 points. The holistic interval is too wide to bound
  label memory.
- **WritingPrefBench:** gpt-oss holistic gain −1.2 [−6.0, +3.3] on a benchmark released after its weights.
- **Home benchmarks:** no gut advantage (q36 on ProcessBench +0.4 [−2.6, +3.2]). BBEH self-preference: none seen, wide intervals.
- **Exposure terciles (X0.3) are uninformative.** One 50-char window per question on CC-2025-30 found 4.7% of clusters, and the tag
  fails the plan's validation (GSM8K 7.6% exposed, GPQA 16.9%). It bounds nothing.
- **SmallMath generator count:** 220 X4-eligible test pairs (floor 100), so SmallMath stays in X4.

## 1. Date tags (X0.1)

- **File:** `X0/date_tags.parquet`, one row per primary item row (10,310 rows of the 10,510 saved, 8,608 unique items, 5,462 question
  clusters). Columns: benchmark first public (C2 §2), where the question text comes from and when it first went public, and a flag
  against each judge date (gpt-oss pretraining Jun 2024, gpt-oss weights Aug 2025, q36 weights Apr 2026, nemol weights Aug 2026).
- **Counts:** 5,987 rows come from benchmarks released after gpt-oss's pretraining cutoff, but only 4,436 have question text that new
  (PPE, ProcessBench and JudgeBench reuse MATH, GSM8K, GPQA, MMLU-Pro and LiveBench). 420 rows (WritingPrefBench) postdate gpt-oss's
  weights. **No saved row postdates q36's or nemol's weights.** For those judges every saved item was public before training.
- **SmallMath contest dates:** DSM filled them for all 600 problems (`X2/sm_contest_dates.csv`, intervals with basis). For q36 (weights
  Apr 15, 2026): 130 test problems before, 112 after, 58 unsure. 43 test problems are after Aug 11, 2026. X0 reuses this column, as
  DEVIATIONS.md records.

## 2. Judge × era difference and gpt-oss on WritingPrefBench (X0.2)

Difference in differences on gain (reasoned − tuned gut): (gpt-oss post − old) − (q36 post − old). Both families read every item, so
benchmark mix cancels. Cutoff: gpt-oss pretraining, Jun 2024. 95% question-cluster bootstrap, B = 2,000.

| era definition | CHECK DiD | HOL DiD |
|---|---|---|
| benchmark release (RT's) | +1.4 [−1.0, +3.7] | +2.8 [−1.7, +7.3] |
| question origin | −0.1 [−2.5, +2.1] | +2.8 [−1.7, +7.3] |
| question origin, Jun 2024 counted as post | +0.5 [−1.9, +2.6] | +2.8 [−1.7, +7.3] |

- **Reproduces RT:** RT had +1.4 [−1.1, +3.7] and +2.8 [−1.8, +7.3]. The holistic rows are identical across definitions because every
  holistic benchmark wrote its own questions.
- **Read:** path (b) predicts a negative checkable DiD (gpt-oss's gain inflated on old items). Under question-origin dating it is −0.1,
  with the lower bound at −2.5, so solution recall differential to gpt-oss is under about 2.5 points. Path (c) predicts a positive
  holistic DiD: +2.8 is in that direction but the interval is too wide to bound (c). Caveats as RT: it tests freshness relative to one
  judge's cutoff, and gpt-oss's post-training date is not stated.
- **WritingPrefBench:** gpt-oss holistic gain −1.2 [−6.0, +3.3] (498 rows, 190 clusters, expert gold), a holistic number no gpt-oss
  training data could contain. q36 on the same items: +3.2 [−2.0, +8.4], but WPB predates q36's weights.

## 3. Exposure terciles with infini-gram mini (X0.3)

**Result: uninformative. The detector fails validation, so this section bounds nothing.** Numbers are reported for the record.

- **What ran:** CC-2025-30 only, one representative item per question cluster, one 50-char window per cluster (k = 1), as
  DEVIATIONS.md says. The API slowed overnight to about 0.2 q/s, so the frozen stop rule (`work/STOP.md`, written at 06:04 before any
  result) ended the count at 08:10 EST with 4,731 of 5,295 clusters counted (5,008 queries in all). The within-round order is a seeded
  random permutation, so the counted clusters are a random sample. The analysis ran once.
- **Exposure is rare:** 4.7% of clusters have a nonzero count (183 of 3,933 with primary test reads: 168 of 3,151 checkable, 15 of 782
  holistic). With one window, eta is 0 or 1, so "dirty" equals "exposed", and 95.3% of clusters tie at score 0.
- **Validation fails (C1 §4):** ProcessBench `gsm8k` 7.6% exposed vs PPE `gpqa` 16.9% (`mmlupro` 16.1%, ProcessBench `math` 14.8%).
  The known positive stratum is below the known negative one, and most exposed clusters have a count of 1 or 2. A detector that
  cannot separate GSM8K from GPQA is uninformative by the plan's rule.
- **Why, from a 7-query probe** (`work/probe.py`, `probe_counts.jsonl`): the API works ("the quick brown fox..." 8,310 hits). GSM8K's
  famous first test question gets 39 hits with its curly apostrophe and 0 with a straight one. A typical GSM8K window ("every day. If
  the beanstalk starts out 4 feet tall") gets 0. So one exact-match window on one monthly crawl misses most copies; exact match also
  breaks on quote, space and LaTeX formatting. DCLM returned 504 on both probes.
- **Contrasts** (3 judges pooled, within benchmark × type, 95% cluster bootstrap):

| contrast | rows | gain | tuned gut |
|---|---|---|---|
| CHECK exposed − clean (5 strata, 1,996 clusters, 140 exposed) | all | −4.0 [−10.2, +2.4] | +1.1 [−4.5, +6.6] |
| CHECK exposed − clean | 50-char windows only | −2.6 [−9.2, +3.8] | +1.8 [−3.8, +7.4] |
| CHECK top − bottom tercile (13 strata, 2,118 clusters) | all | −1.1 [−4.1, +2.0] | +0.9 [−1.8, +3.7] |
| HOL top − bottom tercile (6 strata, 520 clusters) | all | +1.8 [−3.1, +6.3] | +2.6 [−4.0, +9.3] |
| HOL exposed − clean | all | no stratum has 10 exposed clusters | |

- **Read:** the checkable exposed − clean point (gain −4.0, gut +1.1) leans toward path (a), the conservative direction, and away from
  path (b), but it covers 0 and is 12 points wide. Per family: gpt-oss −3.2 [−9.9, +4.3], q36 −5.6 [−13.5, +2.1]. **The tercile rows are
  not a bound:** with 95% of clusters tied at 0, terciles are mostly a random split, so their narrow intervals around 0 hold by
  construction. Full output in `work/expo.txt`.
- **Checks:** the fake-data run (20 random exposures on the final code, `work/fake2/summary.txt`) excludes 0 in 7.4% of intervals
  (nominal 5%). A 400-draw permutation null (`work/calib.py`) gives SD 2.28 for the checkable exposed − clean gain, matching the
  bootstrap SE of about 2.25, so the intervals are calibrated. Before the real run I also fixed the bootstrap to draw independently per
  stratum.
- **Decision: stop X0.3.** More windows would take about 7 hours per round at today's API rate, and a more sensitive tag would need
  normalized or fuzzy matching, which the API does not offer. The contamination question rests on the judge × era difference (§2),
  WritingPrefBench, and X2, X3 and X5. Do not cite X0.3 as "rules out effects over 5 to 6 points".

## 4. Home benchmarks and the BBEH self-family check (X0.4, descriptive)

Interaction = (home judge − other judges) on the home benchmark minus the same difference on every other benchmark. Path (a) predicts a
positive gut interaction.

| home judge, benchmark | rows | tuned gut | reasoned | gain |
|---|---|---|---|---|
| q36 on ProcessBench, CHECK | 1,440 | +0.4 [−2.6, +3.2] | −1.9 [−3.5, −0.2] | −2.3 [−5.3, +0.9] |
| gpt-oss on HealthBench, CHECK | 2,364 | −1.4 [−4.2, +1.5] | +1.8 [−0.6, +4.2] | +3.2 [−0.6, +6.6] |
| gpt-oss on HealthBench, HOL | 150 | +3.6 [−7.9, +15.8] | +2.5 [−6.8, +12.9] | −1.1 [−13.0, +12.4] |

- **No home gut advantage.** q36's raw gut beats gpt-oss on ProcessBench by 3 to 9 points per subset, but it beats gpt-oss by about as
  much elsewhere, so the interaction is +0.4. q36's reasoned read is a little worse at home (−1.9), which is the opposite of recall.
- **BBEH self-family:** 621 primary BBEH reads, 172 own-family (not the plan's 222 of 828, which counted non-primary nemoS reads). The
  naive own − other gaps (gut accuracy −10.5, reasoned −13.2) are confounded: own-family responses come from different generators and
  are harder. The crossed design reads the same responses with both families, so difficulty and leniency cancel. Self-preference on wrong
  answers: gut accept −2.5 [−15.5, +10.9], reasoned accept +6.7 [−3.7, +16.8]; on right answers +6.6 [−7.4, +20.7] and
  +3.4 [−6.7, +14.4]. No sign of self-preference, and the intervals cannot rule out 10 to 15 points.

## 5. SmallMath generator count for X4 (X0.5)

- **Rule:** drop every judge family and vendor (OpenAI including gpt-oss, Anthropic, Google including Gemma, Qwen, NVIDIA). Pair = one
  config, one correct and one wrong sample, both under 5,000 characters.
- **Pool:** 10 of 28 configs remain, 559 pair cells, 352 problems (271 at L3 to L6). Families: Thinking Machines 170 cells, Meta 125,
  Moonshot 122, Llama 77, Mistral 45, DeepSeek 20.
- **X2 test items:** 220 of 300 are X4-eligible (L3 32, L4 62, L5 62, L6 64). My independent count (`X0/work/gencount.py`) matches
  DSM's `x4_neutral` flag on all 300. The plan's floor is 100, so **SmallMath stays in X4** (DSM drew the 100, 60 for Opus).

## Deviations

All in `DEVIATIONS.md`: X0.3 runs on CC-2025-30 only, one representative item per cluster, one window per cluster (k = 1), no
gold-in-document check; X0.3's analysis set is the stop rule in `X0/work/STOP.md` (4,731 of 5,295 clusters counted by 08:10 EST); the bootstrap fix; the BBEH count; DSM's contest dates reused.

## Files

`X0/work/`: `saved.py` and `saved.txt` (X0.1, X0.2, X0.4), `windows.py` (exposure windows), `igcount.py` and `ig_counts.jsonl`
(count cache, one line per query), `window_order.parquet`, `STOP.md`, `expo.py` and `expo.txt` (X0.3), `fakecal*.sh`, `fake/` and
`fake2/summary.txt` (fake-data checks), `calib.py` (null calibration), `probe.py` and `probe_counts.jsonl` (detector probe), `gencount.py` and `gencount.txt` (X0.5).

<!-- done -->
