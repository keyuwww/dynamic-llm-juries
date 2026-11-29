# JudgeBench debate: results

All numbers are on 547 JudgeBench pairs (459 questions; LiveCodeBench excluded), judged by Qwen3.5-4B, Qwen3.5-9B and
gpt-oss-20b. Debate runs only on the **202 split pairs** where the round-0 judges disagree (36.9%). All other pairs keep their
round-0 verdicts. The **64 minority-correct pairs** are those where the majority is wrong but at least one judge is right.

- CIs are 95% bootstrap intervals, clustered by question. p-values are exact two-sided McNemar tests.
- A judge "solved" a question when its own round-0 answer matches the official key.
- Full generated tables: `RESULTS_TABLES.md` (`score.py`). Per-round health checks: `CHECK_r1.md`, `CHECK_r2.md`.

## 1. Headline: the pre-planned 2-round result is not significant

| condition | acc, all 547 [95% CI] | κ | acc, 64 minority-correct | vs majority: fixed / broken | McNemar p |
|---|---|---|---|---|---|
| B2 majority vote | 80.6 [77.4, 83.9] | 0.608 | 0.0 | — | — |
| B1 Qwen3.5-9B alone (best judge, chosen in-sample) | 81.0 [77.5, 84.6] | 0.616 | 37.5 | | |
| B3 vote weighted by competence (P(own answer)), no debate | 80.4 [76.8, 83.7] | 0.606 | 10.9 | 8 / 9 | 1.0 |
| **D1 evidence debate, equal vote** | **81.9** [78.3, 85.1] | 0.635 | 35.9 | **23 / 16** | **0.34** |
| B4 plain debate, equal vote | 82.1 [78.6, 85.3] | 0.638 | 34.4 | 22 / 14 | 0.24 |
| D2 evidence debate, competence-weighted | 81.4 [77.9, 84.7] | 0.625 | 39.1 | 26 / 22 | 0.67 |
| D3 evidence debate, oracle-weighted (upper bound) | 81.7 [78.4, 85.1] | 0.631 | 39.1 | 25 / 19 | 0.45 |
| S self-revision (no other judges), equal vote | 82.6 [79.5, 85.9] | 0.650 | 29.7 | 20 / 9 | 0.061 |

Paired comparisons for the unlocked debate conditions (Δ in points [CI]; fixed / broken; p):

| comparison | Δ | fixed / broken | p |
|---|---|---|---|
| D1 − majority | +1.3 [−0.9, +3.5] | 23 / 16 | 0.34 |
| D1 − Qwen3.5-9B alone | +0.9 [−1.5, +3.3] | 26 / 21 | 0.56 |
| D1 − B3 | +1.5 [−0.7, +3.9] | 26 / 18 | 0.29 |
| B4 − majority | +1.5 [−0.6, +3.6] | 22 / 14 | 0.24 |
| B4 − Qwen3.5-9B alone | +1.1 [−1.6, +3.8] | 31 / 25 | 0.50 |
| B4 − B3 | +1.6 [−0.5, +3.9] | 26 / 17 | 0.22 |
| D1 − B4 | −0.2 [−2.4, +1.8] | 17 / 18 | 1.0 |
| D1 − S (self-revision) | −0.7 [−2.9, +1.5] | 17 / 21 | 0.63 |

**Reading:**
- Neither debate condition beats majority vote, the best single judge or the competence-weighted vote at conventional significance.
- Evidence debate is no better than plain debate.
- Self-revision, where the judge sees no other judges, does at least as well as either debate condition (+2.0 vs majority, p=0.06).
- So the small gains are not specific to exchanging evidence.
- Weighting by the model's own answer probability (B3, D2) does not help: that signal does not identify who solved the question.

Cost: debate adds 0.41M (B4) and 0.51M (D1) output tokens on top of the 1.30M for round 0, and self-revision adds 0.63M.

## 2. Round 2 raises agreement, not accuracy

| condition | acc after r1 | acc after r2 | r2 vs r1: fixed / broken, p | judge agreement on split, r0 → r1 → r2 | mean judge acc on split, r0 → r1 → r2 |
|---|---|---|---|---|---|
| D1 evidence | 83.0 | 81.9 | 5 / 11, p=0.21 | 0.33 → 0.70 → 0.79 | 0.559 → 0.665 → 0.686 |
| B4 plain | 82.6 | 82.1 | 6 / 9, p=0.61 | 0.33 → 0.77 → 0.85 | 0.559 → 0.682 → 0.703 |
| S self-revision | 81.7 | 82.6 | 8 / 3, p=0.23 | 0.33 → 0.46 → 0.48 | 0.559 → 0.611 → 0.630 |

- In both debate conditions, round 2 pushes agreement up sharply (to 0.79 and 0.85), while the equal-vote accuracy slips by 0.5–1.1 points.
- In round 2, right→wrong changes are almost as common as wrong→right ones: 39 vs 52 in evidence debate, 42 vs 55 in plain debate. This is consensus-seeking rather than correction.

### Round 1 (exploratory)

The protocol was pre-planned as 2 rounds. This cut, stopping after round 1, was chosen after seeing the data, so treat it as
exploratory.
- How it was computed: `score.py` was run on the existing round-1 transcripts only (CPU, no new runs). Each condition's vote
  uses the verdicts after round 1. Pairs that aren't split keep their round-0 verdicts.
- CIs use the same method as above: 95% bootstrap, clustered by question.
- Fixed / broken counts are pairs the condition gets right and majority vote gets wrong / the reverse. p is the exact McNemar test.

| condition (after round 1) | acc, all 547 [95% CI] | fixed / broken vs majority | McNemar p |
|---|---|---|---|
| D1 evidence debate, equal vote | 83.0 [79.7, 86.2] | 22 / 9 | 0.029 |
| B4 plain debate, equal vote | 82.6 [79.3, 85.9] | 24 / 13 | 0.099 |
| D2 evidence debate, competence-weighted | 81.5 [77.9, 84.9] | 22 / 17 | 0.52 |
| D3 evidence debate, oracle-weighted (upper bound) | 82.4 [79.2, 85.7] | 20 / 10 | 0.099 |
| S self-revision, equal vote | 81.7 [78.4, 85.0] | 18 / 12 | 0.36 |
| Oracle gate on D1 (upper bound) | 86.5 [83.3, 89.4] | 33 / 1 | 4.1e-9 |

The round-0 conditions don't depend on rounds and are unchanged in this run:
- B2 majority 80.6 [77.4, 83.9];
- B1 Qwen3.5-9B alone 81.0 [77.5, 84.6];
- B3 competence-weighted 80.4 [76.8, 83.7];
- B3o oracle-weighted, no debate 89.0 [86.2, 91.6].

**Paired differences after round 1** (exploratory; same `score.py` run, same format as the round-2 table: Δ in points with
95% bootstrap CI clustered by question; fixed = x right and y wrong, broken = the reverse; exact McNemar p):

| comparison (after round 1) | Δ acc | CI | fixed / broken | exact p |
|---|---|---|---|---|
| D1 − B1 (Qwen3.5-9B alone) | +2.0 | [−0.4, +4.5] | 30 / 19 | 0.15 |
| D1 − B3 | +2.6 | [+0.4, +4.8] | 27 / 13 | 0.039 |
| D1 − S (self-revision after round 1) | +1.3 | [−0.7, +3.3] | 20 / 13 | 0.30 |
| B4 − B1 (Qwen3.5-9B alone) | +1.6 | [−0.9, +4.2] | 31 / 22 | 0.27 |
| S − B1 (Qwen3.5-9B alone) | +0.7 | [−1.8, +3.3] | 29 / 25 | 0.68 |

Only D1 reaches p < 0.05 after round 1, against majority vote (0.029) and against B3 (0.039). That cut was chosen after seeing
the data. No correction for multiple comparisons was applied.

### What round-2 changes do (exploratory)

This uses the existing transcripts (`judgebench/round2_changes.py`, CPU). Units are judge-pairs on the 202 split pairs.
- A round-2 change means the verdict after round 2 differs from the verdict after round 1 (both A/B).
- "Reverting" means a right→wrong change in round 2 by a judge whose round-1 step was wrong→right.
- "Toward current majority" means both other judges held the new verdict after round 1.
- "Toward a solved judge" means at least one other judge holding the new verdict after round 1 had solved the question.
- The two categories overlap.

| condition | round-2 changes | wrong→right | right→wrong | right→wrong that revert a round-1 wrong→right | toward current majority | toward a solved judge | both | neither |
|---|---|---|---|---|---|---|---|---|
| D1 evidence | 91 | 52 (57%) | 39 (43%) | **23 of 39 (59%)** | 45 (49%) | 47 (52%) | 36 (40%) | 35 (38%) |
| B4 plain (comparison) | 97 | 55 (57%) | 42 (43%) | 23 of 42 (55%) | 50 (52%) | 63 (65%) | 42 (43%) | 26 (27%) |

**Reading:**
- **Most of D1's round-2 losses undo round-1 gains.** 23 of its 39 right→wrong changes in round 2 are judges that had been
  corrected in round 1 and then switched back.
- **About half of the round-2 changes go along with a unanimous pair of other judges.**
- **The solved-judge signal is weak in round 2.** Only about half the changes move toward a judge that solved the question.
  38% of D1's round-2 changes move toward neither a majority nor a solved judge, more than in plain debate (27%).
- So the second round of evidence debate mostly reshuffles verdicts rather than converging on the judges who solved the
  question.

## 3. Judges who solved the question make most of the right→wrong changes

Verdict changes by judge on split pairs, round 0 → final:

| condition | changes | wrong→right (by solved / unsolved judge) | right→wrong (by solved / unsolved judge) | wrong→right toward a solved judge | right→wrong toward a solved judge |
|---|---|---|---|---|---|
| D1 evidence | 214 | 145 (19 / 126) | **68 (59 / 9)** | 130 | 6 |
| B4 plain | 234 | 160 (23 / 137) | **73 (64 / 9)** | 143 | 10 |
| S self-revision | 77 | 59 (8 / 51) | 17 (14 / 3) | 51 | 3 |

- **The good part of H3 holds.** Most wrong→right changes are made by judges that had not solved the question, moving toward a judge that had (130 of 145 in D1).
- **The harmful changes come from the judges who had the right answer.** In D1, 59 of 68 right→wrong changes are by judges who solved the question, and almost all of them move toward judges who had not (only 6 move toward a solved judge).
- **The evidence rule doesn't prevent this.** D1's prompt says to change "ONLY if shown a concrete error". Yet D1 has about as many right→wrong changes by solved judges as plain debate (59 vs 64).
- **Self-revision changes far less.** It has 77 changes, and most of those are by unsolved judges correcting themselves.

## 4. What a reliable "who solved it" signal would be worth (oracle results: UPPER BOUNDS)

These use the answer key and cannot be deployed. They show how much a perfect solved/unsolved signal would add.

| oracle variant (upper bound) | acc, all 547 [CI] | Δ vs majority [CI] | fixed / broken vs majority, p | acc, minority-correct |
|---|---|---|---|---|
| Oracle gate on D1 after r2: block right→wrong changes by solved judges | 85.2 [82.0, 88.2] | +4.6 [+2.8, +6.6] | 27 / 2, p=2e-6 | 42.2 |
| Oracle gate on B4 after r2 | 85.2 [82.2, 88.2] | +4.6 [+2.9, +6.4] | 25 / 0, p=6e-8 | 39.1 |
| Oracle gate on D1 after r1 | 86.5 [83.4, 89.2] | +5.9 [+3.9, +7.8] | 33 / 1, p=4e-9 | 51.6 |
| B3o oracle-weighted vote, no debate (w = 1 if solved, else 0.01) | **89.0** [86.2, 91.6] | +8.4 [+6.1, +10.8] | 46 / 0, p=3e-14 | **71.9** |

- **A perfect gate adds about 3.3 points on top of D1:** 81.9 → 85.2 after round 2.
- **Without any debate, the same signal does even better.** Used directly as vote weights on the round-0 verdicts, it gives 89.0%, which beats gated D1 by +3.8 [+1.7, +6.1] (McNemar 30 / 9, p=0.001).
- **On the minority-correct pairs the gap is large:** 71.9% vs 42.2%.
- **The bottleneck is the signal, not the debate.** The value is in knowing who solved the question. The deployable proxy tried here, P(own answer), carries almost none of it (B3 = 80.4%).

## Hypotheses (brief H1–H3)

- **H1 (headroom): supported.**
  - 11.7% of pairs (64) are minority-correct.
  - Competence-backed headroom is **9.9%** [7.4, 12.5] when follow-up answers count, and **9.5%** [7.3, 12.1] from `MY ANSWER:` lines only. This is above the 5% gate.
- **H2 (main result): not supported.**
  - Evidence debate, equal vote (D1) or competence-weighted (D2), does not significantly beat majority vote, the best single judge or the competence-weighted vote.
  - It does not beat plain debate.
  - Self-revision does as well as either debate condition.
  - Gains on the minority-correct pairs (0% → 30–39%) are offset by broken pairs elsewhere.
- **H3 (mechanism): mixed.**
  - Wrong→right changes are indeed by unsolved judges moving toward solved ones.
  - But solved judges cave just as readily, and evidence debate does not reduce right→wrong changes compared with plain debate (68 vs 73).
- **H4 (probes):** not run (dropped by decision).

## Caveats

- **One benchmark, one panel of three small judges.** Greedy decoding, and thinking or reasoning effort set low.
- **Mid-run protocol fixes in round 1** (logged in `../../../PROGRESS.md`), applied before any round-1 result was scored:
  - The debate cap was raised from 768 to 1,536 tokens, with a forced "Time's up" verdict for cut-off messages, because the 9B was cut off on 31% of messages.
  - Finished messages with no A/B verdict are also forced. The four Qwen evidence/plain round-1 jobs started before this second fix, so 5 such Qwen rows kept their previous verdict.
  - Partial outputs from the aborted attempts are kept in `aborted_*/`.
- **Forced verdicts:**
  - In round 1, 8.1% of all messages were cut off and forced. The Qwen3.5-4B in self-revision reached about 20%.
  - Still no verdict: 0.6% in round 1, 0.0% in round 2.
- **B1 is chosen in-sample,** so it is optimistic.
- **"Solved" labels:**
  - They come from one greedy solve.
  - 31 questions with symbolic LaTeX keys count as unknown.
  - About 6% of own answers come from a follow-up question, asked after the judge had seen the responses.
- **gpt-oss's "solution" shown to the other judges is short,** because its working is in a hidden analysis channel.
- **Post-hoc analyses, chosen after seeing round-1 results:**
  - The oracle gate and the round-1-only cut.
  - An "answer-locked" re-scoring was also tried and dropped. It blocked more good changes than bad (round 1: D1 83.0 → 82.1).
  - Self-revision was added as a condition after the debate results were known.
