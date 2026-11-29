# BFF-Bench confirmation test: Step 1 (CPU only), 2026-11-16

## Where the data is
| what | where | notes |
|---|---|---|
| Responses + human labels | `debate_experiment/external/kensho_VERDICTS/verdicts.parquet` (already downloaded) | `dataset == "bffbench"`: 960 responses (80 questions × 2 turns × 6 examinee models: gemma-2-2b, gpt-4o, llama-3.3-70b, phi-4, qwen2.5-7b, yi1.5-34b-16k), each labelled by 3 annotators: Correct / Incorrect / Not sure. Turn-2 rows contain the full conversation (the examinee's own turn-1 answer, then the turn-2 question and answer). |
| Questions + expert references | `data/bffbench.parquet` on `origin/isaac/self_agreement` (also on `isaac/grading_like_experts`); the source is HF `kensho/BFFBench` | 80 questions, 2 turns each, one free-text expert reference per turn (160 references). Not in `data/`. Read with `git show` and not copied yet. |
| Solve labels (Isaac) | `runs/self_solve/*.jsonl`, `results/checks/self_solve.csv` on `origin/isaac/self_agreement` | 4 judges: gpt-oss-120b, **gpt-oss-20b**, nemotron-3-super, qwen3.6-35b, graded by qwen3.5-397b against the reference. Only gpt-oss-20b is one of ours, and it ran at reasoning effort **medium**, 4,096 tokens (ours: low). gpt-oss-20b, finance turns: 94 solved, 64 unsolved, 31 no own answer (of 158). |
| Solve labels and verdicts (Keyu) | `experiments/beyond_capability/` on `origin/keyu/mech-interp` | Summaries only (`out/bff_tables.md`, `bff_summary.json`). Covers Qwen3.5-4B/9B: 3 solves per question turn graded by GLM-5.3-Flash (solved: 4B 52%, 9B 65%), and judging on the same 456 items (no-reference balanced accuracy 0.68–0.77). **The per-item files are git-ignored** and stored on a Modal volume or Cannon scratch, so they are not available here. No gpt-oss-20b. |
| Other BFF judge outputs | `experiments/jev_bff/` (team branches), `cross_benchmark/results/bff*` | Verdicts from TypeSafe Jev and other API judges. None from our three models. `results/` (main) has no BFF. |

## Answers to the questions
- **How many items:**
  - 960 responses in total.
  - **459 have a unanimous human label** (3/3 Correct or 3/3 Incorrect, no "Not sure"): 256 correct, 203 incorrect, from 80 questions, 238 turn-1 and 221 turn-2.
  - **456 after dropping conversation `fc9858ab`**, whose VERDICTS record stores the turn-1 reference where the question should be. Isaac's code excludes it, and Keyu's BFF tables use n = 456.
  - A majority-label version (≥2 of 3) would give 808 items.
  - Recommended: the 456 unanimous items (the team's standard).
- **Judging format: per-response (correct / incorrect), not pairwise.** A pairwise version exists (`kensho/VERDICTSPairwise`) but has not been downloaded.
- **Reference answers:** yes, for all 160 question turns. **But they are free-text** (many questions are conceptual, e.g. "compare and contrast…"), so "solved" cannot be graded by string match as on JudgeBench. It needs an LLM grader that compares the judge's own answer with the reference (the team used qwen3.5-397b and GLM-5.3-Flash). **This is a decision for you:**
  - **(a) Cross-grading by our own models (recommended, no cost).** Each judge's own answer is graded against the reference by the other two judges, and counts as solved if both say correct. No self-grading and no new model. Add a hand-check of about 30 grades.
  - **(b) A paid API grader.** Costs money, needs your OK, and is closer to what the team did.
  - **(c) A single local grader.** gpt-oss-20b would be grading its own answers.
- **Pipeline changes needed:**
  1. **Item loader:** VERDICTS bffbench, unanimous label, minus `fc9858ab`. gold = 1 Correct / 0 Incorrect. The judge sees the conversation as the annotators did (turn 2 includes the examinee's turn-1 exchange).
  2. **Round-0 prompt:** solvejudge v3 adapted to one response:
     - brief working;
     - `MY ANSWER:` becomes a short answer (a number or 1–3 sentences; long-form questions can't have a one-token key);
     - compare the response with your own answer;
     - `VERDICT: CORRECT` / `VERDICT: INCORRECT`.
     - The parser, forced verdict ("Time's up…" with p(CORRECT) vs p(INCORRECT) at the next token) and own-answer follow-up are adapted to match.
  3. **"Solved" grading** against the reference with the chosen grader (new step after round 0).
  4. **Debate (D1) and self-revision prompts:** "is this response correct?" instead of "which response is better". The other judges' answers and verdicts are shown as CORRECT/INCORRECT. Same 1,536-token cap and forced verdict.
  5. **Split items:** judges disagree on correct/incorrect.
  6. **Scoring:**
     - majority of 3 binary verdicts;
     - κ against human labels;
     - B1 fixed in advance as Qwen3.5-9B;
     - exact McNemar test;
     - bootstrap clustered by question (only 80 clusters, so CIs will be wide);
     - the verdict-change table by solved/unsolved judge.
  7. **Settings unchanged:** Qwen thinking off, gpt-oss effort low, greedy; round-0 caps 4,096 (Qwen) and 2,048 (gpt-oss).

## Headroom check
**It can't be computed yet.** There are no saved per-item BFF verdicts from all three of our judges in a form we can reach:
- Keyu's per-item Qwen verdicts and solves are on a Modal volume or Cannon scratch, not here.
- Isaac's only overlapping judge is gpt-oss-20b, at different settings.

Round 0 has to run first, then the solved-grading step. Then the stop rule (headroom < 5%) is applied.

A rough guess, not a measurement: JudgeBench had 11.7% minority-correct (9.9% competence-backed), and on BFF the Qwen judges have no-reference balanced accuracy of about 0.7–0.77. So headroom plausibly lands somewhere around 5–12%, but it could fall under 5%.

## GPU time (L4, from the JudgeBench run times)

BFF prompts are a bit shorter than JudgeBench's: about 820 vs 1,060 tokens median.

| step | wall time | L4-hours |
|---|---|---|
| Pilot (about 20 items × 3 judges, to check the adapted prompts and parser) | about 0.5 h | about 0.5 |
| Round 0, 456 items × 3 judges, one job per model (the 9B is the bottleneck) | about 1.5 h | about 2.3 |
| Solved grading, option (a): about 1,370 answers × 2 graders | about 0.5 h | about 0.7 |
| D1 round 1 + self-revision round 1 in parallel (est. 160–230 split items; 3 + 3 jobs) | about 0.6 h | about 2.2 |
| D1 round 2 (3 jobs) | about 0.6 h | about 1.1 |
| **Total** | **about 4 h wall** | **about 7 L4-hours** |

Plain debate (B4) is not in the pre-registration, so it isn't budgeted.

## Power (worth knowing before pre-registering)
- The JudgeBench round-1 effect was D1 vs majority 22 fixed / 9 broken.
- With a similar number of discordant items on 456 BFF items, the exact McNemar test needs at least 22 of 31 in the debate's favour to reach p < 0.05. If the true effect is the JudgeBench one, the power is only about 60%.
- A non-significant BFF result would therefore not rule out an effect of that size.
