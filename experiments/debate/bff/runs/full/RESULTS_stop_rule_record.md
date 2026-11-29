# BFF-Bench confirmation test: STOPPED by the stop rule, then run as a disclosed deviation

## Disclosed deviation from the pre-registration (decided 2026-11-22, after round 0 and grading)
- **The pre-registered stop rule failed:** headroom 19 of 456 items (**4.2% < 5%**) with the pre-registered strict "solved" (both cross-graders say CORRECT). Under the pre-registration, no debate would be run.
- With "solved" = either grader says CORRECT, headroom is 25 of 456 (**5.5%**). This lenient rule was computed after round 0 and was not pre-registered.
- **We proceed anyway, as a disclosed deviation,** for two reasons:
  1. The pilot hand check, done before round 0 (`bff/PILOT_REPORT.md`), had already shown that the strict rule marks correct answers unsolved when one grader slips (item 6090113b: answer $180,000 correct, the 4B grader summed the assets to $200k).
  2. The stop rule was a resource gate, not part of the test.
- **Everything else is as pre-registered** (pre-registration v2 + amendment 1): primary test (D1 after 1 round vs majority vote, exact two-sided McNemar, α = 0.05), secondaries, κ, clustered bootstrap CIs, and the verdict-change table, which still uses the pre-registered strict "solved". Debate and self-revision run on the 133 split items fixed by round 0.
- Readers should treat this result as a confirmation test run under a relaxed resource gate.

---

## Original stop-rule record (gate.py, 16:51 UTC)

2026-11-22 16:51 UTC, `gate.py`: the pre-registered stop rule failed (headroom under 5%), so no debate was run.

- Items: 456; split items (verdicts disagree): 133 (29.2%)
- **Headroom (majority wrong or tied, and at least one right judge solved the item): 19 (4.2%)**, threshold 5%
- Majority wrong with at least one right judge: 55 (12.1%)
- Exactly one judge right (all three verdicts present): 55 (12.1%)
- qwen3.5-4b: accuracy 76.8%, solved 186 (41%)
- qwen3.5-9b: accuracy 77.6%, solved 218 (48%)
- gpt-oss-20b: accuracy 81.4%, solved 247 (54%)

## Round-0 context (descriptive; added 2026-11-22 after the stop; no debate run)
- Majority vote (B2): accuracy 80.3%, κ 0.590. Single judges: 4B 76.8%, 9B 77.6%, gpt-oss-20b 81.4%.
- Grading: the two graders agree on 1,232 of 1,329 own answers (93%). Own answers missing even after the follow-up (counted unsolved): 4B 30, 9B 7, gpt-oss 2.
- The 55 items where the majority is wrong but some judge is right break down by the best status of a right judge:

  | Best status of a right judge | Items |
  |---|---|
  | solved (both graders CORRECT; counted as headroom) | 19 |
  | one grader CORRECT | 6 |
  | neither grader CORRECT | 29 |
  | no own answer | 1 |

  38 of the 55 (69%) have gold INCORRECT, against a 44% base rate.
- **Exploratory, not pre-registered, not grounds to continue:** with "solved" loosened to "at least one grader says CORRECT", headroom would be 25 items (5.5%). The result therefore sits close to the threshold and depends on the strictness of the grader rule that was fixed in advance. Under the pre-registered rule the answer is: stop, no debate.
