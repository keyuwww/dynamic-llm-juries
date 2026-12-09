# INVENTORY: unified reads, items and blinded batches (BRIEF33)

Nov 23, 2026. Agent ENG, $0, no model calls. Every count below matches its source's reported number. The topic rule recomputed on the
new table reproduces each source's reported domain rule.

TLDR: 33,154 reads of 10,510 items by 3 or 4 judges, from 10 saved sources and 14 benchmarks. 31,176 reads are primary and 26,197 of them
are test rows. The items collapse to 8,808 distinct texts, labelled in 74 blinded batches of 119 or 120.

## Files

| file | what it is |
|---|---|
| `reads_all.parquet` | one row per (item, judge), 33,154 rows |
| `items_all.parquet` | one row per item (the unit a judge read), 10,510 rows, with the text a labeller may see and its `uid` |
| `units.parquet` | one row per `uid`: batch, QA flag, truncation flags. **Not blinded.** Labellers must not open it |
| `batches/B001.jsonl` to `B074.jsonl` | blinded labelling batches, fields `uid`, `question` and `answer` (pointwise only) |
| `qa_sample.jsonl` | 881 units (10%) for the second labeller, same format |
| `MANIFEST.json` | `{"batches": ["B001", ..., "B074"]}` |
| `FREEZE.json` | sha256 of PROTOCOL.md, the frozen code and these tables, written before any label existed |

Code, all from `interp_oct17/` with `../.venv/bin/python -W ignore`:
- `overturn/checkroute/build/build_tables.py`: builds both parquet tables (about 1 s).
- `overturn/checkroute/build/validate.py`: the checks below, output in `build/validate.txt`, `validate.json`, `subset_checks.csv`.
- `overturn/checkroute/build/make_batches.py`: batches, QA sample, manifest, `units.parquet`, stats in `build/batches.json`.

## Sources and counts

| source | path | benchmark (`bench`) | subsets | items | reads | reported | primary reads | test rows |
|---|---|---|---:|---:|---:|---|---:|---:|
| WRH | `share/when_reasoning_helps/runs/reads.csv`, texts and tokens from `scale/OX02` and `next/XB` arm A | `bff`, `rewardbench2`, `judgebench`, `mtbench_math_verdicts`, `bbeh` | 15 | 2,305 | 8,540 | 8,540 reads, 7,942 in tables, 2,305 answers (`data/README.md`) | 7,942 | 6,416 |
| B1 | `overturn/bench/B1/pairs.csv`, `items.jsonl` | `mtbench` | 8 | 1,437 | 4,311 | 4,311 pairs | 4,311 | 3,387 |
| B2 | `overturn/bench/B2/pairs.csv`, `items.jsonl` | `ppe` | 6 | 1,150 | 3,449 | 3,449 (GPQA 449: one q36 read missing) | 3,449 | 2,909 |
| B3 | `overturn/bench/B3/run/pairs.csv`, `data/items.jsonl` | `processbench` | 4 | 600 | 1,800 | 1,800 | 1,800 | 1,440 |
| SW1 | `overturn/sweep/SW1/pairs.parquet`, `items.jsonl` | `healthbench` | 4 | 960 | 2,880 | 2,880 | 2,880 | 2,514 |
| SW2 | `overturn/sweep/SW2/...` | `financebench` | 3 | 1,200 | 3,600 | 3,600 | 3,000 | 2,820 |
| SW3 | `overturn/sweep/SW3/...` | `legalbench` | 4 | 1,064 | 3,192 | 3,192 | 3,192 | 2,832 |
| SW4 | `overturn/sweep/SW4/...` | `helpsteer3` | 6 | 780 | 2,340 | 2,340 | 1,560 | 1,200 |
| SW5 | `overturn/sweep/SW5/...` | `writingprefbench` | 3 | 420 | 1,260 | 1,260 | 1,260 | 987 |
| SW6 | `overturn/sweep/SW6/...` | `xstest` | 1 | 594 | 1,782 | 1,782 | 1,782 | 1,692 |
| **total** | | 14 benchmarks | 54 | 10,510 | 33,154 | | 31,176 | 26,197 |

Reported numbers come from `sweep/final/F_work/out/all_subsets.csv` (54 subset rows), `share/.../results/by_subset.csv`,
`bench/final/RESULTS.md`, `bench/B2/analysis.txt`, `bench/B3/run/analysis.txt` and each `sweep/SW*/results/route.json`.

## Checks (`build/validate.txt`)

- **Per subset, 54 of 54:** count (answers for page rows, pairs elsewhere), reasoned accuracy (exact to 1e-9) and pre-registered type
  all match F's `all_subsets.csv`.
- **WRH join:** every one of the 8,540 share reads matched one OX02 or XB arm A read on (judge, item). Gut margin, gut verdict, reasoned
  verdict, gold and question id are identical. Answers, judges, gut accuracy and reasoned accuracy match `by_subset.csv` on all 15 subsets.
- **Topic rule, recomputed with `K.route` on the new table, against the reported one:**

| source | ours, TOPIC − ALWAYS-R (points) | reported |
|---|---|---|
| B1 MT-Bench | −1.5 [−2.7, −0.4], skips 55.4% of calls and 51.0% of tokens | −1.5 [−2.7, −0.4], 55.4%, 51.0% (kit test) |
| B2 PPE, pooled | −2.0 [−3.3, −0.7] | −2.0 [−3.3, −0.7] |
| B2 PPE, `hp` only | −5.3 [−8.7, −1.7] | −5.3 [−8.6, −1.9] (B2 resampled its own cal and test draw) |
| B3 ProcessBench, tuned gut everywhere | −17.0 [−19.8, −14.1] | −17.0 [−19.8, −13.9] |
| SW1 to SW6 | −2.4, −4.6, −8.2, −3.1, +0.7, −3.2 | identical to 2 decimals, CIs included (`route.json`) |
| sweep test rows | 12,045 | 12,045 (F's pooled domain rule) |

- **No new number from labels.** WRH has no reported 30-label domain rule (the page used cross-fitted folds). On the new split its
  TOPIC − ALWAYS-R is +2.2 [+0.6, +3.7] points. This uses verdicts only.

## Fields

`reads_all.parquet`, one row per (item, judge):

| field | meaning |
|---|---|
| `source`, `bench`, `subset` | source run, benchmark key (14 values), subset as named by the source |
| `item_key`, `item_id`, `qid` | `source:item_id` (unique), the source's own id and question id |
| `qcluster` | question cluster for every bootstrap: `source:qid`, except MT-Bench questions read in both WRH `cmt` and B1, which share `mtbench:<number>` (20 of 20 matched on the turn 1 text) |
| `uid` | blinded labelling unit, `u` + 12 hex of sha256 of the shown (question, answer) text before truncation |
| `juror` | `oss20`, `oss120`, `q36`, and `nemoS` on WRH |
| `format` | `absolute` (grade one answer) or `pairwise` (A or B) |
| `type`, `topic_route` | pre-registered subset type, and whether the source's topic rule sent the subset to the tuned gut |
| `role`, `in_primary`, `in_tables` | sweep role (`claim`, `recall`, `control`, `arm`), the primary-analysis flag, the share `in_tables` flag |
| `gold` | label: 1 = correct, or A better |
| `g`, `gut01` | gut margin (positive leans toward label 1) and the gut verdict |
| `r` | reasoned verdict as each source scored it |
| `split` | `cal` or `test` |
| `rsn_tokens`, `finish` | output tokens of the reasoned read and its stop reason |
| `m_sw` | swapped-order gut margin (B1, SW4, SW5 only) |

`items_all.parquet`: `source`, `bench`, `item_key`, `item_id`, `subset`, `format`, `qid`, `qcluster`, `question`, `answer` (pointwise
only), `uid`, `q_chars`, `a_chars`.

## Decisions

- **Primary rows:** `in_primary` drops 1,978 reads. These are the 598 Nemotron reads of the Nov 9 WRH subsets (left out of every share
  table) and the 1,380 reads of the sweep arms `fb_placebo`, `hs3_general_h` and `hs3_multilingual_h`. The arms repeat items under
  another instruction or a planted page. The sweep side then equals F's 12,045 test rows.
- **Split:** B1, B2, B3 and the sweep keep their own `cal` and `test` columns. WRH had none, so `K._cal_split` (the kit rule: questions
  shuffled with seed 20261112 and taken until a subset has at least 30 items) was run once on its 2,305 items. It gives 30 to 35
  calibration labels per judge × subset.
- **Reasoned verdict:** each source's own scoring. WRH and B2 score an unparsed verdict as 0, B1 and the sweep take its forced-margin
  sign (kit default), and B3 uses its resolved verdict (`rsn_res`, primary in B3).
- **Topic rule:** each source's own. B1 routes writing, roleplay, stem and humanities. B2 routes `hp` only (its primary, GPQA is typed
  holistic but was not routed). B3 routes nothing. The sweep routes its `route.json` subsets. WRH routes its 5 holistic-typed subsets.
- **What a labeller sees:** the item's question, plus the graded answer for pointwise items. Pairwise items show the question only.
  Earlier turns appear with `[USER]` and `[ASSISTANT]` tags. No gold, verdict, benchmark, subset or source.
  - **HealthBench (SW1):** the item's grading criterion is appended as `[GRADING CRITERION]`, because the gold is "criterion met" and the
    same conversation is graded under different criteria. Only the criterion text is kept, not the grader preamble.
  - **MT-Bench (B1) turn 2:** the judge preamble ("This is a two-turn conversation...") is removed, leaving the two user turns.
  - **Other fixed judge instructions** (XSTest, WritingPrefBench, the HelpSteer3 arms) are prompts, not item text, and are not shown.
- **Units:** items with identical shown text share one `uid` and one label (B1 pairs of one turn, JudgeBench pairs of one question,
  HelpSteer3 arm copies). 10,510 items give 8,808 units: 6,372 pointwise and 2,436 pairwise.
- **Truncation:** a question over 4,000 characters shows its first 1,500 and last 2,500 (358 units: 219 FinanceBench pages, 72 long BBEH puzzles, 67 others). An answer
  over 2,500 shows its first 1,500 and last 1,000 (797 units, mostly HealthBench, BFF and RewardBench 2). The cut is marked `[... N characters omitted ...]`.
- **Batches:** units ordered by sha256 of `BRIEF33:order:<uid>` and split into 74 batches of 119 or 120. Every batch holds 11 to 14
  benchmarks. Shown text is 159k to 214k characters per batch (median 189k, about 50k tokens).
- **QA sample:** the 881 units (10%) with the smallest sha256 of `BRIEF33:QA:<uid>`, a simple random sample. Every benchmark appears
  (14 to 133 units each).
- **Blinding check:** batch lines carry only `uid`, `question` and `answer`. A search of all shown text for 28 benchmark and dataset
  names found only content hits ("PPE" as property, plant and equipment, and "Kensho" as a company in BFF questions).

## Caveats

- **Labelling load:** 74 batches is more than a smaller design would need, because pointwise items are labelled with their answer, as
  BRIEF33 asks. BFF (799 answers to 79 questions) and MT-Bench math (228 to 20) carry many near-repeat units.
- **Unbalanced pooling:** FinanceBench, LegalBench, PPE and MT-Bench give 46% of test rows. PROTOCOL.md reports benchmarks weighted equally as a sensitivity.
- **Some question text names its source format,** for example MMLU-Pro's "The following are multiple choice questions" header. This is
  item content, not a name, and was left in.

<!-- done -->
