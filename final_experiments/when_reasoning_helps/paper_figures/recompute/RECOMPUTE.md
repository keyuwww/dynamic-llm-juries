# RECOMPUTE: random routing at 13%, the three-way split, and figure CSVs (BRIEF47)

Nov 30, 2026. Agent RCMP, team IP. $0: saved data only, no model call. Code `recompute.py`, log `recompute.log`. Every number below
comes from that one script, run from `interp_oct17` with `../.venv/bin/python -W ignore ../paper/v2/recompute/recompute.py`
(about 45 s).

TLDR:
1. **Claude-label routing beats random routing at the same 13% savings, by a little.** +0.29 points [0.09, 0.49] against random
   skipping matched within each benchmark and judge, +0.86 [0.60, 1.10] against random skipping everywhere. At Claude's accuracy, a
   random router saves only 3.6% [1.1, 6.3] of reasoning tokens. **Post hoc.**
2. **The gain sits on REASONING items alone.** +13.4 [12.1, 14.7] on REASONING, +1.6 [−0.3, 3.6] on MIXED, +1.8 [0.5, 3.2] on HOLISTIC
   (26,197 reads). Fresh sets repeat it: +15.9 [12.7, 19.3], +0.8 [−5.4, 7.0], −0.2 [−4.1, 3.8]. MIXED behaves like HOLISTIC pooled,
   but sits between the two within benchmarks. **Post hoc**, except one protocol-covered version (below).
3. **Four figure CSVs are ready,** each row tagged frozen or post hoc.

## Checks before any new number

`unit_tests()` reproduces frozen outputs from the same row-level data. **19 of 19 pass** (`recompute.log`):
- **BRIEF33 (`checkroute/data/ana_*`):** pooled gains +1.80, +10.51, +1.55, CLAUDE − ALWAYS −0.32 [−0.58, −0.09], tokens saved 13.23%
  [11.90, 14.64], and all 36 per-benchmark gains in `ana_by_bench.csv`.
- **Track R (`freshroute/R/out/ana_*`):** my random router equals Track R's frozen `p_rand` on all 1,770 rows, and CLAUDE − RANDOM is
  +0.89 [0.12, 1.67] as frozen. Pooled and all 16 per-benchmark gains match.
- **C1 (`promote/C1/CONF.md`):** medium − tuned gut +18.11 [13.66, 22.54] on CHECK, +1.56 [−3.11, 5.64] on HOL.
- **C3 (`promote/C3/out/results.json`):** frontier gain +14.29, 0.00, −2.02 by class, CHECK − HOL +14.29 [3.07, 25.99].
- **Synthetic limits:** a router that skips nothing gives p = 0 everywhere, and one that skips everything gives p = 1.

Conventions are the frozen ones: 95% question-cluster bootstrap (`K.boot`, B = 2,000, seed 0), class contrasts by `K.contrast`, token
shares by `K.ratio`. Gain is reasoned minus tuned gut (30 labels per judge and subset), unless the row says the gut is untuned.

**Independent cross-check:** CTX2's `split_sens.txt` and `c1_contrast.txt` in this folder were written separately and agree: REASONING
alone +13.4 [12.1, 14.7], REASONING − HOLISTIC +11.6, C1 CHECK − HOL +16.6 [10.3, 22.5].

## 1. Random routing at Claude's 13% savings (post hoc)

**Status:** post hoc. BRIEF33's protocol has no random baseline. The RANDOM-CELL definition is frozen in Track R's protocol
(`freshroute/R/PROTOCOL.md`), but here it is applied after the fact to BRIEF33's data.

**Routers,** all scored on BRIEF33's 26,197 test reads (`r1_random_routing.csv`):
- **RANDOM-CELL:** in each source × judge × benchmark cell, the tuned gut with probability p and the reasoned verdict otherwise, where
  p is the share of that cell's reasoning tokens CLAUDE-ROUTE saves. It is an expected value, as in Track R. It matches Claude's
  savings cell by cell, so it already knows which benchmarks Claude mostly skips. CLAUDE − RANDOM-CELL therefore measures what the labels
  add within a benchmark.
- **RANDOM-GLOBAL:** one p = 13.23% on every read. It knows nothing, so CLAUDE − RANDOM-GLOBAL is the labels' whole value.

| set | ALWAYS-R | CLAUDE-ROUTE | RANDOM-CELL | RANDOM-GLOBAL | CLAUDE − RANDOM-CELL | CLAUDE − RANDOM-GLOBAL | tokens saved |
|---|---:|---:|---:|---:|---:|---:|---:|
| **pooled** (26,197) | 79.93 | 79.60 | 79.31 | 78.75 | **+0.29 [0.09, 0.49]** | **+0.86 [0.60, 1.10]** | 13.2% |
| TOPIC-failed 8 (18,047) | 79.77 | 79.22 | 78.92 | 78.34 | +0.30 [0.05, 0.55] | +0.87 [0.58, 1.17] | 13.5% |

- **Against always reasoning:** CLAUDE −0.32 [−0.58, −0.09], RANDOM-CELL −0.62 [−0.81, −0.43], RANDOM-GLOBAL −1.18 [−1.32, −1.06].
- **Matched accuracy:** a uniform random router that reaches Claude's 79.60 saves **3.6% [1.1, 6.3]** of reasoning tokens, against
  Claude's 13.2% (Track R's `random_at_matched_acc`, unchanged).
- **Split of the +0.86:** about a third (+0.29) comes from sorting items within a benchmark and judge. The other two thirds come from
  putting the skips on the right benchmarks. This is a split of point estimates, with no interval.
- **A realized random router, not just its expected value** (`r1_random_sampled.json`): 1,000 draws of a per-read coin with the cell's
  p. CLAUDE − RANDOM is +0.29 on average, between +0.14 and +0.44 in 95% of draws, and positive in 1,000 of 1,000. Tokens saved
  12.8% to 13.7%. This is randomization spread only. The bootstrap interval above covers sampling.
- **By benchmark, against RANDOM-CELL:** the lower bound is above 0 only on RewardBench 2 (+1.50 [0.65, 2.38]), XSTest
  (+0.91 [0.07, 1.82]) and MT-Bench math (+0.15 [0.08, 0.22]). It is negative, with intervals over 0, on HelpSteer3 (−0.97) and
  WritingPrefBench (−0.68). These are the two benchmarks where BRIEF33 found the labels do not separate the gain. Benchmarks with no
  HOLISTIC item give 0 by construction.
- **The auditor's version differs** (`checkroute/audit_work/extra.json`): it matched item counts per benchmark, not tokens. That saved
  15.5% and gave +0.46, with a draw range only and no sampling interval. The token-matched number above is the one to print.

**What it means:** the labels carry real routing signal, but it is small. They roughly triple the savings of chance at equal
accuracy (13.2% vs 3.6%). Most of their edge over chance is knowing which benchmarks are holistic. That fits Track R, where
Claude saved no more than the benchmarks' own metadata.

**Suggested line (post hoc):** "At the same 13\% of reasoning tokens, routing by the labels beats random skipping by +0.3 points [0.1,
0.5] within each benchmark, and by +0.9 [0.6, 1.1] overall."

## 2. REASONING alone vs MIXED vs HOLISTIC (post hoc)

**Status:**
- **Post hoc:** REASONING alone, the three pairwise contrasts and the within-benchmark contrasts. Both frozen analyses (BRIEF33 and
  Track R) pool MIXED into REASONING and report MIXED alone only as a secondary row.
- **Frozen outputs, recomputed:** the MIXED alone and REASONING + MIXED rows.
- **Protocol-covered version:** BRIEF34 Stage A's shape table keeps the three classes apart on the held-out half of 6 benchmarks
  (`gutaxes/A/out/a_shape.csv`): REASONING **+16.5 [14.8, 18.3]**, MIXED +4.9 [2.6, 7.0], HOLISTIC +3.0 [1.1, 4.9] (8,438, 3,066 and
  2,463 reads). If the paper needs a REASONING-alone number with protocol cover, this is it.

**Pooled** (`r2_three_way.csv`, accuracy and gain in points):

| set | class | reads | items | tuned gut | reasoned | gain |
|---|---|---:|---:|---:|---:|---:|
| saved, 14 benchmarks | REASONING | 16,252 | 5,168 | 69.4 | 82.8 | **+13.4 [12.1, 14.7]** |
| | MIXED | 5,232 | 1,700 | 73.3 | 74.8 | +1.6 [−0.3, 3.6] |
| | HOLISTIC | 4,713 | 1,567 | 73.9 | 75.7 | +1.8 [0.5, 3.2] |
| | REASONING + MIXED (frozen) | 21,484 | 6,868 | 70.4 | 80.9 | +10.5 [9.4, 11.7] |
| fresh, 6 benchmarks (Track R) | REASONING | 973 | 575 | 69.3 | 85.2 | **+15.9 [12.7, 19.3]** |
| | MIXED | 264 | 163 | 79.2 | 79.9 | +0.8 [−5.4, 7.0] |
| | HOLISTIC | 533 | 312 | 66.2 | 66.0 | −0.2 [−4.1, 3.8] |

**Contrasts of the gain:**

| set | REASONING − HOLISTIC | REASONING − MIXED | MIXED − HOLISTIC |
|---|---:|---:|---:|
| saved, pooled | **+11.6 [9.8, 13.4]** | +11.9 [9.6, 14.2] | −0.3 [−2.5, 2.1] |
| saved, within benchmark | **+7.7 [4.9, 10.4]** (6 benchmarks) | +7.7 [5.0, 10.3] (8) | +2.7 [−0.4, 5.8] (7) |
| fresh, pooled | **+16.1 [10.9, 21.3]** | +15.2 [7.8, 22.3] | +1.0 [−6.2, 8.8] |
| fresh, within benchmark | +23.5 [10.7, 36.1] (RM-Bench only) | +30.8 [19.4, 43.4] (RM-Bench only) | −7.3 [−19.4, 4.1] (RM-Bench only) |

- **Within benchmark** (`r2_within_bench.csv`): a row-weighted mean of per-benchmark differences over the benchmarks with at least 50
  items in each class, from one cluster bootstrap. Lowering the floor to 20 items changes no saved row. On fresh data it adds FELM:
  REASONING − HOLISTIC is +20.9 [12.9, 29.1] on 2 benchmarks.
- **Not just LegalBench:** without it, REASONING alone gains +9.9 [8.4, 11.4] and REASONING − HOLISTIC is +8.1 [6.0, 10.1].
- **MIXED depends on BFF.** Its 488 BFF reads gain −19.5 [−28.1, −10.5]. Every judge loses there (−11.5 to −27.0 points on 122 reads
  each), so this is a BFF effect, not a Nemotron one.
  - **Without BFF:** MIXED gains +3.7 [2.0, 5.4], and MIXED − HOLISTIC is +1.8 [−0.4, 4.1].
  - **Stage A agrees:** its held-out half has no BFF, and there MIXED (+4.9) sits above HOLISTIC (+3.0).
  - So "MIXED behaves like HOLISTIC" holds pooled, not robustly. The safe wording is that MIXED gains far less than REASONING.
- **Every judge separates REASONING from HOLISTIC.**
  - **Saved:** oss20 +12.8 [10.1, 15.4], oss120 +15.1 [12.5, 17.7], q36 +8.2 [5.8, 10.5], Nemotron +4.7 [−0.1, 9.2] (12 HOLISTIC reads
    only).
  - **Fresh:** oss20 +21.2 [13.7, 28.6], oss120 +12.0 [5.1, 18.7], gpt-5.4-mini +14.1 [4.3, 24.3].
  - **MIXED − HOLISTIC changes sign across judges:** q36 −4.2 [−7.0, −1.3], gpt-oss about +2.5 with intervals over 0.

**What it means for the paper:**
- "Checkable" in BRIEF33's headline means "not holistic": REASONING + MIXED, +10.5. A "math, code, rules" claim should use REASONING
  alone: +13.4 on the saved benchmarks (post hoc), or +16.5 on Stage A's held-out half (protocol-covered).
- The split is not just benchmark identity. Within benchmark, REASONING − HOLISTIC is still +7.7 [4.9, 10.4] (post hoc). The auditor
  got +5.6 [3.2, 8.4] with MIXED folded in.
- **Label caveat:** MIXED is the least reliable class. Three-way κ is 0.80 (saved) and 0.859 (fresh), against 0.83 and 0.875 two-way,
  and the disagreements involve MIXED in 88 of 92 cases (saved) and 8 of 8 (fresh).

## 3. Figure-ready CSVs

Each CSV has `gain`, `lo`, `hi` (or `point`, `lo`, `hi`) in points, plus `n_rows`, a `labels` or `gut` column where it matters, and a
`status` column.

| file | likely figure | rows | contents | status |
|---|---|---:|---|---|
| `fig_gain_by_bench_class.csv` | per-benchmark gain by class | 89 | **Panels:** saved 14 (Claude labels, 4 classes), fresh Track R (Claude labels), C1 fresh gpt-oss (metadata classes), C3 frontier (metadata) | **Frozen output, recomputed:** saved and Track R HOLISTIC, MIXED and REASONING + MIXED. **Post hoc:** REASONING alone, and every C1 and C3 benchmark × class cell |
| `fig_replications.csv` | saved vs fresh vs frontier, pooled by class | 50 | **Rows:** panel × judge × class, plus CHECK − HOL for C1 and C3 | **Frozen:** saved pooled 2-way and MIXED, Track R pooled and per-judge 2-way, C1 pooled CHECK and HOL, all C3 rows. **Post hoc:** the rest, including C1 CHECK − HOL +16.6 [10.3, 22.5] |
| `fig_difficulty_by_class.csv` | difficulty by class | 48 | Stage A held-out half: tuned gut, reasoned and gain for EASY, MEDIUM, HARD and ALL × HOLISTIC, MIXED, REASONING and CHECKABLE, plus the share of gut errors fixed | **Frozen output** (BRIEF34 `a_shape.csv`), reformatted only |
| `fig_reference.csv` | with and without the reference | 80 | Stage B: G0, R0, G1, R1, gain0, gain1, A and G1 − R1, pooled and by family, benchmark, judge and checkability | **Frozen output** (BRIEF34 `b_conf_summary.json`), reformatted only |

**Also usable for a routing panel:** `r1_random_routing.csv`. It has, per set and benchmark:
- the accuracy of ALWAYS-R, CLAUDE, RANDOM-CELL, RANDOM-GLOBAL and the tuned gut
- every difference above
- tokens saved

**Notes for plotting:**
- **Which gut:** saved, C1 and the gpt-oss rows of Track R use the tuned gut. C3 and Track R's gpt-5.4-mini rows use the untuned gut
  (cut 0). Track R's pooled row mixes both. The caption must say so.
- **Classes:** C1 and C3 classes are benchmark metadata (CHECK, HOL, OTHER), not Claude labels.
- **C1 benchmark cells:** SciArena is all HOL and VerifyBench all CHECK, so only FELM and RM-Bench show two classes.
- **Thin cells:** BBEH, BFF and MT-Bench math have 20 or fewer HOLISTIC items. Grey these or drop them. Stage A HOLISTIC HARD has 30
  reads (10 items). Stage B has no HOLISTIC items, and MIXED there is 114 reads in 14 clusters.
- **Ingrid's §7.2 to §7.3** uses a tuned gut with 100 labels. Every gut here uses 30, so the two are not directly comparable.

## Caveats

- **Post hoc means exploratory.** Nothing in §1 or §2 (except the Stage A row) may be tagged confirmed in the paper.
- **RANDOM-CELL is not label-free.** It borrows Claude's skip rate per cell. RANDOM-GLOBAL is the label-free baseline.
- **`K.contrast`** resamples each class on its own, as the frozen code does. The within-benchmark rows use one joint bootstrap instead.
- **Fresh within-benchmark rows rest on RM-Bench alone** (FELM too at a 20-item floor). Treat them as descriptive.
- **Labels are Claude's,** blind to gold and verdicts. κ: 0.83 (saved) and 0.875 (fresh), two-way.
- **Robustrun** (X0 to X5, frontier judges X4) had not finished when this was run. None of its data is used here.

<!-- done -->
