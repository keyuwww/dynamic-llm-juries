**SMOKE TEST: one benchmark, one outer fold. These numbers are NOT results.**

### 1. Q1: does combining help?

**Verdict: LIMITED POTENTIAL FROM COMBINING.** Best combined router (C1–C3, chosen per outer fold on inner validation) minus the better of A and B-per (also chosen on inner validation), pooled with equal weight per benchmark: +0.42 pp, 95% CI [-0.21, +1.10]. Decision rule: 'combining helps' if the lower bound > 0; 'limited potential from combining' if the upper bound < SESOI = 2 pp; otherwise inconclusive.

Per benchmark (secondary; no correction for multiple comparisons):
- RewardBench2-NonSafety: +0.42 pp, 95% CI [-0.21, +1.10] → limited potential from combining

Mechanism check (mean per-judge test AUC, pooled): C_best 0.6482 vs better component 0.5765 (+0.0717); A 0.5765, B-per 0.6494, C1 0.6620, C2 0.6452, C3 0.6482, B-pooled 0.6453.
Individual combined routers vs the better component (pooled):
- C1: +0.92 pp, 95% CI [-0.22, +2.12] → inconclusive
- C2: +0.71 pp, 95% CI [-0.50, +1.88] → limited potential from combining
- C3: +0.42 pp, 95% CI [-0.21, +1.10] → limited potential from combining

### 2. Q2: does routing help at all?

**vs best single judge (val-selected)** (pooled):
- A: Jury-on-Demand-style (kNN / XGBoost): +3.25 pp, 95% CI [+1.88, +4.79] → routing helps
- B-per: EmbedLLM-style, per benchmark: +3.18 pp, 95% CI [+1.83, +4.66] → routing helps
- B-pooled: EmbedLLM-style, 4 benchmarks: +3.75 pp, 95% CI [+2.50, +5.10] → routing helps
- C1: stacking (XGB + B logit): +4.17 pp, 95% CI [+2.54, +5.86] → routing helps
- C2: end-to-end (embedding ‖ hand features): +3.96 pp, 95% CI [+2.50, +5.53] → routing helps
- C3: ensemble (mean of A, B logits): +3.68 pp, 95% CI [+2.27, +5.27] → routing helps
**vs static jury (size tuned on val)** (pooled):
- A: Jury-on-Demand-style (kNN / XGBoost): -0.28 pp, 95% CI [-1.19, +0.71] → limited potential from routing
- B-per: EmbedLLM-style, per benchmark: -0.35 pp, 95% CI [-1.38, +0.73] → limited potential from routing
- B-pooled: EmbedLLM-style, 4 benchmarks: +0.21 pp, 95% CI [-0.70, +1.26] → limited potential from routing
- C1: stacking (XGB + B logit): +0.64 pp, 95% CI [-0.56, +1.92] → limited potential from routing
- C2: end-to-end (embedding ‖ hand features): +0.42 pp, 95% CI [-0.67, +1.60] → limited potential from routing
- C3: ensemble (mean of A, B logits): +0.14 pp, 95% CI [-0.98, +1.35] → limited potential from routing
**vs full 8-judge majority** (pooled):
- A: Jury-on-Demand-style (kNN / XGBoost): +0.35 pp, 95% CI [-0.79, +1.57] → limited potential from routing
- B-per: EmbedLLM-style, per benchmark: +0.28 pp, 95% CI [-0.92, +1.58] → limited potential from routing
- B-pooled: EmbedLLM-style, 4 benchmarks: +0.85 pp, 95% CI [-0.42, +2.24] → inconclusive
- C1: stacking (XGB + B logit): +1.27 pp, 95% CI [+0.00, +2.53] → inconclusive
- C2: end-to-end (embedding ‖ hand features): +1.06 pp, 95% CI [-0.22, +2.41] → inconclusive
- C3: ensemble (mean of A, B logits): +0.78 pp, 95% CI [-0.50, +2.14] → inconclusive

Pooled: 6 of 18 router–baseline comparisons meet 'routing helps'.

Aggregation ablation (reliability-weighted − unweighted top-k majority, pooled): A +1.34 [+0.32, +2.42]; B_per +0.28 [-0.57, +1.25]; B_pooled +1.41 [+0.52, +2.50]; C1 +1.13 [+0.07, +2.20]; C2 +0.71 [-0.14, +1.73]; C3 +1.56 [+0.67, +2.57].

### 3. Scope

These conclusions apply to a pool of 8 open-weight judges, binary gold labels, these 4 benchmarks (BBEH, JudgeBench, RewardBench2 safety subset, RewardBench2-NonSafety) and this feature set. They do not test the regime EmbedLLM was built for (many models), and they use neither judge-output features nor graded human scores.

### 4. Limitations

- The target is binary agreement with benchmark gold, not Jury-on-Demand's tolerance around a graded human score.
- One vote per judge per item: no self-consistency or judge-output features.
- Abstentions (unparseable judge outputs) count as incorrect.
- No correction for multiple comparisons across benchmarks, routers or baselines; only the pooled Q1 contrast is the pre-registered decision.
- Adaptations, not replications: 8 judges (vs EmbedLLM's 112 models), accuracy/kappa (not Kendall's tau), a subset of Jury-on-Demand's features, embedding dimension fixed at 8, backends ['tfidf', 'e5'] only.