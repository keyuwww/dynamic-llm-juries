# PSTA: design and statistics for BRIEF34

Nov 24, 2026. $0. Power comes from `plan/psta_work/power.py` and `powerB.py` (BRIEF33 frame, placebo labels).

TLDR: Stage A detects a hard minus easy gap of about 5.7 points on held-out checkable items, about 7 on holistic. Stage B is powered for the reference interaction. "Gut is enough" at −1.0 needs about 12,000 held-out reads, so the bar is −2.0.

## Shared rules

- **Estimator:** BRIEF33 `frame()`, `K.boot` over `qcluster`, B = 2,000, seed 0. Gain = reasoned − tuned gut.
- **Within benchmark:** gains run from −0.7 to +30 by benchmark, so a label tracking benchmarks repeats BRIEF33. Primary contrasts average per-benchmark contrasts, weighted by the smaller cell's reads (benchmarks with 50+ reads in both cells).
- **Families (R4):** gpt-oss and Qwen must agree in sign.
- **Gold balance:** raters see pointwise answers, so "hard" may track wrong answers. Each primary is also the mean of its gold = 1 and gold = 0 versions, and must keep its sign.

## Stage A: difficulty, saved reads

**Split by benchmark.** Pairs matched on holistic share; `sha256("BRIEF34:A:<a>|<b>")` mod 2 picks dev. MT-Bench and `mtbench_math_verdicts` share clusters, so they stay together. JudgeBench goes to the smaller half.

| half | benchmarks | test reads |
|---|---|---:|
| dev | writingprefbench, helpsteer3, ppe, bbeh, bff, processbench, judgebench | 10,560 |
| held-out | xstest, rewardbench2, mtbench, mtbench_math_verdicts, healthbench, financebench, legalbench | 15,637 (2,924 holistic) |

One blind Claude pass rates all units. The held-out join runs once, after the dev policy is frozen. Sensitivity: drop LegalBench.

**Matched savings.** BRIEF33's policies saved 13% and 39%, so they could not be ranked. Here each saves exactly 30%:
- **Partitions:** checkability C, difficulty D, and CD (9 cells).
- **Order:** cells go to the tuned gut by dev gain, lowest first. The last cell fills by `sha256("BRIEF34:fill:<uid>")`.

**Primaries** (Holm over 4, α 0.05):

| test | question | passes if |
|---|---|---|
| A1 | More gain on hard checkable items? | gain(HARD) − gain(EASY) ≥ +3, lower bound > 0 |
| A2a | Combined router accurate enough? | CD@30 − ALWAYS-R, lower bound ≥ −1.0 |
| A2b | Adding difficulty beats checkability? | CD@30 − C@30, lower bound > 0 |
| A2c | Difficulty alone beats checkability? | D@30 − C@30, lower bound > 0 |

**Power** (held-out, equal cells):
- **A1:** half-width 3.5, MDE about 5.7 under Holm. A skewed rating (15% HARD) widens it.
- **Holistic A1:** MDE about 7, secondary. "Hard holistic items need reasoning" is likely unresolvable.
- **A2b, A2c:** paired, MDE about 1 point (BRIEF33 CLAUDE − TOPIC half-width 0.55).

**Controls:**
- **Permutation (R5, R6):** labels permuted within benchmark × checkability, 1,000 times. A1 and A2b must beat the 97.5th percentile.
- **Length (R7):** CD must beat C × within-benchmark length terciles.
- **Truncation:** report the `finish == length` share, rerun A1 without it.
- **Agreement:** second rater on the 881 QA units. Quadratic kappa below 0.4 is stated first.
- **|g|:** Ingrid's and Janys's lane, exploratory control only.

**Objective difficulty (analysis only):** leave-one-out cross-examinee accuracy (bff, financebench, mtbench_math, split by gold), ProcessBench source order, MATH levels, BBEH tasks. Validity bar: within-benchmark Spearman ρ ≥ 0.2, lower bound > 0. Else call it "Claude-rated difficulty".

## Stage B: reference ablation, Modal

**Prior.** BRIEF20 (`gutnext/final/VERDICT.md`) found, post hoc with one judge, that a reference absorbs reasoning on BFF and CMT. These origin sets are dev and replication only. Confirmation uses fresh sets: PPE (math, mmlupro, gpqa, mbpp, ifeval), ProcessBench, JudgeBench, RewardBench 2 (Math, Factuality).

**Design:**
- **Cells:** per item × judge, G0, R0, G1, R1 (gut or reasoned, without or with the reference). The reference prompt adds one block.
- **Thresholds:** per judge × subset × arm, on dev questions.
- **Split by item:** `sha256("BRIEF34:B:<qcluster>")` mod 3 = 0 is dev; the rest is held-out, stratified by benchmark × checkability.

**Primaries** (both must pass, no correction):

| test | question | passes if |
|---|---|---|
| B1 | Reference absorbs reasoning's gain? | checkable I = gain0 − gain1 ≥ +3, lower bound > 0 |
| B2 | Gut enough with a reference? | G1 − R1, lower bound ≥ −2.0 |

**Power:**
- **B1:** about 2,900 fresh held-out reads, half-width 3.4, MDE about 7. Prior gains there are 17 to 18, so it is powered.
- **B2:** at 15% reference discordance, the lower bound at a true 0 is about −1.8. The pilot measures discordance; the PI sets n.

**Ceiling:** ProcessBench is already at 96.7 reasoned. Also report I on the logit scale. A sign change is a caveat.

**Holistic:** few holistic items have references. Descriptive below 1,000 held-out reads. Difficulty × reference is exploratory.

**Placebo (R6):** a mismatched, length-matched reference from another question in the same subset. Gut on all held-out items, reasoned on a hashed third. G1 − G0 must beat the placebo's effect.

**Noise and drift:**
- **Floor (R5):** same-session duplicate G1 and R1 on a hashed 10%. I must exceed twice the floor.
- **Drift:** rerun G0 and R0 on a hashed 15% of reused reads. Beyond ±2 points, or an interval excluding 0, means a full rerun of that arm.

**Pilot gate:** 100 dev items per family, parse rate ≥ 97%, G1 − G0 ≥ +3 on checkable items.

**Framing:** Stage B is "what the reference changes", kept apart from Stage A.

<!-- done -->
