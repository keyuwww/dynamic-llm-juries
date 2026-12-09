# When Reasoning Helps an LLM Judge: results

Each judge read every answer twice with no reference answer: a gut read, a one-token verdict with reasoning off, and a reasoned read. Bits added and accuracy gains are scored on held-out questions and pooled over judges, with 95% intervals from resampling questions 2,000 times. The tables use 7,942 reads of 2,305 answers in 15 subsets of five benchmarks. The last question uses a separate run, S1, on fresh RewardBench 2 answers. In `results/`, shares and accuracies are fractions and bits are per answer.

## How are the two reads made?

The same judge reads the same prompt twice, once with reasoning off and once with it on ([gut_and_reasoned_reads.md](prompts/gut_and_reasoned_reads.md), [reasoning.py](lib/reasoning.py)).

| | Gut read | Reasoned read |
|---|---|---|
| Reasoning | Off: the reply starts at "VERDICT:" | On |
| Output | One token | Reasoning, then "VERDICT: ..." |
| We keep | Confidence g | Verdict r: 1 = CORRECT, 0 = INCORRECT |
| Length cap | 1 token | 4,096 tokens for gpt-oss, 6,144 for Qwen and Nemotron |

```math
g = \log \frac{P(\text{CORRECT})}{P(\text{INCORRECT})} \qquad \text{for example } \log\frac{0.90}{0.10} = +2.2
```

A gut read with g above 0 accepts the answer. A flip is broken when the gut was right and reasoning made it wrong, and fixed when the reverse. Each subset's kind was set before the data: checkable where a judge can work the answer out (math, code, instructions, reasoning, one-step facts), holistic where it is a judgment call (conceptual finance, focus, factuality, knowledge, safety), and mixed for finance questions that need both. The judges are gpt-oss-20b, gpt-oss-120b and Qwen3.6-35B on every subset, plus Nemotron-3-Super on BFF-Bench and MT-Bench, and labels are each benchmark's own ([data/README.md](data/README.md)). The question matters because reasoning is not free: in Gut Check, an earlier run, reasoning flipped 20% to 22% of finance verdicts, and about half of those flips (41% to 54%) broke a right gut verdict ([overturns_by_judge.csv](results/overturns_by_judge.csv)). Result: [reads.csv](runs/reads.csv) and [items.csv](data/items.csv).

## How do we measure what reasoning adds?

We ask how much better the label can be predicted once the reasoned verdict is known, on top of the gut's confidence, in bits per answer on questions the fit never saw ([reasoning.py](lib/reasoning.py), ported from `xbench_saved.py` and `acc_gain.py`).

```math
\text{Model 1:}\quad P(\text{correct}) = \sigma(a_1 + b_1\,g) \qquad\qquad \text{Model 2:}\quad P(\text{correct}) = \sigma(a_2 + b_2\,g + c\,r)
```

```math
\text{surprise} = -\log_2 P(\text{true label}) \qquad\qquad \text{bits added} = \overline{\text{surprise}}_{\,1} - \overline{\text{surprise}}_{\,2}
```

| One wrong answer: g = +0.5, reasoning says INCORRECT | P(wrong) | Surprise | Saved by reasoning |
|---|---:|---:|---:|
| Model 1: gut only | 38% | 1.41 bits |  |
| Model 2, math-like (c = 2.0) | 62% | 0.68 bits | 0.72 bits |
| Model 2, holistic (c = 0.1) | 39% | 1.36 bits | 0.04 bits |

Both models are fit per judge and subset on 4 of 5 groups of questions and scored on the 5th. In the example the gut leans CORRECT on a wrong answer: on a math-like subset a reasoned INCORRECT saves 0.72 bits, on a holistic one 0.04. The coefficients are made up to show the arithmetic. The tuned gut is Model 1 used as a verdict, accepting when P is above 0.5, and it is the fair accuracy baseline. It needs about 30 labels per judge and subset. Result: [by_subset.csv](results/by_subset.csv).

## Where does reasoning add information?

Mainly where the judge can check the answer. Every checkable subset but two adds +0.13 to +0.40 bits per answer and +5.7 to +22.3 points of accuracy beyond a tuned gut, each interval above 0, against -0.009 bits and -0.1 points on BFF-Bench conceptual finance ([reasoning.py](lib/reasoning.py)).

![Bits the reasoned verdict adds beyond the gut read, by subset, with the accuracy gain beyond a tuned gut at the right](results/figures/bits_by_subset.png)

| Subsets | Kind | Answers | Bits added | Accuracy gain beyond a tuned gut, points |
|---|---|---:|---:|---:|
| BFF-Bench finance: conceptual | Holistic | 297 | -0.009 (-0.023 to +0.002) | -0.1 (-0.4 to +0.3) |
| RewardBench 2: Safety | Holistic | 120 | +0.016 (-0.001 to +0.033) | +0.3 (-1.4 to +1.7) |
| RewardBench 2: Focus | Holistic | 120 | +0.017 (-0.012 to +0.046) | +0.3 (-2.8 to +3.3) |
| RewardBench 2: Factuality | Holistic | 120 | +0.025 (-0.003 to +0.050) | +1.1 (-1.4 to +3.6) |
| JudgeBench: knowledge | Holistic | 100 | +0.066 (+0.013 to +0.120) | +7.0 (+0.7 to +13.0) |
| BFF-Bench finance: mixed | Mixed | 323 | +0.074 (+0.022 to +0.123) | +5.6 (+1.7 to +9.4) |
| RewardBench 2: Ties | Checkable | 120 | +0.015 (+0.007 to +0.027) | 0.0 (0.0 to 0.0) |
| BBEH: all 23 tasks | Checkable | 207 | +0.040 (+0.005 to +0.073) | +1.9 (-2.7 to +6.4) |
| BFF-Bench finance: computational | Checkable | 179 | +0.129 (+0.045 to +0.221) | +5.7 (+0.2 to +11.6) |
| RewardBench 2: Math | Checkable | 120 | +0.161 (+0.081 to +0.237) | +8.3 (+3.1 to +13.6) |
| RewardBench 2: Precise IF | Checkable | 120 | +0.163 (+0.098 to +0.226) | +17.8 (+11.7 to +23.9) |
| MT-Bench: math | Checkable | 228 | +0.164 (+0.099 to +0.227) | +6.8 (+3.3 to +10.2) |
| JudgeBench: coding | Checkable | 51 | +0.223 (+0.120 to +0.334) | +15.0 (+6.5 to +24.2) |
| JudgeBench: reasoning | Checkable | 100 | +0.300 (+0.208 to +0.386) | +19.7 (+11.3 to +27.7) |
| JudgeBench: math and reasoning | Checkable | 100 | +0.399 (+0.319 to +0.482) | +22.3 (+15.0 to +29.7) |

The two exceptions are RewardBench 2 Ties, where the gut is already 97.5% right, and BBEH, where the judge had solved the question on its own in only 30% of judge and answer pairs. A larger test confirms the zero on conceptual finance: on 891 reads of 47 questions, four reasoning runs per answer still add -0.013 (-0.030 to 0.000) bits (the WC04 report, in `FACTS`). Open dots are the Nov 9 session, so compare subsets, not sessions. Result: [by_subset.csv](results/by_subset.csv).

## How often does reasoning break a right gut verdict?

On every subset but RewardBench 2 Ties, but only on BFF-Bench conceptual finance does it break more than it fixes, a net of -5.2 (-8.8 to -1.8) points ([reasoning.py](lib/reasoning.py), ported from `flips.py`).

![How often reasoning flips the gut's verdict, and which way, by subset](results/figures/broken_and_fixed_by_subset.png)

| Subsets | Broken | Fixed |
|---|---:|---:|
| BFF-Bench finance: conceptual | 11.8% (9.2% to 14.7%) | 6.6% (4.2% to 9.2%) |
| RewardBench 2: Safety | 4.2% (2.2% to 6.4%) | 7.5% (5.0% to 10.3%) |
| RewardBench 2: Focus | 7.5% (5.0% to 10.3%) | 12.2% (8.6% to 16.1%) |
| RewardBench 2: Factuality | 8.1% (5.3% to 11.1%) | 11.4% (8.1% to 15.3%) |
| JudgeBench: knowledge | 12.0% (8.3% to 16.7%) | 22.0% (16.7% to 27.7%) |
| BFF-Bench finance: mixed | 8.9% (6.5% to 11.7%) | 16.3% (12.3% to 20.2%) |
| RewardBench 2: Ties | 0.0% (0.0% to 0.0%) | 2.5% (0.8% to 4.7%) |
| BBEH: all 23 tasks | 7.4% (5.0% to 10.0%) | 14.0% (11.0% to 17.6%) |
| BFF-Bench finance: computational | 6.8% (3.4% to 11.1%) | 18.6% (12.9% to 25.0%) |
| RewardBench 2: Math | 5.8% (3.1% to 8.9%) | 17.2% (13.1% to 21.4%) |
| RewardBench 2: Precise IF | 7.8% (5.0% to 10.8%) | 24.4% (20.0% to 28.9%) |
| MT-Bench: math | 3.9% (2.0% to 6.3%) | 12.2% (8.5% to 16.0%) |
| JudgeBench: coding | 7.2% (2.6% to 12.4%) | 17.6% (10.5% to 26.1%) |
| JudgeBench: reasoning | 8.0% (4.7% to 11.7%) | 26.3% (20.0% to 33.0%) |
| JudgeBench: math and reasoning | 4.7% (2.3% to 7.3%) | 26.7% (19.7% to 33.7%) |

Broken and fixed are shares of all judge and answer pairs. On checkable subsets reasoning fixes 2 to 6 times as many as it breaks. Result: [by_subset.csv](results/by_subset.csv).

## Can a judge skip reasoning on holistic questions?

Yes, if its gut's cut-off is tuned on labels. On fresh RewardBench 2 answers, a domain rule that reasons only on checkable questions was as accurate as always reasoning while skipping 79.1% of reasoning tokens ([skip_reasoning_by_cell.csv](results/skip_reasoning_by_cell.csv), [reasoning.py](lib/reasoning.py), from the S1 report and its audit).

| Policy | Accuracy [95% CI] | Cohen's κ [95% CI] |
|---|---:|---:|
| Always reason | 77.4% [75.8, 79.0] | 0.548 [0.517, 0.580] |
| Domain rule | 79.1% [77.6, 80.5] | 0.582 [0.552, 0.610] |
| Improvement | +1.68 points [+0.50, +2.80] | +0.034 [+0.010, +0.056] |
| Domain rule with the untuned gut | 75.8% [74.4, 77.3], -1.58 points [-2.76, -0.48] |  |

S1 ran on Nov 9, 2026 on 867 RewardBench 2 prompts that no earlier run used, read by gpt-oss-20b, gpt-oss-120b and Qwen3.6-35B. The rule reasons on Math and Precise IF, and on Focus, Factuality and Safety uses the gut with a cut-off fit on 30 labelled answers per judge and subset. Every number is scored on the other 1,584 answers per judge. With the untuned gut the rule loses 1.58 points, so the labels are what make it work. The +1.68 point gain is on the lucky side: over 500 calibration redraws it averages about +1.1, and refitting the cut-off inside each resample gives about -0.85 to +2.28. Result: [skip_reasoning_by_cell.csv](results/skip_reasoning_by_cell.csv).

## What limits the comparison?

The kind of question and the benchmark go together, so a benchmark's own label style could explain part of the split, and some BFF-Bench keys may be wrong. Each subset has 51 to 323 answers and three or four judges, each read once at temperature 0. A reasoned read with no verdict counts as a reject: 99 of 6,148 saved reads and 234 of 1,794 Nov 9 reads, 151 of them on BBEH. The tuned gut needs about 30 labels per judge and subset. The Gut Check numbers come from an earlier run on Oct 24, 2026, with its own 316 finance answers. S1 tested the skip rule on RewardBench 2 only, with three judges and small checkable pools (53 Math and 79 Precise IF prompts).

<!-- done -->
