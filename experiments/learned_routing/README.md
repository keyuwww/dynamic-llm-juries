# Learned routing for dynamic juries (Andrew)

Can we predict, for each item, which of the 8 pool judges will grade it correctly, and does routing to
the predicted-best judges beat the best single judge or a static jury? This adapts two methods: a
Jury-on-Demand-style reliability router (kNN / XGBoost on text features) and EmbedLLM-style judge
embeddings. They are adaptations, not replications; the differences are listed in each notebook's
Methodology section. The benchmarks are BBEH, JudgeBench, RewardBench2 and RewardBench2-NonSafety.

## Notebooks

| notebook | what | results |
|---|---|---|
| `learned_routing_causal_followup.ipynb` | v2 router experiments (§0–13), plus §14: a causal follow-up on whether the router's reliance on uppercase ratio is causal (casing intervention, ablation, conditional permutation) | `results/*.csv`, `results/causal/*.csv`, `results/figures/` |
| `learned_routing_experiments_v3.ipynb` | **Main / latest.** Combines judge embeddings with the reliability router (A, B, C1–C3) under nested cross-validation. Q1: does combining help? Q2: does routing help at all? | `results/v3/final_writeup.md`, `results/v3/*.csv`, `results/v3/figures/` |

The plan behind v3 is in [`ROUTING_PLAN_1.md`](ROUTING_PLAN_1.md). v3's `JudgeEmbed` model was ported from a teammate's Colab notebook, `judge_embedding_vs_features.ipynb`, which is not included here.

**Headline (v3, `results/v3/final_writeup.md`):** routing helps modestly. Over the best single judge
(pooled), C2 gains +1.8 pp [+0.9, +2.7] and C3 +1.7 pp; A and B-per gain about +1 pp. Combining
embeddings with features gives little over the better component (+0.1 pp [-0.6, +0.8]). Routers
recover at most about 29% of the oracle headroom, and per-judge AUROC is only 0.6–0.7.

## Rerunning

1. Put the team judge-pool data in `data/` next to the notebooks: `data/{BBEH,JudgeBench,RewardBench2,RewardBench2-NonSafety}/` with `judgments.jsonl` and `jev_items.csv`. It comes from the `judge_pool_benchmarks` archive on the team Drive ("Judge Pool Results"). It isn't committed because it's about 290 MB.
2. Install `numpy pandas scikit-learn xgboost scipy shap matplotlib torch sentence-transformers`.
3. Run the notebook from top to bottom. The v3 notebook writes to `results/v3/` and the v2/causal notebook writes to `results/` and `results/causal/`.

Notebook outputs (plots and result tables) are kept. Warnings and progress widgets were removed.
