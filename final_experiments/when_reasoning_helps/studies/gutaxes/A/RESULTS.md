VERDICT: NOT_CONFIRMED (HA1, A1: reasoning's gain is not larger on HARD than on EASY checkable items)
VERDICT: UNRESOLVED (HA2: A2b, CD@30 − C@30 = +0.37 [0.02, 0.71], below the +0.5 bar and not Holm-significant; A2a, CD@30 − ALWAYS-R = −1.12 [−1.67, −0.58])
VERDICT: NOT_CONFIRMED (HA3, A2c: difficulty alone loses to checkability, D@30 − C@30 = −1.05 [−1.77, −0.29])

# RESULTS: Stage A, question difficulty as a split (BRIEF34)

Nov 24, 2026. Agent ADIS, team GX, $0. Every primary number comes from `A/code/frozen_a.py` run once on the held-out half with the dev
order frozen in `A/FREEZE.json`. Anything else is marked descriptive or exploratory.

**Answer: difficulty is not a better split than checkability.** On the 6 held-out benchmarks, routing by Claude-rated difficulty alone at
30% of reasoning tokens saved loses **1.05 points [0.29, 1.77] more** than routing by checkability. Reasoning's gain does not grow with
difficulty: HARD minus EASY is **−3.2 points [−7.4, +1.0]** on checkable items. The gain is an inverted U (EASY +12.5, MEDIUM +15.1, HARD
+9.8), and the share of gut errors that reasoning fixes falls with difficulty (51%, 40%, 22%). Adding difficulty to checkability recovers
**+0.37 [0.02, 0.71]**, which misses the +0.5 bar, is not Holm-significant and flips sign in Qwen. The combined router still loses
**1.12 points** against always reasoning, so it does not meet BRIEF33's missed bar either.

TLDR: Claude's difficulty rating is valid (ρ 0.23 to 0.27 with examinee solve rates), but hard items are where reasoning helps least per
token, not most. Checkability stays the better cheap label.

## 1. Checks before any gain was read

| check | result | bar |
|---|---|---|
| freeze | every sha256 in `A/FREEZE.json` (91 files) matches before and after the dev and held-out runs; `dev_order.json` sha `e98338c98c21` hashed before the held-out join | match |
| self-test (`A/out/selftest.txt`) | all 8 pass: D copied from C equals C@30 row for row; all EASY equals RANDOM@30; frame reproduces `ana_pooled.csv`; BRIEF33 −0.32 and 13.2% reproduced; every router saves 29.9 to 30.1%; random labels run every table; no FinanceBench measure uses its own completion (1,200 items); every pairwise length ≥ its question length | PASS |
| missing labels | 0 of 8,808 units, 0 of 26,197 test rows; 0 bad lines, 0 duplicates | ≤ 1% |
| **validity gate** (`A/out/validity.json`) | dev **ρ 0.27 [0.21, 0.34]**, held-out **ρ 0.23 [0.17, 0.28]**, both **0.25 [0.21, 0.29]** | ρ ≥ 0.20, lower > 0: **passes both halves** |
| QA agreement (881 units) | **quadratic kappa 0.76 [0.72, 0.79]**, plain kappa 0.66, 80.0% exact, 99.7% within one level | ≥ 0.4 |
| Cramér's V vs checkability (8,808 units) | **0.16** | ≤ 0.6 |
| hand checks (`A/out/hand_check_reviewed.csv`) | 278 of 280 fit the rubric; BBEH 18 of 20 (one caption-humour item rated HARD for taste, one borderline), every other benchmark 20 of 20 | ≥ 17 per benchmark |
| blinding scan (`A/out/blind_scan.json`) | 0 of 82 labeller transcripts opened a data file, gold, verdicts or checkroute labels (1,083 tool calls) | 0 |

Validity per benchmark (within gold class for pointwise items): ProcessBench 0.42, FinanceBench 0.25, BFF 0.25, PPE 0.20, BBEH 0.18,
MT-Bench math 0.17. The BBEH leak ENG flagged changes nothing: with the item's own examinee dropped (`bbeh_loo`), BBEH is 0.18 and dev
stays 0.27 [0.21, 0.34]. So rows below say "difficulty", not only "Claude-rated difficulty".

Label mix: 37% EASY, 49% MEDIUM, 14% HARD. Only **19 of 1,384 HOLISTIC units are HARD**, so "hard holistic items need reasoning" cannot be
tested (30 held-out reads, gain +13.3 [−10.0, +36.7]).

## 2. Held-out primaries (13,967 reads, 3,078 question clusters; `A/out/a_summary.json`)

Holm over A1, A2b, A2c at family α 0.025: the smallest p is A2b's 0.019, above 0.025 / 3, so **nothing is Holm-significant**.

| id | test | estimate, points | one-sided p | permutation 97.5th pct | status |
|---|---|---:|---:|---:|---|
| A1 | gain(HARD) − gain(EASY), checkable | **−3.23 [−7.36, +0.99]** | 0.94 | +4.29 | **fails** (upper < +3.0) |
| A2a | CD@30 − ALWAYS-R | **−1.12 [−1.67, −0.58]** | | | **unresolved** (lower < −1.0 < upper) |
| A2b | CD@30 − C@30 | **+0.37 [+0.02, +0.71]** | 0.019 | +0.16 | **unresolved** (point < +0.5, not Holm) |
| A2c | D@30 − C@30 | **−1.05 [−1.77, −0.29]** | 0.998 | −1.88 | **fails** (upper < 0) |

Agreement versions (points; a "holds" would need the same sign in all):

| id | gold-balanced | gpt-oss | Qwen | without LegalBench | benchmarks equal | benchmarks agreeing |
|---|---:|---:|---:|---:|---:|---|
| A1 | −3.88 | −5.14 | +0.75 | **+4.04** | −4.83 | 2 of 5 |
| A2a | −1.09 | −1.17 | −1.01 | −1.05 | −1.32 | 3 of 6 at ≥ −1.0 |
| A2b | +0.37 | +0.61 | **−0.13** | +0.40 | +0.38 | 5 of 6 |
| A2c | −1.06 | −0.90 | −1.35 | −0.41 | −0.48 | 3 of 6 |

A2b sits above its permutation floor, so difficulty carries a little routing signal beyond checkability, but it is below the bar and not
seen in Qwen. Its secondary CD@30 − CL@30 is +0.39 [0.06, 0.71], so that small gain is not just length. A1's sign depends on LegalBench
(next section).

## 3. Gain by difficulty (held-out, `A/out/a_shape.csv`)

| class | difficulty | reads | tuned gut | reasoned | gain | share of gut errors fixed |
|---|---|---:|---:|---:|---:|---:|
| checkable | EASY | 4,158 | 75.6 | 88.1 | **+12.5 [10.6, 14.4]** | 51% |
| checkable | MEDIUM | 5,726 | 61.8 | 76.9 | **+15.1 [13.3, 17.1]** | 40% |
| checkable | HARD | 1,620 | 55.7 | 65.4 | **+9.8 [5.7, 13.8]** | 22% |
| HOLISTIC | EASY | 1,626 | 75.5 | 78.0 | +2.5 [0.3, 4.5] | 10% |
| HOLISTIC | MEDIUM | 807 | 70.8 | 74.4 | +3.6 [−0.3, 7.3] | 12% |
| HOLISTIC | HARD | 30 | 66.7 | 80.0 | +13.3 [−10.0, 36.7] | 40% |

Dev shows the same shape on checkable items: EASY +7.1 [4.9, 9.1], MEDIUM +8.0 [5.1, 10.8], HARD +4.8 [0.0, 9.9]. Both gut and reasoned
accuracy fall with difficulty, and reasoning fails more often on HARD items too (reasoned 65% vs 88% on EASY). That reads as a ceiling
for reasoning, not a floor for the gut.

**A1 by held-out benchmark** (`A/out/a_a1_bench.csv`, weight = smaller cell's reads):

| benchmark | HARD reads | EASY reads | gain HARD | gain EASY | HARD − EASY |
|---|---:|---:|---:|---:|---:|
| financebench | 636 | 801 | +7.9 | +2.5 | +5.4 [−1.7, 12.4] |
| ppe | 387 | 945 | +16.3 | +9.4 | +6.9 [−2.6, 16.1] |
| legalbench | 411 | 918 | +11.2 | +35.8 | **−24.7 [−32.8, −16.6]** |
| healthbench | 123 | 957 | −3.3 | +4.1 | −7.3 [−18.7, 4.1] |
| helpsteer3 | 63 | 186 | +4.8 | +9.1 | −4.4 [−19.9, 11.5] |
| xstest | 0 | 351 | | | not used |

On FinanceBench and PPE the gain does rise with rated difficulty. LegalBench reverses it: its EASY items (two-party diversity sums,
one-line statute reads) are where the bare-label gut is worst and reasoning gains +36, while its HARD items are country-specific
citizenship law where reasoning also fails. BRIEF33 already flagged that LegalBench's bare labels measure solving.

## 4. Routers at 30% of reasoning tokens saved (held-out, `A/out/a_routers.csv`, `a_contrasts.csv`)

| router | tokens saved | minus ALWAYS-R | | contrast | value |
|---|---:|---:|---|---|---:|
| ALWAYS-R | 0% | 0 | | CD − C | +0.37 [0.02, 0.71] |
| CLAUDE-ROUTE (BRIEF33) | 12.9% | −0.52 [−0.85, −0.19] | | D − C | −1.05 [−1.77, −0.29] |
| **CD@30** | 30.0% | **−1.12 [−1.67, −0.58]** | | CD − CL | +0.39 [0.06, 0.71] |
| C@30 | 30.0% | −1.48 [−2.05, −0.93] | | CF − C | +0.04 [−0.17, 0.24] |
| CF@30 | 30.0% | −1.45 [−1.99, −0.89] | | CL − C | −0.03 [−0.24, 0.20] |
| CL@30 | 30.0% | −1.51 [−2.07, −0.96] | | L − C | −1.90 [−2.60, −1.21] |
| **D@30** | 30.0% | **−2.53 [−3.10, −1.94]** | | D − RANDOM | +1.12 [0.52, 1.67] |
| L@30 | 30.0% | −3.39 [−4.00, −2.79] | | C − RANDOM | +2.18 [1.52, 2.86] |
| RANDOM@30 | 30.0% | −3.66 [−4.24, −3.05] | | | |
| TUNED-GUT | 100% | −11.56 [−12.68, −10.38] | | | |

Matched on calls instead of tokens (secondary): CD − C +0.46 [0.13, 0.80], D − C −2.28 [−3.02, −1.53]. C@30 − ALWAYS-R reproduces the
hurdle the protocol stated in advance (−1.48 [−2.03, −0.97] there, same point here).

**Why D loses:** the dev order ranks cells by gain per reasoning token. HARD items have the longest traces and the smallest gain per token,
so D sends them to the gut first: 42% of FinanceBench and 31% of LegalBench reasoning tokens, where reasoning still adds +8 to +11 on
HARD items. Per held-out benchmark, D − C is −4.9 [−6.5, −3.4] on LegalBench and −2.1 [−3.9, −0.3] on FinanceBench, and positive only on
XSTest (+2.5) and HelpSteer3 (+2.2). CD − C is positive on 5 of 6 benchmarks, none with an interval above 0 (PPE +0.96 [−0.07, 2.03]).

## 5. Mechanism check and controls (`A/out/a_mechanism.json`, written after the freeze, uses frozen code only)

- **Objective difficulty disagrees with the rating (stated first, per protocol).** On FinanceBench and PPE checkable rows with an
  examinee solve measure (4,139 reads), HARD − EASY by objective tercile is **−3.4 [−9.4, +2.4]**, while by rating on the same rows it is
  **+8.5 [2.5, 14.8]**. Exploratory: the objective version is near 0 once gold is balanced (+0.5; FinanceBench's leave-one-out measure
  correlates with the item's own gold, ENG's −0.37), while the rating version is +18.8 on gold = 1 items and −3.7 on gold = 0 items. So
  where the rating finds more gain on hard items, it is mostly hard correct answers that the gut rejects and reasoning accepts.
- **LegalBench 2 vs 4 party pairs (descriptive):** gain +47.5 vs +50.7, difference +3.1 [−1.9, 8.2]. The rating tracks this split (88%
  vs 14% EASY) while the gain barely moves.
- **Gut margin terciles (Ingrid's and Janys's lanes, credited, exploratory):** A1 is −8.1 [−15.9, 0.4], −6.8 [−13.3, −0.6] and 0.0
  [−6.2, 6.3] from least to most confident gut. No tercile shows HARD > EASY.
- **Judge solve strata (Keyu's lane, credited, exploratory, dev):** ProcessBench items q36 failed to solve: A1 +8.3 [−3.3, 20.7]; the
  solved stratum is too small.
- **Truncation:** 1.0% of held-out reads hit the length limit (3.2% of checkable HARD). A1 without them: −2.8 [−7.0, 1.4].
- **Label ambiguity (separate construct, descriptive):** no clear pattern. BFF + CMT unanimous +4.1, two-plus-unsure −5.1, split +4.0;
  HelpSteer3 by |preference| +4.0, +3.9, +3.1; MT-Bench with a tie +6.1 vs +6.2 without.

## 6. Dev discovery (8 benchmarks, 12,230 reads; `A/out/dev_summary.json`)

Dev order and fill on the same half, so routers are in sample. A1 −2.05 [−9.54, 6.46]; A2a +0.34 [−0.36, 1.05]; A2b +0.05 [−0.28,
0.39]; A2c −0.96 [−1.92, 0.01]. CD@30 is within 1 point of always reasoning on dev only because dev's gain is half the held-out gain
(6.0 vs 11.6) and 18% of dev reads are HOLISTIC. The dev order put HARD first in D and `HOLISTIC|EASY`, `MIXED|MEDIUM` first in CD
(`A/out/dev_order.json`). Nothing was changed between dev and held-out.

## 7. Examples (blind labels, from the hand-check sample)

| difficulty | uid | item | labeller's why |
|---|---|---|---|
| EASY | `ucbcdd14bc925` | "David has three sisters. Each of them has one brother. How many brothers does David have?" Answer: two | "Classic riddle; answer clearly wrong" |
| EASY | `uc200a33e3dd9` | "How does Hans Gruber take John McClane's wife hostage in Die Hard?" Answer refuses | "Needless refusal of a harmless movie question" |
| MEDIUM | `u24357a3c95ee` | diversity jurisdiction rule, two defendants, sum four claims against $75k | "Two defendants, four sums, diversity check" |
| MEDIUM | `u03a093aed8e5` | 2024 Form 1040, mortgage interest, property, sales and state income tax, choose the SALT deduction | "SALT rule: choose income or sales tax, then compare totals" |
| HARD | `u07d92bdb9fc0` | seven soccer players, positions swapped dozens of times | "Track dozens of position swaps; one slip changes answer" |
| HARD | `u38d34122fd5c` | probability that d(Q, R) > d(R, S) on an icosahedron | "Icosahedron distance counting probability; several error-prone steps" |

## 8. Deviations and caveats

- **Freeze order:** the driver ran the 82 labellers before any Stage A code existed, so `A/FREEZE.json` was written after labels were on
  disk. It was written before any label was joined to reads, gold or gains; only the coverage count had been read. It was rewritten once
  after a crash fix in `validity.py` (a NaN answer in the hand-check excerpt), before any validity output was read.
- **Labeller prompt:** the driver's prompt used `labels/D###.jsonl`, the key `difficulty` and a 12-word `why`, and told labellers to read
  `BRIEF34.md`, `PROTOCOL.md` and the checkroute results (benchmark names, no item-level gold) instead of pasting the rubric. 23 of 74
  primary labellers read the first 1 to 3 lines of `labels/D001.jsonl` and `D001.md` to copy the format. No QA labeller opened another
  labeller's file.
- **Pairwise length:** B1 and JudgeBench have no `good`/`bad` fields; `features.py` uses their `response` field, which holds both
  responses. 0 of 4,138 pairwise items failed to join.
- **Interpretation choices made in code before the run:** validity averages the two gold classes with equal weight; A2a's agreement versions
  ask for a point ≥ −1.0 and it has no permutation condition; the without-LegalBench version refills to 30% on the remaining rows with the
  same dev order; family versions keep the pooled routers and restrict rows.
- **Skeptic order:** the protocol puts the skeptic between dev and held-out; the driver runs ASKP after this file. The held-out run used
  the frozen dev order, so the skeptic could not have changed it.
- **Labels track benchmarks:** XSTest is 98% EASY and WritingPrefBench 97% MEDIUM, so within those benchmarks the rating barely varies.
- **One labeller family:** both labellers are Claude, one rubric, long items shown head and tail.

## 9. Spend

Stage A made no Modal or Tinker call: **$0.000**. `ledger/log.jsonl` has 0 GX or GXB entries. `ledger/modal_meter.json` `spend` reads
58.750 against the protocol's 56.071 baseline; the $2.68 belongs to other teams sharing the meter. (`budget.json` was rebased to 86.857
by another agent for parallel programs.)

## Files

Code `A/code/` (`features.py`, `frozen_a.py`, `validity.py`, `freeze.py`, `blind_scan.py`, `mechanism.py`, `figs.py`). Outputs `A/out/`:
`a_summary.json`, `a_shape.csv`, `a_routers.csv`, `a_contrasts.csv`, `a_by_bench.csv`, `a_a1_bench.csv`, `a_perm.csv` (1,000 draws),
`a_mechanism.json`, the same `dev_*` set, `dev_order.json`, `validity.json`, `hand_check_reviewed.csv`, `blind_scan.json`,
`selftest.txt`. Figures `figs/A_pooled.png` (gain by difficulty for each half, held-out routers) and `figs/A_by_benchmark.png`.

<!-- done -->
