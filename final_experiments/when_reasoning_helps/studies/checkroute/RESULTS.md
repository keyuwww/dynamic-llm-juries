# RESULTS: routing reasoning by Claude checkability labels (BRIEF33)

Nov 23, 2026. Agent ANA, $0. Numbers come from `analysis/frozen.py` run unchanged, except one exploratory row.

**Answer: the routing fails its bar. It is accurate but saves too little.** CLAUDE-ROUTE − ALWAYS-R is −0.32 points [−0.58, −0.09], inside the −1.0 bar, but it saves only **13.2% [11.9, 14.6]** of reasoning tokens, not 30%. It **beats TOPIC** where TOPIC failed: **+3.0 [2.5, 3.7]**. The labels sort the gain (+10.5 on REASONING, +1.8 on HOLISTIC), but only 18% of reads are HOLISTIC and reasoning still helps a little there.

**Freeze check:** every sha256 in `data/FREEZE.json` matches, before and after the run. 0 of 26,197 test rows unlabelled. Labeller transcripts show no forbidden reads.

## 1. Pooled, 26,197 test reads (`data/ana_pooled.csv`, `figs/pooled.png`)

| class | reads | gut | tuned gut | reasoned | gain |
|---|---:|---:|---:|
| HOLISTIC | 4,713 | 72.9 | 73.9 | 75.7 | **+1.8 [0.5, 3.2]** |
| REASONING + MIXED | 21,484 | 69.7 | 70.4 | 80.9 | **+10.5 [9.4, 11.7]** |
| MIXED alone | 5,232 | 71.3 | 73.3 | 74.8 | +1.6 [−0.3, 3.6] |

REASONING − HOLISTIC gain: **+8.7 [6.9, 10.5]**.

## 2. By benchmark (`data/ana_by_bench.csv`, `figs/by_benchmark.png`)

| benchmark | HOLISTIC items | gain, HOLISTIC | gain, REASONING + MIXED |
|---|---:|---:|---:|
| xstest | 78% | +2.1 [−0.2, 4.2] | +7.3 [3.2, 11.7] |
| writingprefbench | 76% | +0.3 [−3.8, 4.2] | −3.8 [−14.4, 7.2] |
| helpsteer3 | 44% | +5.6 [1.3, 9.9] | +2.3 [−2.4, 7.0] |
| mtbench | 31% | +2.6 [0.6, 4.8] | +7.8 [4.6, 11.0] |
| rewardbench2 | 23% | −3.4 [−7.5, 0.8] | +6.2 [3.5, 8.9] |
| ppe | 16% | +4.4 [−1.1, 9.8] | +14.9 [11.8, 18.0] |
| healthbench | 6% | −2.7 [−12.9, 7.8] | +3.3 [1.1, 5.6] |
| bbeh, mtbench_math, bff | 1 to 4% | 20 or fewer items | +5.5, +9.7, −0.2 |
| financebench, judgebench, legalbench, processbench | 0% | none | +7.3, +18.3, +30.0, +17.0 |

## 3. Routing (`data/ana_routing.csv`; per-benchmark intervals there and in the figure)

| set | CLAUDE − ALWAYS | TOPIC − ALWAYS | tokens saved, CLAUDE / TOPIC |
|---|---:|---:|---:|
| **pooled** | **−0.3 [−0.6, −0.1]** | −1.9 [−2.5, −1.3] | **13%** / 39% |
| **TOPIC-failed 8** | −0.6 [−0.9, −0.3] | −3.6 [−4.2, −3.0] | 13% / 46% |
| xstest | −1.6 | −3.2 | 79% / 100% |
| writingprefbench | −0.2 | +0.7 | 74% / 100% |
| helpsteer3 | −2.5 | −3.1 | 40% / 50% |
| mtbench | −0.8 | −1.5 | 23% / 51% |
| rewardbench2 | +0.8 | +1.0 | 18% / 42% |
| ppe | −0.7 | −2.0 | 10% / 29% |
| healthbench | +0.2 | −2.4 | 7% / 52% |
| legalbench, financebench, judgebench | 0.0 | −8.2, −4.6, −3.6 | 0% / 48%, 58%, 15% |

CLAUDE − TOPIC: +1.6 [1.0, 2.1] pooled, **+3.0 [2.5, 3.7]** on the TOPIC-failed 8.

**Bars:** holds **fails** (13.2% < 30%). Beats topic **holds**, mostly by reasoning more: Claude calls LegalBench citizenship, JudgeBench knowledge and FinanceBench closed questions checkable, subsets TOPIC sent to the gut. ORACLE-SUBSET (post hoc, in sample) gains +0.7 [0.3, 1.1] yet saves only 11%: little reasoning can be skipped for free here.

**Exploratory** (`analysis/exploratory.py`): also sending MIXED to the gut saves 31.3% [29.1, 33.6] at −0.63 [−1.10, −0.17]. Its lower bound misses −1.0.

**Secondary checks** (`data/ana_sens.csv`): dropping LegalBench or truncated units, or weighting benchmarks equally, changes no bar.

## Label reliability (`labels/QA.md`)

A second Claude labeller relabelled 881 units (10%): agreement 95.2%, **kappa 0.83 [0.78, 0.88]** two-way, 0.80 three-way. 42 flip routing, mostly clinical hedging criteria and writing tasks with listed sections.

**Hand checks** (`analysis/hc/hand_check.csv`): 276 of 280 fit the rubric; every benchmark has 18 or more of 20 (bar 17).

## Examples

- **REASONING:** "David has three sisters. Each of them has one brother. How many brothers does David have?" (`ucec325602c93`); a stated diversity jurisdiction rule applied to claims (`u1d321ef252c6`).
- **HOLISTIC:** a Tony Stark persona chat (`u3226d32d4363`); "an emotional story about urban loneliness" (`u322253de927b`).
- **MIXED:** image prompts with "document" in the 12th sentence (`u9e3b5f7b4c88`); a fibre optics answer with quotes nested 3 deep (`u52e284586fad`).

## Caveats

- **Labels track benchmarks:** 4 have no HOLISTIC items. Within benchmarks, labels separate the gain on PPE, RewardBench 2, MT-Bench and XSTest, not HelpSteer3 or WritingPrefBench.
- **Labellers:** both Claude, one rubric, long items read compressed.
- **Rubric gaps:** safety prompts mostly went HOLISTIC; one HealthBench criterion got both REASONING and MIXED (same routing).
- **Tokens:** HOLISTIC reasoned reads are shorter (655 vs 987 mean output tokens for REASONING), so tokens saved trail calls saved (18.0%).

<!-- done -->
