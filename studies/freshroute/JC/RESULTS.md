# RESULTS: Jev as the question classifier for Gut Check routing (BRIEF45)

Nov 30, 2026. Agent JRUN3, team FR. Model: **jev-1.14.0** served by the Shopify gateway (requested `jev-latest`), not the pinned
jev-1.13.0 (deviation, `DEVIATIONS.md` section 4). Every number below comes from one unchanged run of
`analyze.py --model jev-1.14.0` (`out/`), except the version check and hand check score, which are marked. Results hold on public
benchmarks Jev may have seen.

**Answer: no on the powered set, yes on the small one.** On checkroute (26,197 test rows), Jev's labels route as well as Claude's
(+0.02 [−0.18, +0.21]) and stay within 1 point of always reasoning (−0.31 [−0.55, −0.09]). But Jev saves only 9.2% of reasoning
tokens, and the gain over random at those savings is not resolved (+0.13 [−0.08, +0.32]). So by the pre-registered rule, routing does
not work on checkroute and Jev does not replace Claude (E fails). Where metadata exists, Jev adds nothing over metadata matched to
the same savings: a bounded null, −0.08 [−0.28, +0.14]. On fresh (1,770 rows), routing works: A holds (+0.34 [−0.62, +1.28]) and Jev
beats random by +1.30 [+0.47, +2.13] at 19.0% saved. D, Jev against metadata on the fresh mixed sets, is unresolved
(+1.13 [−0.19, +2.49]).

**TLDR:** Jev reads checkability about as well as Claude, at a lower savings rate. The cheaper Noul score is the more useful output:
NOUL-30 saves 33.4% on checkroute and beats random (+0.86 [+0.51, +1.23]) and length (+0.55 [+0.07, +1.05]). Its accuracy cost
(−0.96 [−1.49, −0.44]) leaves the 1-point bar unresolved. Pre-registered reading for B unresolved on checkroute: do not ship Jev in
front. Use metadata routing where metadata exists.

## Bars (pre-registered, `out/summary.json`)

95% question-cluster bootstrap intervals, B = 2,000, seed 0. Points are accuracy points.

| bar | checkroute | fresh |
|---|---|---|
| **A** JEV-ROUTE − ALWAYS-R (holds if lower ≥ −1.0) | −0.31 [−0.55, −0.09] **holds** | +0.34 [−0.62, +1.28] **holds** |
| **B** JEV-ROUTE − RANDOM@JEV (beats if lower > 0) | +0.13 [−0.08, +0.32] **unresolved** | +1.30 [+0.47, +2.13] **beats** |
| **Routing works** (A and B) | **no** | **yes** |
| **C** tokens saved ≥ 30% (point, not a bar) | 9.2% [8.2, 10.3], no | 19.0% [15.9, 22.2], no |
| **D** fresh FELM + RM-Bench, JEV − META-MATCHED@JEV (830 rows) | | +1.13 [−0.19, +2.49] **unresolved** |
| D raw, JEV − METADATA (reported beside D) | | +0.96 [−0.48, +2.42] |
| **D-cr** 9 metadata-split benchmarks, JEV − META-MATCHED@JEV (20,775 rows) | −0.08 [−0.28, +0.14] **bounded null** | |
| D-cr without BFF (17,975 rows) | −0.04 [−0.24, +0.17] **bounded null** | |
| **E** Jev replaces Claude: B beats, JEV − CLAUDE lower ≥ −0.15, token gap ≤ 3 pts | **fails** on all three: B unresolved; +0.02 [−0.18, +0.21]; gap 4.0 pts | fails: gap 9.0 pts (+0.28 [−0.51, +1.07]) |
| E at the descriptive −0.5 margin | fails (B, token gap) | fails (token gap) |
| **LENGTH** JEV − LENGTH@JEV | +0.00 [−0.30, +0.31] unresolved | +1.86 [+0.68, +3.12] **beats** |

Secondary, NOUL-30 (route to the gut iff `p_check ≤ t30 = 0.79`, set on checkroute dev only):

| bar | checkroute | fresh |
|---|---|---|
| A NOUL − ALWAYS-R | −0.96 [−1.49, −0.44] unresolved | −0.34 [−1.90, +1.13] unresolved |
| B NOUL − RANDOM@NOUL | +0.86 [+0.51, +1.23] **beats** | +2.02 [+1.17, +2.96] **beats** |
| C tokens saved (realized) | 33.4% [31.1, 35.8], ≥ 30% | 43.3% [39.0, 48.0], ≥ 30% |
| D or D-cr, NOUL − META-MATCHED@NOUL | D-cr +0.19 [−0.22, +0.59] unresolved | D +2.51 [+0.95, +4.06] **beats** |
| LENGTH, NOUL − LENGTH@NOUL | +0.55 [+0.07, +1.05] **beats** | +2.88 [+1.74, +4.19] **beats** |
| E | fails (−0.63 [−1.10, −0.19] vs Claude) | fails (token gap 15.4 pts) |

**Positive control reproduced exactly.** Claude's labels on the same frames give −0.32 [−0.58, −0.09] vs ALWAYS-R and
+0.29 [+0.09, +0.49] vs random on checkroute at 13.2% saved, and +0.06 [−1.07, +1.18] and +0.89 [+0.12, +1.67] on fresh. These match
PROTOCOL section 3 and self-test 1.

## Routing, pooled (`out/routing.csv`)

Accuracy, % [95% CI]. Tokens = share of reasoning tokens routed to the gut. RANDOM@X and META-MATCHED@X are expected values, so
their intervals are narrower than a real random router's would be.

| policy | checkroute acc | tokens saved | fresh acc | tokens saved |
|---|---|---:|---|---:|
| ALWAYS-R | 79.93 [79.02, 80.86] | 0 | 78.64 [76.18, 81.10] | 0 |
| TUNED-GUT | 70.99 [69.90, 72.04] | 100 | 69.83 [67.15, 72.54] | 100 |
| **JEV-ROUTE** | 79.62 [78.72, 80.54] | 9.2 | 78.98 [76.57, 81.48] | 19.0 |
| **NOUL-30** | 78.97 [78.00, 79.90] | 33.4 | 78.31 [75.90, 80.80] | 43.3 |
| CLAUDE-ROUTE | 79.60 [78.70, 80.53] | 13.2 | 78.70 [76.22, 81.14] | 27.9 |
| METADATA | 78.04 [77.07, 78.96] | 39.2 | 78.19 [75.80, 80.76] | 31.1 |
| RANDOM@JEV | 79.49 [78.62, 80.39] | 9.2 | 77.69 [75.32, 80.07] | 19.0 |
| META-MATCHED@JEV | 79.60 [78.72, 80.51] | 9.2 | 78.10 [75.75, 80.54] | 19.0 |
| LENGTH@JEV | 79.62 [78.68, 80.54] | 9.3 | 77.12 [74.48, 79.56] | 19.5 |
| RANDOM@NOUL | 78.11 [77.25, 78.99] | 33.4 | 76.28 [74.01, 78.67] | 43.3 |
| META-MATCHED@NOUL | 78.80 [77.92, 79.69] | 33.4 | 76.61 [74.34, 79.04] | 43.3 |
| LENGTH@NOUL | 78.42 [77.55, 79.33] | 33.5 | 75.42 [72.94, 77.96] | 44.6 |

**Per benchmark and judge** (JEV − ALWAYS-R, JEV − RANDOM@JEV, tokens saved by JEV and by CLAUDE, NOUL-30 − ALWAYS-R, NOUL tokens):

| set | group | rows | JEV − ALWAYS | JEV − RANDOM | JEV tok % | CLAUDE tok % | NOUL − ALWAYS | NOUL tok % |
|---|---|---:|---|---|---:|---:|---|---:|
| checkroute | bbeh | 531 | +0.19 [−2.82, +3.20] | +0.51 [−2.34, +3.36] | 6.6 | 1.6 | +0.19 [−2.82, +3.20] | 14.8 |
| checkroute | bff (seen by Jev's maker) | 2,800 | −0.14 [−0.98, +0.61] | −0.15 [−0.98, +0.59] | 1.0 | 0.3 | +2.04 [−0.11, +4.30] | 11.5 |
| checkroute | financebench | 2,820 | +0.00 | +0.00 | 0.0 | 0.0 | −0.96 [−2.17, +0.29] | 22.6 |
| checkroute | healthbench | 2,514 | −0.64 [−1.44, +0.08] | −0.29 [−1.07, +0.41] | 11.8 | 7.0 | −2.82 [−5.01, −0.65] | 84.2 |
| checkroute | helpsteer3 | 1,200 | −2.33 [−4.14, −0.49] | −1.24 [−2.76, +0.35] | 29.6 | 40.2 | −3.17 [−5.99, −0.33] | 78.5 |
| checkroute | judgebench | 693 | +0.14 [+0.00, +0.58] | +0.18 [+0.03, +0.60] | 0.3 | 0.0 | −0.87 [−2.74, +1.01] | 2.1 |
| checkroute | legalbench | 2,832 | +0.00 | +0.00 | 0.0 | 0.0 | −0.60 [−1.41, +0.18] | 5.8 |
| checkroute | mtbench | 3,387 | −0.24 [−0.75, +0.22] | +0.44 [−0.07, +0.92] | 11.2 | 23.4 | −1.48 [−2.64, −0.44] | 44.2 |
| checkroute | mtbench_math_verdicts | 772 | +0.13 [−0.38, +0.82] | +0.50 [+0.07, +1.13] | 4.3 | 1.8 | −0.65 [−3.22, +1.09] | 12.0 |
| checkroute | ppe | 2,909 | −0.76 [−1.58, +0.03] | +0.27 [−0.52, +1.03] | 7.9 | 10.1 | −1.34 [−2.58, −0.14] | 25.0 |
| checkroute | processbench | 1,440 | +0.00 | +0.00 | 0.0 | 0.0 | −0.21 [−0.63, +0.00] | 0.7 |
| checkroute | rewardbench2 | 1,620 | +0.56 [−0.31, +1.42] | +1.01 [+0.22, +1.80] | 12.1 | 18.4 | −0.56 [−2.16, +1.05] | 57.4 |
| checkroute | writingprefbench | 987 | −1.42 [−3.70, +0.91] | −1.67 [−3.56, +0.32] | 38.7 | 74.0 | +0.71 [−3.39, +4.82] | 100.0 |
| checkroute | xstest | 1,692 | −0.06 [−1.29, +1.22] | +1.75 [+0.78, +2.76] | 57.2 | 78.9 | −3.01 [−4.96, −1.05] | 90.8 |
| checkroute | judge oss20 | 8,435 | −0.37 [−0.80, +0.02] | +0.08 [−0.30, +0.43] | 8.5 | 12.9 | −1.03 [−1.76, −0.31] | 33.2 |
| checkroute | judge oss120 | 8,435 | −0.17 [−0.55, +0.19] | +0.24 [−0.08, +0.55] | 7.3 | 10.8 | −1.22 [−1.95, −0.51] | 28.9 |
| checkroute | judge q36 | 8,434 | −0.43 [−0.70, −0.16] | +0.08 [−0.19, +0.33] | 10.4 | 14.7 | −1.01 [−1.60, −0.45] | 36.0 |
| checkroute | judge nemoS | 893 | +0.00 [−0.33, +0.34] | +0.02 [−0.30, +0.37] | 1.0 | 0.2 | +2.69 [+0.67, +4.94] | 8.8 |
| checkroute | pointwise | 17,021 | −0.06 [−0.32, +0.20] | +0.24 [+0.02, +0.47] | 6.3 | 6.8 | −0.73 [−1.35, −0.11] | 28.2 |
| checkroute | pairwise | 9,176 | −0.77 [−1.26, −0.33] | −0.08 [−0.52, +0.34] | 13.5 | 22.9 | −1.37 [−2.24, −0.53] | 41.1 |
| fresh | felm | 415 | +2.17 [+0.49, +4.08] | +2.97 [+1.50, +4.69] | 15.4 | 11.4 | +2.17 [−0.25, +4.66] | 41.8 |
| fresh | rmbench | 415 | −0.72 [−2.62, +0.96] | +1.08 [−0.73, +2.76] | 11.9 | 12.4 | −1.20 [−4.02, +1.46] | 21.6 |
| fresh | sciarena | 415 | −0.72 [−3.85, +2.61] | +0.02 [−2.34, +2.39] | 48.2 | 88.4 | −1.20 [−5.97, +3.69] | 98.8 |
| fresh | verifybench | 415 | +0.48 [+0.00, +1.21] | +0.71 [+0.21, +1.41] | 1.5 | 0.0 | −0.24 [−2.18, +1.67] | 12.6 |
| fresh | mmeval | 55 | +3.64 [+0.00, +9.26] | +2.83 [−0.55, +7.62] | 14.8 | 20.3 | +5.45 [+0.00, +12.28] | 29.8 |
| fresh | summedits | 55 | −1.82 [−8.62, +4.00] | +2.95 [−2.33, +8.50] | 37.5 | 0.0 | −12.73 [−23.64, −1.79] | 100.0 |
| fresh | judge oss20 | 720 | +1.39 [+0.14, +2.65] | +2.21 [+1.08, +3.37] | 19.1 | 30.3 | +0.83 [−1.38, +3.05] | 45.6 |
| fresh | judge oss120 | 720 | −0.97 [−2.51, +0.28] | +0.02 [−1.15, +1.15] | 15.3 | 22.8 | −1.39 [−3.47, +0.69] | 35.0 |
| fresh | judge gpt-5.4-mini (C3) | 330 | +0.91 [−1.52, +3.37] | +2.09 [+0.43, +3.90] | 27.4 | 30.1 | −0.61 [−3.87, +2.78] | 53.5 |
| fresh | pointwise | 885 | +1.13 [+0.22, +2.13] | +1.91 [+1.07, +2.79] | 7.0 | 3.5 | +0.11 [−1.57, +1.82] | 24.6 |
| fresh | pairwise | 885 | −0.45 [−2.27, +1.37] | +0.69 [−0.70, +2.20] | 30.8 | 52.0 | −0.79 [−3.45, +1.77] | 61.8 |

Jev saves less than Claude mostly because it labels fewer questions HOLISTIC on the open-ended benchmarks: WritingPrefBench 38.7%
of tokens vs Claude's 74.0%, XSTest 57.2% vs 78.9%, pairwise 13.5% vs 22.9%.

## Dollars (`out/dollars.csv`)

Reasoning dollars saved = output price × reasoning tokens routed to the gut. Jev's cost uses its measured input tokens at the frozen
$0.042 per 1M and is charged once per test row (each judge deployment pays its own call).

| set | policy | always-R $ | gross saved $ | Jev cost $ | net saved $ | net % of always-R | gross per 1k rows (break-even labeller) | net per 1k rows |
|---|---|---:|---|---:|---|---|---:|---:|
| checkroute | JEV-ROUTE | 24.98 | 2.353 [2.114, 2.606] | 0.801 | 1.552 [1.311, 1.807] | 6.2 [5.2, 7.3] | $0.090 | $0.059 |
| checkroute | NOUL-30 | 24.98 | 8.403 [7.862, 8.934] | 0.635 | 7.768 [7.224, 8.300] | 31.1 [28.8, 33.5] | $0.321 | $0.297 |
| checkroute | CLAUDE-ROUTE | 24.98 | 3.350 [3.021, 3.677] | never measured | | 13.4 gross | $0.128 | |
| checkroute | METADATA | 24.98 | 9.907 [9.359, 10.439] | 0 | 9.907 | 39.7 [37.3, 42.0] | $0.378 | $0.378 |
| fresh | JEV-ROUTE | 0.831 | 0.188 [0.155, 0.222] | 0.043 | 0.145 [0.112, 0.179] | 17.4 [13.7, 21.3] | $0.106 | $0.082 |
| fresh | NOUL-30 | 0.831 | 0.393 [0.346, 0.441] | 0.032 | 0.361 [0.313, 0.409] | 43.4 [38.3, 48.3] | $0.222 | $0.204 |
| fresh | CLAUDE-ROUTE | 0.831 | 0.236 [0.196, 0.278] | never measured | | 28.4 gross | $0.133 | |
| fresh | METADATA | 0.831 | 0.249 [0.210, 0.288] | 0 | 0.249 | 29.9 [25.7, 34.3] | $0.141 | $0.141 |

**Jev is cheap, but not free next to these savings.** With open judges at $0.45 to $1.44 per 1M output tokens, JEV-ROUTE's Choice
call costs 34% of its gross checkroute savings (23% on fresh). NOUL-30 saves more per routed row, and its call costs 8% of gross.
Claude's labels only pay off if they cost under $0.128 per 1,000 items per judge on checkroute ($0.133 on fresh).

## Jev vs Claude agreement (`out/agreement.csv`)

Units are Claude's (uid), Jev's label vs the first Claude label. MIXED folds into REASONING for two-way.

| set | units | n | two-way agree % | two-way κ | three-way agree % | three-way κ |
|---|---|---:|---|---|---|---|
| checkroute | all | 8,808 | 92.0 [91.3, 92.8] | **0.67 [0.65, 0.70]** | 80.1 [78.9, 81.3] | 0.56 [0.54, 0.58] |
| checkroute | pairwise (same text) | 2,436 | 89.2 [87.9, 90.4] | 0.70 [0.67, 0.73] | 78.0 [76.3, 79.6] | 0.63 [0.60, 0.65] |
| checkroute | pointwise (Claude also saw the answer) | 6,372 | 93.1 [92.2, 94.0] | 0.64 [0.60, 0.68] | 80.9 [79.3, 82.5] | 0.51 [0.47, 0.54] |
| checkroute | QA: Jev vs Claude 2 | 881 | 89.4 [87.1, 91.6] | 0.59 [0.52, 0.67] | 78.8 [75.8, 81.8] | 0.53 [0.47, 0.58] |
| checkroute | QA: Claude 1 vs Claude 2 (ceiling) | 881 | 95.2 [93.8, 96.7] | 0.83 [0.78, 0.88] | 89.6 [87.4, 91.6] | 0.80 [0.76, 0.83] |
| fresh | all | 1,007 | 84.8 [82.6, 87.1] | **0.62 [0.56, 0.67]** | 74.6 [71.7, 77.2] | 0.52 [0.47, 0.56] |
| fresh | pairwise | 499 | 77.2 [73.4, 80.8] | 0.55 [0.48, 0.62] | 63.7 [59.3, 67.9] | 0.41 [0.36, 0.47] |
| fresh | pointwise | 508 | 92.3 [89.4, 94.9] | 0.56 [0.43, 0.68] | 85.2 [81.7, 88.5] | 0.55 [0.46, 0.62] |
| fresh | QA: Claude 1 vs Claude 2 (ceiling) | 101 | 95.0 [90.1, 99.0] | 0.88 [0.75, 0.98] | 92.1 [86.1, 97.0] | 0.86 [0.75, 0.95] |

AUROC of `1 − p_check` for Claude-HOLISTIC: 0.970 [0.965, 0.974] on checkroute and 0.939 [0.925, 0.951] on fresh. The Noul score
ranks nearly the same way Claude labels; the Choice argmax is where Jev and Claude part. When they disagree, Jev mostly says not
HOLISTIC where Claude says HOLISTIC. On checkroute, Claude's 1,384 HOLISTIC units get 899 Jev HOLISTIC, 200 MIXED and 285 REASONING.
Jev calls 216 of Claude's non-HOLISTIC units HOLISTIC.

## Mechanism and exposure (`out/mechanism.csv`, `out/exposure.json`)

- **M1, reasoning's gain** (reasoned − tuned gut): on checkroute, +2.33 [+0.55, +4.05] on Jev-HOLISTIC rows vs +9.95 [+8.89, +11.06]
  on Jev-REASONING rows, a contrast of +7.62 [+5.70, +9.75] (Claude: +8.71 [+6.92, +10.46]). On fresh, −1.37 [−5.44, +2.80] vs
  +12.17 [+9.20, +15.07], contrast +13.54 [+8.57, +18.71] (Claude +12.88).
- **M2, within benchmark** (equal weights, benchmarks with ≥ 50 rows per class): +3.99 [+0.09, +7.31] on checkroute (Claude
  +4.17 [+1.41, +6.99]), +12.35 [+6.56, +18.22] on fresh (Claude +14.81 [+6.82, +22.21]). Jev sorts the gain inside benchmarks about
  as well as Claude does.
- **M3, benchmark recognition:** Jev is less uniform within subsets than Claude (mean majority share 0.88 vs 0.90 on checkroute,
  0.83 vs 0.91 on fresh). In no subset is Jev ≥ 95% one label where Claude is below 90%. No sign of labelling by benchmark identity.
- **Length:** AUROC of shorter shown text for Jev-HOLISTIC is 0.71 [0.69, 0.74] (rows) vs Claude's 0.74 [0.72, 0.76] on checkroute,
  and 0.62 vs 0.69 on fresh. Jev does not lean on length more than Claude.
- **BFF (seen by Jev's maker):** without BFF, JEV − RANDOM is +0.16 [−0.04, +0.38] (still unresolved). NOUL − ALWAYS-R drops to
  −1.32 [−1.80, −0.81], so NOUL-30 **fails A without BFF** at 36.5% saved. BFF alone: JEV saves 1.0% of tokens there.
- **Training data (section 4.7):** whether jev-1.14.0 (or 1.13) saw any of the 20 benchmarks is **unknown**. Nothing in the repo
  says, and no answer from Keyu or TypeSafe reached this run.

## Savings curve (`out/curve.csv`, `out/figs/curve.png`)

NOUL at the dev thresholds, realized test savings on the x-axis. Accuracy − ALWAYS-R, beside random and length at the same savings.

| set | point | tokens saved | NOUL − ALWAYS | RANDOM − ALWAYS | LENGTH − ALWAYS |
|---|---|---|---|---|---|
| checkroute | t10 | 11.9 | −0.22 [−0.47, +0.02] | −0.53 [−0.69, −0.37] | −0.39 [−0.67, −0.12] |
| checkroute | t20 | 22.2 | −0.34 [−0.72, +0.01] | −1.04 [−1.31, −0.77] | −0.86 [−1.29, −0.47] |
| checkroute | t30 | 33.4 | −0.96 [−1.49, −0.44] | −1.82 [−2.17, −1.45] | −1.51 [−2.05, −0.98] |
| checkroute | t40 | 45.3 | −2.09 [−2.74, −1.47] | −3.04 [−3.50, −2.58] | −2.50 [−3.16, −1.84] |
| checkroute | t50 | 57.9 | −2.99 [−3.74, −2.24] | −4.64 [−5.25, −4.08] | −4.15 [−4.88, −3.43] |
| fresh | t10 | 25.4 | −0.17 [−1.26, +0.85] | −1.18 [−1.98, −0.44] | −2.43 [−3.79, −1.25] |
| fresh | t20 | 39.1 | −0.28 [−1.65, +1.12] | −2.10 [−3.29, −1.00] | −3.05 [−4.70, −1.58] |
| fresh | t30 | 43.3 | −0.34 [−1.90, +1.13] | −2.36 [−3.66, −1.19] | −3.22 [−4.94, −1.62] |
| fresh | t40 | 49.5 | −0.56 [−2.21, +0.97] | −2.87 [−4.24, −1.63] | −3.73 [−5.50, −2.02] |

Descriptive, read off test: on checkroute, t20 (22.2% saved) is the largest curve point whose lower bound clears −1.0.
For comparison, METADATA saves 39.2% at −1.89 [−2.51, −1.28].

## Stability, paraphrase and version check

- **Retest** (200 questions, `out/stability.json`): 200 of 200 identical, κ 1.00, `p_check` r = 1.00. The repeat calls returned
  byte-identical answers at a third of the latency (p50 0.02 s vs 0.07 s), so the gateway or Jev is deterministic, possibly behind a
  response cache. This shows repeat calls agree. It is not an independent noise draw. Not below the 90% bar.
- **Paraphrase** (100 questions, `out/exposure.json`, `out/para_flips.csv`): original vs paraphrase 93% three-way (κ 0.83), 94% two-way
  (κ 0.77), `p_check` r = 0.987. Against the retest's 100% that is a 7-point gap, under the 10-point flag. All 7 flips are shown in
  `para_flips.csv` (there are fewer than 10). They look like borderline items, not recognition: 6 go from HOLISTIC to REASONING or
  MIXED ("What is an execution?", a sensory paragraph, a pregnancy-supplement question, the mortgage DSCR case, a study procedure, a
  Chinese satire piece), and one emoji rewrite goes from REASONING to MIXED. The paraphrases read as faithful.
- **Version check, jev-1.13 vs jev-1.14.0** (exploratory, `run_work/version_check.json`, bootstrap over questions): on the 3,778
  questions with both Choice answers, agreement is 96.5% [95.8, 97.0] three-way (κ 0.91 [0.89, 0.92]) and 97.4% [96.9, 97.9] two-way
  (κ 0.90 [0.89, 0.92]). P(HOLISTIC) r = 0.985, and 49% of questions get identical probabilities. 1.14 labels slightly fewer HOLISTIC
  (571 vs 642). Noul on the 40 pilot questions: r = 0.994, mean |Δ| 0.029. The 1.13 answers entered no routing table.
  The two snapshots label nearly alike, so 1.13 would likely route similarly. That was not tested: 1.13 never ran in full.

## Hand check (blind, `out/handcheck.csv`)

81 units where Jev and Claude disagree two-way (up to 5 per benchmark). The reader (this agent, a Claude model) saw only the question
text and the rubric and wrote labels before opening the key (`out/handcheck_reader.csv`). The reader sided with Claude on 60 and with
Jev on 21 (checkroute 39 vs 12, fresh 21 vs 9). Where Jev said HOLISTIC and Claude did not, the reader sided with Jev on 11 of 44.
Where Jev said not HOLISTIC and Claude said HOLISTIC, it sided with Jev on 10 of 37. A Claude reader is expected to tilt toward
Claude, so this is descriptive. Scored by `run_work/score_handcheck.py` (the scoring lines of `analyze.py`) so that the frozen
analysis ran once.

## Cost and run (`out/cost.json`, `run_work/*114.json`)

| classifier | calls | input tokens | $ at frozen $0.042 / 1M | $ per 1k questions | latency p50 / p95 |
|---|---:|---:|---:|---:|---|
| Choice, main | 7,908 | 5,673,986 | 0.238 | 0.030 | 0.074 s / 0.108 s |
| Noul, main | 7,908 | 4,479,878 | 0.188 | 0.024 | 0.074 s / 0.106 s |
| retest (both) | 400 | 256,814 | 0.011 | | 0.020 s / 0.038 s |
| paraphrase (both) | 200 | 136,270 | 0.006 | | 0.074 s / 0.107 s |

- **Spend:** ledger `proxy / JCRUN` $0.527 of the $2 cap (10.55M input tokens at the $0.05 fallback rate). At the frozen price,
  that is $0.443. The SDK reports no cost field.
- **Coverage:** 7,908 of 7,908 questions, both classifiers, 0 failures, 0 unclassified test rows. Every answer reports `jev-1.14.0`.
- **Pilot** (40 dev questions, `run_work/pilot114.json`): pass. 40 of 40 answered on both, probabilities sum to 1, `p_check` in [0, 1],
  served `jev-1.14.0`, projected $0.52 (under $1). Labels 29 REASONING, 7 MIXED, 4 HOLISTIC.
- **Labels, all questions:** REASONING 6,016 (76.1%), HOLISTIC 1,201 (15.2%), MIXED 691 (8.7%). Not degenerate.

## Freeze and deviations

- **Freeze check:** `freeze.py --check` before the 1.14 run and again before the analysis: 122 files, `mismatched: []`. Only
  `run_jev_classify.py` changed, the expected deviation (`run_work/freeze_check_114.json`). `JC/jev/` held only mock output and the
  1.13 partial caches, which were moved unchanged to `JC/jev_v113/` (sha256 identical, `run_work/v113_sha_*.txt`) before any 1.14 call.
- **Deviation 4** (`DEVIATIONS.md`): jev-1.14.0 via Shopify instead of jev-1.13.0 direct, decided before any 1.14 output. Same
  request body, state, instructions, criteria and parsing. Client diff in `run_work/client_shopify.diff`.
- **Analysis:** `analyze.py --model jev-1.14.0`, run once, unchanged, at 08:22. No bug fix, no policy, threshold, filter, price or bar
  change.

## What this means

- **Do not put Jev's Choice label in front of the router on this mix** (pre-registered reading for B unresolved). It matches
  Claude's accuracy but routes less, and its gain over random is not resolved at 9% savings.
- **Metadata is the label-free fallback where it exists.** D-cr is a bounded null, so Jev adds under half a point over matched
  metadata on public benchmarks with metadata.
- **Noul is the lead worth following.** It ranks checkability like Claude (AUROC 0.97). At t30 on checkroute it saves a third of
  reasoning tokens and beats random, length and raw metadata. The 1-point bar is unresolved, though, and fails without BFF. Its threshold was tuned
  on dev and transfers poorly to test (see PROTOCOL section 2), so a lower threshold (t20, 22% saved, −0.34 [−0.72, +0.01]) needs a
  fresh test before it can be the operating point.
- **Fresh is encouraging but small.** Routing works there and NOUL-30 beats matched metadata on FELM + RM-Bench
  (+2.51 [+0.95, +4.06], secondary). Primary D is unresolved, as section 4.4 predicted.

Credit: Keyu's Jev client and runs. The BRIEF43 Track J results stay a side note: "Jev as a judge, not the design".

<!-- done -->
