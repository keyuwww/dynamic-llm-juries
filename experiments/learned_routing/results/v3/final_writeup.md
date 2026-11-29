### 1. Q1: does combining help?

**Verdict: LIMITED POTENTIAL FROM COMBINING.** Best combined router (C1–C3, chosen per outer fold on inner validation) minus the better of A and B-per (also chosen on inner validation), pooled with equal weight per benchmark: +0.12 pp, 95% CI [-0.59, +0.79]. Decision rule: 'combining helps' if the lower bound > 0; 'limited potential from combining' if the upper bound < SESOI = 2 pp; otherwise inconclusive.

Per benchmark (secondary; no correction for multiple comparisons):
- BBEH: +0.11 pp, 95% CI [-2.07, +2.17] → inconclusive
- JudgeBench: +0.48 pp, 95% CI [-0.81, +1.92] → limited potential from combining
- RewardBench2: -0.39 pp, 95% CI [-1.39, +0.67] → limited potential from combining
- RewardBench2-NonSafety: +0.26 pp, 95% CI [-0.10, +0.63] → limited potential from combining

Mechanism check (mean per-judge test AUC, pooled): C_best 0.6733 vs better component 0.6517 (+0.0216); A 0.6492, B-per 0.6609, C1 0.6756, C2 0.6593, C3 0.6740, B-pooled 0.5829.
Individual combined routers vs the better component (pooled):
- C1: -0.49 pp, 95% CI [-1.26, +0.30] → limited potential from combining
- C2: +0.82 pp, 95% CI [+0.00, +1.67] → combining helps
- C3: +0.67 pp, 95% CI [+0.10, +1.23] → combining helps

### 2. Q2: does routing help at all?

**vs best single judge (val-selected)** (pooled):
- A: Jury-on-Demand-style (kNN / XGBoost): +0.95 pp, 95% CI [+0.04, +1.90] → routing helps
- B-per: EmbedLLM-style, per benchmark: +1.13 pp, 95% CI [+0.37, +1.93] → routing helps
- B-pooled: EmbedLLM-style, 4 benchmarks: -0.66 pp, 95% CI [-1.52, +0.26] → limited potential from routing
- C1: stacking (XGB + B logit): +0.51 pp, 95% CI [-0.46, +1.53] → limited potential from routing
- C2: end-to-end (embedding ‖ hand features): +1.83 pp, 95% CI [+0.93, +2.74] → routing helps
- C3: ensemble (mean of A, B logits): +1.67 pp, 95% CI [+0.80, +2.58] → routing helps
**vs static jury (size tuned on val)** (pooled):
- A: Jury-on-Demand-style (kNN / XGBoost): +0.97 pp, 95% CI [+0.06, +1.87] → routing helps
- B-per: EmbedLLM-style, per benchmark: +1.15 pp, 95% CI [+0.40, +1.89] → routing helps
- B-pooled: EmbedLLM-style, 4 benchmarks: -0.64 pp, 95% CI [-1.54, +0.23] → limited potential from routing
- C1: stacking (XGB + B logit): +0.53 pp, 95% CI [-0.42, +1.47] → limited potential from routing
- C2: end-to-end (embedding ‖ hand features): +1.84 pp, 95% CI [+0.98, +2.70] → routing helps
- C3: ensemble (mean of A, B logits): +1.69 pp, 95% CI [+0.80, +2.58] → routing helps
**vs full 8-judge majority** (pooled):
- A: Jury-on-Demand-style (kNN / XGBoost): +3.19 pp, 95% CI [+2.18, +4.22] → routing helps
- B-per: EmbedLLM-style, per benchmark: +3.37 pp, 95% CI [+2.33, +4.42] → routing helps
- B-pooled: EmbedLLM-style, 4 benchmarks: +1.58 pp, 95% CI [+0.67, +2.45] → routing helps
- C1: stacking (XGB + B logit): +2.75 pp, 95% CI [+1.76, +3.75] → routing helps
- C2: end-to-end (embedding ‖ hand features): +4.06 pp, 95% CI [+3.13, +5.03] → routing helps
- C3: ensemble (mean of A, B logits): +3.91 pp, 95% CI [+2.91, +4.96] → routing helps

Pooled: 14 of 18 router–baseline comparisons meet 'routing helps'.

Aggregation ablation (reliability-weighted − unweighted top-k majority, pooled): A +3.58 [+2.92, +4.26]; B_per +2.93 [+2.28, +3.58]; B_pooled +0.63 [+0.10, +1.16]; C1 +2.26 [+1.72, +2.82]; C2 +2.19 [+1.56, +2.77]; C3 +3.05 [+2.49, +3.67].

### 3. Scope

These conclusions apply to a pool of 8 open-weight judges, binary gold labels, these 4 benchmarks (BBEH, JudgeBench, RewardBench2 safety subset, RewardBench2-NonSafety) and this feature set. They do not test the regime EmbedLLM was built for (many models), and they use neither judge-output features nor graded human scores.

### 4. Limitations

- The target is binary agreement with benchmark gold, not Jury-on-Demand's tolerance around a graded human score.
- One vote per judge per item: no self-consistency or judge-output features.
- Abstentions (unparseable judge outputs) count as incorrect.
- No correction for multiple comparisons across benchmarks, routers or baselines; only the pooled Q1 contrast is the pre-registered decision.
- Adaptations, not replications: 8 judges (vs EmbedLLM's 112 models), accuracy/kappa (not Kendall's tau), a subset of Jury-on-Demand's features, embedding dimension fixed at 8, backends ['tfidf', 'e5'] only.