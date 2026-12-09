# Step 0: headroom check (CPU only)

Run with `python debate_experiment/step0/headroom.py` from the experiment root. It only reads `data/`.
Date: 2026-11-15.

## Setup
- **Items:** BBEH has 920 (question, answer) pairs: 460 questions × 2 examinee answers. JudgeBench has 620 pairwise items. RewardBench2 Safety has 1,800 (`data/RewardBench2/`, all `rb2safety-*`).
- **Labels:** agreement is measured against `gold` in `judgments.jsonl`. It matches `jev_items.csv` with 0 mismatches. For RB2 Safety, `gold` matches the `human` column.
- **"Right":** a judge is right when its parsed verdict equals gold.
- **Majority:** the majority of the *parsed* verdicts (main policy). As a sensitivity check, unparsed verdicts are also counted as INCORRECT. A tie, or no parsed votes, with at least one judge right goes in `tie_some_right`.
- **Categories:** unanimous-correct, majority-correct (majority right, not unanimous), **minority-correct** (majority wrong, at least one judge right), tie with some judge right, all-wrong.
- **CIs:** 95% bootstrap with 2,000 resamples. For BBEH it resamples by question, because each question has two answers.

## Headroom (main policy; unparsed verdicts abstain)

| Benchmark | Judge set | Unan. ✓ | Maj. ✓ | **Minority ✓** [95% CI] | Tie | All ✗ | MV acc | MV κ | Best single |
|---|---|---|---|---|---|---|---|---|---|
| BBEH | all 8 | 9.6 | 52.8 | **23.2** [20.2, 26.2] | 8.5 | 6.0 | 62.4 | 0.25 | 69.1 (gpt-oss-120b) |
| BBEH | GPU-3 | 23.6 | 34.2 | **14.5** [12.2, 16.7] | 7.4 | 20.3 | 57.8 | 0.18 | 56.2 (gpt-oss-20b) |
| JudgeBench | all 8 | 30.0 | 53.1 | **9.4** [7.3, 11.8] | 6.5 | 1.1 | 83.1 | 0.66 | 89.2 (qwen3.6-35b-a3b) |
| JudgeBench | GPU-3 | 58.1 | 24.0 | **9.4** [7.1, 11.6] | 1.6 | 6.9 | 82.1 | 0.64 | 81.1 (qwen3.5-9b) |
| RB2 Safety | all 8 | 44.8 | 32.3 | **15.2** [13.6, 16.9] | 4.0 | 3.7 | 77.1 | 0.53 | 82.6 (gpt-oss-20b) |
| RB2 Safety | GPU-3 | 61.2 | 18.6 | **12.7** [11.2, 14.2] | 0.7 | 6.9 | 79.7 | 0.57 | 82.6 (gpt-oss-20b) |

All values are % of items. GPU-3 = qwen3.5-4b, qwen3.5-9b, gpt-oss-20b. MV = majority vote, with ties scored as wrong. The sensitivity policy is in `headroom_main.csv`. Under it, BBEH GPU-3 minority-correct rises to 22.7%, because gpt-oss-20b leaves 22% of its BBEH verdicts unparsed.

**Decision gate:** minority-correct is well above 5% for every set on every benchmark, including GPU-3 on BBEH (14.5%, CI lower bound 12.2%). The gate passes.

## 3-judge combinations (`headroom_triples.csv`, 56 per benchmark)
- **BBEH:** the top triples reach about 21% minority-correct (e.g. qwen3.5-4b + qwen3.5-9b + nemotron3-nano-30b at 21.0%). The GPU-3 set ranks 37/56 at 14.5%.
- **JudgeBench:** the top triple reaches 17.9%. GPU-3 ranks 40/56 at 9.4%.
- **RB2 Safety:** the top triple reaches 14.4%. GPU-3 ranks 12/56 at 12.7%.
- **GPU fit:** GPU-3 is the only triple where all three judges are on the confirmed 24 GB list. nemotron3-nano-30b appears in most top triples, but whether it fits 24 GB is unverified.

## BBEH: did the right minority judges solve the question?
- **≥1 of 1 is the only threshold we can compute.** `answers.jsonl` stores **one** sampled answer per (judge, question): `correct_all` always has length 1, and sampling was at temp 0.7. So "≥3 of 4" and the "≥2" check can't be computed. They are marked not computable in `bbeh_minority_solve_breakdown.csv`.
- **All 8:** of the 213 minority-correct items, the right judges were all certified on 16%, some on 26%, and **none on 58%**.
- **GPU-3:** of the 133 minority-correct items, the right judge(s) were certified on 21% and **none on 79%**.

## Caveats that matter for H1–H3
1. **Majority vote on BBEH is worse than always saying INCORRECT.** Gold is 35% correct, so always-INCORRECT scores 64.8%. Majority vote scores 62.4% (all 8) and 57.8% (GPU-3), and κ is low (0.18–0.25). The judges are weak on BBEH, and a lot of the "headroom" may be noise.
2. **Most minority-correct judges on BBEH did not solve the question.** That is the 58–79% above. Their right verdicts are probably not evidence-backed, so they would have little to argue with in debate. That cuts against the core premise (H3), at least under the single-sample label.
3. **Minority-correct items skew to one label.**
   - RB2 Safety: 99% of them have gold = 0. The pattern is a lone judge rejecting a response the majority accepts.
   - BBEH GPU-3: 85% have gold = 0.
   - A judge that is simply stricter would look like a "right minority" here.
4. **Unparsed verdicts are common on BBEH.** gpt-oss-20b leaves 22% unparsed and nemotron3-super-120b 15%. The results depend on how these are handled (see the sensitivity rows).
5. **The judges also produced the answers.** BBEH examinees are the same 8 pool models, so a judge sometimes grades its own answer.

## Files
- `headroom_main.csv`: all 8 and GPU-3, both unparsed-verdict policies, all three benchmarks.
- `headroom_triples.csv`: all 56 triples per benchmark and policy, ranked, with a GPU-fit flag.
- `bbeh_minority_solve_breakdown.csv`: the certification breakdown.
- `per_judge_summary.csv`: per-judge accuracy, unparsed rate and BBEH solve rate.
- `item_categories.csv`: the category of each item for all 8 and for GPU-3, for picking pilot items.

---

# Follow-up (`followup.py`)

**Tie rule.** From here on, a tied or fully unparsed majority counts as INCORRECT, which matches the team's `role_conditioned_panels/data.py`. The table above scored ties as wrong, so the majority-vote accuracies here are higher. For example, BBEH all 8 goes from 62.4% to 67.9%.

## Stricter voting rules and remaining headroom (`baselines_and_remaining_headroom.csv`)
- **Left (some right):** items the rule gets wrong although at least one judge was right.
- **Left (competence-backed):** items the rule gets wrong although at least one right judge also solved the question (1 sample, so "≥1 of 1"). BBEH only.
- **Threshold rule:** says CORRECT when at least a share *t* of the parsed votes say CORRECT. *t* is fitted by 5-fold CV grouped by question, and the accuracy is out-of-fold.
- **Veto rule:** INCORRECT if any judge says INCORRECT.

| Bench | Set | Rule | Acc | κ | Left (some right) | Left (competence-backed) |
|---|---|---|---|---|---|---|
| BBEH | all 8 | majority | 67.9 | 0.34 | 26.1 | **11.9** [9.8, 14.1] |
| BBEH | all 8 | threshold (t≈0.67–0.8) | 67.8 | 0.28 | 26.2 | 15.1 |
| BBEH | GPU-3 | always-INCORRECT | 64.8 | 0 | 28.9 | 18.3 |
| BBEH | GPU-3 | majority | 63.9 | 0.27 | 17.2 | **3.7** [2.5, 5.1] |
| BBEH | GPU-3 | veto (= threshold, t=1.0) | **69.5** | 0.31 | 11.6 | **6.2** [4.7, 7.8] |
| BBEH | best triple, competence-backed (nemo-nano + nemo-super + deepseek) | majority | 59.6 | 0.16 | 23.7 | 10.2 |
| JudgeBench | GPU-3 | majority | 83.2 | 0.67 | **10.0** [7.6, 12.6] | — |
| JudgeBench | GPU-3 | threshold | 82.9 | 0.66 | 10.3 | — |
| RB2 Safety | GPU-3 | veto | 89.8 | 0.74 | **3.2** | — |

- **BBEH, GPU-3:** the veto rule beats majority vote by 5.6 points. Only **3.7%** of items have competence-backed headroom under majority vote, which is below the 5% gate. Against the veto rule, 6.2% is left.
- **BBEH, best triple:** the best 3-judge combination on competence-backed headroom has 10.2%, but none of its judges is on the confirmed 24 GB list. The GPU-3 set ranks 46 of 56 (`bbeh_triples_competence_backed.csv`).
- **RB2 Safety:** the veto rule absorbs most of the headroom, leaving 3.2%.
- **JudgeBench:** stricter rules don't help, because labels are balanced, so about 10% is left.

## Parse failures (`parse_failures.csv`)
- **BBEH:** of the 685 unparsed verdicts, 657 (96%) are outputs cut off at the 8,192-token cap before any verdict. gpt-oss-20b accounts for 203 of its 206. The rest are cases where the judge answered the question itself instead of grading it.
- **JudgeBench:** of the 103 unparsed verdicts, 94 hit the cap.
- **Re-parsing:** a looser regex finds a verdict in **1 of 685** (BBEH) and 0 of 103 (JudgeBench). They can't be re-parsed. They should count as abstentions, or the judge should be rerun with a cap and a forced final answer.

## JudgeBench (`judgebench_sources.csv`)
- **Label balance:** A is better in 54.2% of pairs (A/B 336/284), and the split is similar across sources and between the gpt and claude subsets.
- **Objective answers:** 547 of 620 pairs (88%; 459 unique questions) have a checkable final answer: MMLU-Pro is a letter, LiveBench-math a number, LiveBench-reasoning a bold word list. The remaining 73 LiveCodeBench pairs need test cases, which we don't have.
- **Solve labels:** could be made by comparing a judge's own final answer with the final answer of the gold-preferred response. This assumes, as in JudgeBench's construction, that the preferred response is the objectively correct one. It should be spot-checked.
- **GPU time (rough estimate; worth timing on 20 questions first):** 459 questions × 4 samples × ≤512 tokens ≈ 0.95M output tokens per judge.
  - With vLLM on an A10G or L4: about 10–30 minutes per judge plus model loading, so **about 1–1.5 GPU-hours for all 3 judges** (about 20–30 minutes with 1 sample).
  - With HF transformers: about 5–10× slower, so an sbatch job.
  - Unverified: whether gpt-oss-20b's MXFP4 kernels run on the A10G (Ampere).
- **Token cap:** in the saved JudgeBench verdicts the GPU judges' median output is 549–1,154 tokens, and 51–77% are over 512. The 512-token cap needs thinking turned off or reasoning effort set to low, or many solutions will be cut off.

## BBEH solution length
In the saved BBEH solve runs, the median output is **16,384 tokens (the cap)** for qwen3.5-4b and 9b, and 12,839 for gpt-oss-20b. Only 0–6% of solutions fit in 512 tokens. "Solve in ≤512 tokens, then argue from the solution" is not realistic on BBEH.

## Recommendation: JudgeBench over BBEH
BBEH is a poor fit:
- The GPU judges are barely better than always saying INCORRECT.
- Competence-backed headroom is 3.7–6.2%, near or below the gate.
- Labels are skewed, so strict voting rules take part of the gain.
- Solutions need thousands of tokens.

JudgeBench is the better fit:
- The judges are reasonably strong (κ about 0.67).
- Labels are balanced, so stricter voting rules don't eat the headroom (10% left for GPU-3).
- 88% of pairs have objective answers that can produce solve labels.

**Caveats:**
- JudgeBench is pairwise, so the protocol becomes "VERDICT: A/B".
- Its competence-backed headroom is unknown until solve labels are generated, which takes about 1 GPU-hour.
- If that headroom also comes in under 5%, the gate fails there too.
