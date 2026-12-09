# PREF: plan for question 2, the expert-reference ablation

Nov 24, 2026. PREF, team GX, $0.

**TLDR:** the 2 × 2 already exists at $0 on BFF and CMT (OX02 arms A and B: 3 jurors, 2 families, gut and reasoned, one session). There the reference flips reasoning's gain, in raw accuracy: from +3.9 to −1.4 points on BFF, and from +8.8 to +0.7 on CMT. The checkable leg is nearly known on finance and math; what remains is confirming it off finance. The holistic leg is close to untestable: every set with a reference is 90 to 100% REASONING or MIXED by Claude's labels.

## 1. Saved reference reads

| source | contents | use |
|---|---|---|
| `overturn/scale/OX02/pairs.csv`, arms A and B | BFF 799, CMT 228. oss20, oss120, q36; gut and reasoned; no reference and full reference | **Primary 2 × 2.** Arm A is BRIEF33's WRH reads (all ids match) |
| `full/pick2_keys_not_solutions/runs/` | same answers. 20b gut and reasoned; arms none, full, key, wrong key | session drift, key vs full, placebo |
| `fleet_oct15/data/` (`jev_p_ref`) | BFF 456 (inside the 799). 8 reasoned judges and JEV one-pass scores, none vs human | descriptive only: no within-judge gut |
| `overturn/gutnext` | REF1 and KEY1 were specified and never run | reuse their item builds |

## 2. Benchmarks with references

| set | reference | Claude labels (R / M / H) | new reads |
|---|---|---|---|
| BFF | expert, full | 640 / 150 / 9 | no |
| CMT | expert-corrected, full | 211 / 10 / 7 | no |
| FinanceBench `fb_closed`, 500 | PatronusAI `answer` | 466 / 34 / 0 | yes |
| PPE math, gpqa, mmlupro, 450 pairs | `gold_answer` key | 450 / 0 / 0 | yes |
| MT-Bench B1 math and reasoning, 296 pairs | CMT's corrected references (same 20 questions) | 258 / 14 / 24 | yes |
| BBEH, 207 | `target` key | 175 / 23 / 9 | yes |
| HealthBench | physician `ideal_completions` (`openai/healthbench` main file) | 53 H, 613 M overall | only if 150 or more items join (PINV checks this at $0) |

**Excluded:**
- LegalBench and ProcessBench: the reference equals the label.
- JudgeBench, RB2, HelpSteer3, WritingPrefBench and XSTest: no reference.
- MT-Bench coding: GPT-4 references, 37.5% wrong per NFL.

## 3. Prompts

NFL (2503.05061, sec. 4) keeps "the prompt identical except for the text of the reference". We do the same, on the in-house template, so the saved reads stay comparable:
- **Instruction:** the kit instruction the no-reference read used, unchanged.
- **Reference block:** `EXPERT REFERENCE ANSWER for the final question (treat as ground truth):\n{ref}\n\n`, inserted just before the user text's final line, as in OX02 arm B and Pick 2 `full` (assert one match).
- **No-reference arm:** the same prompt without the block.
- **Reads:**
  - gut: 1 token after `VERDICT:`, no thinking, T 0;
  - reasoned: 4,096 tokens (oss), 6,144 (Qwen);
  - seed 201.

## 4. Design

- **Cells:** reference (none or with) × read (gut or reasoned) × juror (oss20, oss120, q36), crossed with Claude's checkability label. Add Q1's difficulty if it is frozen by then.
- **New sets:** both arms run fresh on Modal, in one session.
- **Estimand:** `I = gain_ref − gain_none`, where gain = reasoned − tuned gut.
  - The tuned gut is fit per arm on the same 30 calibration labels.
  - Raw gut is secondary.
  - 95% question-cluster bootstrap.
- **Splits:** BFF and CMT are already seen, so they are discovery only. Confirmation is the new sets, 50/50 by sha256 of `BRIEF34:REF:<qcluster>`.
- **Placebo:** a mismatched reference (hashed derangement within each subset) on the dev halves of FinanceBench and PPE. The gut should fall to its no-reference level or below.

## 5. Hypotheses and bars

- **H2a, checkable (REASONING and MIXED), confirmation sets pooled.**
  - **Holds** if the upper bound of `I` is below 0 and the upper bound of `gain_ref` is at most +1.0.
  - **Fails** if the lower bound of `gain_ref` is above +3.0.
  - Holds: one-token grading is the default wherever a reference exists. Fails: C1's result is specific to BFF.
- **H2b, flip on holistic:** holds if the lower bound of `I_HOL − I_CHK` is above 0. Only about 200 items in 80 clusters qualify, so the detectable effect is about 8 points. Expect **unresolved**, and say so in advance.
- **H2c, less everywhere:** `I` below 0 in both classes.
- **Secondary:** full vs key, family, benchmark, Pick 2 drift, dollars per answer.

## 6. Sizes and cost

- **Reads:** about 10,100 juror-item units, each with a gut and a reasoned read: FinanceBench 1,500 and PPE 1,350, MT-Bench 888 and BBEH 621 per arm, plus 1,425 placebo units. HealthBench adds up to 2,880 per arm.
- **Cost:** about $6 at measured Modal rates (oss120 about $0.0002 a read, q36 about $0.001). Budget $12 to $18 for long BBEH traces and prefill, about $6 for HealthBench and $3 for cold starts. That stays under $40, and PINV replaces these with metered numbers.
- **Order:**
  1. pilot, 12 per subset;
  2. gate, parse rate 0.90 or more;
  3. dev;
  4. skeptic;
  5. confirmation.

  Check `ledger/modal_meter.json` against 56.071 before each batch.

## 7. Novelty and risks

- **Prior work:** NFL Table 13 (reasoning effort with a reference: "little overall impact"), SLMJury 2606.07810 (math), C1 (+4.1 accuracy, BFF) and OX02 P4.
- **New here:** the per-item label crossing and the unseen benchmarks.
- **Risks:**
  - the holistic leg is thin;
  - key vs full tracks the benchmark;
  - Tinker (BFF, CMT) vs Modal (new sets);
  - a reference is an expert label, so this is a mechanism result, kept apart from Q1.

<!-- done -->
