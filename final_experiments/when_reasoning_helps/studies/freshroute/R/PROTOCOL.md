# PROTOCOL: per-question checkability routing on fresh mixed benchmarks (BRIEF43 Track R)

Nov 29, 2026. Agent RENG. Frozen before any Claude label existed (`R/labels/` was empty). `R/FREEZE.json` holds the sha256 of this
file, of `R/analysis/frozen.py`, of the data tables and of every batch file. Every number in `R/RESULTS.md` comes from
`R/analysis/frozen.py` run unchanged. Anything else is marked exploratory. Method as in BRIEF33 (`overturn/checkroute/PROTOCOL.md`);
the differences are listed in section 6.

## 1. Labelling rubric (verbatim from `overturn/checkroute/PROTOCOL.md`)

> REASONING = the answer can be checked (math, code, a rule or format constraint, a count, a fact the judge can derive or verify from the item); HOLISTIC = taste, style, open-ended quality or judgement with no checkable core; MIXED = both.

- **Unit:** one line of `R/batches/B###.jsonl` or `R/qa_sample.jsonl`: `uid`, `question` and, for pointwise items, `answer`.
  Pairwise items show the question only.
- **Output:** one JSON line per uid in `R/labels/B###.jsonl` (`R/labels/QA.jsonl` for the second labeller):
  `{"uid": ..., "label": "REASONING|HOLISTIC|MIXED", "why": "<= 15 words"}`. Every uid exactly once.
- **Blinding:** a labeller reads only its own input file and this section. It never opens `R/reads.parquet`, `R/items.parquet`,
  `R/build/`, `R/analysis/`, `R/out/`, `R/ENG.md`, the source folders (`overturn/gutpaper/promote/`) or another labeller's output. It
  does not guess the benchmark. The QA labeller does not read `R/labels/B*.jsonl` until its own file is written.
- **Routing:** MIXED is routed and pooled as REASONING.

## 2. Data

- **Sources (saved reads only, $0):**
  - **C1** (`overturn/gutpaper/promote/C1`): oss20 and oss120 on VerifyBench, FELM, RM-Bench and SciArena-Eval. Gut (1 token) and
    medium-effort reasoned reads. 30 cal and 180 test items per benchmark. Verdicts from C1's frozen `frame_real()` (parsed verdict,
    else the sign of the forced margin, else 0).
  - **C3** (`overturn/gutpaper/promote/C3`): gpt-5.4-mini gut (effort none) and reasoned (effort medium) on 55 scored items from each
    of VerifyBench, FELM, RM-Bench, SciArena-Eval, MM-Eval and SummEdits. Verdicts from C3's frozen `real_reads()` and `add_conf()`
    (unparsed reasoned verdict takes the gut verdict). C3's open judges (oss20, oss120, q36) read the gut only, so they cannot be
    routed and are kept in `reads.parquet` with `routable` false.
- **Tables:** `R/reads.parquet` (3,660 rows, one per item × judge) and `R/items.parquet` (1,380 items with texts). Built by
  `R/build/build_tables.py`, which asserts that the tuned gut, the reasoned verdict, g and the tokens equal C1 `out/rows.csv`
  (1,440 rows) and C3 `out/frame.csv` (330 rows).
- **Scored rows:** `in_primary` true and `split == "test"`: **1,770 rows** (C1 oss20 720, C1 oss120 720, C3 gpt-5.4-mini 330), 1,050
  items, 1,007 labelling units, 980 question clusters. Calibration rows (240, C1 only) only fit the tuned gut. C3 pilot rows are not
  used.
- **Rows by benchmark:** FELM, RM-Bench, SciArena and VerifyBench 415 each; MM-Eval and SummEdits 55 each.
- **Reasoning tokens:** completion tokens of the reasoned read (`rsn_tokens`). Mean 587 (oss20), 331 (oss120), 297 (gpt-5.4-mini).
- **Join:** labels join to reads by `uid` (content hash of the shown question and answer, the BRIEF33 rule). Every item with the same
  shown text takes the same label. 40 units were read in both C1 and C3.
- **Clusters:** `qcluster` joins items that share a source question id or the same question text within a benchmark (so VerifyBench
  completions of one question, SummEdits summaries of one document and C1/C3 overlaps are one cluster).
- **Metadata classes** (`meta_class`, the sources' own, frozen in C1 and C3): CHECK = VerifyBench, SummEdits, FELM math and reasoning,
  RM-Bench math and code; HOL = SciArena, FELM writing_rec, RM-Bench chat; OTHER = the rest (MM-Eval, FELM wk and science, RM-Bench
  safety).
- **Missing labels:** a test row whose uid has no valid label is routed to reasoning and counted (`unlabelled_rows`). If more than 1%
  of test rows are unlabelled, the missing batches are labelled again before the analysis is run. The analysis does not change.

## 3. Frozen analysis

Every definition below is code in `R/analysis/frozen.py`. The kit is `overturn/sweep/kit/kit.py` (sha256 `e7876b71...339fd`, unchanged).

**3.1 Tuned gut** (`frame()`): for each source × judge × benchmark, `K.fit_thr(g, gold)` on the 30 cal rows (C1's frozen fit; C1 cal
rows are spread over subsets, so a per-subset fit would rest on 3 to 8 labels). On test rows the tuned gut says 1 when `g` exceeds the
cut-off. **gpt-5.4-mini has no cal reads, so its tuned gut is the raw gut at cut 0** (C3's frozen gut rule). Self-test 4 checks both
against the sources.

**3.2 Policies on test rows** (`frame()`):

| policy | verdict |
|---|---|
| ALWAYS-R | the reasoned verdict `r` on every row |
| CLAUDE-ROUTE | the tuned gut on HOLISTIC items, `r` on REASONING and MIXED items |
| RANDOM | random routing at matched savings, as an expected value: in each source × judge × benchmark cell, the tuned gut with probability p and `r` otherwise, where p is the share of that cell's reasoning tokens CLAUDE-ROUTE saves. Expected tokens saved equal CLAUDE-ROUTE's in every cell (self-test 6) |
| METADATA | the tuned gut where `meta_class == "HOL"`, else `r` (the benchmarks' metadata classes; MM-Eval has none, so it is always reasoned) |
| ORACLE-SUBSET | reference only: per source × benchmark × subset, whichever of ALWAYS-R and the tuned gut scores higher on the same test rows (judges pooled). In sample |

Also reported: TUNED-GUT (the tuned gut everywhere) and RAW-GUT (`gut01`, cut 0).

**3.3 Intervals:** 95% question-cluster bootstrap, `K.boot` over `qcluster` (B = 2,000, seed 0), judges pooled as rows. Contrasts
between two item groups use `K.contrast`, token shares use `K.ratio`. RANDOM's p is fixed at its full-sample value inside the
bootstrap. All numbers are in points or percent.

**3.4 Outputs** (written to `R/out/`):
1. **Pooled HOLISTIC vs REASONING** (`split_table(T)`, `ana_pooled.csv`): per class, gut, tuned gut and reasoned accuracy and the gain
   (reasoned − tuned gut), each with its interval; the REASONING − HOLISTIC contrast of the gain; MIXED alone as a secondary row.
2. **By benchmark and by judge** (`ana_by_bench.csv`, `ana_by_juror.csv`): the same, plus the share of items and of test rows labelled
   HOLISTIC and the share labelled MIXED.
3. **Routing** (`routing()`, `ana_routing.csv`): pooled, on the mixed-type set (FELM and RM-Bench, frozen), per benchmark, per source
   and per judge:
   - accuracy of every policy with its interval;
   - CLAUDE-ROUTE − ALWAYS-R, METADATA − ALWAYS-R, RANDOM − ALWAYS-R, TUNED-GUT − ALWAYS-R, ORACLE-SUBSET − ALWAYS-R;
   - CLAUDE-ROUTE − RANDOM and CLAUDE-ROUTE − METADATA;
   - the share of reasoning tokens saved by CLAUDE-ROUTE, RANDOM, METADATA and ORACLE-SUBSET, and calls saved;
   - `random_tokens_saved_at_CLAUDE_acc`: the tokens a uniform random router saves at CLAUDE-ROUTE's accuracy,
     s* = (ALWAYS-R − CLAUDE) / (ALWAYS-R − TUNED-GUT), clipped to [0, 1] (descriptive).

   `ana_cells.csv` gives the same per source × judge × benchmark × subset.
4. **Hand-check sample** (`ana_handcheck.csv`, section 3.8).

**3.5 Bars, pre-registered** (`bars()`, `ana_summary.json`), from BRIEF43 ("as in BRIEF33"):
- **A, within 1 point of always reasoning:** pooled CLAUDE-ROUTE − ALWAYS-R. **Holds** if the lower 95% bound is ≥ −1.0 point,
  **fails** if the upper bound is < −1.0, otherwise **unresolved**.
- **B, more saved than random at matched accuracy:** tested in its equivalent form, CLAUDE-ROUTE − RANDOM at matched tokens, pooled.
  **Beats** if the lower bound is > 0, **worse** if the upper bound is < 0, otherwise **unresolved**. (Random accuracy falls
  monotonically with savings whenever the tuned gut is below reasoning, so beating random at matched tokens is the same as saving more
  than random at matched accuracy. s* is reported beside it.)
- **Routing works** if A holds and B beats. Otherwise it does not, and RESULTS.md says which bar missed.
- **C, BRIEF33's savings floor (reported, not part of the verdict):** CLAUDE-ROUTE saves ≥ 30% of reasoning tokens (point estimate).
- **Secondary, vs metadata (reported, not part of the verdict):** on the mixed-type set (FELM, RM-Bench), CLAUDE-ROUTE − METADATA
  beats if the lower bound > 0, worse if the upper bound < 0, else unresolved. Per-benchmark rows are descriptive.

**3.6 Secondary checks** (`ana_sens.csv`). None changes a bar.
- without units whose question or answer was truncated (17 questions, 43 answers)
- C1 only, low effort (`r_low`, `low_tokens`) as the reasoning arm
- benchmarks weighted equally (mean of per-benchmark differences, each benchmark's clusters resampled with its own draws) for
  CLAUDE − ALWAYS-R, CLAUDE − RANDOM and CLAUDE − METADATA

**3.7 Label reliability** (`reliability()`, `ana_reliability.json`): `R/labels/QA.jsonl` (101 units) against the first labels on
the shared uids. Agreement and Cohen's kappa two-way (MIXED folded into REASONING) and three-way, plus the confusion table. **If the
two-way kappa is below 0.5, RESULTS.md says so first**, before any routing number.

**3.8 Hand checks:** for each benchmark, the 20 units with the smallest sha256 of `BRIEF43:HC:<uid>` among its units
(`ana_handcheck.csv`). A reader checks each label against the rubric by hand. Below 17 of 20 on a benchmark is a caveat in RESULTS.md,
not a stop. Also quote 2 examples of each label.

## 4. Code paths

| step | path | run from `interp_oct17/` |
|---|---|---|
| tables | `overturn/freshroute/R/build/build_tables.py` | `../.venv/bin/python -W ignore overturn/freshroute/R/build/build_tables.py` |
| batches | `overturn/freshroute/R/build/make_batches.py` | same pattern, writes `R/batches/`, `R/qa_sample.jsonl`, `R/MANIFEST.json`, `R/build/units.parquet` |
| power reference (verdicts only, no labels) | `overturn/freshroute/R/build/power_check.py` | same pattern, writes `R/build/power_check.json` |
| self-test (synthetic labels, no real label read) | `overturn/freshroute/R/analysis/frozen.py --selftest` | writes `R/analysis/selftest.txt`, about 90 s, PASS on Nov 29 |
| frozen analysis | `overturn/freshroute/R/analysis/frozen.py` | reads `R/labels/B*.jsonl` and `R/labels/QA.jsonl`, writes `R/out/ana_*` |

Bash calls stay under 5 minutes. The frozen run takes about 90 s. Run it detached (`nohup ... &`) and poll.

Self-test results (`R/analysis/selftest.txt`, PASS):
1. Labels copying the metadata class give CLAUDE-ROUTE = METADATA on every row.
2. All REASONING gives CLAUDE-ROUTE = RANDOM = ALWAYS-R and 0 tokens saved.
3. All HOLISTIC gives CLAUDE-ROUTE = RANDOM = TUNED-GUT.
4. The tuned gut and reasoned verdict equal C1 `rows.csv` and C3 `frame.csv` on every row.
5. ALWAYS-R and TUNED-GUT accuracy equal C1 CONF.md (78.3, 68.8) and C3 results.json (80.3, 74.2).
6. RANDOM's expected tokens saved equal CLAUDE-ROUTE's in every cell; random labels run every table (CLAUDE − RANDOM −0.74
   [−2.02, +0.45], as a random labeller should).

## 5. Rules

- **Before the join:** RANA checks the sha256 in `R/FREEZE.json` against this file, `R/analysis/frozen.py`, the tables and the batch
  files, and says so in RESULTS.md. A mismatch is reported first.
- **No changes after labels exist:** no new policy, cut-off, cell key, row filter or bar. A fix to a bug in `frozen.py` is allowed
  only with the diff, the reason and both results in RESULTS.md.
- **Writing:** Isaac's style. Numbers carry 95% intervals. Every deliverable ends with `<!-- done -->`.

## 6. Differences from BRIEF33, all fixed before labels

- **Tuned gut per judge × benchmark, not per subset:** fresh cal rows are 30 per benchmark across subsets (C1's frozen choice).
- **gpt-5.4-mini gut at cut 0:** C3 read no cal items with the frontier judge.
- **TOPIC is replaced by METADATA** (the benchmarks' HOL class), and BRIEF33's "beats topic" bar by BRIEF43's "beats random" bar.
  There is no TOPIC-failed set here.
- **Only scored test units are labelled** (1,007), not cal or pilot items.
- **Salts:** `BRIEF43:order`, `BRIEF43:QA`, `BRIEF43:HC`.

<!-- done -->
