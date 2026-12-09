VERDICT: CONFIRMED (HB1, B1 holds on held-out items: A = +6.8 [3.6, 9.9], above F_A 0.94, same sign in gpt-oss, Qwen, FinanceBench and PPE. In points only: the reference cuts the same share of errors from the gut and from reasoning, see 3)
VERDICT: NOT_CONFIRMED (HB2, B2 fails: with the reference the tuned gut is 3.7 points behind reasoning, G1 − R1 = −3.7 [−6.0, −1.5]; FinanceBench alone is unresolved at −0.6 [−3.2, 1.8])
VERDICT: UNRESOLVED (HB3, untested: FinanceBench and PPE hold 0 HOLISTIC items, as PROTOCOL 3.1 said in advance)

# CONF: Stage B confirmation on held-out items (BRIEF34)

Nov 25, 2026. Agent BCON, team GXB. Frozen runner (`B/code/run.py --stage conf`) and frozen analysis (`B/code/frozen_b.py --set conf`),
run once on the 874 confirmation items (338 question clusters, no overlap with dev or `cal`), 3 jurors, 10 cells. Only HB1 passed dev and
survived the skeptic; the protocol computes both primaries on the same reads, so HB2 is reported as well.

**Answer: an expert reference shrinks reasoning's gain over the tuned gut from +10.5 to +3.7 points, but the gut with a reference is still
worse than reasoning with one.** B1 holds as frozen, with no "not in X" caveat. B2 fails pooled and on PPE. On the informative FinanceBench
leg, A is +5.6 [1.5, 9.8] and the gut is within noise of reasoning (−0.6 [−3.2, 1.8]), but not shown within 1 point.

TLDR: the absorption is real in points and replicates, at about 60% of dev's size (+6.8 vs +11.7). It is not more than a proportional cut in
errors: the reference removes 62% of the gut's errors and 61% of reasoning's, and the gut simply had more to lose. "With a reference, skip
reasoning" is not supported.

## 1. Run checks

- **Freeze:** `B/FREEZE.json` matches before launch and after the analysis. It was rewritten once before launch for the spend attribution
  fix below (only `common.py` changed; old record `B/FREEZE_pilot_dev.json`). No item, split, cell, bar or analysis changed.
- **Spend guard fix (DEVIATIONS.md, BCON):** `program_spend` was meter − $56.071, which counted every team's Modal use since Nov 24 ($30.79)
  and would have stopped the launch. It now counts GXB as PROTOCOL 3.7 says: pilot $3.19 + dev upper bound $7.54 + the meter delta since the
  confirmation launch. `test_runner.py` passes after the edit.
- **Cache:** 0 cache hits at plan for all 30 juror × cell files; 0 unpaid rows among the confirmation reads (`B/out/conf_checks.json`).
- **Reference blocks:** one per reference or placebo prompt in every cell (for example 1,118 of 1,118 in each G1), 0 in no-reference prompts
  (`B/out/plan_conf.json`).
- **Parse:** every juror × cell at least 97.9% (lowest q36 R0d); core cells at least 98.3% (oss20 R0); gut cells 99.9 to 100%. Length stops
  0.44% of reasoned reads (oss20 0.86%, q36 0.45%, oss120 0%). Dropping the 22 rows with an unparsed or length-stopped core read leaves A
  +6.9 [3.6, 9.9] and G1 − R1 −3.6 [−5.9, −1.4].
- **Bridge (fresh vs saved Tinker reads, same items):** pooled gut +0.0 [−0.5, 0.6], reasoned +0.1 [−0.9, 1.1]; every juror inside ±2
  points with an interval covering 0. Flip rates: gut 2.2%, reasoned 7.4%. No backend effect.
- **Rows:** 2,622 juror × item rows with all four core cells (protocol said 2,621). 37 items (111 rows) have a placebo equal to the true
  reference and are dropped from the placebo rows, as frozen.

## 2. Primaries (tuned gut, juror × item rows, 95% question-cluster intervals, B = 2,000, seed 0)

Accuracy in points. gain0 = R0 − G0, gain1 = R1 − G1, A = gain0 − gain1.

| slice | rows (clusters) | G0 | R0 | G1 | R1 | gain0 | gain1 | A | G1 − R1 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| **pooled, checkable** | 2,622 (338) | 69.7 | 80.2 | 88.6 | 92.3 | **+10.5 [7.6, 13.6]** | **+3.7 [1.5, 6.0]** | **+6.8 [3.6, 9.9]** | **−3.7 [−6.0, −1.5]** |
| gpt-oss (oss20 + oss120) | 1,748 | 67.5 | 78.9 | 87.2 | 92.6 | +11.4 [8.0, 14.8] | +5.4 [3.2, 7.8] | +6.0 [2.6, 9.5] | −5.4 [−7.8, −3.2] |
| Qwen (q36) | 874 | 74.0 | 82.7 | 91.4 | 91.7 | +8.7 [5.3, 12.1] | +0.2 [−3.0, 3.2] | +8.5 [4.3, 12.7] | −0.2 [−3.2, 3.0] |
| **FinanceBench** (prose reference) | 1,890 (94) | 71.4 | 77.6 | 88.8 | 89.4 | +6.2 [2.6, 10.0] | +0.6 [−1.8, 3.2] | **+5.6 [1.5, 9.8]** | **−0.6 [−3.2, 1.8]** |
| **PPE** (answer key) | 732 (244) | 65.3 | 86.8 | 88.1 | 99.6 | +21.5 [16.1, 26.6] | +11.5 [8.5, 14.6] | **+10.0 [4.6, 15.0]** | **−11.5 [−14.6, −8.5]** |
| oss20 | 874 | 67.7 | 78.6 | 86.5 | 91.7 | +10.9 [6.6, 14.9] | +5.2 [2.3, 7.9] | +5.7 [1.0, 10.3] | −5.2 [−7.9, −2.3] |
| oss120 | 874 | 67.3 | 79.2 | 87.9 | 93.5 | +11.9 [8.1, 16.2] | +5.6 [3.4, 8.2] | +6.3 [2.6, 10.3] | −5.6 [−8.2, −3.4] |
| Qwen × FinanceBench | 630 (94) | 75.4 | 79.4 | 89.8 | 88.6 | +4.0 [−0.2, 8.1] | −1.3 [−5.6, 2.5] | +5.2 [−0.2, 10.9] | +1.3 [−2.5, 5.6] |
| gpt-oss × FinanceBench | 1,260 (94) | 69.4 | 76.8 | 88.3 | 89.8 | +7.4 [3.3, 11.5] | +1.6 [−0.8, 4.3] | +5.8 [1.4, 10.0] | −1.6 [−4.3, 0.8] |

- **B1 holds:** point +6.8 ≥ +3.0 and lower bound +3.6 > F_A 0.94. A is positive in gpt-oss, Qwen, FinanceBench and PPE, so no "holds
  pooled, not in X" caveat. Every juror is positive too.
- **B2 fails:** upper bound −1.5 < −1.0. Same sign in all four slices. On FinanceBench alone it is unresolved (lower bound −3.2, minus
  F_B2 0.39). On PPE it fails by 11.5 points. At the labelled −2.0 secondary bar it is unresolved (upper bound −1.5 is above −2.0).
- **Qwen × FinanceBench** (skeptic must-fix 4): A +5.2 [−0.2, 10.9], unresolved on its own, as the skeptic bet.
- **Raw gut** (no tuned cut-off): A +7.8 [5.2, 10.5], G1 − R1 −3.1 [−5.2, −1.1]. Same calls.
- **Dev vs confirmation:** A fell from +11.7 to +6.8, mostly because the no-reference gain was smaller on held-out items (+10.5 vs +13.3;
  the saved reads predicted +10.1). G1 − R1 went from −1.6 [−4.9, 1.5] to −3.7 [−6.0, −1.5].
- **MIXED vs REASONING (exploratory):** REASONING A +7.4 [4.5, 10.6] on 2,508 rows; MIXED −5.3 [−25.9, 14.7] on 114 rows and 14 clusters.

## 3. What the reference does (frozen secondaries and the skeptic's rows)

- **Proportional error cut, not more (exploratory, skeptic must-fix 1).** The reference removes **62%** of the gut's errors and **61%** of
  reasoning's. If both lost the same share, A would be +6.5; observed is +6.8, so **A beyond the proportional null is +0.3 [−1.4, 1.8]**.
  The log error ratio interaction is +0.04 [−0.18, 0.23]. On dev, gpt-oss × FinanceBench carried an excess of +7.1 [2.5, 12.9]; on
  held-out items it is +1.2 [−1.1, 3.2]. That dev finding did not replicate. Only Qwen pooled shows an excess (+2.6 [0.2, 5.4]), and neither
  of its legs does alone.
- **Logit scale (frozen):** A_logit = **+0.14 [−0.11, 0.36]**. Same sign as A in points, interval covers 0. On PPE it flips sign (−2.24
  [−5.80, −1.39]), because R1 sits at 99.6%. PROTOCOL 3.4 calls a sign change a caveat: on PPE, A in points is the gut catching up to a
  near-perfect reasoner.
- **Error ratio (frozen):** (1 − G1) / (1 − R1) = **1.47 [1.18, 1.92]**. With the reference the gut makes about half again as many errors
  as reasoning.
- **Bits beyond the gut margin (frozen):** 0.128 [0.097, 0.161] without the reference, 0.071 [0.050, 0.094] with it; drop **+0.058 [0.026,
  0.089]**. The lower bound is above 0, so by the frozen rule B1 is not flagged as a ceiling effect. Reasoning still adds information with
  the reference, which matches B2 failing.
- **Tokens (frozen):** reasoned output with the reference is **0.62 × [0.58, 0.66]** as long. The reference shortens the check.
- **Reasoning's fixes:** on the 448 rows where R0 fixed a G0 error, G1 is right 82% of the time and R1 95%.

## 4. Placebo, noise floor, controls

- **Placebo bar (frozen): passes.** G1 − Gpl = **+34.9 [28.7, 40.8]** on 2,511 rows (FinanceBench +34.8, PPE +35.2). A length-matched
  wrong reference pulls the gut to 54% in both sets, below no reference (71% and 65%). The effect follows the reference's content.
- **Copy vs check (secondary):** (Rpl − R0) − (Gpl − G0) = +5.5 [−6.3, 15.7] on 831 rows of the placebo third. Dev's +6.2 [0.9, 11.7] does
  not replicate with confidence. FinanceBench +10.1 [−4.4, 23.5], PPE −10.1 [−21.2, 0.5].
- **Noise floor (frozen, 288 duplicate reads per cell, 96 items, 76 clusters):** f_G0 1.0%, f_R0 9.0%, f_G1 0.7%, f_R1 1.4%. F_A = **0.94**,
  F_B2 = **0.39** points, at the low end of the protocol's 1.0 to 1.4 guess. The reference also makes reasoning far more stable (T 0.7
  flips 9.0% without it, 1.4% with it). The old |A_dup − A_orig| on the 96 items is 0.35 points (reported, not used).

## 5. FinanceBench, the informative leg

- **Cleanest number (skeptic must-fix 3):** on the 46 of 94 qids whose answers carry both gold labels (the reference is the same for right
  and wrong answers), A = **+6.7 [1.7, 11.5]**, G1 − R1 −1.6 [−3.9, 0.4].
- **The reference is the grader's key in prose.** FinanceBench gold is the human graders' verdict against this same reference (BSKP,
  `SW2/loader.py`). That is the Kensho setup, not a leak, but it is a best case for a reference.
- **Verbatim items carry much of A (exploratory, new on confirmation).** On 74 of 630 FinanceBench items (12%) the reference string appears
  verbatim in the graded answer, and 97% of them are gold correct. There A is +21.2 [10.6, 32.8]; on the other 556 items it is **+3.5
  [−0.5, 7.6]**. On dev, removing the 30 verbatim items left A at +11.0, so this is a held-out fragility, not a dev artefact. The pooled
  FinanceBench A rests partly on the gut matching a string.
- **By subset:** `fb_closed` A +7.7 [3.0, 12.6]; `fb_evidence` +3.5 [−1.1, 8.0] (the evidence passage already gives the judge part of a
  reference).

## 6. PPE, the positive control

- **The manipulation works:** the key lifts the gut by +22.8 points, and the placebo bar passes on PPE alone.
- **Ceiling (skeptic must-fix 2):** R1 is 99.6% on PPE, and 100% on GPQA. PPE math R0 is 97.2% (100% on dev), so math's A of +17.1 [8.5,
  26.0] is mostly the gut catching up to a near-perfect reasoner.
- **B2 fails on every key type, numbers included:** letter A or B −16.4 [−23.9, −9.4] (53 items), letter C to J −13.5 [−18.0, −9.5] (109),
  number −5.7 [−10.6, −1.6] (82). On dev, number keys were −0.9. The one-token gut cannot map an option letter to a response, and here it
  also misses some numeric matches.
- **By family:** gpt-oss × PPE G1 − R1 is −15.2 [−19.1, −11.3]; Qwen × PPE −4.1 [−6.6, −2.0]. oss20 × PPE A is +0.4 [−8.2, 9.0]: for oss20
  the key helps the gut and reasoning by the same amount.

## 7. Exploratory: by Stage A difficulty (`labels/D*.jsonl`, 0 missing)

| Claude difficulty | rows (clusters) | gain0 | gain1 | A | G1 − R1 |
|---|---:|---:|---:|---:|---:|
| EASY | 717 (117) | +4.3 [2.4, 6.6] | +1.1 [−1.2, 3.4] | +3.2 [0.1, 6.6] | −1.1 [−3.4, 1.2] |
| MEDIUM | 1,224 (203) | +14.4 [9.7, 19.1] | +3.8 [0.5, 7.9] | +10.5 [5.5, 15.4] | −3.8 [−7.9, −0.5] |
| HARD | 681 (144) | +10.0 [3.7, 17.3] | +6.0 [2.9, 9.5] | +4.0 [−2.2, 10.6] | −6.0 [−9.5, −2.9] |

Same inverted U as dev and Stage A. The gut with a reference comes closest to reasoning on EASY items and falls furthest behind on HARD
ones. Not frozen, no claim.

## 8. Skeptic's bets against the outcome

| bet (B/SKEPTIC.md) | outcome |
|---|---|
| B1 holds pooled, A about +8 to +10 | holds, A +6.8, a little lower |
| FinanceBench A about +5 to +7, lower bound about +1 to +2 | +5.6 [1.5, 9.8] |
| Qwen × FinanceBench unresolved | +5.2 [−0.2, 10.9], unresolved |
| excess over the proportional null for gpt-oss × FinanceBench only | did not replicate: +1.2 [−1.1, 3.2]; pooled +0.3 [−1.4, 1.8] |
| B2 unresolved pooled, fails on PPE letter keys, near 0 on FinanceBench | **fails** pooled; fails on all PPE key types; −0.6 on FinanceBench |

## 9. What this means (PROTOCOL 5)

- **HB1:** "With an expert reference, reasoning's gain over the gut shrinks by about two thirds (+10.5 to +3.7 points), in both families and
  on both sets." The mechanism is a proportional one: the reference fixes the same share of everyone's errors, and the gut had more errors.
  It does not make the gut catch up beyond that.
- **HB2:** "Reasoning still adds 3.7 points with a reference." The gut is not enough, even with the grader's key. On FinanceBench the gap is
  within noise but not shown within 1 point. BRIEF20's BFF and CMT result ("reasoning adds almost nothing with a reference") travels as a
  smaller gain, not as "the gut is enough".
- **HB3:** untested; no expert-referenced holistic set exists in our data. The OX02 low-checkability rows (seen data, `B/DISC.md`) showed no
  flip.
- This is a mechanism result. At use time a reference is an expert label. It does not change the label-free result from Stage A or BRIEF33.

## 10. Dollars

- **Confirmation real: $6.83** (meter `spend` $86.865 at launch 15:55:53 to $93.692 at 16:38, after q36's idle tail). The ledger window
  holds only GXB rows, so the whole delta is GXB. Dry run said $10.20 central, $14.25 high.
- **Ledger:** GXB $12.63 for confirmation (estimate $13.37), $22.69 total of the $35 cap.
- **Program (GXB):** pilot $3.19 + dev at most $7.54 (about $3.92 by ledger share) + confirmation $6.83 = **at most $17.56** of $40
  (about $13.94 on the ledger-share split of dev). Logged in `B/out/spend.log`.

## Files

- Frozen outputs: `B/out/b_conf_summary.json`, `B/out/b_conf_wide.csv`, `B/out/b_floor.json`, `B/out/plan_conf.json`,
  `B/out/conf_checks.json`, `B/out/run.log`, `B/out/spend.log`, raw reads `B/raw/<juror>__<cell>.jsonl`.
- Exploratory ($0, not frozen): `B/conf_work/explore.py` → `explore.txt` (family × set, subsets, parse-clean, both-label qids, PPE key
  types, proportional null), `B/conf_work/extra.py` → `extra.txt` (difficulty, old floor, placebo by set), `B/conf_work/verbatim.txt`,
  `B/conf_work/checks.py`.
- Figures (`B/code/figs.py`, from the frozen outputs): `figs/B_pooled.png` (the 2 × 2 and estimands, dev vs confirmation),
  `figs/B_by_benchmark.png` (A and G1 − R1 by set, family and PPE subset).

<!-- done -->
