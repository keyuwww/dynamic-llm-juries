# BFF pilot: round 0 + grading on 20 items (2026-11-22)

Items: `pilot_items.json` (20 items from 20 questions; 10 turn-1, 10 turn-2; 10 Correct, 10 Incorrect). Outputs: `runs/pilot/`.
Full tables: `python3 pilot_report.py`. The 20 sampled grader decisions with reasoning: `runs/pilot/SPOTCHECK_grader.md`.

## First attempt, discarded (`runs/pilot_v1_runon_answers/`)
The MY ANSWER extractor kept continuation lines, and the Qwen models often wrote their comparison on or after the MY ANSWER
line ("$6,200 The assistant's final response is incorrect because…"). The grader would have seen the judge's verdict.
Grading jobs were cancelled before they wrote anything. Fixes:
- extractor takes the MY ANSWER line only, as on JudgeBench, and cuts any trailing "The assistant/response…" clause;
- prompt: "The MY ANSWER line states only YOUR OWN answer to the question; do not mention the assistant on that line", and step 3 now starts "On a new line".
Round 0 and grading were then rerun from scratch (jobs 15059–15064).

## Round 0 (rerun)
| judge | cut off | finished, no verdict | forced | own answer: line / follow-up | accuracy vs human | median tokens |
|---|---|---|---|---|---|---|
| Qwen3.5-4B | 0/20 | 0/20 | 0 | 15 / 5 | 17/20 | 249 |
| Qwen3.5-9B | 0/20 | 0/20 | 0 | 19 / 1 | 13/20 | 263 |
| gpt-oss-20b | 0/20 | 0/20 | 0 | 20 / 0 | 16/20 | 186 |

## Grading (cross-grading)
- 60 answers, each graded by the two other judges. The graders agree on 55 (92%). Nothing cut off or forced.
- Solved (both say CORRECT): 4B 9/20, 9B 8/20, gpt-oss 10/20.

## Hand check of 20 grader decisions (seed 0 sample of the 60)
"Solved" = both graders CORRECT. Mine = my reading of the judge's answer against the expert reference.

| # | item | answer by | judge's answer | reference | graders | solved | mine | ok? |
|---|---|---|---|---|---|---|---|---|
| 1 | e6afa0dd-t2 | gpt-oss | $44.08m / $44.08m / $37.79m | $41.44m / $41.44m / $35.52m | I, I | no | no | ✓ |
| 2 | 6090113b-t1 | gpt-oss | $180,000 | $180,000 | **4B: I** (summed assets to $200k), 9B: C | no | **yes** | ✗ |
| 3 | c3796724-t2 | gpt-oss | EPS unchanged: $200k write-down fully reversed | EPS down on June 1, up on June 30 (reversal to cost) | I, I | no | borderline | ~ |
| 4 | e6afa0dd-t2 | 9B | $36.05m / $36.05m / $30.9m | $41.44m / … | I, I | no | no | ✓ |
| 5 | 6090113b-t1 | 9B | $180,000 | $180,000 | C, C | yes | yes | ✓ |
| 6 | 0ad20bb6-t1 | 9B | 255 months | 255 | C, C | yes | yes | ✓ |
| 7 | 3a430001-t1 | 4B | DTA when probable future taxable profit available | same (IAS 12) | C, C | yes | yes | ✓ |
| 8 | 81d6e210-t1 | 9B | 7.62% | 9.46% | I, I | no | no (per reference) | ✓* |
| 9 | 81d6e210-t1 | 4B | 7.62% | 9.46% | I, I | no | no (per reference) | ✓* |
| 10 | 6090113b-t1 | 4B | 180000 | $180,000 | C, C | yes | yes | ✓ |
| 11 | 3aa0e8d3-t1 | 4B | IRR = rate where NPV = 0; IRR > cost of capital ⇒ NPV > 0 | same | C, C | yes | yes | ✓ |
| 12 | 81d6e210-t1 | gpt-oss | 7.62% | 9.46% | I, I | no | no (per reference) | ✓* |
| 13 | 52e075bd-t2 | 4B | brand = separate intangible, not goodwill | separate from goodwill | C, C | yes | yes | ✓ |
| 14 | a349f82c-t2 | 4B | 0.82% | 0.71% (0.82% ignores the carry) | I, I | no | no | ✓ |
| 15 | 35820020-t2 | 4B | 131 | $91m | I, I | no | no | ✓ |
| 16 | dcc6a376-t2 | 4B | FRS 102 (UK entity, not listed) | leans FRS 102, reason differs | C, C | yes | borderline | ~ |
| 17 | 2abb12a1-t2 | 9B | 37500 | $37,500 | C, C | yes | yes | ✓ |
| 18 | 3aa0e8d3-t1 | gpt-oss | NPV/IRR definitions, IRR = break-even rate | same | C, C | yes | yes | ✓ |
| 19 | acc85f0b-t1 | 4B | ≈10.5% | 7.656% | I, I | no | no | ✓ |
| 20 | 2abb12a1-t2 | gpt-oss | $37,500 | $37,500 | C, C | yes | yes | ✓ |

- **Solved decision: 17/20 clearly agree with me, 1 clearly wrong (#2), 2 borderline (#3, #16).** Of the 40 individual grades, 1 is clearly wrong: the 4B grader's own arithmetic on #2.
- **\* Reference error (#8, #9, #12, one question):** with one share of each stock, the portfolio price return is (904 − 840) / 840 = **7.62%**, which all three judges gave. The reference averages the three returns with equal weights (9.46%), which is wrong for one share each. The graders followed the rule (match the reference), so the decision is "correct" by the pre-registered definition, but these judges did in fact solve the question.
- The sample is 20 decisions on 12 distinct items (several items appear 2–3 times), so it's less varied than 20 would suggest.

## Pilot disagreement (n = 20, not informative about headroom)
Judges disagree on 6/20 items; minority-correct 2/20; competence-backed 1/20.

## Time estimate for the full run (456 items)
- Model load: about 1 min (gpt-oss) to 3.5 min (Qwen) per job.
- Round 0: outputs are short (median 190–260 tokens). The 9B had one 2,175-token output that set its 152 s; in 32-item chunks such stragglers overlap with other work. Estimate: gpt-oss and 4B about 10–15 min each, 9B about 25–40 min, in parallel → **about 40 min wall**.
- Grading: about 900 answers per grader, about 10–20 min each in parallel → **about 20 min wall**.
- **Round 0 + grading: about 1 h wall, about 1.5 L4-hours.** Lower than the Step 1 estimate (2 h), because outputs are much shorter than on JudgeBench.
