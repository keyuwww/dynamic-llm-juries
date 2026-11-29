# Brief: Evidence-based debate among LLM judges, targeted at minority-correct items

## Context

We're a Harvard AC297R team working with Kensho on **dynamic LLM juries**: choosing, per question, which LLM judges grade a response, measured by agreement with human labels (Cohen's κ).

What we already know:

- **No Free Labels** (Kensho's paper): without a reference answer, a judge agrees with human experts mainly on questions it can answer correctly itself.
- **Plain debate among judges rarely beats a simple majority vote.** Most gains come from the vote, and judges conform under peer pressure (Choi et al., NeurIPS 2025; Hu et al., NeurIPS 2025; Weng et al., ICLR 2025).
- **Debate has helped when:**
  - the debaters are different models (ReConcile, ACL 2024)
  - one side has information the others lack (Khan et al., ICML 2024)
  - agents' confidence is trustworthy and they start out disagreeing (Zhu et al., Findings of ACL 2026)
  - a separate judge makes the final call (Yao et al., 2025)
- **Our team's probes:** Minh trained linear probes on judge activations to predict whether a verdict is right. Ingrid found judges "know more than they say" on safety items.

## The idea

Majority vote has a hard limit. When only a **minority** of judges can solve a question, the vote goes the wrong way however you count. Debate is the only way the minority can convince the others.

We test a debate designed to win on exactly those items:

1. Judges solve the question first, so they have evidence.
2. They vote independently.
3. They debate **only** when they disagree.
4. They argue with their worked solutions, not rhetoric.
5. The final decision weights judges by a competence signal rather than counting heads.

## Hypotheses

- **H1 (headroom):** On our benchmarks, a meaningful share of items are *minority-correct*: the majority verdict is wrong, but at least one judge is right.
- **H2 (main result):** Evidence-based, competence-weighted debate on split items beats:
  - majority vote
  - the best single judge
  - competence-weighted voting *without* debate
  - plain debate

  The gains should concentrate on minority-correct items.
- **H3 (mechanism):** The gain comes from wrong → right flips by judges that couldn't solve the question, moving toward judges that could, with fewer right → wrong flips than plain debate.
- **H4 (optional add-on):** Accepting a flip only when the judge's probe score also moves blocks harmful conformity and improves accuracy further.

## Step 0: headroom check (CPU only; do this first)

Use existing saved verdicts (Minh's saved verdicts from the team's 8-judge pool, plus human labels) to compute, per benchmark and for the judge set we plan to use, the share of items that are:

- unanimous and correct
- majority-correct
- **minority-correct** (majority wrong, at least one judge right)
- all wrong

Also break minority-correct items down by whether the correct judge(s) solved the question (from the solve labels).

**Decision gate:** if minority-correct items are under about 5% on BFF, report this and try another judge set or benchmark before running any debate. Debate cannot beat majority vote by more than this share.

## Setup

**Judges:** three open-weight models from **different families** that fit a 24 GB GPU. Suggested:

- Qwen3.5-9B
- gpt-oss-20b (check that it fits)
- one ≤9B model from a third family (e.g. Llama-3.1-8B-Instruct or Ministral-8B), if solve labels exist or can be generated

Fall back to Minh's set (Qwen3.5-4B, Qwen3.5-9B, gpt-oss-20b) if needed.

**Benchmarks:** start with **BFF-Bench (459 items)**. Add RewardBench-2 Safety and JudgeBench once the pipeline works.

**Prompts:** reuse the team's judge prompts (`prompts.py` in Minh's code), extended for solve-then-judge.

**Decoding:** temperature 0, fixed seeds, capped lengths:

| Output | Max tokens |
| --- | --- |
| Solution | 512 |
| Debate message | 256 |

## Protocol per item

**Round 0 (independent):** each judge, separately:

1. Writes its own short solution to the question.
2. Compares the response against it.
3. Outputs `VERDICT: CORRECT` or `VERDICT: INCORRECT`.

Save the probability of the verdict token (logits). For open-weight judges, also save the activation at the verdict token.

**If all judges agree:** stop; that is the final verdict.

**If judges disagree:** run up to 2 debate rounds.

- **What each judge sees:** the other judges' solutions and verdicts, plus a short message pointing to the specific step or number where they think another judge is wrong.
- **The rule for changing a verdict:** "Change your verdict only if shown a concrete error in your own solution or a calculation you can verify. Don't change it because others disagree."
- **Optional v2:** let judges run a short Python calculation for BFF arithmetic, and include the output as evidence.

**Final decision:** a competence-weighted vote. Weights come from a competence signal:

- **Oracle:** the solve label (an upper bound; not usable in deployment)
- **Predicted:** the judge's logit confidence in its own solution, Minh's probe score, or agreement between its round-0 solution and the other judges' solutions

## Conditions

Every condition runs on the same items with the same judges.

| ID | Condition | Purpose |
| --- | --- | --- |
| B1 | Best single judge | Baseline |
| B2 | Majority vote of round-0 verdicts | Main baseline |
| B3 | Competence-weighted vote, no debate (predicted weights) | Separates the effect of debating from the effect of weighting |
| B4 | Plain debate on all items (see others' verdicts and rationales, revise, equal vote; Hu et al. style) | Standard debate baseline |
| B5 | Minh's escalate-to-a-stronger-judge results, if available | Team baseline |
| D1 | Evidence debate on split items, equal-weight final vote | Effect of the debate design |
| **D2** | **D1 + competence-weighted final vote (predicted weights)** | **Main method** |
| D3 | D1 + oracle-weighted final vote | Upper bound |
| D4 (optional) | D2 + only accept flips the judge's probe supports | H4 |

**Key comparisons:**

| Comparison | Question it answers |
| --- | --- |
| D2 vs B3 | Does debate add anything beyond weighting? |
| D2 vs B2 | Does it beat majority vote? |
| D1 vs B4 | Does the evidence design beat plain debate? |

## What to measure

- **Agreement with human labels:** accuracy and κ, for all items **and** for the minority-correct subset separately.
- **Flip matrix for each debate condition:** for every verdict change, record:
  - direction (right → wrong / wrong → right)
  - whether the flipping judge solved the question
  - whether the judges it moved toward solved it
- **Agreement among judges vs agreement with humans,** before and after debate.
- **Cost:** tokens per condition. Debate only runs on split items, so report the share of items debated.
- **Uncertainty:** bootstrap 95% confidence intervals over items for all headline numbers.

## Engineering constraints

- **Hardware:** Harvard OnDemand Jupyter, NVIDIA A10G (24 GB). Interactive sessions last about 2 hours. Batch jobs via `sbatch -p gpu` (L4, 24 GB) can run up to 2 days.
- **Checkpointing:** write results incrementally (one JSONL line per item per round) and make every script resumable. A session can end at any time.
- **Pilot first:** run about 30–50 split items end to end before scaling up.
- **Package installs:** install packages into a persistent environment (`pip install --user` or a conda env). Use vLLM if it installs cleanly; otherwise use Hugging Face transformers. Activations need a forward pass with `output_hidden_states=True` (see Minh's `acts_from_gen.py`).
- **Model cache:** set `HF_HOME` to a directory with enough space.
- **Shared data:** don't modify or delete any shared data or team files. Write everything to a new folder, e.g. `debate_experiment/`.
- **Ask before:** anything that costs money (Modal credits, paid APIs), and before deleting anything.

## Inputs needed

- BFF-Bench items, responses and human labels.
- Solve labels: whether each judge answered each question correctly.
- Saved verdicts from the team's judge pool, for Step 0.
- Minh's code: `prompts.py`, `judge_data.py`, `vllm_generate.py`, `acts_from_gen.py`, and the `role_conditioned_panels` folder it imports from.
- Minh's probe weights or scores, only for the predicted weights and D4.

If anything is missing, stop and list what's needed rather than guessing.

## Deliverables

1. Code in `debate_experiment/`, with a README on how to run each step.
2. Step 0 headroom table, per benchmark.
3. Raw outputs: solutions, transcripts, per-round verdicts, logits and activations.
4. A results table: conditions × {accuracy, κ, accuracy on minority-correct items, tokens}, with confidence intervals.
5. The flip matrix, and a half-page summary: what supports or contradicts H1–H4, plus caveats.

## Order of work

1. Load and align data (items, human labels, solve labels, saved verdicts).
2. Step 0 headroom check, then the decision gate.
3. Round 0 (solve-then-judge) for the chosen judges on BFF. This gives B1, B2 and B3.
4. Pilot D1 and D2 on 30–50 split items; fix prompts.
5. Full runs of D1–D3 and B4.
6. Optional: D4, the other benchmarks, and Python tool use.
