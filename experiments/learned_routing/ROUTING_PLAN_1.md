# Plan: does combining EmbedLLM-style judge embeddings with Jury-on-Demand-style routing help?

## Files
- **Target:** `learned_routing_causal_followup.ipynb`. Sections 0–13 are the same as `learned_routing_experiments_fast-3.ipynb`; it adds §14, a causal follow-up on uppercase ratio. Save your work as `learned_routing_experiments_v3.ipynb`. Do not modify the original notebook or anything under `data/` or `results/causal/`. Write new outputs to `results/v3/` so the v2 results stay intact.
- **Reference only:** `judge_embedding_vs_features (1).ipynb` (the filename has a space and parentheses). Port its `JudgeEmbed` model and the gradient-check cell. Rewriting it in PyTorch is fine, since sentence-transformers already installs torch. Keep a gradient or sanity check for any model you write by hand.

## Framing
Call the methods "EmbedLLM-style judge embeddings" and a "Jury-on-Demand-style reliability router". Say they are adaptations, not replications. Add a short "Relation to the papers" subsection to the Methodology that lists these differences:
- **Target:** the label is binary agreement with benchmark gold. Jury-on-Demand instead labels a graded judge score as reliable when it falls within a tolerance of the human score.
- **Pool size:** 8 judges, versus EmbedLLM's 112 models. EmbedLLM's main advantage, compressing many models into vectors, cannot show up with 8.
- **Metrics:** accuracy and kappa instead of Kendall's tau, because the gold labels are binary.
- **Features:** a subset of Jury-on-Demand's linguistic features. There are no features from the judges' own outputs, since each judge cast one vote per item.

## Pre-registered questions and decision rule
Write these into the notebook before any results cells, and don't change them after seeing results.

- **Q1 (the main question): does combining help?** Compare the best combined router (C1–C3 below) with the *better of its two components* (A or B). Measure test accuracy of the weighted jury, plus mean per-judge AUC as the mechanism check.
- **Q2: does routing help at all?** Compare every router with the best single judge, the static jury with validation-tuned size, and the full 8-judge majority.
- **Smallest effect of interest:** 2 percentage points of accuracy. Set this as a constant `SESOI_PP = 2.0`.
- **Pooled estimate:** the difference between methods, averaged with equal weight per benchmark. Its 95% CI comes from a group bootstrap stratified by benchmark (2,000 resamples of question groups within each benchmark).
- **Conclusion rule for Q1:**
  - **"Combining helps":** the pooled CI lower bound is > 0.
  - **"Limited potential from combining":** the pooled CI upper bound is < `SESOI_PP`, meaning a gain of 2 pp or more is ruled out.
  - **"Inconclusive":** anything else. Say plainly that the data can't tell these apart.
- Report the same three-way verdict per benchmark as a secondary result. Note that no correction for multiple comparisons is applied.

## Primary analysis: nested, grouped 5-fold cross-validation
The current 20% test sets (133–1,403 items) are too small for a null result to mean much. For the primary analysis, use an **outer 5-fold CV over question groups**, so every item is tested exactly once:
- Inside each outer fold, split the training groups 75/25 into inner train and validation. Run the validation grid and model selection exactly as now, then refit on inner train + validation and predict the outer test fold.
- Bootstrap the paired differences over all items' out-of-fold predictions.
- Keep the existing single-split sections working. They are secondary now.

## Routers
Every router outputs P(judge j correct | item) for all 8 judges and plugs into the existing reliability-weighted top-k jury, with jury size tuned on validation.

- **A. Jury-on-Demand-style (existing):** per-judge kNN and XGBoost. Add these cheap features, computed separately for prompt and response:
  - gzip compression ratio;
  - Shannon entropy of the token distribution;
  - a readability index (use `textstat` if it installs, otherwise a hand-coded Flesch formula);
  - count of capitalised tokens as a named-entity proxy;
  - repeated n-gram share.

  Skip any feature that needs a large model download.
- **B. EmbedLLM-style:** `JudgeEmbed`, a learned judge vector ⊙ projected frozen text embedding, followed by a linear head trained with BCE. Feed it the **QR-mode** text (prompt + response), not the prompt alone. Use the same embedding backends as A. Tune embedding dimension {4, 8, 16} and L2 on validation, with early stopping on held-out training groups. Two variants:
  - **B-per:** trained per benchmark.
  - **B-pooled:** trained on the training partitions of all 4 benchmarks together, with judge vectors shared across benchmarks. This is closer to EmbedLLM's data regime. Never use another benchmark's test groups.
- **C. Combined**, three ways:
  - **C1. Stacking:** per-judge XGBoost from A, plus B's logit for that judge as an extra feature. B's logits on the training rows must be **out-of-fold** (from an inner CV) to avoid leakage.
  - **C2. End-to-end:** the EmbedLLM architecture with the question tower's input changed to [text embedding ‖ standardised hand features from A], trained jointly in one model.
  - **C3. Ensemble:** the average of A's and B's logits, as the simplest possible combination.

## Aggregation ablation
Also report an **unweighted** top-k majority for the selected router alongside the weighted one, so the effect of reliability weighting is visible.

## Diagnostics to report
- Mean per-judge AUC for A, B, and C1–C3. If combining doesn't raise AUC, the jury can't improve either.
- Oracle headroom and headroom captured, as now.
- How often each judge is selected, as now.

## Runtime budget: 30–40 minutes for the full run
Only the Q1/Q2 verdicts matter in this run. Everything that doesn't feed them is switched off, not deleted. Add a flag for each, defaulting to off.

**Off for this run:**
- §9c, the 5 random-split repeats. The nested CV replaces them and was the biggest time cost (about 9 min).
- §8, cross-benchmark transfer.
- §11, SHAP and the router-comparison figures.
- §10.3, the cost figure. Keep cost numbers in the tables.
- §14, the causal follow-up on uppercase ratio. It adds 5–10 minutes and doesn't bear on Q1 or Q2. Keep its code, but don't run it.

**Grid reductions:**
- Text backends: TF-IDF and E5 only. These were the two backends v2 selected; drop MiniLM and BGE.
- Text mode for B and C: QR only. A keeps Q and QR.
- Embedding dimension for B: fixed at 8. L2 is chosen from two values on validation.
- Jury size 1–8: keep the full range. It only changes the aggregation, so it costs almost nothing.

**Order of priority**, in case of a time squeeze:
- Must have: A, B-per, C1, C2, C3, nested CV, pooled bootstrap.
- Nice to have: B-pooled and the unweighted-vote ablation.

**Timing protocol:**
1. Run the smoke test (FAST flag, one benchmark, one outer fold) and time each router.
2. Extrapolate to 4 benchmarks × 5 outer folds. Print the projection.
3. If the projection is over 40 minutes, trim in this order, telling me before launching:
   1. drop B-pooled;
   2. use XGBoost only (drop kNN) inside A and C1;
   3. use TF-IDF only.

   Never trim the nested CV or the pooled bootstrap. Those are what make a null result meaningful.

## Operations
- First run the smoke test as described above. Then launch the full run in the background so it survives the terminal closing:
  `nohup jupyter nbconvert --to notebook --execute --ExecutePreprocessor.timeout=-1 learned_routing_experiments_v3.ipynb --output learned_routing_experiments_v3_executed.ipynb > results/v3/run.log 2>&1 &`
- Fix the seeds and keep caching embeddings by text.

## Final write-up, generated from results with no hard-coded numbers
1. The Q1 verdict ("combining helps", "limited potential" or "inconclusive"), with the pooled difference and CI, and the per-benchmark verdicts.
2. The Q2 verdict against each baseline.
3. **Scope:** these conclusions apply to a pool of 8 open-weight judges, binary gold labels, these 4 benchmarks, and this feature set. They do not test the regime EmbedLLM was built for (many models), and they don't use judge output features or graded human scores.
4. **Limitations:** the binary gold target versus Jury-on-Demand's human-score tolerance; one vote per judge; abstentions counted as incorrect; no correction for multiple comparisons.
