VERDICT: PARTIAL

# LIT: is "route the judge's reasoning per item by checkability" new?

Nov 23, 2026. Agent LIT, team CR, $0. `PROTOCOL.md` did not exist when this was written, so nothing here binds it. 44 logged
queries (`lit_work/searches.log`: 39 arXiv, 5 web; the web ones returned off-topic Bing pages and were not used). Every arXiv id
below was fetched from its abstract page this session. Full text was read for the 6 closest (`lit_work/*.txt`).

**TLDR:** every piece is published on its own. Reasoning pays where answers are computed (Sprague). For judges, a one-pass verdict
matches reasoning where it "can be read off the text" and its confidence marks that boundary (JEV-as-a-Judge). A one-token margin
gates reasoning inside one judge (CAMEL, F/S-RM). Content routers switch reasoning on per query (Semantic Router, Think When Needed,
DRR). JudgeLRM even had GPT-4 label each judge item "needs reasoning or not" (kappa 0.82 against humans), but used the label only to
explain domain-level gains. Nobody has used a **blind, per-item checkability label from a separate strong LLM, with no training**, to
decide when an **off-the-shelf judge** reasons, with that judge's **own calibrated one-token gut** on the other branch, and scored it
**across many held-out benchmarks against always-reason and a topic rule** under pre-registered bars. That combination, and the
item vs topic comparison where topic already failed (−4.2 points [−6.3, −1.8]), is our delta.

## The 5 closest (full text read)

**1. 2609.26550, JEV-as-a-Judge: Accept When Confident, Escalate When Unsure (Sep 2026). Closest in finding.**
- **Shown:** a decision-only judge (label probabilities, no text) is within about 2 points of GPT-6 "wherever the verdict can be read
  off the text" (chat, refusals, grounded factuality) and trails where it "must derive or check a result": expert knowledge −7.0,
  code −12.9, math −14.3, logic −27.6 points. "A skill splits the same way across benchmarks": code-repair pairs with visible bugs
  tie, LiveCodeBench trails by 21.4. A confidence cascade with τ = 0.9 frozen in advance beats GPT-6 by +0.93 [0.24, 1.66] points
  on 1,610 held-out pairs, escalating 31.5% at 41% of the fee. A pre-specified live test on 570 pairs from PPE and JudgeBench
  matched GPT-6 exactly. Routing weakens on style-adversarial pairs and reference-free prose.
- **Not shown:** routing by the item's content type. The read-off vs derived split is a post hoc skill breakdown; the router is
  confidence only. The first stage is a separate purpose-built model, not the judge's own gut.
- **Delta:** we route by a content label, and both branches are the same judge. This is also the paper a reviewer will cite to say
  "just gate on confidence", so we need a margin-gate baseline (see below).

**2. 2504.00050, JudgeLRM: Large Reasoning Models as a Judge (Mar 2025, v3 Nov 2025). Closest in labeller.**
- **Shown:** GPT-4 rated each PandaLM item's "reasoning needed to judge" on 1 to 10 (5+ counts as needed). Against 100 hand labels,
  kappa was 0.82. SFT gains fall as a domain's reasoning share rises (slope −0.41, R² 0.53 over 5 domains); RL gains rise with it
  (R² 0.95). The appendix notes the label is not set by question type: judging one math item needed no reasoning, judging one
  writing item did.
- **Not shown:** the label is used only for domain-level correlation of training gains. It never routes inference, never compares a
  gut and a reasoned read, and never leaves PandaLM.
- **Delta:** we use the same kind of label as a router, at item level, across benchmarks. Their kappa 0.82 is a useful reference
  for our kappa bar of 0.5.

**3. 2510.08731, When to Reason: Semantic Router for vLLM (Oct 2025, NeurIPS MLSys workshop). Closest in mechanism.**
- **Shown:** a fine-tuned ModernBERT classifies each query (trained on about 12K MMLU-Pro items over 14 domains) and turns reasoning
  on only where useful. On MMLU-Pro with Qwen3-30B-A3B: +10.24 points accuracy, −48.5% tokens and −47.1% latency against direct vLLM
  inference. Savings sit in history, law and health.
- **Not shown:** judges; any label other than domain; any held-out benchmark (trained and tested on MMLU-Pro).
- **Delta:** it is a trained topic router for solvers. Our TOPIC policy is its judge analogue, and it already failed out of
  distribution in our data. The per-item label is the step it does not take.

**4. 2601.18146, Think When Needed: Model-Aware Reasoning Routing for LLM-based Ranking (Jan 2026, v2 Jul 2026).**
- **Shown:** a gradient-boosted router head on pre-generation features (ranking dispersion plus yes-probabilities from a
  ChatGPT-built diagnostic checklist) picks Think or Non-Think per instance. MovieLens with Qwen3-4B: +6.3% NDCG@10 at −49.5%
  tokens. Non-Think beats Think on 35% of MS-MARCO instances (Qwen3-14B). "Self-select" (the LLM picks its own mode) is near
  random (0.209 vs 0.207, router 0.216, MovieLens Qwen3-8B). The ideal mode for the same instance differs across models, and the
  authors warn the router may degenerate under distribution shift.
- **Not shown:** judging, a calibrated gut branch, no-training routing, or cross-dataset transfer.
- **Delta:** ours needs no router training and is tested out of distribution by design. Their model-specific ideal mode is a real
  threat to a model-agnostic label: we should report CLAUDE-ROUTE per judge, not only pooled.

**5. 2603.20212, Fast-Slow Thinking RM (Mar 2026).**
- **Shown:** one Qwen3 RM gives a first-token A/B verdict and escalates to CoT when both its margin and a token-confidence score fall
  below thresholds set once on training data. Qwen3-8B hybrid scores 84.3 vs 84.2 always-slow, with tokens saved 39.1% on
  RewardBench, 22.3% on RM-Bench and only 6.2% on JudgeBench. On JudgeBench the fast rate is 2.8% (knowledge) to 28.6% (coding),
  so confidence routing does not save where items are checkable.
- **Not shown:** off-the-shelf judges, content-based routing, benchmarks beyond three.
- **Delta:** same two-branch structure, different router. Their 6% savings on JudgeBench shows margin gates alone save little on
  checkable sets; a content label should save more on holistic sets and nothing on checkable ones, which is testable.

Also read in full: **2608.30224, The Differential Reasoning Router (Aug 2026).** Supervised heads on cached multimodal embeddings
route between Gemini 2.5 Flash Lite with thinking off and on, plus human review, in one e-commerce annotation workflow. It matches
the best confidence router at over 60% reasoning-token savings. Joint failures of both modes concentrate in subjective rules, while
objective rules are "directly verifiable". This is the checkable vs holistic pattern for annotators, from one workflow, with a
trained router.

## Other relevant work (abstracts fetched)

| Id | What it showed | Why it is not our claim |
|---|---|---|
| 2409.12183 To CoT or not to CoT | CoT helps mainly on math and logic; on MMLU only items with "=" gain; "CoT can be applied selectively" | Solvers, net accuracy; the "=" rule is a lexical router we could add as a free baseline |
| 2602.20670 CAMEL | Verdict-token log-prob margin tracks correctness; reflect only below a margin; RL-trained, 82.9% on 3 RM benchmarks | Trained RM, confidence router |
| 2611.00505 To Jev or Not to Jev | 5 of 14 System-1 models match GPT-5.6 without reasoning; reference-guided ones match reasoning judges on JudgeBench | Separate models, no routing by item type |
| 2509.13332 Explicit Reasoning Makes Better Judges | Thinking about 10 points better on RewardBench for Qwen3 0.6B to 4B; on Safety, rubrics beat thinking | No routing; small models |
| 2608.19802 Stopping and Routing LLM Judge Panels | Routes specialist judges on declared slices from a small labelled audit set | Routes judges, not reasoning; slices are declared, i.e. topic |
| 2510.20369 Ask a Strong LLM Judge when Your RM Is Uncertain | Uncertainty routing from a scalar RM to a reasoning judge beats random calls | Two models, confidence router |
| 2505.20664 Self-Route, 2505.14631 LHRM, 2505.13379 Thinkless, 2505.11896 AdaCoT | Trained think or no-think selection in solvers, 30% to 55% token savings | Trained, solvers |
| 2611.16961 Value of Thinking (HDM) | Self-routing block estimates the value of thinking from one forward pass, zero-or-T tokens | Trained, hidden-state router (Minh's lane) |

## What a reviewer would say is "not new"

- "Reason on math and code, skip on taste." Shown by Sprague for solvers and by JEV for judges. The finding that checkable items gain
  more is a replication; only the routing result and its transfer are new evidence.
- "A one-token margin can gate reasoning." Shown by CAMEL and F/S-RM. Our gut branch is not new; the router is.
- "An LLM can label whether judging needs reasoning." Shown by JudgeLRM (kappa 0.82). Our label reliability check is a replication.

## Our exact delta

1. **Router:** a blind label from a separate strong LLM (question and answer text only, no gold, verdict, benchmark or subset
   name), zero training, versus confidence gates (JEV, CAMEL, F/S-RM) and trained routers (Semantic Router, Think When Needed, DRR).
2. **Two reads of one judge:** the same off-the-shelf judge's tuned gut (30 calibration labels per judge × subset) vs its reasoned
   read. JEV and F/S-RM use a purpose-built first stage.
3. **Held-out transfer:** about 23 subsets across BFF-Bench, RewardBench 2, JudgeBench, MT-Bench, BBEH, PPE and six sweep
   benchmarks, including benchmarks with no categories. No published router of reasoning is tested this widely out of distribution.
4. **Item vs topic, head to head:** where the topic rule already failed in our data. This directly tests JEV's remark that a skill
   "splits the same way across benchmarks", i.e. that checkability is an item property.

Useful either way: if CLAUDE-ROUTE holds, a free item label replaces both topic rules and per-subset tuning. If it fails while the
post hoc calibration gate holds (−0.3 [−1.1, +0.4] in `overturn/sweep/final/RESULTS.md`), checkability is not readable from the
item text, which argues for confidence or calibration routing instead.

## Suggestions for PROTOCOL.md (not yet frozen)

- **Add a CONF-ROUTE baseline:** reason only where |g| is below a cut fit on the same 30 calibration labels. Without it, the obvious
  review is "JEV and F/S-RM already do this". Also report LABEL AND CONF (gut only on HOLISTIC items with a confident margin).
- **Add Sprague's "=" rule** as a free lexical router baseline (no new calls).
- **Report per judge**, given Think When Needed's finding that the best mode for an item differs across models.
- **Report tokens saved on REASONING-heavy sets** next to F/S-RM's 6% on JudgeBench, the published reference point.

<!-- done -->
