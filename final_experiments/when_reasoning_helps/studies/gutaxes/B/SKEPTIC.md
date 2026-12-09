VERDICT: SURVIVES

# SKEPTIC: can Stage B dev (`B/DISC.md`) be explained away?

Nov 25, 2026. Agent BSKP, team GXB, $0 (saved dev reads only, no paid batch). Scripts and outputs in `B/skeptic_work/` (`sk1.py` to
`sk5.py`, each with its `.txt`). Same rows, same cluster bootstrap (B = 2,000, seed 0) as `frozen_b.py`.

**Answer: B1 survives as frozen.** The reference shrinks reasoning's gain in points, and none of label leakage, label noise, parse
artefacts or one family explains that. **But the mechanism sentence is too broad.** "The reference does most of reasoning's work, in both
families and on both sets" holds on the relative error scale only for gpt-oss on FinanceBench. In Qwen and on PPE, the reference cuts the
same share of errors from the gut and from reasoning, and the point shrinkage follows from the gut having more errors to lose.

TLDR: confirmation should run unchanged. RESULTS.md should state A in points and say where it is only a proportional error cut.

## 1. Does the reference leak the label? No.

- **Within a question, the reference is the same for right and wrong answers.** On the 28 FinanceBench qids with both gold labels, A is
  **+8.3 [2.9, 13.5]** (714 rows). The reference can only help by being compared with the answer.
- **Not string matching.** A frozen lexical rule (share of the reference's numbers, else content words, found in the answer; cut fit on
  `cal`) scores 80% on `cal` but **62.6%** on dev, far below G1's 88%. A is positive in every answer/reference overlap tercile (+10.7,
  +8.4, +14.5). DISC's verbatim cut (+11.0 without the 30 verbatim items) agrees.
- **Content matters.** The placebo reference drops the gut by 41.9 points (DISC), so the effect is the reference's content, not its
  length or position.
- **Framing point:** FinanceBench gold is the human graders' verdict against this same reference (`SW2/loader.py`, Patronus results
  files). So the "prose expert reference" is the grader's key in prose. Say that in RESULTS.md; it is the Kensho setup, not a leak.

## 2. Is it a ceiling? Not from label noise. Partly a proportional error cut.

- **Label noise cannot create A.** Symmetric label noise e scales every contrast by (1 − 2e), so it shrinks A, never makes it. Only 8 of
  310 FinanceBench dev items (2.6%) and 1 of 116 PPE items have all 6 reference reads wrong. Dropping them gives A **+12.2 [7.5, 17.2]**.
  R1 is 90%, so reasoning had room to gain with the reference and did not.
- **Reasoning's fixes:** on rows where R0 fixed a G0 error, G1 is right 80% of the time (FinanceBench 87%, PPE 70%). The gut with a
  reference recovers most of what reasoning fixed.
- **The real ceiling issue: a proportional error cut also gives A > 0.** The gut starts with more errors (32.7%) than reasoning (19.4%).
  If the reference removed the same share of both, A would still be positive. Observed shares and the interaction on the log error ratio,
  log[(err G0 / err R0) / (err G1 / err R1)] (`sk4.txt`):

| slice | share of errors cut, gut | share cut, reasoning | A (points) | A under equal share | log error ratio interaction | frozen logit A |
|---|---:|---:|---:|---:|---:|---:|
| pooled | 64% | 48% | +11.7 | +8.5 | **+0.37 [0.07, 0.69]** | +0.53 [0.17, 0.90] |
| FinanceBench | 65% | 43% | +11.2 | +6.3 | **+0.48 [0.14, 0.88]** | +0.63 [0.22, 1.08] |
| PPE | 62% | 71% | +12.9 | +14.0 | −0.27 [−1.19, 0.36] | **−0.08 [−1.00, 0.60]** |
| gpt-oss | 65% | 44% | +13.6 | +9.2 | +0.45 [0.08, 0.81] | +0.65 [0.22, 1.07] |
| Qwen | 62% | 57% | +7.7 | +7.0 | +0.12 [−0.27, 0.56] | +0.23 [−0.21, 0.70] |
| gpt-oss × FinanceBench | 67% | 38% | +13.4 | +6.3 | +0.63 [0.24, 1.09] | |
| Qwen × FinanceBench | 60% | 57% | +6.8 [0.0, 12.4] | +6.4 | +0.06 [−0.40, 0.53] | |

- Pooled, A beats the proportional null by **+3.2 [0.5, 6.2]** points, so B1 is more than a ceiling. That excess comes from gpt-oss on
  FinanceBench (+7.1 [2.5, 12.9]). Qwen (+0.8 [−1.7, 3.0]) and PPE (−1.1 [−3.7, 1.6]) sit on the null.
- **PPE math is a pure ceiling:** R0 is already **100%** on the 38 number-key items, so all of math's A (+23.7) is the gut catching up to a
  perfect reasoner. The frozen logit A changes sign on PPE, which PROTOCOL 3.4 calls a caveat.

## 3. Parse artefacts? No.

- 9 of 1,278 rows have an unparsed or length-stopped reasoned read in a core cell (oss20 R0 mostly). Dropping them: A **+11.7 [6.9,
  16.4]**, G1 − R1 −1.65. Gut cells parse 100%, no gut margin is missing.
- **Tuned threshold asymmetry:** G1 gets its own cut-off, R1 cannot. The raw gut gives A +11.3 (DISC), so the cut-off does not drive A.
- **Over-literal reasoning with the reference is real but symmetric.** With the reference, 93% of gut errors and 88% of reasoned errors
  on FinanceBench are false negatives; oss20 rejects "$5,466.312 million" against "$5466.00" (`fb-closed-067b547ea63b`). But the reference
  breaks a correct read about as often for the gut (4.8% of rows) as for reasoning (5.5%). A comes from fixes: gut 25.6% of rows, reasoning
  15.1% (`sk3.txt`).

## 4. One family? No, but Qwen is thin.

- A is positive for every juror on both sets (oss20, oss120, q36; `sk1.txt`). Leave one cluster out: pooled A 10.3 to 12.4, FinanceBench
  9.3 to 12.1.
- **Qwen × FinanceBench** is the weak cell: A +6.8 [0.0, 12.4] on 41 clusters, and on the relative scale it is null (table above). The
  frozen sign checks are by family and by set separately, so this cell does not appear in them.
- FinanceBench A is concentrated: 5 of 41 clusters carry 60 of the 104 net row units. Without them A is +5.7 [1.4, 9.4]. That cut selects
  on outcome, so it is a fragility note, not a test.

## 5. Correction to DISC's PPE letter shortcut

DISC puts part of PPE's B2 deficit on keys that are the letter A or B. Keys C to J, which cannot collide with the response labels, show
the same deficit (`sk5.txt`):

| PPE key | items | G1 | R1 | G1 − R1 | A |
|---|---:|---:|---:|---:|---:|
| letter A or B | 35 | 82.9 | 98.1 | −15.2 [−26.7, −5.7] | +9.5 [−5.7, 25.7] |
| letter C to J | 43 | 80.6 | 93.8 | **−13.2 [−24.0, −2.3]** | +6.2 [−3.1, 15.5] |
| number (math) | 38 | 97.4 | 98.2 | −0.9 [−2.6, 0.0] | +23.7 [13.2, 35.1] |

The gut cannot map an option letter to a response's content in one token; it can match a number. A on letter keys pooled is +7.7
[−0.9, 16.2], so PPE's positive control rests on math.

## Must fix before RESULTS.md (no bar, cell or set changes)

1. **Restate the mechanism.** Replace "the reference does most of reasoning's work, in both families and on both sets" with: "In points,
   A is positive in both families and both sets. Beyond a proportional error cut, it holds only for gpt-oss on FinanceBench." Report the
   log error ratio interaction and the frozen logit A per family and per set, labelled exploratory, next to A.
2. **Say PPE math is a ceiling** (R0 100%) and that PPE's B2 failure is a letter-key effect for all letters, not the A/B collision.
3. **Call the FinanceBench reference the grader's key**, and report the both-label qid A (+8.3 [2.9, 13.5]) as the cleanest FinanceBench
   number.
4. **Report Qwen × FinanceBench** with its interval on confirmation, since the frozen sign checks do not cross family with set.
5. **Spend attribution** (DISC's last point) must be settled in `DEVIATIONS.md` before `launch --stage conf`, or the frozen guard stops
   the run.

## What I bet on confirmation

- **B1 holds pooled**, A about +8 to +10, lower bound well above F_A. Saved confirmation gain0 on FinanceBench is only +6.3, so
  FinanceBench A lands near +5 to +7 with a lower bound near +1 to +2.
- **Qwen × FinanceBench unresolved**; the log error ratio interaction is positive for gpt-oss on FinanceBench only and about 0 on PPE.
- **B2 unresolved pooled**, fails on PPE letter keys, near 0 on FinanceBench.

<!-- done -->
