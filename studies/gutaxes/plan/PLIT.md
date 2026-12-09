# PLIT: prior work on difficulty, reasoning and references for judges (BRIEF34)

Nov 24, 2026. Agent PLIT, team GX, $0. `overturn/gutaxes/PROTOCOL.md` did not exist when this was written, so nothing here binds it.
44 logged queries (`plan/plit_work/searches.log`: 42 arXiv, 2 web; the web ones returned junk). 23 abstracts fetched, 6 papers
read in full, plus the difficulty section of JEV-as-a-Judge reused from `checkroute/lit_work/jev.txt` (`plit_work/fetched.log`).

**TLDR:** the two facts BRIEF34 builds on are published. Judges agree with experts mainly on questions they can answer, and a correct
reference fixes most of that (No Free Labels, Kensho). A reference lets a no-reasoning judge match reasoning judges on JudgeBench
(To Jev or Not to Jev). Nobody has run the **full 2 × 2 (gut vs reasoned, with vs without reference) on the same judges, crossed with a
per-item checkability label**. Nobody has tested **difficulty against checkability** as the split for the reasoning gain. Both
questions are PARTIAL: the pieces exist, the crossed test does not.

## Per-question novelty

| question | NOVELTY | exact gap |
|---|---|---|
| Q1. Does difficulty track the gut vs reasoning gap better than checkability, or with it? | **PARTIAL** | Gains by difficulty are shown at subset level (RewardBench Chat vs Chat Hard) or with judge-error difficulty (JEV). No one crosses an examinee-based or blind-rated difficulty with checkability per item, for the same judge, on held-out benchmarks |
| Q1b. Can a blind Claude difficulty rating route reasoning, label-free? | **OPEN** | No judge-routing paper uses an external difficulty rating. Solver work trains difficulty-aware budgets. LLM difficulty ratings are only moderately valid (ρ ≈ 0.44 to 0.49) |
| Q2. Does an expert reference flip the pattern (gut enough on checkable items)? | **PARTIAL** | Gut + reference vs reasoning without reference is shown (To Jev, Qwen3 study). Reasoning + reference, the 4th cell, is missing for modern reasoning judges, and no paper splits the result by checkability |
| Q2b. With a reference, does reasoning matter more on holistic items? | **PARTIAL, near OPEN** | Only indirect: references hurt a decision model on RB2 Focus and Precise IF. No reasoned arm |
| "Judges agree with experts only on questions they can answer" | **CLOSED** | No Free Labels, S2J, Competence. Keyu's lane anyway; cite, do not claim |
| Reference correctness matters more than authorship; a wrong reference is worse than none | **CLOSED** | No Free Labels Table 3. Use as a placebo, not a finding |

## The 5 closest (full text read)

**1. 2503.05061, No Free Labels (Krumdick et al., Kensho; Mar 2025, v4 Sep 2026). The BFF-Bench source.**
- **Shown:** 5 judges, 1,036 single and 604 pairwise expert-labelled responses on BFF-Bench and (C)MT-Bench. With no reference, κ falls
  sharply on questions the judge got wrong as a candidate (GPT-4o pairwise 0.78 to 0.30). A human reference recovers it (0.83). Pooled,
  single grading Δκ (judge right minus wrong) is +0.25 with no reference and −0.02 with a human reference on BFF. Correct GPT-4o
  references nearly match human ones (κ 0.61 vs 0.69); Wrong references drop κ to 0.21. **Appendix G, Table 9:** GPT-4o with and without
  CoT is flat in every reference arm (None 0.44 vs 0.46, Human 0.59 vs 0.60). Also: 15 of 40 (37.5%) MT-Bench GPT-4 references for math
  and reasoning were wrong or inconsistent, hence the corrected (C)MT-Bench.
- **Not shown:** reasoning models (CoT was a short prompt in GPT-4o), more than one judge in the CoT ablation, any holistic item,
  any split by item type or difficulty other than the judge's own solve.
- **Delta:** this is the reviewer's first citation for Q2 ("CoT does not matter with a reference"). Our test differs on the judge
  (thinking models, where the reference-free gain is +10.5), on coverage (holistic items) and on the crossing with checkability.

**2. 2611.00505, To Jev or Not to Jev (Oct 2026). Closest result for Q2.**
- **Shown:** with a GPT-5.6 reference, 11 of 14 no-reasoning decision models reach 90.3 to 93.4% on JudgeBench, indistinguishable from
  GPT-5.6 thinking (93.1) and Opus thinking (94.7). Without a reference the best is 84.6 (d1-ultra). On PPE best-of-16 every reference-guided model
  matches GPT-5.6 thinking. But "the reference helps only when a single correct answer exists": Kev-4B on RB2 Precise IF drops to 28%
  (checklist 50%) and on Focus to 70% (Choice 93%); reference is worse than the checklist on RB2 for 11 of 14 models.
- **Not shown:** generative judges with a reference, so no reasoning + reference cell. References are model-made, not expert.
- **Delta:** they show gut + ref ≈ reasoning on checkable sets. We add the 4th cell, same judge in all cells, and the item-level split.
  Their Precise IF result warns that "checkable" (a format constraint) and "has one right answer" are not the same axis.

**3. 2306.05685, MT-Bench (Zheng et al., 2023). The original reference-guided grading.**
- **Shown:** on 10 math questions × 2 orders, GPT-4 judge failures were 14/20 default, 6/20 with a CoT prompt ("answer independently
  first"), 3/20 reference-guided. The reference was GPT-4's own answer generated beforehand. CoT judges often copy the answer's mistake.
- **Not shown:** CoT and reference together, any non-math category, any interval.
- **Delta:** 20 judgments, one judge, self-made reference. It frames the hypothesis (reasoning is a self-made reference) but tests nothing at scale.

**4. 2509.13332, Explicit Reasoning Makes Better Judges (Sep 2025, v2 May 2026).**
- **Shown:** Qwen3 0.6B to 4B on RewardBench. Thinking gain for 4B: Chat +1.0, Chat Hard +18.7, Reasoning +19.0. A Sonnet 3.5 reference on the
  non-thinking model narrows but does not close the gap (4B Reasoning 77.1 base, 85.7 with reference, 96.1 thinking; Chat Hard 60.1,
  70.3, 78.8). Overlap: thinking alone fixes 22.5% of Chat Hard and 16.6% of Reasoning items, 2.7% of Chat. Authors suggest "non-thinking
  mode for easy cases".
- **Not shown:** thinking + reference. Difficulty is a subset name (Chat Hard is adversarial LLMBar, not graded difficulty). Small models only.
- **Delta:** the closest prior for "reasoning gain tracks difficulty", but at subset level and confounded with item type, which is
  exactly what our crossed design separates.

**5. 2608.18719, Competence, Not Accuracy (Aug 2026). Method warning for Q1.**
- **Shown:** a reference-free judge acts as a latent solver; discriminability is bounded by its competence c and answer space k (needs
  c > 1/k). Marginal AUC is confounded by item difficulty (a judge that reads only difficulty scores above chance); a within-question
  AUC removes it (factual QA 0.855 marginal vs 0.735 within; confound +0.12). Research math stays at chance (0.49).
- **Not shown:** reasoning vs no reasoning, references.
- **Delta:** not a competitor. It tells us how to measure Q1 without fooling ourselves (see suggestions).

**Also relevant (difficulty section read): 2609.26550, JEV-as-a-Judge.** Difficulty as the number of 13 other judges that err. Both
judges score 99.8/99.7% where none err and 9.6% where 10 or more err; the whole decision-only vs GPT-6 gap sits at middle difficulty
(−13.1 where 3 to 5 err, −15.3 where 6 to 9 err). An inverted U, partly forced by defining difficulty from judge errors against the same gold.

## Other work (abstracts fetched)

| id | what it showed | why it is not our claim |
|---|---|---|
| 2611.31269 Perovskite judges | Opus with the reference key κ 0.982; unassisted 0.557; retrieved passages 0.576 | No reasoning arm, one quantitative domain |
| 2509.22099 S2J | Reward models misjudge 14 to 37% of queries they can solve | Training fix; solve vs judge, not difficulty |
| 2610.38402 Medical item difficulty | LLM difficulty ratings: ρ 0.447 to 0.494; pairwise beats absolute; Claude Opus 5 absolute ρ 0.443 / 0.488 | Exam items, not judging; sets an expectation for our blind rating |
| 2505.10320 J1, 2505.02387 RM-R1 | Trained thinking judges learn to write their own reference answer (RM-R1 solves math/code first, writes rubrics for chat) | Training; supports "reasoning = self-made reference" |
| 2610.05094 Judge design choices | 10 reasoning judges on QA correctness: lower reasoning effort changed neither accuracy nor leniency | Easy set (96.5% accuracy); no reference arm |
| 2410.12784 JudgeBench | Strong judges near random on hard knowledge, reasoning, math, code pairs | No reference or reasoning crossing |
| 2608.07968 Thinking Hard, Not Smart | Reasoning models do not ration compute by difficulty | Solvers; supports an external difficulty router |
| 2611.25135 Calibrated Decision Rewards | Reference-free decision reward matches the answer key on MATH; gain grows with difficulty | Policy training, not judge accuracy |
| 2408.09235 Reference-Guided Verdict, 2504.10481 xVerify | Reference-based judges or small verifiers agree well with humans on QA | Reference only; no gut vs reasoning |

## What a reviewer would say is "not new"

- "A reference makes judges agree with experts." No Free Labels, Perovskite, MT-Bench. Replication only.
- "With a reference you don't need reasoning." To Jev (no-reasoning + ref matches thinking on JudgeBench) and No Free Labels Table 9
  (CoT flat). Our new evidence is the reasoning + reference cell and the holistic side.
- "Reasoning helps more on hard items." Qwen3 study (Chat Hard) and JEV (middle difficulty). Our new evidence is the crossing with
  checkability and an examinee-based difficulty that is not built from judge errors.

## Suggestions for PROTOCOL.md (not frozen)

1. **Pick Q2 benchmarks where the reference-free gain is large.** BRIEF33 gives BFF −0.2 (and No Free Labels found no CoT effect on
   BFF). On BFF the gut already ties reasoning, so "the reference makes the gut enough" cannot flip there. Lead the flip test with
   JudgeBench (+18.3), ProcessBench (+17.0), MT-Bench math (+9.7) and PPE (+14.9); keep BFF as Kensho's replication.
2. **Use corrected MT-Bench references** ((C)MT-Bench), not the GPT-4 ones: 37.5% are wrong or inconsistent.
3. **Add a wrong-reference placebo** on a small slice (No Free Labels' Wrong arm). If the gut with a wrong reference collapses while the
   reasoned read overrules it, that is the mechanism: the gut copies, reasoning checks.
4. **Split "checkable" into one-right-answer vs constraint-checkable** (Precise IF style) for Q2, as a secondary label or a flagged
   subset. To Jev shows the reference hurts on constraint items.
5. **Q1 measurement:** report the gain within difficulty strata with each stratum's share of correct answers; prefer balanced accuracy
   or a within-question contrast where several answers share a question (Competence, Remark 2). Allow a non-monotone shape (JEV's
   inverted U) and flag items every judge misses (gold may be wrong). Do not define difficulty from judge errors.
6. **Validate the Claude difficulty rating** against cross-examinee accuracy and MATH levels before using it as a router; ρ near 0.45 is
   the published level. Pairwise ratings were more valid than absolute ones.
7. **Free mechanism check from saved tokens:** if reasoning is a self-made reference, reasoned output tokens on checkable items should
   fall when a reference is shown. Report tokens per cell of the 2 × 2.

<!-- done -->
