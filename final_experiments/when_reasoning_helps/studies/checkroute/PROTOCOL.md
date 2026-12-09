# PROTOCOL: route the judge's reasoning by per-item checkability (BRIEF33)

Nov 23, 2026. Agent ENG. Frozen before any Claude label existed (`labels/` was empty). `data/FREEZE.json` holds the sha256 of this
file, of `analysis/frozen.py` and of the data tables. Every number in RESULTS.md comes from `analysis/frozen.py` run unchanged. Anything
else is marked exploratory.

## 1. Labelling rubric (verbatim)

> REASONING = the answer can be checked (math, code, a rule or format constraint, a count, a fact the judge can derive or verify from the item); HOLISTIC = taste, style, open-ended quality or judgement with no checkable core; MIXED = both.

- **Unit:** one line of `data/batches/B###.jsonl` or `data/qa_sample.jsonl`: `uid`, `question` and, for pointwise items, `answer`.
  Pairwise items show the question only.
- **Output:** one JSON line per uid in `labels/B###.jsonl` (`labels/QA.jsonl` for the second labeller):
  `{"uid": ..., "label": "REASONING|HOLISTIC|MIXED", "why": "<= 15 words"}`. Every uid exactly once.
- **Blinding:** a labeller reads only its own input file and this section. It never opens `data/units.parquet`,
  `data/items_all.parquet`, `data/reads_all.parquet`, `data/INVENTORY.md`, `build/`, `analysis/` or another labeller's output. It does
  not guess the benchmark. The QA labeller does not read `labels/B*.jsonl` until its own file is written.
- **Routing:** MIXED is routed and pooled as REASONING.

## 2. Data

- **Reads:** `data/reads_all.parquet`, rows with `in_primary` true (31,176 reads, 14 benchmarks). This drops the Nemotron reads of the
  Nov 9 share subsets and the sweep arms (`data/INVENTORY.md`).
- **Scored rows:** `split == "test"` only (26,197 rows). Calibration rows only fit the tuned gut.
- **Join:** labels join to reads by `uid`. Every item with the same shown text takes the same label.
- **Missing labels:** a test row whose uid has no valid label is routed to reasoning and counted (`unlabelled_rows`). If more than 1% of
  test rows are unlabelled, the missing batches are labelled again before the analysis is run. The analysis itself does not change.

## 3. Frozen analysis

Every definition below is code in `analysis/frozen.py`. The kit is `overturn/sweep/kit/kit.py` (sha256 `e7876b71...339fd`, unchanged).

**3.1 Tuned gut** (`frame()`): for each judge × subset (subset key `source:subset`), `K.fit_thr(g, gold)` on the `cal` rows, which
hold 30 or more labels (30 to 48). On test rows the tuned gut says 1 when `g` exceeds the cut-off. This equals `K.route`'s TUNED-GUT
(self-test 5).

**3.2 Policies on test rows** (`frame()`):

| policy | verdict |
|---|---|
| ALWAYS-R | the reasoned verdict `r` on every row |
| TOPIC | the tuned gut where `topic_route` (the source's own subset-type rule), else `r` |
| CLAUDE-ROUTE | the tuned gut on HOLISTIC items, `r` on REASONING and MIXED items |
| ORACLE-SUBSET | reference only: per subset, whichever of ALWAYS-R and the tuned gut scores higher on the same test rows (judges pooled). In sample |

Also reported: TUNED-GUT (the tuned gut everywhere) and RAW-GUT (`gut01`).

**3.3 Intervals:** 95% question-cluster bootstrap, `K.boot` over `qcluster` (B = 2,000, seed 0), judges pooled as rows. Within a
benchmark the judges read the same items (one PPE read is missing), so this equals the kit's judge-mean accuracy (self-test 4). Contrasts between two item groups use
`K.contrast`, and token shares use `K.ratio`. All numbers are in points or percent.

**3.4 Outputs:**
1. **Pooled HOLISTIC vs REASONING** (`split_table(T)`, `data/ana_pooled.csv`): for each class, gut accuracy, tuned gut accuracy,
   reasoned accuracy and the gain (reasoned − tuned gut), each with its interval. Also the REASONING − HOLISTIC contrast of the gain, and
   MIXED alone as a secondary row.
2. **By benchmark** (`split_table(T, "bench")`, `data/ana_by_bench.csv`): the same per benchmark, plus the share of items, and of test
   rows, labelled HOLISTIC, and the share labelled MIXED.
3. **Routing** (`routing()`, `data/ana_routing.csv`), pooled, on the TOPIC-failed set and per benchmark:
   - accuracy of every policy;
   - CLAUDE-ROUTE − ALWAYS-R, TOPIC − ALWAYS-R and ORACLE-SUBSET − ALWAYS-R;
   - CLAUDE-ROUTE − TOPIC;
   - the share of reasoning tokens (`rsn_tokens` of routed test rows over all test rows) and of calls saved by CLAUDE-ROUTE, TOPIC and
     ORACLE-SUBSET.

   `data/ana_cells.csv` gives the same per subset.

**3.5 Bars, pre-registered** (`bars()`, `data/ana_summary.json`):
- **Routing holds** if the pooled CLAUDE-ROUTE − ALWAYS-R lower 95% bound is ≥ −1.0 point **and** CLAUDE-ROUTE saves ≥ 30% of reasoning
  tokens (point estimate). It **fails** if the upper bound is below −1.0 or the saving is below 30%. Otherwise it is **unresolved**.
- **Beats topic** if, pooled over the TOPIC-failed benchmarks, CLAUDE-ROUTE − TOPIC is > 0 with the lower bound > 0. It is **worse** if
  the upper bound is < 0. Otherwise it is **unresolved**. Per-benchmark rows are descriptive.
- **TOPIC-failed set, frozen:** `financebench`, `healthbench`, `helpsteer3`, `judgebench`, `legalbench`, `mtbench`, `ppe` and
  `xstest`. These are the benchmarks whose TOPIC − ALWAYS-R upper bound is below 0 on this table. It was computed from verdicts only,
  before any label (`build/validate.txt`). TOPIC equals ALWAYS-R on `bbeh`, `mtbench_math_verdicts` and `processbench` (no holistic
  subset). It does not fail on `bff`, `rewardbench2` or `writingprefbench`.

**3.6 Secondary checks** (`data/ana_sens.csv`). None changes a bar.
- without `legalbench` (bare labels measure solving, `sweep/final/RESULTS.md`)
- without units whose question or answer was truncated
- benchmarks weighted equally (mean of per-benchmark differences, each benchmark's clusters resampled with its own draws)

**3.7 Label reliability** (`reliability()`, `data/ana_reliability.json`): `labels/QA.jsonl` against the first labels on the shared uids.
Report agreement and Cohen's kappa two-way (MIXED folded into REASONING) and three-way, plus the confusion table. **If the two-way kappa is
below 0.5, RESULTS.md says so first**, before any routing number.

**3.8 Hand checks:** for each benchmark, the 20 units with the smallest sha256 of `BRIEF33:HC:<uid>` among its units. A reader checks each
label against the rubric by hand. Below 17 of 20 on a benchmark is a caveat in RESULTS.md, not a stop. Also quote 2 examples of each label.

## 4. Code paths

| step | path | run from `interp_oct17/` |
|---|---|---|
| tables | `overturn/checkroute/build/build_tables.py` | `../.venv/bin/python -W ignore overturn/checkroute/build/build_tables.py` |
| source checks | `overturn/checkroute/build/validate.py` | same pattern, output `build/validate.txt` |
| batches | `overturn/checkroute/build/make_batches.py` | same pattern |
| self-test (synthetic labels, no real label read) | `overturn/checkroute/analysis/frozen.py --selftest` | output `analysis/selftest.txt`, about 90 s, PASS on Nov 23 |
| frozen analysis | `overturn/checkroute/analysis/frozen.py` | reads `labels/B*.jsonl` and `labels/QA.jsonl`, writes `data/ana_*` |

Bash calls stay under 5 minutes. The frozen run takes about 90 s. Run it detached (`nohup ... &`) and poll.

Self-test results (`analysis/selftest.txt`):
1. Labels copying the topic type give CLAUDE-ROUTE = TOPIC on every row.
2. All REASONING gives CLAUDE-ROUTE = ALWAYS-R and 0 tokens saved.
3. All HOLISTIC gives CLAUDE-ROUTE = TUNED-GUT.
4. TOPIC − ALWAYS-R equals `route.json` on SW1 to SW6, intervals included.
5. The tuned gut equals `K.route` on B1.
6. Random labels run every table.

## 5. Rules

- **Before the join:** ANA checks the sha256 in `data/FREEZE.json` against this file, `analysis/frozen.py` and the data tables, and
  says so in RESULTS.md. A mismatch is reported first.
- **No changes after labels exist:** no new policy, cut-off, subset key, row filter or bar. A fix to a bug in `frozen.py` is allowed
  only with the diff, the reason and both results in RESULTS.md.
- **Writing:** Isaac's style. Numbers carry 95% intervals. Every deliverable ends with `<!-- done -->`.

<!-- done -->
