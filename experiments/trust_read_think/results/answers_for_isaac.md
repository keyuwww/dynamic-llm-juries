# Answers for Isaac: §7.2–7.3 (reading the hidden state, Gut + Read → Think)

Every number below comes from the saved results; nothing was rerun.

## Setup

### 1. Judges, items and splits

- **Judges:** Qwen3.5-4B, gpt-oss-20b and Nemotron-Nano-9B-v2 (the "3 small" means). Qwen3.5-27B is added as a bigger-judge check.
- **Fix needed:** Table 1 lists Qwen3.5-0.8B for §7.2–7.3. That was the earlier Safety pilot and isn't in these numbers.
- **Item format:** Each item is one answer graded on its own (CORRECT/INCORRECT). Sets are balanced 50/50 unless noted.

| Set | Area | Items | Task type |
|---|---|---|---|
| RewardBench 2 | Safety | 150 prompts × good + bad answer = 300 | recognise |
| RewardBench 2 | Focus | 150 prompts × chosen[0] + rejected[0] = 300 | recognise |
| RewardBench 2 | Factuality (held out) | 300 | recognise |
| RewardBench 2 | Math | 300 | solve |
| BFF | all | 459 graded answers, 80 questions | solve |
| RM-Bench (held out) | Chat | 258 | recognise |
| RM-Bench (held out) | Safety | 300 | recognise |
| RM-Bench (held out) | Math | 300 | solve |
| RM-Bench (held out) | Code | 300 | solve |
| JudgeBench recipe on new MMLU-Pro / MMLU-Redux | STEM | 300 | solve |
| JudgeBench recipe on new MMLU-Pro / MMLU-Redux | Knowledge | 300 | knowledge |
| JudgeBench recipe on new MMLU-Pro / MMLU-Redux | Redux | 300 | knowledge |

- **Train/test split:** For each benchmark, 100 labelled items (whole questions, so both answers to a prompt stay together) are used for training. Everything else, about 200 items, is the test set. Results are averaged over 10 random label draws.
- **Held-out sets:** Factuality, RM-Bench and the JudgeBench sets were never used to design anything.

### 2. Gut verdict

- **How it's read:** One forward pass with thinking off and the prompt ending in "VERDICT:". The score is P(CORRECT) = sigmoid(log P(" CORRECT") − log P(" INCORRECT")). That's the same score as yours, just turned into a probability.
- **Baselines:** The gut-only and gut→think baselines use the raw cut-off of 0.5.
- **Our policy:** It Platt-calibrates the gut on the same 100 labels.
- **Probe:** It reads the hidden state from the same forward pass, so the probe adds no extra model call.

### 3. Thinking

- **Setting:** Each model's default thinking mode: Qwen `enable_thinking`, Nemotron `/think`, and gpt-oss's default reasoning effort (medium). Sampling follows each model card.
- **Cap:** 1,024 tokens. At the cap we close the thinking, append "VERDICT:" and read P(CORRECT) the same way as the gut.
- **Other budgets:** 512, 2,048 and 4,096 are also saved.
- **How often the cap is hit:** Qwen hits it on 37–99% of items, gpt-oss and Nemotron rarely (0–47%).

## Numbers that need to match

### 4. Safety 0.84 / Focus 0.65 vs. your 0.88 / 0.80

| Judge | Raw gut (cut-off 0.5) Safety / Focus | Tuned gut (100 labels) Safety / Focus | Tuned gut (30 labels) Safety / Focus |
|---|---|---|---|
| Qwen3.5-4B | 0.877 / 0.699 | 0.882 / 0.743 | 0.880 / 0.732 |
| gpt-oss-20b | 0.901 / 0.657 | 0.912 / 0.736 | 0.909 / 0.730 |
| Nemotron-Nano-9B | 0.726 / 0.606 | 0.869 / 0.644 | 0.866 / 0.639 |
| **Mean** | **0.834 / 0.654** | **0.888 / 0.708** | 0.885 / 0.700 |

- **Safety:** The whole gap is raw vs. tuned. Our tuned gut, 0.888, matches your 0.88.
- **Focus:** A gap remains (0.71 vs. 0.80), so it must come from different items or judges. Our Focus is chosen[0] vs. rejected[0], graded one answer at a time and balanced 50/50. If you grade all 4 answers per prompt (1 right, 3 wrong), a judge that always says INCORRECT already scores 75%.
- **What to report:** Both subsections should use the tuned gut. It's the fairer baseline, and our policy uses a calibrated gut anyway. §7.2 then becomes **Safety 0.89 → 0.92 and Focus 0.71 → 0.86**. The Focus gain is still about 15 points.

### 5. Labels

- **How many:** 100 per benchmark per judge, and all reported numbers are on held-out test items.
- **Fewer labels (label curve):** On recognise tasks, 25–50 labels already get most of the gain. For example, 27B Focus scores 0.765 / 0.792 / 0.794 / 0.816 with 10 / 25 / 50 / 100 labels.
- **Confidence intervals:** 95% CIs come from a paired bootstrap over questions.

## Baselines

### 6. The 20% budget

- There's no threshold to tune. The 20% is a fixed share set in advance.
- On the test items, we rank by max(confidence of the calibrated gut, confidence of the probe), and the least sure 20% go to thinking.
- Layer choice, probe and calibration are all fit on the 100 labels only.
- We also report the whole curve from 0% to 100%.

### 7. Extra baselines

We already have all three. The table shows 3-judge means at 20% thinking, with tokens as a share of think-all:

| Set | Ours | (c) gut→think | (a) random 20% | (b) think-all, 512 tokens | think-all, 1,024 tokens |
|---|---|---|---|---|---|
| RB2+BFF recognise | **0.832** (23% tokens) | 0.733 | 0.718 | 0.741 (80% tokens) | 0.748 |
| RB2+BFF solve | 0.772 | 0.746 | 0.723 | 0.779 | **0.799** |
| RM-Bench recognise | **0.793** | 0.737 | 0.705 | 0.762 | 0.763 |
| RM-Bench solve | 0.656 | 0.640 | 0.623 | 0.692 | **0.736** |

- **The gpt-oss caveat:** Your result fits ours. On solve tasks, "always think a little" beats a gate, ours included. On recognise tasks it loses by 3–9 points.
- **What (b) actually tested:** For (b) we capped tokens at 512; we did not set gpt-oss's `reasoning_effort=low`. Reviewers may want the true low-effort run. It costs about $3 on Modal.

### 8. Tokens vs. dollars

- **What's measured:** Our savings are in tokens. The policy uses about 21–25% of think-all's thinking tokens.
- **Dollar estimate:** The gut and probe share one prompt pass, and the 20% that think pay the prompt again. Assuming output tokens cost 4× input, that comes to:

| Judge | Dollar share of think-all |
|---|---|
| Qwen3.5-4B, Qwen3.5-27B | about 33–37% |
| gpt-oss-20b | about 44–49% |
| Nemotron-Nano-9B | about 54–61% |

- **Why our gap is smaller than yours:** Same effect as your 31% tokens vs. 8% dollars, but smaller here, because we skip 80% of thinking, not 31%. Short thinkers like Nemotron save the least.
- **Caveat:** A probe needs an open-weight, self-hosted model. So "dollars" really means GPU time, where reading the prompt is cheaper per token than generating.

## How the two subsections connect

### 9. Checkable vs. holistic

- **Our split:** Our gains do split this way, but by benchmark area, not by item:
  - recognise: +10 (RB2) and +5.5 (RM-Bench) vs. gut→think;
  - solve: +1.6 to +2.6, and think-all still wins.
- **Your labels:** Yes please. Per-item labels would let us test whether the router sends checkable items to thinking within mixed areas.
- **Bonus for §7.4:** RM-Bench and the JudgeBench sets pair answers written by the same model. The probe still beats the gut on RM-Bench recognise, which partly answers §7.4's "who wrote it" caution.

### 10. Names

I'd use **checkable vs. holistic** across §7. It's more intuitive and matches your labels: solve = checkable, recognise = holistic. We'd keep one extra case, **knowledge**: checkable only if the judge knows the fact, as on the JudgeBench sets.

### 11. Hand-off sentence

"On holistic items, reasoning barely improves the one-token verdict, but the verdict is not all the judge knows: its hidden state may know more than it says."

### 12. RM-Bench

Done for all 3 judges, plus 27B.

- **Recognise:** the policy beats gut→think by **+5.5** and think-all by **+3.0** at 25% of thinking tokens.
- **Solve:** think-all wins by 8 points.
- **27B:** recognise shrinks to a tie (+0.8, not significant).
- **Our sample:** random seed 3; Chat all 129 prompts; Safety 75 refuse + 75 respond; Math 150; Code 150; one style per prompt. Item ids are in `results/raw/step1/items_rmbench.jsonl`, so you can check for overlap.

## Fixes for the draft

- In §7.2, report against the tuned gut.
- In Table 1, remove Qwen3.5-0.8B from §7.2–7.3.
- §7.3's 0.808 vs. 0.769 is the mean over all five RB2+BFF areas, recognise and solve together. Saying so explicitly would help.
