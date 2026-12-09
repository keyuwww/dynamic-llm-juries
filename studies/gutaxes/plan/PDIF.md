# PDIF: plan for question 1, is difficulty a better split than checkability?

Nov 24, 2026. $0. Metadata only; no gain was read by difficulty.

TLDR: 9 of 14 benchmarks carry an analysis measure. Rate every BRIEF33 unit blind (EASY, MEDIUM, HARD), validate the rating against those measures, then compare splits within subsets and as routers.

## 1. Analysis measures in the saved reads (scoring only)

Test items in brackets. LOO = leave one out (the item's own gold never enters).

| benchmark | measure | source field |
|---|---|---|
| bff (700) | cross-examinee accuracy, LOO (10 answers per question); human grader agreement | `scale/OX02/items.jsonl` `group` (unanimous, two_plus_unsure, split) |
| mtbench_math (193) | cross-examinee accuracy, LOO (11 per question, mean 0.74); human agreement | same `group` |
| financebench (940) | cross-examinee accuracy, LOO (6.8 answers per question) | gold by `qid` |
| ppe, 5 checkable subsets (~630) | per-prompt accuracy of the examinee's 32 samples | `bench/B2/items.jsonl` `mean_score` |
| processbench (480) | MATH level, Omni-MATH difficulty, GSM8K step count | `bench/B3/data/items.jsonl` `level` (balanced on gold, AUROC 0.50) |
| bbeh (177) | 23 tasks, task accuracy across 8 examinees, LOO | `next/XB/items.jsonl` `task` |
| legalbench (944) | `diversity_5` vs `diversity_6`, party-pair count | SW3 `meta.task`, `n_pd_pairs` |
| helpsteer3 (400) | human preference strength, \|overall_preference\| 1 to 3 | SW4 meta |
| writingprefbench (329) | human score gap 1, 2, 3 | SW5 `meta.gap` |

**None usable:** mtbench B1 (turn only), judgebench, rewardbench2 (balanced, LOO accuracy constant), healthbench (repeats are criteria, not examinees), xstest (1.5 models per prompt).

**Two constructs, kept apart:**
- **Solve difficulty:** examinee accuracy, levels, tasks.
- **Label ambiguity:** human agreement, preference strength, score gap. It caps both arms near 50%, so a smaller gain there is a noise ceiling.

**Gold confound:** LOO accuracy still tracks the item's gold, and a gut leaning "correct" looks good on easy questions. Examinee-accuracy contrasts are primary within gold class (balanced accuracy).

## 2. Blind Claude difficulty rating (label free, usable for routing)

- **Units:** BRIEF33's 8,808 uids and 74 batches (pairwise: question only). New labellers, output `labels/diff/`, blind to checkability labels, gold, verdicts, benchmarks.
- **Rubric, verbatim:**

> Rate how hard it is for a careful expert, without tools, to reach the right verdict on this item from what is shown. EASY = evident on one careful read: a short fact, one step, or an obvious quality gap. MEDIUM = a few steps, one specialist fact, or weighing two or three points. HARD = a long derivation, many interacting constraints, specialist expertise, long context to search, or several steps where one slip changes the verdict. Rate effort and expertise, not whether the answer is checkable or matters of taste.

- **Output:** `{"uid", "diff": "EASY|MEDIUM|HARD", "steps": int, "why": "<= 15 words"}`.
- **Item features (code):** `q_chars`, `a_chars`, numbered steps, equations, counted constraints.
- **Reliability:** relabel `qa_sample.jsonl` (881 units), weighted kappa ≥ 0.5.
- **Validity gate, before any gain is read:** pooled within-benchmark Spearman of the rating with the section 1 solve measures ≥ 0.2, lower bound > 0. If it fails, routing rows say "Claude rating", not "difficulty".
- **Overlap:** Cramér's V against checkability; over 0.6 is a thin-cell caveat.

## 3. Crossed design

- **Outcome per test read:** gain = reasoned correct − tuned gut correct (BRIEF33 definitions, 26,197 rows).
- **Cells:** 3 difficulty × 2 checkability (MIXED as REASONING), within subset.
- **Split:** benchmark halves by fixed hash, stratified so each holds 2 of the 4 holistic-rich benchmarks (xstest, writingprefbench, helpsteer3, mtbench) and 3 or more with an analysis measure.
- **Contrasts, subset fixed effects, question-cluster bootstrap:**
  1. **C_check:** REASONING minus HOLISTIC gain, within subsets that hold both.
  2. **C_diff:** HARD minus EASY gain, same restriction. The gain may peak at MEDIUM (floor on HARD, ceiling on EASY), so the shape is reported.
  3. **Interaction:** C_diff in REASONING minus C_diff in HOLISTIC.
- **Policies:** DIFF-ROUTE (gut on EASY), CROSS-ROUTE (gut on cells whose dev gain upper bound is < 2 points, frozen for confirmation), CHECK-ROUTE, ALWAYS-R.
- **Controls, credited:** C_diff within gut margin terciles (Ingrid, Janys) and judge solve where saved (Keyu: B3 `q36_solve`, `bbeh_solve`). If C_diff vanishes, difficulty proxies their signal.
- **Placebo:** difficulty shuffled within subset 200 times (noise floor).

## 4. What makes difficulty the better split (confirmation half)

- **Difficulty wins** if both hold: (a) C_diff − C_check > 0 with lower bound > 0, on the same rows and subsets; (b) DIFF-ROUTE loses less than CHECK-ROUTE per 10% of tokens saved, with the lower bound of the difference > 0.
- **Combination wins** if the interaction lower bound is > 0 and CROSS-ROUTE meets BRIEF33's missed bar: lower bound vs ALWAYS-R ≥ −1.0, and 30% or more of tokens saved.
- **Checkability stays** if C_diff − C_check has upper bound < 0, or C_diff is inside the placebo floor.
- **Mechanism check:** the solve measures must move C_diff the same way as the rating on their benchmarks, or the rating is reported as an artefact.

## 5. Cost and risks

- **Cost:** $0. 74 Claude batches plus QA, about 50k tokens each, detached with `run.lock`.
- **Risks:** pairwise ratings miss closeness between responses (human tags cover two benchmarks). HARD reasoned reads are longer, so report tokens and calls saved. 73 BBEH responses cut at 12,000 characters (gold rate 0.04) are dropped as a sensitivity.

<!-- done -->
