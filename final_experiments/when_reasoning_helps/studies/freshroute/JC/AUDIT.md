# AUDIT: BRIEF45 Jev as the question classifier (full run, jev-1.14.0)

Nov 30, 2026. Agent JAUD3, team FR. $0, no model calls. Code and logs in `JC/audit_work3/` (`common.py`, `a01` to `a06`). This
replaces `AUDIT_blocked.md`, which covered the stopped 1.13 run.

**Grade: B.** Every number in `JC/RESULTS.md` reproduces from the raw caches with my own code. The freeze held, the one tuned
quantity was tuned on dev only, and every pre-registered bar verdict is right and stable across bootstrap seeds. The grade is B, not A,
because the text gets one verdict wrong and leans on a comparison the protocol rejects. Both mistakes are about NOUL-30, the result
RESULTS.md calls "the lead worth following". Four text fixes would make this an A. None changes a number or a primary bar.

TLDR: the negative primary result is solid. On checkroute, B is unresolved (+0.13 [−0.08, +0.32]), so Jev's Choice label does not go in
front of the router, and D-cr is a bounded null. The Noul story needs two corrections. NOUL-30 does **not** fail A without BFF
(−1.32 [−1.80, −0.81] is unresolved under the protocol's rule). It also does **not** beat matched metadata on checkroute
(+0.19 [−0.22, +0.59]); it only beats raw metadata, which saves 6 points more.

## What I recomputed

- **Own code:** `audit_work3/common.py` does not import `analyze.py`. It reads `jev/*.jsonl` and recomputes each label as the argmax
  of the three probabilities. It rebuilds uid to `qkey` from the items tables with the `cut(q, 4000, 1500)` rule (equal to `qmap.parquet`
  on all 8,808 and 1,285 uids), reads Claude's first labels from `labels/B*.jsonl`, and computes the dev threshold, all policies, the
  per-cell RANDOM, META-MATCHED and LENGTH matching, dollars, κ, AUROC, M1 to M3 and the curve. It has its own cluster bootstrap (B = 2,000,
  seed 0, contrasts on seeds 0 and 1). The tuned gut, `r`, `gold` and `qcluster` come from the two frozen `frame()` functions,
  called with an empty label table, as PROTOCOL section 2 requires.
- **Automated match** (`a06_compare*.out`): 4,921 interval values from my recompute were checked against `out/routing.csv`. With
  `analyze.py`'s within-`qkey` tie-break for LENGTH (uid), **0 differ** by more than 0.005. With mine (item key), the only differences
  are 179 LENGTH values, all on checkroute. The protocol says "ties by `qkey`" and leaves ties inside a `qkey` open. The largest headline
  effect is NOUL − LENGTH@NOUL at +0.55 [+0.06, +1.05] instead of [+0.07, +1.05]. That verdict ("beats") holds either way and on every seed.
- **By hand against RESULTS.md** (`a02` to `a04`), every table and inline figure matches. This includes:
  - **Bars:** both sets, JEV-ROUTE and NOUL-30, A, B, C, D, D-cr (20,775 rows, and 17,975 without BFF), E, LENGTH;
  - **Positive control:** Claude's −0.32 [−0.58, −0.09] at 13.2% and +0.29 [+0.09, +0.49] on checkroute, and +0.06 [−1.07, +1.18] and
    +0.89 [+0.12, +1.67] on fresh;
  - **Routing:** all 12 pooled policy rows, all 31 benchmark, judge and format rows;
  - **Dollars:** always-R $24.98 and $0.831, gross, Jev cost $0.801 and $0.635, net, shares, per-1k and break-even values, and the 34%,
    23% and 8% cost ratios;
  - **Agreement:** κ 0.67 [0.65, 0.70] and 0.62 [0.56, 0.67], all format rows, the QA triad, AUROC 0.970 and 0.939, and the confusion
    counts 899, 200, 285 and 216;
  - **Mechanism:** M1 +7.62 and +13.54, M2 +3.99 [+0.09, +7.31] and +12.35, and Claude's +4.17 and +14.81;
  - **Length AUROC:** 0.71 vs 0.74 and 0.62 vs 0.69;
  - **Curve:** t10 to t50 (thresholds 0.32, 0.60, 0.79, 0.89, 0.93);
  - **Stability:** BFF-only and no-BFF rows, retest 200 of 200, paraphrase 93% (κ 0.83) and 94% (κ 0.77), r 0.987, the same 7 flips;
  - **Version check:** 96.5% (κ 0.91), 97.4% (κ 0.90), r 0.985, 49% identical, 571 vs 642 HOLISTIC, Noul r 0.994;
  - **Hand check:** my own selection of the same 81 units, 60 vs 21, 39 vs 12, 21 vs 9, 11 of 44, 10 of 37;
  - **Cost:** the token, dollar and latency table, ledger $0.527 over 16,416 entries (pilot 80 + full 15,736 + retest 400 +
    paraphrase 200), $0.443 at $0.042 per 1M;
  - **Labels:** 6,016, 1,201 and 691, with 0 unclassified rows.
- **Display rounding only:** a few 1-decimal figures are rounded twice, first to 2 decimals (WritingPrefBench Claude 74.05 shows as
  74.0, C3 Jev 27.45 as 27.4, fresh Jev tokens lower bound 15.85 as 15.9). No figure is off by more than 0.05.
- **Seeds** (`a05_seeds.out`, seeds 0 to 5, B = 2,000): no verdict flips. Checkroute B lower bound runs from −0.09 to −0.07. E's
  Claude margin runs from −0.19 to −0.17, never above −0.15. D-cr stays inside [−0.30, +0.14]. Fresh B lower bound runs from +0.45 to
  +0.50, fresh D lower bound from −0.25 to −0.15, and NOUL without BFF upper bound from −0.85 to −0.81.

## Freeze and deviations

- **Hashes** (`a01_freeze.out`): my sha256 of all 122 `FREEZE.json` files. One differs: `code/run_jev_classify.py`, the one file
  cleared to change. `analyze.py`, `PROTOCOL.md`, both frozen frames, the kit, the reads and the labels all match.
  `run_work/run_jev_classify.frozen.py` hashes to the frozen value.
- **Client edit:** transport, key loading, ledger and pin only. `CHOICE_INSTR`, `CHOICE_CRIT`, `NOUL_INSTR` and `NOUL_CRIT` are
  identical in the live and frozen client and match PROTOCOL section 1 word for word (up to line wrapping). The request state is
  `{"question": text}`.
- **Order:** freeze 06:19:35. `DEVIATIONS.md` section 4 was saved at 08:17:23, before the first 1.14 call (first ledger charge and first
  cache line at 08:17:50 to 08:17:51). The 1.13 caches in `jev_v113/` have the same sha256 as before the move. `jev/` holds only
  jev-1.14.0 answers through `shopify`, one per `qkey`.
- **One analysis run:** all `out/` tables are stamped 08:22:05 to 08:22:17, and `summary.json` shows the hand check with `read: 0`, so
  `analyze.py` was not rerun after the reader labels. `score_handcheck.py` was written at 08:19, before the analysis.
- **Unbacked claim:** RESULTS says `freeze.py --check` ran "before the 1.14 run and again before the analysis". Only one 1.14 check is
  saved (`freeze_check_114.json`, 08:22:00, after the run), and `run114.sh` does not call it. The hashes match now, so nothing is lost.
  The sentence should say one check, at 08:22.
- **Model deviation:** this is the real limit of the study. Every number is for jev-1.14.0, served for `jev-latest`, not the pinned
  jev-1.13.0. The switch was forced (no TypeSafe key, then a spent OpenRouter key). It was logged before any 1.14 output and was not
  informed by outcomes: the 1.13 labels were never joined to reads. The version check (κ 0.91 on 3,778 questions) makes a large 1.13
  difference unlikely, but 1.13 never ran in full.

## Tuning rules

- **Only `t30` was tuned**, on the 4,979 checkroute dev rows, from `p_check` and `rsn_tokens` alone. My own threshold is 0.79, and
  t10 to t90 equal `summary.json`. No gold, verdict or Claude label enters it. No fresh row tunes anything.
- **Test-matched NOUL** exists only in `explore.csv` and is not cited as a result. The curve reading ("t20 needs a fresh test before it
  can be the operating point") follows the protocol's "descriptive, read off test" rule.
- **Matching:** RANDOM@X and META-MATCHED@X expected tokens equal X's in every cell (largest gap 1.6e-16 of cell tokens). They are
  fixed on the full test set and held across draws.
- **Prices:** the frozen $0.042 per 1M is used. The ledger's $0.05 is logged as a deviation and only affects the spend line.

## Fixes needed in RESULTS.md

1. **NOUL-30 without BFF is unresolved, not "fails A".** −1.32 [−1.80, −0.81]: the upper bound is above −1.0 on all six seeds, and
   the protocol says fails only if the upper bound is below −1.0. The error is in the BFF bullet and repeated in "What this means" ("fails
   without BFF"). Correct reading: unresolved, with the point estimate past the 1-point margin.
2. **NOUL-30 does not beat metadata at matched savings on checkroute.** "Beats random, length and raw metadata" is true, but raw
   METADATA saves 39.2% against NOUL's 33.4%. Section 4.3 rejects exactly this comparison ("a router that sends fewer items to the gut
   looks better on accuracy for free"). Matched: D-cr +0.19 [−0.22, +0.59] unresolved, pooled +0.17 [−0.17, +0.51]. NOUL also loses
   2.8 to 3.2 points on HealthBench, HelpSteer3 and XSTest, where it sends 78% to 91% of tokens to the gut. That points to sorting by
   benchmark type, which M2 never tested for Noul. The "lead worth following" sentence should cite D-cr.
3. **"Route as well as Claude's" and "reads checkability about as well as Claude" overstate.** +0.02 [−0.18, +0.21] compares two
   routers at different savings (9.2% vs 13.2%), the same confound. The pre-registered test of that claim, E, fails on all three
   conditions. Against random at its own savings, Jev gains +0.13 (unresolved) where Claude gains +0.29 (resolved). Choice κ with Claude
   is 0.67 against Claude's own 0.83. Only the Noul ranking (AUROC 0.97) supports "about as well". Suggested: "Jev matches Claude's
   accuracy while saving 4 points fewer tokens; E fails."
4. **Smaller points:**
   - **Fresh E:** this fails on the Claude margin too (lower bound −0.51 < −0.15), not only on the token gap. At the descriptive −0.5
     margin it also fails on both.
   - **M3:** "no subset is Jev ≥ 95% one label where Claude is below 90%" holds on the two-way fold only, and the means quoted (0.88 vs
     0.90) are two-way. On three-way labels, four subsets meet the flag (`a03b`): BFF `fin_conc`, 262 units, Jev 97.7% REASONING
     against Claude's 56.5% REASONING and 41.6% MIXED; and three SummEdits subsets of 5 or 6 units, two of which Jev labels all
     HOLISTIC. This reflects how rarely Jev uses MIXED rather than item recognition, but the fold should be named.
   - **Freeze check:** one check, as above.
   - **Retest p95:** "0.038 s" for both classifiers is Choice's p95; Noul's is 0.028 s.

## Points for the reader (no fix needed, already stated or minor)

- **Retest is uninformative.** 200 of 200 are byte-identical at a third of the latency, consistent with a response cache.
  RESULTS says so. It follows that the paraphrase gap (7 points) is measured against a zero-noise baseline, not real sampling noise.
- **Fresh "routing works" depends on the reasoning arm.** With C1 low effort as the reasoning arm (`sens.csv`, 1,440 rows), JEV −
  RANDOM is +0.94 [−0.02, +1.90], unresolved. The primary fresh verdict stands, but it is the smaller and more fragile set.
- **Hand check blinding cannot be verified.** The key, with both labels, was written to `out/` at 08:22. The reader file is stamped
  08:26:14, the same second as the score, and was written by the same agent. RESULTS states the Claude tilt, and the result is
  descriptive.
- **Exposure:** jev-1.14.0 training data is unknown, which RESULTS states. BFF results are labelled "seen by Jev's maker".

## Claim by claim

| claim | verdict | why |
|---|---|---|
| Checkroute A holds, B unresolved, routing does not work | **stands** | −0.31 [−0.55, −0.09] and +0.13 [−0.08, +0.32], reproduced, stable on 6 seeds |
| D-cr bounded null, also without BFF | **stands** | −0.08 [−0.28, +0.14] and −0.04 [−0.24, +0.17], inside ±0.5 on every seed |
| E fails on checkroute | **stands** | B unresolved, margin −0.18 < −0.15, token gap 4.0 points |
| Fresh A holds, B beats, routing works | **stands, fragile** | +1.30 [+0.47, +2.13] holds on every seed; unresolved with the low-effort arm |
| Fresh D unresolved | **stands** | +1.13 [−0.19, +2.49], as section 4.4 predicted |
| NOUL-30 beats random and length on checkroute | **stands** | +0.86 [+0.51, +1.23]; +0.55 with a lower bound of +0.06 or +0.07 depending on the tie-break |
| NOUL-30 fails A without BFF | **wrong** | unresolved by the pre-registered rule (upper −0.81) |
| NOUL-30 beats metadata | **overstated** | raw only; matched D-cr is unresolved |
| Jev routes as well as Claude | **overstated** | compares routers at different savings; E fails |
| Do not ship Choice in front; metadata where it exists | **stands** | this is the protocol's pre-registered reading for B unresolved |
| Dollars, κ, M1 to M3, curve, cost, version check | **stands** | reproduced to display precision |

<!-- done -->
