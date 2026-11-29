# BFF-Bench confirmation test: results

## Disclosed deviation from the pre-registration (decided 2026-11-22, after round 0 and grading)
- **The pre-registered stop rule failed:** headroom 19 of 456 items (**4.2% < 5%**) with the pre-registered strict "solved" (both cross-graders say CORRECT). Under the pre-registration, no debate would be run.
- With "solved" = either grader says CORRECT, headroom is 25 of 456 (**5.5%**). This lenient rule was computed after round 0 and was not pre-registered.
- **We proceed anyway, as a disclosed deviation,** for two reasons:
  1. The pilot hand check, done before round 0 (`bff/PILOT_REPORT.md`), had already shown that the strict rule marks correct answers unsolved when one grader slips (item 6090113b: answer $180,000 correct, the 4B grader summed the assets to $200k).
  2. The stop rule was a resource gate, not part of the test.
- **Everything else is as pre-registered** (pre-registration v2 + amendment 1): primary test (D1 after 1 round vs majority vote, exact two-sided McNemar, α = 0.05), secondaries, κ, clustered bootstrap CIs, and the verdict-change table, which still uses the pre-registered strict "solved". Debate and self-revision run on the 133 split items fixed by round 0.
- Readers should treat this result as a confirmation test run under a relaxed resource gate.

The original stop-rule record is in `runs/full/RESULTS_stop_rule_record.md`.

---

Generated 2026-11-22 19:00 UTC by `score_bff.py` (pre-registration v2 + amendment 1, PROGRESS.md, 2026-11-22). Status: **COMPLETED**.

- Items: 456 BFF-Bench responses with unanimous human labels (255 Correct, 201 Incorrect), 79 questions (bootstrap clusters).
- Split items (round-0 verdicts disagree; debate and self-revision run only on these): **133** (29.2%).
- Headroom (stop rule): majority wrong or tied and at least one right judge solved the item: **19 (4.2%)** (threshold 5%). Majority wrong with at least one right judge: 55 (12.1%). Exactly one judge right (all three verdicts present): 55 (12.1%).

## Primary test (pre-registered)

**D1 after 1 round vs majority vote:** 82.5% vs 80.3%; Δ = +2.2 points [95% CI -1.2, +5.2]; fixed 27 / broken 17; exact two-sided McNemar p = 0.174: **not significant at α = 0.05**.

## All conditions

| condition | accuracy [95% CI] | κ vs human labels | accuracy on split items |
|---|---|---|---|
| B2 majority vote (round 0) | 80.3 [75.3, 85.1] | 0.590 | 58.6 |
| B1 qwen3.5-4b alone (round 0) | 76.8 [71.6, 81.4] | 0.521 | 46.6 |
| B1 qwen3.5-9b alone (round 0) | 77.6 [72.5, 82.3] | 0.537 | 49.6 |
| B1 gpt-oss-20b alone (round 0) | 81.4 [75.8, 86.2] | 0.614 | 62.4 |
| D1 evidence debate, 1 round | 82.5 [77.4, 86.9] | 0.637 | 66.2 |
| D1 evidence debate, 2 rounds | 81.8 [76.7, 86.2] | 0.622 | 63.9 |
| S self-revision, 1 round | 81.1 [75.8, 86.0] | 0.603 | 61.7 |
| S self-revision, 2 rounds | 81.6 [76.4, 86.2] | 0.613 | 63.2 |

## Secondary comparisons (pre-registered; no multiplicity correction)

| comparison | Δ accuracy [95% CI] | D1 right, other wrong | D1 wrong, other right | exact McNemar p |
|---|---|---|---|---|
| D1 evidence debate, 1 round − B1 qwen3.5-4b alone (round 0) | +5.7 [+2.0, +9.3] | 41 | 15 | 0.000686 |
| D1 evidence debate, 1 round − B1 qwen3.5-9b alone (round 0) | +4.8 [+1.3, +8.2] | 40 | 18 | 0.00535 |
| D1 evidence debate, 1 round − B1 gpt-oss-20b alone (round 0) | +1.1 [-2.4, +4.8] | 34 | 29 | 0.615 |
| D1 evidence debate, 1 round − S self-revision, 1 round | +1.3 [-1.7, +4.2] | 25 | 19 | 0.451 |
| D1 evidence debate, 2 rounds − D1 evidence debate, 1 round | -0.7 [-2.5, +1.2] | 11 | 14 | 0.69 |

First column of counts = the first-named condition right and the second wrong.

## Round 0

| judge | accuracy | κ | verdicts forced | own answer: line / follow-up / none | solved (both graders CORRECT) |
|---|---|---|---|---|---|
| qwen3.5-4b | 76.8 | 0.521 | 0 | 317 / 109 / 30 | 186 (41%) |
| qwen3.5-9b | 77.6 | 0.537 | 0 | 437 / 12 / 7 | 218 (48%) |
| gpt-oss-20b | 81.4 | 0.614 | 2 | 452 / 2 / 2 | 247 (54%) |

Grader agreement (cross-grading): 1232 of 1329 answers (93%).

Round-0 categories (all 456 items): unanimous correct 288, majority correct 78, one judge right 55, all wrong 35.

## Verdict changes by solved / unsolved judge (split items, per judge and item)

| condition | step | changes | wrong→right by solved | wrong→right by unsolved | right→wrong by solved | right→wrong by unsolved |
|---|---|---|---|---|---|---|
| D1 evidence | round 0 → 1 | 151 | 15 | 76 | 15 | 45 |
| D1 evidence | round 1 → 2 | 83 | 10 | 30 | 12 | 31 |
| D1 evidence | round 0 → 2 | 160 | 16 | 78 | 18 | 48 |
| S self-revision | round 0 → 1 | 71 | 9 | 36 | 2 | 24 |
| S self-revision | round 1 → 2 | 26 | 1 | 14 | 4 | 7 |
| S self-revision | round 0 → 2 | 77 | 7 | 43 | 3 | 24 |

## Debate health

| condition | round | judge | rows | cut off | forced | still no verdict | median tokens |
|---|---|---|---|---|---|---|---|
| evidence | 1 | qwen3.5-4b | 133 | 2 | 2 | 0 | 169 |
| evidence | 1 | qwen3.5-9b | 133 | 5 | 5 | 0 | 200 |
| evidence | 1 | gpt-oss-20b | 133 | 2 | 3 | 0 | 250 |
| evidence | 2 | qwen3.5-4b | 133 | 1 | 1 | 0 | 177 |
| evidence | 2 | qwen3.5-9b | 133 | 5 | 5 | 0 | 210 |
| evidence | 2 | gpt-oss-20b | 133 | 0 | 0 | 0 | 214 |
| self | 1 | qwen3.5-4b | 133 | 3 | 3 | 0 | 148 |
| self | 1 | qwen3.5-9b | 133 | 2 | 2 | 0 | 175 |
| self | 1 | gpt-oss-20b | 133 | 1 | 1 | 0 | 247 |
| self | 2 | qwen3.5-4b | 133 | 0 | 0 | 0 | 139 |
| self | 2 | qwen3.5-9b | 133 | 0 | 0 | 0 | 173 |
| self | 2 | gpt-oss-20b | 133 | 0 | 0 | 0 | 212 |

## Limitations noted in advance

- Panel diversity: in the team's Tinker preview our panel's mean pairwise error correlation is 0.48 (top triples 0.22–0.36), so a lone right judge is relatively rare (amendment 1).
- "Solved" is graded by the two other judges against free-text references; the pilot hand check found 1 clear grader error and 2 borderline calls in 20, and one wrong reference (item 81d6e210, portfolio price return).
- Secondary comparisons are not corrected for multiplicity.
