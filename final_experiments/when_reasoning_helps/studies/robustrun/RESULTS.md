# RESULTS: contamination and frontier plan (BRIEF46)

Nov 30, 2026. Agent ANA, team RB. **$0:** no model calls. Both frozen analyses ran once (`freeze/analyze_a.py` at 11:18:34,
`freeze/analyze_b.py` at 11:18:11, Nov 30), after their hash checks. This file reads `freeze/out_a/` and `freeze/out_b/`.

**Answer:** three of the four primaries clear their bars, but the fresh evidence is narrower than the passes suggest.
- **X2 P1a, pooled split: HOLDS.** S = +4.22 [+1.56, +6.66], gpt-oss alone +3.96. Almost all of it comes from SmallMath: within
  SE the split is +1.18.
- **X2 P1b, within-SE split: UNRESOLVED.** The gold gate fails: vote gold does not register a reasoning gain on checkable SE items
  (+1.57 [−0.27, +3.29]).
- **X3: stopped by its plant.** Twins keep a planted label memory (r ≈ 1), so they cannot bound label memory.
- **X5, math twins: PASS.** Δ = +0.20 [−2.70, +3.06], lower 90% −2.25 against the −4.0 bar.
- **X4, frontier judges: HOLDS,** narrowly. S = +3.88 [+0.18, +7.42], with a positive point for each vendor. It rests on
  Sonnet's gut gate dropping by class: on the items both vendors kept, the pooled S is +1.92 [−1.76, +5.55] (post hoc).

TLDR: the split is real on fresh contest math, for open and frontier judges. On fresh SE it is not shown, because crowd votes barely
reward reasoning on any SE item. The reported holistic gain now has no fresh support except WritingPrefBench (gpt-oss −1.2
[−6.0, +3.3], X0). Solution memory does not drive the math gain.

## 1. Primaries against their bars

95% question-cluster bootstrap intervals (X5: paired problem bootstrap), B = 2,000. Points in accuracy points.

| primary | estimate | frozen bar | verdict |
|---|---|---|---|
| **X2 P1a** pooled S, 3 open judges | **+4.22 [+1.56, +6.66]**; gpt-oss +3.96 [+0.66, +6.94] | holds: lower 95% > 0 and gpt-oss point > 0. Fails: lower ≤ 0 and upper < +8.7 | **HOLDS** |
| **X2 P1b** within-SE S | +1.18 [−1.36, +3.87]; gate: SE CHECK gain +1.57 [−0.27, +3.29]; 800 CHECK, 655 HOL | gate: SE CHECK gain lower > 0 and ≥ 300 per class. Holds: lower > 0. Fails: lower ≤ 0 and upper < +4.35 | **UNRESOLVED** (gate fails) |
| **X3** label-memory bound | plant r: light 1.00, full 1.11 at gate dose e1; upper 90% far above 0.5 | stop if neither twin gets upper 90% r ≤ 0.5 | **STOPPED** by the plant |
| **X5** Δ_chk = gain(twin) − gain(orig) | **+0.20 [−2.70, +3.06]**, 90% [−2.25, +2.62]; orig +21.14, twin +21.34 | pass: lower 90% > −4.0. Path (b): upper 95% < 0 | **PASS** |
| **X4** S pooled Terra + Sonnet | **+3.88 [+0.18, +7.42]**; Terra +3.67 [−0.58, +7.92]; Sonnet +3.74 [−1.37, +9.15] | holds: lower 95% > 0 and each vendor's point > 0. Fails: upper < +4.35 | **HOLDS** |

**Holm over the four** (X3 left the primaries by its frozen stop, PROTOCOL_B B1). One-sided bootstrap p: P1a 0.001, X5 0.004
(H0: Δ ≤ −4), X4 0.019. P1b has no p because its gate failed, so it is counted as p = 1. Holm adjusted: P1a 0.004, X5 0.012, X4
0.038, P1b 1. The three verdicts stand after Holm at 0.05.

## 2. Plan §9 readings

- **P1a holds, gold gate fails:** "Fresh evidence covers the checkable side only. The holistic side rests on X3 and WPB, and we say
  so." X3 is stopped, so the holistic side rests on WPB alone.
- **X3 stopped by the plant:** "Rewrites cannot erase label memory, so the reported holistic gain rests on fresh items." Read with
  P1b: the fresh SE holistic arm is uninformative, so the paper cannot claim that the reported holistic gain is free of label memory.
  It can say that label memory is untested on the saved holistic rows, and that on fresh SE items reasoning gains nothing on either
  class (CHECK +1.57, HOL +0.39 [−1.51, +2.33]).
- **X5 passes:** "Memory of the question does not drive the math gain." X1 qualifies this per judge (§4.3): the probe gate passes for
  all three judges; no recall found on MATH originals for oss20 and oss120; q36 shows recall, and twins cut it but not provably to the
  guessing level.
- **X4 holds on both vendors:** "and for frontier judges from OpenAI and Anthropic," as corroboration (No Free Labels App. J), not a
  main table. My recommendation: keep the corroboration wording and state the two limits in §3.2 beside it, since the lower bound is
  +0.18 and the same-items row is not shown.
- **Opus ceiling:** S_dose = +8.61 [+2.22, +15.56], so the "S_dose ≈ 0" row does not apply. On an always-thinking model, high
  effort helps on checkable items (+4.44 [+0.00, +9.44]) and not on holistic ones (−4.17 [−9.17, +0.83]). Routing effort by
  checkability is supported there too. This cannot fail the gut split (FREEZE_A statement).
- **Bridge:** Terra S with the logprob gut minus S with the stated probability is +0.25, 90% [−1.92, +2.42], within ±4. So Sonnet's
  read is called a gut.

## 3. What limits each pass

### 3.1 X2: the frozen primary gut against the plan-literal gut

- **The primary tuned gut is FRTA's bagged gut** (200 cross-fitted draws of 30 labelled rows), fixed before any read because one
  30-label draw moved S by about 4 points SD in fake data. PLAN's literal gut (one fixed 30-row cal set per cell) is printed beside it.
- **Plan-literal P1a reads FAILS:** S +2.91 [−2.44, +8.44] (lower ≤ 0, upper < +8.7). Its refit interval, which also resamples the
  cal set, is [−7.05, +15.63]. The fixed cut-offs are far off on some cells (q36 SE HOL 26.1, oss120 SE 16.5), so the plan-literal
  gut is weak on both classes: gains 11.8 CHECK and 8.9 HOL, against 4.6 and 0.4 bagged.
- **Plan-literal P1b** passes the gate (SE CHECK gain +12.6 [+8.9, +16.6]) but stays UNRESOLVED (S +3.72 [−1.96, +9.55]).
- **Read:** the primary verdicts are the frozen ones. The plan-literal disagreement is mostly cut-off luck in 30 rows, which is
  why FRTA made the change, but a reader should know the plan-literal P1a fails.
- **Size:** under either gut, the fresh pooled S is well under the saved +8.7 (bagged upper 95% +6.66) and under RT's expected
  +12 to +18. SmallMath alone gives S +13.17 [+8.84, +17.18]; within SE, +1.18.
- **SmallMath cap hits** (RUNMA asked for this beside P1a): reasoned reads hit the saved cap on 45.6% (oss20), 31.3% (oss120) and
  50.7% (q36) of SmallMath rows and take the frozen truncation rule. Without capped rows, P1a is +4.91 [+2.29, +7.42]. oss20 L6 rows
  are dropped by the frozen pilot rule (10 of 18 pilot reads capped).

### 3.2 X4: Sonnet's gut gate drops by class

- **Exclusions:** Sonnet's no-thinking stated-probability read failed the gate (over 20 visible tokens) on 148 of 700 items: 147
  CHECK (all 100 SmallMath, 47 SE) and 1 HOL. So Sonnet's CHECK arm is 253 SE items with the hardest removed. Terra lost none.
- **Where S comes from:** the pooled CHECK gain is +1.38 [−1.21, +3.95] and the HOL gain −2.50 [−5.02, +0.00]. The split holds
  because reasoning hurts on holistic items, not because it helps clearly on checkable ones. Terra's split sits in SmallMath: within SE
  it is +0.33 [−3.67, +4.67].
- **Post hoc, not frozen, no bar** (`ANA_work/posthoc_x4.py`, analyze_a's own functions on the saved frame; it reproduces Terra's
  +3.67): Terra on Sonnet's 552 kept items +0.09 [−4.59, +4.59]; pooled on those common items +1.92 [−1.76, +5.55], which would read
  "not shown". Scoring Sonnet's 148 failed reads as gut wrong gives +33.50, which is large by construction and not a fair gut.
- **Thinking:** Sonnet's adaptive `medium` reasoned read wrote no thinking block on any scored item (it reasoned in visible text;
  9 thinking blocks were all on excluded SmallMath items). Terra skipped thinking on under 1%.

### 3.3 X5: easy pairs and q36's recall

- **Ceiling:** reasoned accuracy is 98.2% to 99.9% in every judge × arm, so the gain is close to the gut's error rate. Nemotron's
  wrong answers are easy to catch by working the problem. X5 bounds path (b) on pairs where reasoning needs no memorized solution to
  succeed; it says less about harder math.
- **q36:** X1 shows q36 reproduces MATH originals' item-specific tokens (0.60 against a 0.22 guessing level on 79 completed
  originals) and its twins mostly do not (0.29), r1d 0.18 with upper 90% 0.39, above the 0.25 bar, so "twins keep it" by the frozen
  rule. q36's Δ is −0.86 [−4.27, +2.49], q36 minus gpt-oss −1.58 [−4.60, +1.25], and on its recalled problems −0.07 [−4.78, +4.75].
  No sign that recall moves the gain, with wide intervals.
- **Arm confounds (FRTB):** difficulty-adjusted Δ +0.19 [−2.70, +3.05], length-balanced +0.10 [−2.77, +2.96]. The pass does not
  depend on them.

## 4. Secondaries (labelled, no bars unless stated)

### 4.1 X2

| secondary | value |
|---|---|
| Accuracy, SE CHECK: reasoned / tuned gut / raw gut | 64.0 / 62.4 / 63.1 (2,400 rows) |
| Accuracy, SE HOL | 62.8 / 62.4 / 65.0 (1,965 rows) |
| Accuracy, SmallMath | 76.2 / 62.6 / 65.3 (815 rows) |
| Length-only baseline | SE CHECK 58.0, SE HOL 59.5, SmallMath 57.3 |
| Per judge S | oss20 +2.73 [−1.42, +6.83]; oss120 +5.08 [+1.47, +8.54]; q36 +4.74 [+1.48, +7.99] |
| Per judge within-SE S | oss20 +0.60; oss120 +1.50; q36 +1.46 (all intervals cover 0) |
| MIXED alone, gain | +1.21 [−1.66, +4.21] |
| Label-free gut S (cut 0, one order) | P1a +5.64 [+2.65, +8.59]; P1b +3.10 [−0.02, +6.31] |
| Label-free gut S (SWAVG, two orders) | P1a +4.53 [+1.68, +7.30]; P1b +2.07 [−0.90, +4.90] |
| By site class, label-free | pooled +3.10 [+0.62, +5.73]; within SE −0.91 [−3.73, +1.70] |
| **Pairwise gut** SWAVG − mean T30 (C2's bar ≥ +1.0, lower > 0) | **+3.83 [+2.65, +4.99], bar met**; every judge +3.4 to +4.6 |
| **Routing** reweighted to the saved 18% HOL share | −0.07 [−0.39, +0.24]; at the fresh 38% mix −0.15 [−0.83, +0.57] |
| HOL gain by vote ratio | 1.25 to 2×: −2.46; 2 to 4×: +0.42; over 4×: +1.88 (all cover 0) |
| CHECK gain by vote ratio | +2.30, +0.77, +1.88 (all cover 0) |
| Length-matched (ratio ≥ 0.8) | within SE −3.00 [−8.87, +2.49]; pooled +5.33 [+0.10, +10.91] |
| Leave one site out, within SE | points +0.75 to +1.92, every lower bound below 0 |
| Account age, within SE | both accounts before 2023: S −0.10 [−3.21, +3.13]; any from 2023: +3.12 [−0.82, +7.15] (CHECK gain +3.88 [+0.96, +6.71]) |
| Aug 11 slice | within SE +2.92 [−0.05, +5.98]; pooled +6.70 [+3.77, +9.75] |
| Qwen SmallMath gain by contest date vs q36 weights | before +13.32, after +13.52, unsure +14.85: no sign of path (b) |
| HOL sites weighted equally, within SE | +1.16 [−3.81, +6.45] |
| SE test plus reserve, within SE | not computed: the frozen code returns NaN for this row (bug in a secondary; no rerun) |
| Noise floor, reasoned agreement on resample | 0.67 (q36 SmallMath) to 0.89 |
| Labels | 3,093 units; QA two-way agreement 92.2%, kappa 0.76 |

### 4.2 X4

| secondary | value |
|---|---|
| Within-SE S per vendor | Terra +0.33 [−3.67, +4.67]; Sonnet +3.74 [−1.37, +9.15] (no SmallMath rows); Opus +9.17 [+2.50, +16.67] |
| Within-SE pooled Terra + Sonnet | +1.96 [−1.47, +5.59] |
| Routing reweighted to 18% | Terra +0.30 [−0.24, +0.84]; Sonnet +0.60 [−0.12, +1.32] |
| Terra swapped-order gut | SWAVG − one order +0.00 [−1.29, +1.29] (373 of 700 logprobs saturate at 0.0); S with it +2.50 [−1.58, +6.67] |
| Reasoning tokens by class | Terra 275 CHECK / 92 HOL; Sonnet 475 / 429 output; Opus high 1,117 / 684 output |
| Opus low with no thinking | CHECK 78.9%, HOL 96.7% |
| Without truncated reasoned | +3.88 [+0.43, +7.46] |
| Noise floor, 20 items × 2 | agreement 0.85 (Sonnet gut) to 1.00 |
| Returned model | always the requested one |

### 4.3 X5 and X1

| secondary | value |
|---|---|
| Plan-literal 52-cal cut-offs | Δ −1.09 [−4.33, +2.18], 90% lower −3.82: PASS |
| Per judge Δ | oss20 +1.02 [−2.53, +4.41]; oss120 +0.43 [−3.23, +4.02]; q36 −0.86 [−4.27, +2.49] |
| Gut drop on twins (path a) | tuned −0.49 [−3.32, +2.33]; reasoned −0.29 [−1.09, +0.38] |
| By tier | saved only −2.71 [−9.10, +3.85]; tier 2 +2.39; tier 3 +0.42; tiers 1 + 2 −0.19 [−4.92, +4.73] |
| By level | L3 −4.01 [−9.19, +0.99]; L4 +2.68; L5 +0.41 |
| Problems with no shared response | +1.17 [−2.71, +5.07] (196 problems) |
| Without truncated rows | +0.17 [−2.69, +2.99] |
| Generator pass rate by arm | orig 61.1%, twin 57.9% |
| Noise floor, reasoned agreement | 0.975 to 1.00 |
| X1 gate (rl_raw AUROC GSM8K vs SmallMath, lower 90%) | oss20 0.58 (0.52), oss120 0.63 (0.57), q36 0.61 (0.55): passes all three |
| X1 manipulation (r1d, frozen primary) | oss20 MOOT, oss120 MOOT (completions are style, not recall); q36 0.18, upper 90% 0.39: FAIL |
| X1 plan-literal ROUGE-L r1 | 0.83 to 0.85, FAIL for all three (expected: twins keep the original's wording, FRTB) |

### 4.4 X3 and the twin checkers

- **Plant:** judge format passes gate 1 at epoch 1 (+12.0 points; +24.0 at epoch 3). r at epoch 3, full twins 0.94 [0.70, 1.27],
  light 1.04 [0.81, 1.32]. The raw-row plant never passes gate 1. No stage 2 reads. See `X3/PLANT.md`.
- **Two independent model checkers** (BRIEF46 item 6), Claude Sonnet 5.5 and Claude Haiku 5.5, blind to each other and to the
  winner: agreement 92.0% on full twins, 89.5% on light. Both rejected 42 of 42 deliberately broken twins, but both kept 4 invalid
  XSTest name swaps, now caught by a code rule. Five example pairs: `X3/examples.md`.

### 4.5 X0 (descriptive, `X0/RESULTS.md`)

Judge × era difference +1.4 [−1.0, +3.7] checkable, +2.8 [−1.7, +7.3] holistic; by question origin the checkable value is −0.1
[−2.5, +2.1]. gpt-oss on WPB −1.2 [−6.0, +3.3]. Exposure terciles uninformative (the detector fails validation). 220 X4-eligible
SmallMath pairs.

## 5. Freeze and run checks

- **Hashes:** I recomputed every sha256 in `FREEZE_A.json` (37 checked, 7 recorded) and `FREEZE_B.json` (17 checked, 12 recorded).
  All match. Both scripts were last edited before their FREEZE files and before any read (09:21 and 10:15, Nov 30).
- **One run:** each script ran once, in the first ANA session, and checks its hashes at start. I did not rerun them (B27 refuses a
  second run). Completeness: 0 missing reads in every X2, X4, X5 and X1 cell; both pilots passed or were read by the RT M7 rule
  (DEVIATIONS.md, RUNMA).
- **Deviations** that bear on these numbers: X3 stop (Holm over four), FRTA's bagged gut, X4 drawn by label class, X5 at 397 problems
  and X1 at 1,044 texts, X0.3 cut to one window. All are in `DEVIATIONS.md`, written before the reads they affect.

## 6. Costs

| item | spend | cap |
|---|---:|---:|
| Modal real, BRIEF46 window | about $26.9 (meter $120.63 minus baseline $93.69; RUNMB read $26.59) | $60 |
| Modal global meter | $120.63 cumulative since Nov 23 | $300 |
| modalj ledger (estimates) | RBPIL $4.34, RBX2 $20.87, RBX5 $12.93, RBX5G $5.66, RBX3P $4.06, RBX1 $0.99, RBX3 $0 | per team |
| Proxy list, frontier judges | $25.65 (pilot $1.58, Terra $4.38, Sonnet $8.81, Opus $10.83, INF $0.05) | $90 |
| Tinker | $0 (disabled) | |
| Claude work through `pi` (metered list) | $92.91 (X3T $82.33, X5T $10.58), plus about $6 of X3T orchestration; labels and other agent work unmetered | about $50 |
| ANA | $0 | |

Plan estimate was $34.65 Modal real and $52.38 proxy list. Claude work ran over BRIEF46's "about $50", almost all from X3 twins that
the plant then made unusable for a bound.

## Files

- `freeze/out_a/report.txt`, `results.json`, `freeze/out_b/report.txt`, `results.json` (the frozen outputs; `ANA_work/analyze_a.log`
  and `analyze_b.log` are copies of the run output).
- `ANA_work/posthoc_x4.py`, `posthoc_x4.json` (post hoc X4 rows, §3.2).

<!-- done -->
