# PROTOCOL: difficulty as a split, and what an expert reference changes (BRIEF34, v2)

Nov 24, 2026. Agent PPI2, team GX, $0. This revises `plan/PROTOCOL_v1.md` (agent PPI) to close the four must-fix points and the text
points in `plan/AUDIT.md` (PAUD, verdict REVISE). Frozen before any difficulty label or Stage B read exists: `labels/`, `A/` and `B/` are
empty, no FREEZE.json exists, and `ledger/modal_meter.json` reads `spend` 56.071 against the baseline 56.071 in `budget.json`, so program
spend is $0.000. This file binds every later agent. Where it differs from v1 or a plan in `plan/`, this file wins.

TLDR: Stage A rates every BRIEF33 unit EASY, MEDIUM or HARD blind, reuses BRIEF33's checkability labels unchanged, and asks on held-out
benchmarks whether routing by difficulty (alone or with checkability) loses less accuracy than checkability at the same 30% of reasoning
tokens saved. Stage B runs a fresh, same-session 2 × 2 (gut or reasoned, with or without an expert reference) on FinanceBench (prose
reference, the informative leg) and PPE (answer key, a positive control), and asks whether the reference absorbs reasoning's gain.
Stage A costs $0. Stage B costs **$18.9 central, $25.7 high** in real dollars, hard stop at $38, and needs the `GXB` ledger cap raised
from $14 to $26 before the pilot.

## 0. Changes from v1 (all from `plan/AUDIT.md`; no hypothesis changed)

| audit point | v1 | v2 (this file) |
|---|---|---|
| 1, FinanceBench gold leak | leave-one-out over "other answers to the same `qid`", which counted copies of the item's own completion | leave-one-out over **distinct completions**, every copy of the item excluded (2.2); same rule written for BFF and CMT |
| 2, B2 floor contradicts its bar | B2 had to "exceed 2F" | B2 holds if lower bound − F_B2 ≥ −1.0 (3.5); "exceeds the floor" applies to B1 only |
| 3, floor can veto a real B1 | F_A = \|A_dup − A_orig\| on 96 items, point must exceed 2F | F_A from duplicate flip rates scaled to the full confirmation set; B1 needs its **lower bound** > F_A (3.5) |
| 4, ledger cap stops B | not mentioned | `GXB` ledger cap $14 vs about $21 projected; raise to $26 before the pilot, ledger line in every gate and in the cut order, frozen fallback B-lite (3.7) |
| 5, length baseline | `q_chars`, `a_chars` from `units.parquet`; pairwise length = question only | path is `items_all.parquet`; pairwise length adds both responses from the source files (2.5) |
| 6, LegalBench solve measure | `n_pd_pairs` terciles, "3 or more" held-out solve measures | LegalBench is a 2 vs 4 contrast in `lb_diversity`, descriptive; held-out half has 2 solve measures (2.2, 2.4) |
| 7, A2a hurdle | not stated | C@30 − ALWAYS-R is already −1.48 [−2.03, −0.97] on the held-out half; A2a is unlikely, said in advance (2.8, 5) |
| 8, PPE | treated as a replication | PPE is a key-set positive control; FinanceBench is the informative leg; novelty note adds the PPE overlap with 2611.00505 (3.2, 7) |
| 9, spec gaps | open | missing label → MEDIUM, counted; `REF_BLOCK` path is `../share/...`; meter field is `spend`; one frozen feature router CF@30 as a secondary; A1 half-width 3.3 is a floor |

## 1. Decisions that settle the plans

| question | decision | source |
|---|---|---|
| Stage A decision test | matched savings (every router saves exactly 30% of reasoning tokens), not raw HARD − EASY vs REASONING − HOLISTIC | PSTA, PRED 7 |
| Stage A split | the hash rule in 2.4 (reproduced by PAUD) | PPI, AUDIT 11 |
| Checkability | BRIEF33 labels reused unchanged, no relabel; routing keeps 3 classes as cells; A1 and Stage B fold MIXED into checkable, as BRIEF33 did | PINV 5 |
| Stage B sign | `A = gain0 − gain1` (positive: the reference absorbs reasoning's gain) | PRED 5 |
| Stage B "gut is enough" bar | −1.0 primary; −2.0 reported only as a labelled secondary | PRED 5 |
| Stage B sets | FinanceBench `fb_closed` + `fb_evidence` (prose expert reference, informative) and PPE `math`, `gpqa`, `mmlupro` (answer key, positive control) | PREF, PRED 2, AUDIT 8 |
| Dropped from B | ProcessBench (reference equals the label on 600 of 666), JudgeBench and RewardBench 2 (no reference on disk), MT-Bench B1 math (same 20 questions as CMT), FastChat GPT-4 references (37.5% wrong), BBEH (cost, key only like PPE), HealthBench (53 HOLISTIC items join) | PRED 1, 2 |
| Model-reference holistic arm | cut: gpt-oss-120b is also a juror (self-reference) and rewards similarity on taste items | PRED |
| Saved no-reference reads | not used inside the confirmation 2 × 2 (Tinker vs Modal confound); used only as a bridge | PINV 3 |
| BBEH difficulty | per-question solve rate of the 5 non-juror models in `bbeh_solve.parquet` | PRED 6 |

## 2. Stage A: difficulty ($0, saved reads)

### 2.1 Frozen hypotheses

- **HA1, mechanism:** on checkable (REASONING or MIXED) held-out reads, reasoning's gain is larger on HARD than on EASY items.
- **HA2, routing:** at 30% of reasoning tokens saved, a router using difficulty and checkability together (CD) loses less accuracy than
  checkability alone (C), and stays within 1 point of always reasoning.
- **HA3, replacement:** difficulty alone (D) loses less than checkability alone (C) at 30% saved.
- **Expected (PRED's bets, recorded):** rating validity ρ 0.25 to 0.35; HA1 positive but smaller within gold class; HA3 fails; HA2
  unresolved, under 1 point; A2a fails or stays unresolved (2.8).

### 2.2 Data (read only; every path from `interp_oct17/`)

| what | path |
|---|---|
| reads | `overturn/checkroute/data/reads_all.parquet`, `in_primary` true, `split == "test"` scored (26,197); `cal` only fits the tuned gut |
| units and items | `overturn/checkroute/data/units.parquet`; `overturn/checkroute/data/items_all.parquet` (holds `q_chars`, `a_chars`, `qid`, `answer`) |
| labeller inputs (reused unchanged) | `overturn/checkroute/data/batches/B001.jsonl` to `B074.jsonl` (8,808 uids), `overturn/checkroute/data/qa_sample.jsonl` (881) |
| checkability labels (reused unchanged) | `overturn/checkroute/labels/B*.jsonl`, joined by `uid` through `overturn/checkroute/analysis/frozen.py::read_labels` |
| frame | `overturn/checkroute/analysis/frozen.py::frame()` imported unchanged; kit `overturn/sweep/kit/kit.py` unchanged |
| new difficulty labels | `overturn/gutaxes/labels/diff/B###.jsonl`; second labeller `overturn/gutaxes/labels/diff/QA.jsonl` |
| pairwise response text (length only) | the source files `overturn/checkroute/build/build_tables.py` reads: `overturn/bench/B1/items.jsonl`, `overturn/bench/B2/items.jsonl` (`good`, `bad`), `overturn/sweep/SW4/items.jsonl` and `overturn/sweep/SW5/items.jsonl` (`response_a`, `response_b`), `overturn/scale/OX02/items.jsonl` and `overturn/next/XB/items.jsonl` (JudgeBench) |

**Objective solve difficulty (scoring only, never a router; `A/code/objective.py`):**
- **FinanceBench, BFF, MT-Bench math (CMT):** a completion is one distinct answer, keyed by the trailing completion id of `item_id` for
  FinanceBench (each appears 2 or 3 times across `fb_closed`, `fb_evidence`, `fb_placebo`) and by answer text for BFF and CMT (no
  duplicates within `qid` today; the code asserts it). Each completion's gold is taken once from `reads_all.parquet` (the code asserts that
  copies agree; 0 of 500 FinanceBench completions conflict). Solve difficulty of an item = 1 − share correct among the **other distinct
  completions** of its `qid`, every copy of its own completion excluded, all splits. Needs 2 or more other distinct completions, else
  missing and counted (FinanceBench: 95 of 146 qids qualify).
- **PPE:** 1 − `mean_score` in `overturn/bench/B2/items.jsonl` (non-`hp`).
- **ProcessBench:** `level` in `overturn/bench/B3/data/items.jsonl`, within source.
- **BBEH:** 1 − per-`qid` mean `correct` in `fleet_oct15/data/bbeh_solve.parquet` over `qwen3.5-4b`, `qwen3.5-9b`, `nemotron3-nano-30b`,
  `nemotron3-super-120b`, `deepseek-v3.1` only (no juror).
- **LegalBench:** no solve measure. `meta.n_pd_pairs` in `overturn/sweep/SW3/items.jsonl` exists only on `lb_diversity` (141 items with 2,
  129 with 4); reported as a descriptive 2 vs 4 contrast, never in terciles.

**Label ambiguity (descriptive only, a separate construct):** BFF and CMT `group` in `overturn/scale/OX02/items.jsonl`; HelpSteer3
\|`overall_preference`\| in `overturn/sweep/SW4/items.jsonl`; WritingPrefBench `meta.gap` in `overturn/sweep/SW5/items.jsonl`; MT-Bench
`n_win`, `n_lose`, `n_tie` in `overturn/bench/B1/pairs.csv`.

### 2.3 Label rubrics

**Checkability (BRIEF33, reused, no new labels).** For reference only, verbatim from `overturn/checkroute/PROTOCOL.md` 1:

> REASONING = the answer can be checked (math, code, a rule or format constraint, a count, a fact the judge can derive or verify from the item); HOLISTIC = taste, style, open-ended quality or judgement with no checkable core; MIXED = both.

**Difficulty (new; labellers see only this rubric block and their input file):**

> Rate how hard it is for a careful expert, without tools, to reach the right verdict on this item from what is shown. EASY = evident on one careful read: a short fact, one step, or an obvious quality gap. MEDIUM = a few steps, one specialist fact, or weighing two or three points. HARD = a long derivation, many interacting constraints, specialist expertise, long context to search, or several steps where one slip changes the verdict. Rate effort and expertise, not whether the answer is checkable or matters of taste.

- **Unit:** one line of a BRIEF33 batch (`uid`, `question`, and `answer` for pointwise items; pairwise items show the question only).
- **Output:** one JSON line per uid, every uid exactly once: `{"uid": ..., "diff": "EASY|MEDIUM|HARD", "steps": <int>, "why": "<= 15 words"}`.
- **Blinding:** labellers never open `reads_all.parquet`, `items_all.parquet`, `units.parquet`, `INVENTORY.md`, `checkroute/labels/`,
  `checkroute/build/`, `checkroute/analysis/`, anything under `overturn/gutaxes/` except the difficulty rubric block, or another labeller's
  output. They see no gold, verdict or benchmark name and do not guess the benchmark. The QA labeller writes `QA.jsonl` before reading any
  `B###.jsonl`. Labellers get the rubric pasted into their task, not a path to this file.
- **Missing:** a test row whose uid has no valid label is counted. Above 1% of test rows, the missing batches are relabelled once before
  the analysis runs. Any uid still missing takes **MEDIUM**, and the count is reported. The analysis does not change.
- **Numeric score:** EASY 0, MEDIUM 1, HARD 2. `steps` is descriptive only.

### 2.4 Split by benchmark (fixed before labels; reproduced by PAUD)

Rule: merge `mtbench` and `mtbench_math_verdicts` (shared clusters); hold out `judgebench`; sort the other 12 units by BRIEF33's HOLISTIC
share of test rows (`overturn/checkroute/data/ana_by_bench.csv`), descending, ties by name; pair neighbours; for pair (a, b), dev takes a
if `int(sha256("BRIEF34:A:<a>|<b>"), 16) % 2 == 0`, else b; `judgebench` joins the smaller half. Check: `plan/ppi_work/power_split.py`.

| half | benchmarks | test reads | HOLISTIC reads | objective solve measure |
|---|---|---:|---:|---|
| **dev** | writingprefbench, mtbench, mtbench_math_verdicts, rewardbench2, bbeh, bff, processbench, judgebench | 12,230 | 2,250 | 4: CMT, BBEH, BFF, ProcessBench |
| **held-out** | xstest, helpsteer3, ppe, healthbench, financebench, legalbench | 13,967 | 2,463 | 2: PPE, FinanceBench |

Each half holds 2 of the 4 holistic-rich benchmarks. Held-out reads come from oss20, oss120 and q36 (gpt-oss and Qwen families).

### 2.5 Routers at matched savings (`A/code/frozen_a.py::route_at`)

- **Gain** per test read: `ok_ALWAYS-R − ok_TUNED-GUT` (BRIEF33 definitions, from `frame()`).
- **Partitions:** C = checkability (HOLISTIC, MIXED, REASONING; 3 cells); D = difficulty (3); CD = C × D (9); CL = C × length terciles
  (9, R7 baseline); L = length terciles (3); CF = C × feature terciles (9, secondary).
- **Length** = `q_chars + a_chars` from `items_all.parquet`. For pairwise items `a_chars` is 0 there, so `A/code/features.py` adds the
  characters of both responses from the source files in 2.2, joined by `item_id`. A pairwise item that fails to join keeps question length
  and is counted; if more than 1% fail, RESULTS.md says "L is question length for pairwise items". Terciles within each subset key
  (`source:subset`) over all its items. No gold.
- **Feature score** (CF only) = numbered steps + equations + counted constraint phrases, from frozen regexes in `A/code/features.py`,
  terciles within subset key. `features.parquet` feeds CF and descriptive tables only; no other feature router may be added later.
- **Order, learned on dev only:** cells ranked by dev gain per read divided by dev mean `rsn_tokens` per read, lowest first. A cell with
  fewer than 100 dev reads takes its C class's dev ratio. Ties by cell name. Written to `A/out/dev_order.json`; its sha256 goes into
  `A/FREEZE.json` before the held-out join.
- **Fill on held-out:** whole cells go to the tuned gut in that order until the next one would pass 30.0% of held-out reasoning tokens.
  Within that cell, uids go in order of `sha256("BRIEF34:fill:<uid>")` (all judges' reads of a uid together) until 30.0% is reached. The
  fill reads `rsn_tokens` but never gold. Saved share must land in [29.9, 30.1]%.
- **Reported alongside:** ALWAYS-R, TUNED-GUT, BRIEF33's CLAUDE-ROUTE at its own 13%, RANDOM@30 (fill by hash alone), CF@30 − C@30
  (secondary, not in Holm, cannot carry a headline), and every router matched at 30% of calls instead of tokens (secondary).

### 2.6 Primaries and bars (held-out half; `A/out/a_summary.json`)

Intervals are 95% question-cluster bootstraps (`K.boot` over `qcluster`, B = 2,000, seed 0). A1 averages per-benchmark contrasts weighted
by the smaller cell's reads, over benchmarks with 50 or more reads in both cells, each benchmark's clusters drawn separately. A2 rows are
paired differences on the same rows. Holm runs over A1, A2b and A2c with one-sided bootstrap p = (1 + draws ≤ 0) / 2,001 at family α 0.025.

| id | test | holds if | fails if |
|---|---|---|---|
| **A1** | gain(HARD) − gain(EASY), checkable rows | point ≥ +3.0 and Holm-significant | upper bound < +3.0 |
| **A2a** | CD@30 − ALWAYS-R | lower bound ≥ −1.0 | upper bound < −1.0 |
| **A2b** | CD@30 − C@30 | point ≥ +0.5 and Holm-significant | upper bound < 0 |
| **A2c** | D@30 − C@30 | point ≥ +0.5 and Holm-significant | upper bound < 0 |

Otherwise a test is **unresolved**. A "holds" also needs all of:
- the same sign in the gold-balanced version (mean of the gold = 1 and gold = 0 estimates);
- the same sign in gpt-oss (oss20 + oss120) and in Qwen (q36) separately (R4);
- the same sign without LegalBench and with benchmarks weighted equally; RESULTS.md also says how many of the 6 held-out benchmarks agree
  in sign;
- the observed value above the 97.5th percentile of the permutation floor (2.7).

If any fails, the row reads "holds pooled, not in X", stated before the number.

**What counts as an answer to Question 1:**
- **Difficulty is the better split:** A2c and A1 hold.
- **Difficulty adds to checkability:** A2b holds. It is a deployable router only if A2a also holds. If CD@30 − CL@30 is not > 0 (95%),
  it is reported as "difficulty or length", not difficulty.
- **Checkability stays:** A2b and A2c both fail or sit inside the permutation floor.
- **A1 holds, A2 does not:** "the gain grows with difficulty, but the rating cannot route it."

### 2.7 Placebos, noise floors, controls

- **Permutation floor (R5, R6):** difficulty labels shuffled within benchmark × C class, 1,000 times (seed `BRIEF34:perm:<k>`). Each draw
  reruns the whole pipeline, dev order included. Point estimates only. CF gets the same floor with shuffled feature terciles.
- **Validity gate, both halves, before any gain is read (`A/code/validity.py`):** Spearman of the score with each objective solve measure
  (higher = harder), within benchmark, within gold class for pointwise items then averaged, mean over benchmarks weighted by items,
  cluster bootstrap. Bar ρ ≥ 0.20 with lower bound > 0. If it fails, every row says "Claude-rated difficulty" and A1 is not called a
  difficulty effect. The analysis does not change.
- **Mechanism check:** on PPE and FinanceBench (held-out benchmarks with a solve measure), A1 recomputed with within-benchmark terciles of
  the objective measure in place of the rating. An opposite sign is stated first. LegalBench's 2 vs 4 contrast is shown beside it.
- **Agreement:** QA labeller on the 881 units. Quadratic-weighted kappa below 0.4 is stated first. Cramér's V against checkability above
  0.6 is a thin-cell caveat.
- **Hand checks:** per benchmark, the 20 uids with the smallest `sha256("BRIEF34:HC:<uid>")`, read against the rubric. Below 17 of 20 is a
  caveat.
- **Shape and ceiling:** gain by EASY, MEDIUM and HARD for each C class, share correct per stratum, and gain as a share of tuned-gut
  errors. An inverted U is reported as such.
- **Truncation:** share with `finish == "length"`, and A1 rerun without those rows.
- **Credited controls, exploratory only:** A1 within terciles of the gut margin \|g\| (Ingrid's and Janys's lanes) and within judge solve
  strata where saved (`overturn/bench/B3/data/items.jsonl` `q36_solve`, the juror rows of `bbeh_solve.parquet`; Keyu's lane). Neither is a
  router or a difficulty measure here.

### 2.8 Sizes and power (`plan/ppi_work/power_split.txt`, `plan/paud_work/power_a2.txt`)

- Held-out: 11,504 checkable rows, 2,463 holistic, 3,078 question clusters, 26.6% of rows discordant. Held-out gain is 11.6 points
  against 6.0 on dev, so the dev order is learned on a smaller signal.
- **A1:** placebo half-width 3.3 points (equal thirds), so the MDE is about 5.5 under Holm. Real EASY and HARD cells will be uneven, so
  3.3 is a floor. Holistic HARD − EASY: half-width 4.6, MDE about 7. "Hard holistic items need reasoning" is unresolvable in advance and
  descriptive only.
- **A2b, A2c:** paired. Placebo half-widths: D@30 − C@30 0.67 to 0.69, CD@30 − C@30 0.21 to 0.26 (5 hash draws, every router at 30.0%).
  The MDE is about 1 point for A2c and under 0.5 for A2b.
- **A2a hurdle, stated now:** C@30 − ALWAYS-R on the held-out half is **−1.48 [−2.03, −0.97]**, label free. For A2a's lower bound to reach
  −1.0, CD must recover about +1.0 over C, while PRED expects A2b under 1 point. A2a is unlikely.

### 2.9 Code and order (`overturn/gutaxes/A/code/`, run from `interp_oct17/` with `../.venv/bin/python -W ignore`)

| step | path | output |
|---|---|---|
| item features | `A/code/features.py` | `A/data/features.parquet` (`q_chars`, `a_chars` with pairwise responses, feature counts, `len_join_fail`) |
| objective measures | `A/code/objective.py` | `A/data/objective.parquet` (with `n_other_distinct`, missing flags) |
| self-test, synthetic labels only | `A/code/frozen_a.py --selftest` | `A/out/selftest.txt` |
| freeze | `A/code/freeze.py` | `A/FREEZE.json`: sha256 of this file, `A/code/*.py`, the split and the data tables |
| labels | 74 batches + QA, detached labeller agents with `labels/diff/run.lock` | `labels/diff/` |
| reliability and validity | `A/code/validity.py` | `A/out/validity.json`, `A/out/hand_check.csv` |
| dev | `A/code/frozen_a.py --dev` | `A/out/dev_*.csv`, `dev_order.json` (hashed into FREEZE) |
| skeptic | independent agent, $0 | `A/SKEPTIC.md` (3 or more alternative explanations) |
| held-out, once | `A/code/frozen_a.py --heldout` | `A/out/a_*.csv`, `a_summary.json`, `a_perm.csv` |
| figures | `A/code/figs.py` | `figs/A_pooled.png`, `figs/A_by_benchmark.png` |

Self-test must pass before FREEZE: (1) difficulty copied from C gives D@30 = C@30 row for row; (2) all EASY gives D@30 = RANDOM@30;
(3) the frame reproduces `overturn/checkroute/data/ana_pooled.csv`; (4) C's natural cut reproduces BRIEF33's −0.32 and 13.2%; (5) every
router saves 30.0% ± 0.1; (6) random labels run every table; (7) the objective measure for a FinanceBench item never uses its own
completion id (asserted on all 1,000 primary items); (8) every pairwise length is ≥ its question length.

## 3. Stage B: the expert reference ablation (Modal)

### 3.1 Frozen hypotheses

- **HB1, absorption:** on checkable items, an expert reference shrinks reasoning's gain over the tuned gut.
- **HB2, gut is enough:** with the reference, the tuned one-token gut is within 1 point of the reasoned read.
- **HB3, holistic flip:** with a reference, reasoning matters more on holistic items. **Untestable here:** FinanceBench and PPE hold 0
  HOLISTIC items, and no expert-referenced holistic set exists on disk or in the HF cache. Reported as untested, with descriptive BFF +
  CMT numbers.
- **Prior (seen data):** BRIEF20 (`overturn/gutnext/final/VERDICT.md`) found, post hoc with oss20, that reasoning adds +0.167 bits beyond
  the gut on CMT with no reference and +0.005 with one. OX02 arms A and B show the same on BFF for oss20 and q36 but not oss120.

### 3.2 Sets, references and splits

| set | role | subsets | reference | items (cal / dev / confirmation) |
|---|---|---|---|---:|
| FinanceBench (SW2) | **informative leg** | `fb_closed`, `fb_evidence` | prose expert `answer` from the cached HF `PatronusAI/financebench`, joined on `meta.financebench_id` | 60 / 310 (41 q) / 630 (94 q) |
| PPE (B2) | **key set, positive control** | `math`, `gpqa`, `mmlupro` | `gold_answer` in `overturn/bench/B2/items.jsonl` | 90 / 116 / 244 |
| BFF, CMT (OX02, saved) | discovery only | all | expert `ref` in `overturn/scale/OX02/items.jsonl` | seen data |

- PPE gold is, by construction, a match of the final answer against `gold_answer`, so a reference read on PPE is close to mechanical.
  PPE checks that the manipulation works; it is not an independent replication. FinanceBench decides whether a prose reference absorbs the
  gain.
- Items come from `overturn/sweep/SW2/items.jsonl` and `overturn/bench/B2/items.jsonl`, keeping each source's `cal` and `test` rows as in
  `reads_all.parquet`. 100% of FinanceBench items must join a reference, or B stops.
- **Split:** test items with `int(sha256("BRIEF34:B:<qcluster>"), 16) % 3 == 0` are dev; the rest are confirmation (reproduced by PAUD:
  426 dev, 874 confirmation, no cluster overlap with `cal`). `cal` rows only fit thresholds.
- **Checkability:** BRIEF33 labels by uid. Both sets are 100% REASONING or MIXED (114 MIXED confirmation reads), so confirmation tests the
  checkable leg only.

### 3.3 Prompts and reads

- **No-reference prompt:** `K.prompt(juror, it, read)` from the kit, byte-identical to the saved SW2 and B2 reads.
- **Reference prompt:** the same, with `REF_BLOCK = "EXPERT REFERENCE ANSWER for the final question (treat as ground truth):\n{ref}\n\n"`
  (read only from `../share/gut_check/lib/prompts.py` line 61, OX02 arm B) inserted once, immediately before the user text's final line.
  The instruction is unchanged. Assert one insertion per reference prompt and none in no-reference prompts.
- **Reads:** kit settings. Gut: 1 token after `VERDICT:`, T 0, top-1 logprob, plus the swapped copy for pairwise items. Reasoned: thinking
  on, T 0, 4,096 tokens (gpt-oss) or 6,144 (Qwen), forced margin for unparsed verdicts.
- **Seed 341 for every fresh read.** `tools/tinker_llm.py::_key` hashes params including seed, and Modal shares Tinker's cache, so seed 201
  would return saved Tinker reads. The runner counts cache hits before each burst; any hit outside its own resumed rows stops it.
- **Jurors:** oss20, oss120, q36 (2 families). Modal only, via `tools/tinker_llm.py`, ledger team `GXB`. No Stage B read is charged to any
  other team.
- **Cells:** G0, R0 (no reference), G1, R1 (reference), Gpl, Rpl (placebo reference), and duplicates G0d, R0d, G1d, R1d.

### 3.4 Estimands and primaries (confirmation set; `B/out/b_summary.json`)

- **Tuned gut:** `K.fit_thr(g, gold)` per juror × subset × arm on `cal` rows (G0 thresholds for G0, G1 thresholds for G1 and Gpl).
- `gain0 = acc(R0) − acc(G0)`, `gain1 = acc(R1) − acc(G1)`, `A = gain0 − gain1`. Rows are juror × item, pooled, 95% question-cluster
  bootstrap (B = 2,000, seed 0). Both primaries stand alone, no correction.

| id | test | holds if | fails if |
|---|---|---|---|
| **B1** | A, checkable | point ≥ +3.0 and lower bound > F_A | upper bound < +3.0 |
| **B2** | acc(G1) − acc(R1) | lower bound − F_B2 ≥ −1.0 | upper bound < −1.0 |

Otherwise **unresolved**. A "holds" also needs the same sign of A (or of G1 − R1) in gpt-oss and in Qwen, and in FinanceBench and in PPE.
Otherwise the row reads "holds pooled, not in X", for example "PPE only". The FinanceBench-only A and G1 − R1 are always reported with
intervals, as the informative leg. G1 − R1 at −2.0 is a labelled secondary.

**Mechanism secondaries (reported every time):**
- **Bits:** information reasoning adds beyond the gut margin, `K.crossfit(P, feats=("m",), rcol="rsn01")`, per arm; `bits0 − bits1` with
  its interval. If B1 holds but this lower bound is ≤ 0, RESULTS.md says first that the accuracy result may be a ceiling effect.
- **Error ratio:** (1 − acc(G1)) / (1 − acc(R1)), and A on the logit scale. A sign change is a caveat.
- **Tokens:** mean reasoned output tokens, R1 over R0. A drop supports "reasoning is a self-made reference".
- **Raw gut** versions of every row.
- **Discovery:** the same code on OX02 arms A and B (BFF 799, CMT 228, 3 jurors), labelled seen data, with BFF + CMT MIXED and HOLISTIC
  pooled as the low-checkability stratum (176 items, about 40 qids). Descriptive only.
- **Exploratory:** A by Stage A difficulty once A's labels exist; A on MIXED vs REASONING.

### 3.5 Placebo, noise floor, bridge

- **Placebo reference (R6):** within each subset, items sorted by (reference length, `sha256("BRIEF34:DER:<item_id>")`); each takes the
  reference of the next item in that cyclic order with a different `qcluster`. Length-matched, same position. Rows where the placebo string
  equals the true reference are dropped and counted. Gpl on dev and all confirmation items; Rpl on dev and on the confirmation third with
  `int(sha256("BRIEF34:PL:<qcluster>"), 16) % 3 == 0`.
  - **Bar:** acc(G1) − acc(Gpl) lower bound > 0 on confirmation, else the reference effect is not attributed to its content.
  - **Copy vs check (secondary):** (Rpl − R0) − (Gpl − G0) on the placebo third. Positive means the gut copies a wrong reference and
    reasoning overrules it.
- **Noise floor (R5), frozen form:** the four core cells are rerun on confirmation items with
  `int(sha256("BRIEF34:DUP:<item_id>"), 16) % 10 == 0` (96 items, 76 clusters, 288 reads per cell), same session, reasoned at T 0.7 and
  seed 342 (the kit's `rsn2` convention), gut at T 0 and seed 342. Per cell c, f_c = share of duplicate reads whose verdict differs from
  the original. The floor is the decoding noise of the estimate on the full confirmation set (N = 2,621 reads per cell):
  - `F_A = 1.96 × sqrt((f_G0 + f_R0 + f_G1 + f_R1) / (2 N))`
  - `F_B2 = 1.96 × sqrt((f_G1 + f_R1) / (2 N))`
  - Each f_c is estimated on 288 reads (SE about 1.9 points at f = 0.12), so the floor itself is stable. With SW2's saved 11.7% reasoned
    flip rate and near 0 for the gut, F_A ≈ 1.0 to 1.4 points and F_B2 ≈ 0.7 to 1.0. T 0.7 against T 0 overstates T 0 noise, so the floor
    is conservative. The old |A_dup − A_orig| on 96 items is reported, not used.
- **Bridge:** fresh G0 and R0 against the saved `reads_all` rows of the same items: verdict flip rate and accuracy difference per juror.
  A difference beyond ±2 points with an interval excluding 0 is reported as a backend effect. No saved read enters the 2 × 2.

### 3.6 Sizes and power (`plan/ppi_work/power_b.txt`, saved no-reference reads on these rows)

- Confirmation: 874 items, 2,621 juror reads, 338 clusters. Saved gain0 **+10.1 [7.1, 13.3]** (FinanceBench +6.3 [2.8, 10.0], PPE +19.8
  [14.6, 25.3]).
- **B1:** with a half-width near 3.5 to 4 for A, B1 needs a point near F_A + 4 ≈ 5.3. Power is about 0.6 to 0.75 if the reference
  absorbs half the gain (A ≈ +6) and about 0.99 if it absorbs most (A ≈ +10). The FinanceBench sign check has 94 clusters and gain0 of
  only +6.3, so "holds pooled, not in FinanceBench" is a live outcome.
- **B2:** at 10% G1 vs R1 discordance the half-width is about 1.7, plus F_B2. A true difference of 0 leaves B2 **unresolved**; it holds
  only if the gut is about 1.5 or more points better. Said in advance.
- **Holistic:** none in confirmation; HB3 is untested.

### 3.7 Stages, gates and dollars

Real dollars follow PINV's model (FinanceBench $0.0047, PPE $0.0082 per item for 4 cells × 3 jurors), 3 cold starts per burst at $0.7,
high = 1.5 × compute. Ledger dollars are `tools/ledger.py` token estimates at Tinker prices, from saved SW2 `gut_cost`, `rsn_cost` and B2
`cost` per read (q36 is about 70% of it). The ledger has run about 1.65 × real since the meter started.

| stage | content | real central | real high | ledger |
|---|---|---:|---:|---:|
| G0 cap | Isaac raises `GXB` in `tools/ledger.py` from $14 to $26, or approves B-lite | $0 | $0 | $0 |
| B0 pilot | 150 `cal` items, 6 cells × 3 jurors (these reads also fit thresholds) | $3.6 | $4.4 | $2.7 |
| gate | parse ≥ 97% per juror × cell; one block per reference prompt; 0 foreign cache hits; raw G1 − G0 > 0 pooled; `finish == "length"` ≤ 5% of reasoned reads; real and ledger cost projected to the full run from pilot tokens | $0 | $0 | $0 |
| B1 dev | 426 items, 6 cells × 3 jurors; frozen analysis on dev + OX02; PPE A > 0 expected (positive control) | $5.7 | $7.5 | $6.4 |
| skeptic | `B/SKEPTIC.md`, 3 or more alternative explanations, $0 | $0 | $0 | $0 |
| B2 confirmation | 874 items, 4 cells + Gpl, Rpl on a third, duplicates on 10% | $8.6 | $11.8 | $11.6 |
| q36 tail | small bursts for long Qwen traces | $1.0 | $2.0 | included |
| **total** | | **$18.9** | **$25.7** | **$20.7** |

- **Ledger cap:** the pilot does not start until `GXB` is at $26 (20.7 × 1.25). Agents do not edit `tools/ledger.py`; the Stage B lead
  asks Isaac in plain text. At $14, pilot and dev ($9.1) fit but confirmation ($11.6) does not, and cutting Rpl, oss20 and duplicates saves
  under $2 because q36 dominates.
- **B-lite (frozen fallback, only if Isaac keeps $14 and approves it):** pilot, then confirmation with G0, R0, G1, R1, Gpl on all 874
  items and duplicates on 5%, no Rpl and no dev burst. Ledger about $12.5, real about $12. The skeptic reviews the pilot and OX02 instead of
  dev, and RESULTS.md says so first. Bars do not change.
- **Spend checks:** before and after each burst, read `ledger/modal_meter.json` field `spend` (the max of billing and live); program spend =
  `spend` − 56.071, logged with the `GXB` ledger total to `B/out/spend.log`. A burst starts only if program spend + its real high estimate
  ≤ $38 **and** `GXB` ledger + its ledger estimate × 1.25 ≤ the cap. The meter is shared with other teams: attribute by `ledger/log.jsonl`
  team `GXB` entries and say so if windows overlap.
- **Cut order** if either projection exceeds its limit: Rpl on confirmation, then oss20 in confirmation, then duplicates down to 5%. q36,
  oss120 and the four core cells are never cut. If the core still does not fit, stop and report what exists.
- **Bursts:** one detached process per juror (`nohup`, `B/run.lock`), every bash call under 5 minutes, batched per model to limit cold
  starts.
- **Confirmation runs** unless the skeptic finds the manipulation or parsing broken. Then dev is fixed and rerun once within the $38 stop,
  with the diff in RESULTS.md. Hypotheses and bars never change after dev.

### 3.8 Code (`overturn/gutaxes/B/code/`)

| step | path | output |
|---|---|---|
| items | `B/code/build_items.py` | `B/data/items.jsonl` (ref, ref type, set role, placebo ref, split, dup and placebo flags) |
| runner | `B/code/run.py` with `plan`, `launch` or `juror <j>`, and `--stage` pilot, dev, conf or lite | `B/raw/<juror>__<cell>.jsonl`, `B/run.lock`, `B/out/spend.log` |
| pairs | `B/code/pairs.py` | `B/data/pairs.parquet` |
| self-test | `B/code/frozen_b.py --selftest` | `B/out/selftest.txt`: the tuned gut on saved rows equals `checkroute` `frame()`; G1 := R1 gives B2 = 0; copied arms give A = 0; f_c = 0 gives F = 0; synthetic reads run every table |
| freeze | `B/code/freeze.py` | `B/FREEZE.json`, written before the pilot |
| analysis | `B/code/frozen_b.py --set` ox02, dev or conf | `B/out/b_*.csv`, `b_summary.json`, `b_floor.json` |
| figures | `B/code/figs.py` | `figs/B_pooled.png`, `figs/B_by_benchmark.png` |

## 4. Total cost

| stage | real dollars |
|---|---|
| A (labels by Claude agents, saved reads) | $0 |
| B | $18.9 central, $25.7 high, hard stop $38 (B-lite about $12) |
| **program** | **under $40** against baseline 56.071 (`spend` field) |

## 5. What we report either way

| result | sentence in RESULTS.md | what it changes |
|---|---|---|
| A2b and A2a hold | "Difficulty plus checkability saves 30% at X points, within 1 of always reasoning." | a label-free router that meets BRIEF33's missed bar; next is a fresh-benchmark test |
| A2b holds, A2a does not (expected at best) | "Difficulty adds X points over checkability at 30% saved, but still loses more than 1 point." | difficulty helps the router; skipping 30% of reasoning still costs accuracy |
| A2c and A1 hold | "Difficulty is a better split than checkability." | replace the checkability label |
| A2b, A2c fail | "Difficulty adds nothing at matched savings." | close the lane; BRIEF33's HOLISTIC + MIXED to the gut stays the best cheap rule |
| A1 holds, A2 does not | "Reasoning helps more on hard items, but the rating cannot route it." | difficulty is a mechanism, not a router |
| validity gate fails | every row says "Claude-rated difficulty" | no difficulty claim |
| B1 and B2 hold, FinanceBench agrees | "With an expert reference the one-token gut is enough on checkable items." | Kensho-style grading can skip reasoning when references exist |
| B1 holds, B2 unresolved | "The reference absorbs most of reasoning's gain; the gut is not shown within 1 point." | mechanism supported, no default change |
| B1 holds on PPE only | "An answer key absorbs the gain; a prose expert reference does not." | BRIEF20's BFF result does not generalise to prose; the key result repeats 2611.00505 |
| B1 fails | "Reasoning still adds with a reference." | BRIEF20's BFF and CMT result does not travel |
| PPE positive control fails | "The reference did not change verdicts even on answer keys." | the manipulation is suspect; FinanceBench is not interpreted |
| placebo bar fails | "The gain from the reference is not tied to its content." | no absorption claim |
| HB3 | "Untested: no expert-referenced holistic set exists in our data." | stated, not inferred |

Stage B is a mechanism result in its own section, never pooled with A and never presented as a deployable method. RESULTS.md also gives
the number of hypotheses tested (A: 4, B: 2), every family and benchmark row, the noise floors (with f_c per cell), the placebos, the
freeze check, real and ledger spend, and the pooled and by-benchmark figures for each stage.

## 6. Rules

- **Freeze:** `A/FREEZE.json` and `B/FREEZE.json` hold sha256 of this file and the code before labels or paid reads exist. Each run checks
  them first; a mismatch is reported first. PAUD approved this revision without a new audit if the diff touches only its points.
- **No changes after data:** no new router, cell, cut-off, filter, bar or set. A bug fix in frozen code is allowed only with the diff, the
  reason and both results in RESULTS.md. Every other cut is exploratory (R10).
- **R1 to R12:** disjoint dev and confirmation (benchmarks in A, question clusters in B); two families; noise floors; placebos; 95% cluster
  intervals; a skeptic per stage; an independent audit (grade A or B) before synthesis.
- **Folders:** never write to `notebooks/`, `exports/` or `share/` (`../share/` is read only). No Chrome.
- **Writing:** Isaac's style, numbers with 95% intervals, every deliverable ends with `<!-- done -->`.

## 7. Novelty (PLIT, spot-checked in `plan/plit_work/nfl.txt` and `jev2.txt`)

- **Q1, PARTIAL:** reasoning gains by difficulty exist only at subset level (2509.13332, Chat Hard) or with difficulty built from judge
  errors (2609.26550). New: blind-rated and examinee-based difficulty crossed with checkability per item, tested as a router at matched
  savings on held-out benchmarks.
- **Q2, PARTIAL:** No Free Labels (2503.05061) Table 9 finds CoT flat with a reference for GPT-4o. 2611.00505 finds reference-guided
  non-reasoning judges match reasoning judges on JudgeBench **and on PPE best-of-16** (model-written GPT-5.6 references), so our PPE leg
  is expected to repeat it. New: the full 2 × 2 on the same thinking judges, a prose expert reference (FinanceBench), a length-matched
  placebo reference, and bits as well as accuracy.

<!-- done -->
