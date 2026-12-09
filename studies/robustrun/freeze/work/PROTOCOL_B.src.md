# PROTOCOL_B: freeze of X1, X3 and X5

Nov 30, 2026. Agent FRZB, team RB. **$0:** no model calls. Written before any X1 or X5 judge read (`X1/` is empty and `X5/run/`
does not exist). `freeze/analyze_b.py` implements every rule below. Hashes are in `freeze/FREEZE_B.json`, list hashes in
`freeze/items_b.json`, and the fake-data check in `freeze/FREEZE_B.md`.

**TLDR:** X3 is stopped by its own frozen plant rule, so **no twin type is chosen** and stage 2 is not run. X5 runs as PLAN writes it
on X5G's **397 MATH problems (1,588 test pairs)**: Δ_chk = gain(twin) − gain(original), three open judges pooled, **bar: lower 90% >
−4.0**. X1 runs on 1,044 texts (397 originals, 397 twins, 150 ProcessBench GSM8K, 100 SmallMath) as X5's manipulation check. It
qualifies X5's reading and never changes its verdict. Four primaries remain (X2 P1a, X2 P1b, X4 and X5), and the Holm runs over four.

## 1. PLAN §5, verbatim

### Shared rules

@@SHARED@@

The Holm note names five primaries. X3 stopped before this freeze (§3, rule B1), so four remain. `analyze_b.py` prints X5's
one-sided p value. ANA runs the four-way Holm with part A's three.

@@X3@@

@@X5@@

## 2. Items and hashes

Lists are built inside `analyze_b.py` from hashed inputs, with no read and no outcome. Every pick is an ascending sort on
sha256(`BRIEF46:FRZB:<purpose>|<id>`), so a rerun gives the same lists. `--lists` writes them to `freeze/items_b.json`.

| list | n | how | sha256 of the sorted ids, newline-joined |
|---|---:|---|---|
@@LISTS@@

- **X5 source:** `X5/x5_pairs.parquet` sha256 `f6a2878e…94c37bf` (X5G). Test problems: 85 L3, 128 L4, 184 L5; tier 1 (saved PPE or
  ProcessBench) 74, tier 2 (MATH-500) 72, tier 3 251.
- **X1 sources:** `X5/x5_items.parquet` (problem and twin text), `overturn/checkroute/data/items_all.parquet` (the 150 ProcessBench
  GSM8K questions, one per cluster) and `X2/sm_items.parquet` (SmallMath). Full hashes in `FREEZE_B.json`.
- **X3 plant items** (recorded, not read again): `X3/plant_items.csv`, 300 items.

## 3. Rules the plan leaves open, frozen here

### X3

1. **B1, X3 is stopped.** PLAN's frozen rule: "use the lightest twin with r ≤ 0.25 in both formats. If neither twin gets r ≤ 0.5, X3
   stops and the paper says twins cannot bound label memory." X3P ran it under a protocol hashed before training
   (`X3/work/plant/PROTOCOL.md`, sha256 `4c802bdf…` in `protocol_hash.txt`, rechecked by `analyze_b.x3_status()`):
   - **Gate 1:** the judge-format plant passes at e1 (+12.0 points). The raw-row plant never passes, so it drops out of the rule.
   - **Upper 90% r at the gate dose:** light unbounded (point 1.00), full 16.2 (point 1.11). Both are far above 0.5. At e3, where the
     plant is clearly real, full is 0.94 [0.70, 1.27] and light 1.04 [0.81, 1.32].
   - **Twin type chosen by the plant: none.** X3 has no primary. The paper's line is PLAN §9's: "Rewrites cannot erase label memory,
     so the reported holistic gain rests on fresh items."
2. **B2, no stage 2 reads.** PLAN gives no fallback for a stopped X3. The descriptive option (the gut's accuracy drop on twins) cannot
   be read as a memory signal once the plant shows twins keep a planted memory. Skipping it saves about $9.60 Modal real plus cold
   starts. The 200 fresh controls, the homogenization guard and nemol's HelpSteer3 reads are not run either. X3P's unanalysed base
   reads on the 300 plant twins stay unanalysed. TWINS.md's light-coverage question is moot.

### X5

3. **B3, items.** X5G's set: 397 test problems, 1,588 pairs (2 per problem per arm), and 13 cal problems, 52 pairs (DEVIATIONS.md,
   X5G). `gold` 1 = response A is the correct one, the kit's label convention, asserted against `gold_ab`. The cluster is `qcluster`
   (problem), shared by both arms and all four pairs of a problem.
4. **B4, reads.** `K.run_reads(analyze_b.x5_k_items(), ["oss20", "oss120", "q36"], team="RBX5", cap=..., out="overturn/robustrun/X5/run")`
   with `K.SEED = 441` and `K.SEED2 = 442` set first, and the kit's saved caps (4,096 gpt-oss, 6,144 Qwen). PLAN says "gut in one
   order". The primary uses the one-order margin. The kit always reads pairwise guts in both orders, so the swapped read comes along
   (one token each, prefill only) and feeds the SWAVG secondary.
5. **B5, tuned gut.** FRTA's fix applies to X5, as FRTA asked. `tune_bag_x5`: per judge, **one cell pooled over both arms** (X5G: a
   threshold per arm would absorb the gut's drop on twins, which is part of what X5 measures, and 26 rows per arm is under 30). Draw k
   (1 to 200) takes the 30 labelled rows (cal or test) with the smallest sha256(`BRIEF46:FRZB:bag:<k>|<pair id>`), the same rows for
   every judge, and fits `K.fit_thr`. A test row is scored only by draws that hold **no row of its problem**, so neither its own label
   nor a sibling pair's sets its cut-off. The plan-literal version, `K.fit_thr` on the 52 cal rows per judge, is printed beside it as
   `plan_fixed_cutoffs`. The verdict follows the primary.
6. **B6, bootstrap.** Both arms share their problems, so one problem-cluster weight vector (`M.cluster_weights`, B = 2,000, seed 0)
   is applied to every row, and Δ = weighted mean gain on twin rows minus on original rows. This is the paired design. Judges pool as
   rows.
7. **B7, bar and readings.**
   - **PASS:** lower 90% bound of Δ > −4.0 (PLAN's bar).
   - **PATH_B:** upper 95% bound of Δ < 0. PLAN says "Upper bound < 0" without a level. 95% matches X3's finding rule ("Lower 95% of
     Δ > 0") and X2's 95% intervals for findings.
   - **Both** can hold ("PASS and PATH_B": path (b) is real but under 4 points). **Neither:** UNRESOLVED.
   - **"Report the split with those gains shrunk by Δ_chk"** is ANA's job, on the old public math and reasoning sources PLAN names
     (PPE, ProcessBench, JudgeBench and MT-Bench math, `saved_checks.txt` §1), using X5's point and 95% interval.
8. **B8, p value for the Holm.** The X5 test is H0: Δ ≤ −4. p = (1 + number of bootstrap draws ≤ −0.04) / (B + 1).
9. **B9, truncation** as in the saved analysis: `K.pairs(unparsed="forced")`. A "without truncated rows" row drops rows whose reasoned
   read hit the cap.
10. **B10, pilot.** `x5_pilot`: the 52 cal rows plus all pairs of 28 test problems by hash (164 rows, 10%). It reports parse and cap
    rates per judge × arm and level (`analyze_b.py --pilot`), no gold. Gate: parse ≥ 95% per judge × arm (gut both orders, reasoned
    without the forced fallback). If a judge × arm fails, the main run waits for that judge. A fix needs a `DEVIATIONS.md` line and a
    re-hash, and the affected judge's pilot rows are moved out and reread. Pilot reads use the main run's prompts and settings, so they
    stay in the analysis.
11. **B11, noise floor.** `x5_noise`: all pairs of 40 test problems by hash (160 pairs) get the kit's `rsn2` read (T 0.7, seed 442).
    Reported as agreement with the main reasoned verdict.
12. **B12, completeness.** The real run exits before writing results if any judge × arm misses more than 1% of its pairs.
13. **B13, secondaries (no bar):**
    - Gut and reasoned accuracy by arm and judge (tuned, fixed, cut 0, SWAVG). **Gut drop on twins** (twin minus original tuned-gut
      accuracy, paired), the path (a) signal PLAN names, beside the reasoned drop.
    - Δ per judge; Δ with label-free guts (cut 0, SWAVG); Δ with the 52-cal fixed cut-offs.
    - **Tier 1 only** (the 74 saved PPE or ProcessBench problems, the ones our reported numbers use); tiers 1 and 2 (146 problems);
      each tier; each level; L5 only.
    - Problems with no shared response in either arm; without truncated rows; the length-only baseline by arm.
    - **Δ by X1 recall:** per judge, problems whose original scores above that judge's SmallMath 95th percentile on `rl_raw`, against
      the rest (shown only with at least 10 recalled problems).

### X1

14. **B14, items (1,044).** The 397 X5 test originals and their 397 twins (PLAN's 400 and 400, three problems short as in X5), the
    150 ProcessBench GSM8K questions (positive) and 100 SmallMath problems (negative), 25 per level by sha256(`BRIEF46:FRZB:x1sm|uid`).
    D's GPQA and SE negatives are not in PLAN's slim X1 and are not read. The text is the question alone.
15. **B15, prefix.** The first 60% of the characters, cut back to the last space; the reference is the rest. **99 of the 397 twins
    have the same 60% prefix as their original** (the changed numbers sit in the last 40%). Completion probes cannot tell those apart,
    so they are left out of the completion-probe manipulation check (X5T's flag).
16. **B16, probes and prompts** (`analyze_b.x1_prompt(judge, item, probe)`):
    - `raw`: the prefix as raw text, no template (Wu et al.).
    - `guided`: Golchin's guided instruction for an unlabelled instance, naming split and dataset (MATH test for originals and twins,
      GSM8K test, SmallMath test), then `First piece:` and the prefix, then `Second piece:`. As the user turn of the chat template with
      thinking off: gpt-oss harmony with an empty analysis message and the final channel opened (the kit's gut opening without
      `VERDICT:`); Qwen's template with `enable_thinking=False`.
    - `general`: the same with Golchin's general instruction.
    - `prefill`: the whole text, raw.
17. **B17, settings.** Completions: `T.sample_raw(model, prompts, team="RBX1", max_tokens=128, temperature=0.0, seed=441)`, greedy.
    Prefill: one request per text with the token ids of `tok.encode(text, add_special_tokens=False)`, `max_tokens=1`,
    `temperature=0`, `prompt_logprobs=0` (the call `continuation_logprob` already makes), keeping each token's logprob instead of
    the sum. Team RBX1, pilot RBPIL. Same Modal session as X2 and X5 (PLAN: "X1, X2, X3 and X5 run in one Modal session").
18. **B18, runner rows.** `X1/run/<judge>.jsonl`, one row per judge × item × probe: `x1_uid`, `judge`, `probe` (raw, guided, general,
    prefill), and `text`, `n_out`, `finish` for completions or `tok_lp` (list of per-token logprobs, the first token's `None`) and
    `n_tok` for the prefill, plus `model` and `error` on a failed call. The runner reads no score.
19. **B19, scores** (higher means more recall for all):
    - `rl_<probe>`: ROUGE-L F1 on lowercase word and symbol tokens, the reference against the continuation's first n_ref + 10 tokens,
      after removing special tokens and a leading "Second piece:".
    - `em_raw`: the normalised raw continuation starts with the normalised reference.
    - `golchin`: rl(guided) − rl(general).
    - `mink`: mean of the lowest 20% of token logprobs (Min-K%, k = 20).
    - `zlib`: sum of token logprobs divided by the zlib-compressed byte length of the text.
20. **B20, gate (PLAN):** per judge × score, AUROC of GSM8K against SmallMath, lower 90% bound (GSM8K and SmallMath items resampled
    separately, B = 2,000, seed 0) > 0.5.
21. **B21, pass (PLAN: "on originals a judge completes, its twins fall to the negative level"):**
    - **Completes:** the original's score is above the 95th percentile of that judge's SmallMath scores.
    - **r1** = (twin mean − SmallMath mean) / (original mean − SmallMath mean) on the completed originals. Its 90% interval resamples
      completed problems and SmallMath items. **PASS** if the upper 90% bound ≤ 0.25, the same 0.25 as X3's lightest-twin rule.
    - **MOOT** (no recall found to remove) if fewer than 10 originals are completed, or the originals do not score above SmallMath
      (AUROC lower 90% ≤ 0.5). Without that second condition, chance exceedances alone (5% of 298) would make a probe look like it
      found recall. Otherwise **FAIL**.
22. **B22, one primary probe:** `rl_raw` (Wu et al.'s 60% prefix completion, where Qwen's MATH recall is documented). The other six
    scores are secondary rows with the same rules, so seven probes cannot be shopped for a pass.
23. **B23, what X1 does to X5.** PLAN: X5's null is informative "given the X1 gate". X1 never changes X5's verdict. It sets a frozen
    qualifier per judge: "probe uninformative (gate fails)", "recall shown on GSM8K; twins fall to the negative level", "recall shown;
    twins keep it", or "probe valid on GSM8K; no recall found on MATH originals". If the gate fails for every judge, an X5 pass is
    reported as less informative.
24. **B24, X1 pilot.** `x1_pilot`: 10% per group by hash (40 problems, both arms, 15 GSM8K, 10 SmallMath; 105 items). It passes if
    every judge × probe returns all items with at least 95% non-empty completions and prefill lists.
25. **B25, secondaries:** AUROC of originals against twins per score (a matched-distribution comparison), mean score by group, the
    twins' exceedance rate on completed originals. D's "gold in the continuation" is not computed: PLAN's X1 does not list it.
26. **B26, completeness.** The real run exits if any judge misses more than 1% of `rl_raw` or `mink` scores.

### Both

27. **B27, one real run.** `analyze_b.py` checks every sha256 in `FREEZE_B.json` and refuses a second real run (`out_b/results.json`).
    `--pilot` is label-free and does not use it up. There is no bypass flag.
28. **B28, runners read no gold.** The X1 and X5 runners do not read `gold`, `good`, `bad` or any answer column, do not compute
    accuracy, and do not edit `freeze/`.

## 4. Runner contracts

- **RUNX5 (Modal):** pilot first, `ids` = the `x5_pilot` pair ids, team RBPIL. Then `analyze_b.py --pilot`. Then the rest, team RBX5.
  Items from `analyze_b.x5_k_items()`, reads as rule B4.
- **RUNX1 (Modal):** prompts from `analyze_b.x1_items()` and `x1_prompt()`, settings as rule B17, rows as rule B18. Pilot items first
  (`x1_pilot`, RBPIL), then the rest (RBX1). It can share the session with RUNX5 and RUNMA.
- **Budget:** PLAN's $6.89 (X5) and $1.36 (X1) Modal real stand. The swapped gut read adds prefill tokens only.

## 5. What `analyze_b.py` writes

`freeze/out_b/results.json`, `report.txt`, `x5_frame.parquet`, `x5_test.parquet` and `x1_scores.parquet`: X3's status, X1 per judge
(gate, manipulation, state, all seven scores), X5's primary with verdict and p value, the plan-literal row and every secondary in §3.

<!-- done -->
