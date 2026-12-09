# C1 AUDIT: grade A

Nov 25, 2026. Agent C1A, team GPR, $0. I read `BRIEF35.md`, `PORTFOLIO.md` (binding), EVAL.md §5 and C1, `CONF.md`, `STATUS.md`,
`PILOT.md`, `FREEZE.json`, `build.py`, `run.py`, `analyze.py` and `spend.log`. I recomputed the deciding numbers from `data/raw/*.jsonl`
and the HF source files with my own code in `audit_work/`:
- `a1_items.py` (`a1_items.json`): freeze hashes, my own benchmark loader, gold and class, the selection rebuilt, stricter disjointness.
- `a2_metrics.py` (`a2_metrics.json`): my own verdict parser, cal fits, fill and multinomial cluster bootstrap, plus sensitivity checks.
  It imports neither `kit.py` nor `analyze.py`.
- `a3_extra.py` (`a3_extra.json`): spend, RANDOM@s, dollars and the two quoted transcripts.

TLDR: CONFIRMED stands. Every point estimate reproduces exactly and every interval lands within 0.2 points (0.01 in ρ) of CONF.md. All
1,440 test rows match the frozen `rows.csv` on tuned gut, low and medium verdicts. The freeze is clean and the selection rebuilds item for
item. I found three VerifyBench test items whose questions match saved BBEH questions once whitespace is normalised. Dropping them moves
nothing.

## Deciding numbers, recomputed

| quantity | CONF.md | mine | bar | result |
|---|---|---|---|---|
| **P1 ρ**, CHECK, both judges (668 rows) | **0.851 [0.711, 0.991]** | **0.851 [0.701, 0.984]** | ≥ 0.75, lower ≥ 0.50 | holds |
| tokens low / medium | 142 / 557 = 0.255 [0.234, 0.280] | 142.4 / 557.5 = 0.255 [0.232, 0.281] | ≤ 0.50 | holds |
| ρ, oss120 alone | 0.852 [0.694, 1.000] | 0.852 [0.687, 1.000] | ≥ 0.50 | holds |
| tokens, oss120 alone | 0.274 [0.248, 0.302] | 0.274 [0.248, 0.302] | ≤ 0.50 | holds |
| ρ, oss20 alone | 0.850 [0.675, 1.036] | 0.850 [0.661, 1.038] | | |
| denominator guard, medium − gut | +18.11 [+13.66, +22.54] | +18.11 [+13.70, +22.69] | lower > 0 | passes |
| ρ benchmark-resampled | [0.688, 0.900] | [0.688, 0.900] | | |
| **P2 ALWAYS-LOW − CONF-CAL@s** (1,440 rows) | **+7.22 [+4.64, +9.70]** | **+7.22 [+4.72, +9.89]** | lower > 0 | holds |
| P2 oss20 / oss120 | +7.92 / +6.53 | +7.92 [+4.83, +11.11] / +6.53 [+3.76, +9.48] | point > 0 each | holds |
| P2 benchmark-resampled | [+2.36, +13.06] | [+2.36, +13.06] | | |
| P2 equal benchmark weights | +7.22 [+4.60, +9.79] | +7.22 [+4.43, +9.72] | | |
| s and realised share, oss20 / oss120 | 0.800 / 0.730; 0.7996 / 0.7305 | 0.8005 / 0.7295; 0.7996 / 0.7305 | ±0.1 points | within |
| accuracy ALWAYS-LOW / CONF-CAL / ALWAYS-MED / tuned gut | 77.9 / 70.7 / 78.3 / 68.8 | 77.92 / 70.69 / 78.26 / 68.82 | | |

Verdict from my numbers: P1 holds, P2 holds, **CONFIRMED**.

**Controls and secondaries I also recomputed (all match):**
- **RANDOM@s:** 71.09; CONF-CAL − RANDOM −0.40 [−1.63, +0.84].
- **HOL control (514 rows):** low − gut +2.33, medium − gut +1.56, low − medium +0.78.
- **Noise floor:** 9.72% of 72 duplicates flip (oss20 13.9%, oss120 5.6%).
- **Low − medium:** all rows −0.35 [−2.10, +1.38]; CHECK −2.69 [−5.39, −0.30].
- **ρ variants:** without medium length stops 0.824; raw gut as reference 0.846; without VerifyBench 0.817 [0.616, 0.965].
- **Dollars, scenario (b):** ALWAYS-LOW 47.3%, CONF-CAL@s 35.9%, LADDER 50.4%.
- **Hand-read examples:** `vb|633` (oss20, gold incorrect) and `vb|1614` (gold correct) read as quoted.
  - **`vb|633`:** low accepts in 69 tokens while noting "B B O Y G is wrong"; medium rejects in 325.
  - **`vb|1614`:** low accepts in 375 tokens; medium loops on "So Mary is mother of Floyd and Brad" to 4,096.

## How I checked

- **Parsing:**
  - **Reasoned verdicts:** my own parser reads the last harmony final channel. It agrees with the stored `v` on all 3,432 reasoned rows (low, medium and T 0.7 duplicates).
  - **Unparsed rows:** 23 unparsed test rows (oss20 medium 22, oss20 low 1). Every one has a forced margin. 19 of oss20 medium's are
    length stops; oss120 has none.
  - **Gut margins:** rebuilt from the token and its top-1 logprob. They agree except for two conventions, and neither changes a
    test verdict.
    - **Saturated reads:** the kit clips p at 1 − 1e−12, so a margin there is 27.63.
    - **Near ties:** 9 reads with |g| < 0.002, where the kit's margin sign overrides the sampled token.
- **Fits:** L2 logistic of gold on g per judge × benchmark on the 30 cal rows, the same objective as `K.fit_thr`.
  - **Cuts:** they match `results.json`, including oss120 RM-Bench's 9.96.
  - **Unregularised fits:** they change P2 to +7.15 and leave ρ at 0.851.
- **Fill:** I scored two rules and both give identical skips (1,125 rows) and P2.
  - **Frozen greedy rule:** rewritten from scratch.
  - **Strict score order:** skip in order and stop at the prefix closest to s.
- **Bootstrap:** multinomial over question clusters, B = 2,000, `default_rng(0)`, percentile intervals, ratios recomputed in each draw.
  These are different draws from the kit's, which explains the interval gaps above.

## Freeze

- **Hashes:** all eight sha256 values in `FREEZE.json` match the files on disk today. This covers `item_table.parquet`, `items.jsonl`,
  `build.py`, `run.py`, `analyze.py`, `kit.py` and `frozen.py`, plus all 5,040 prompts rebuilt from the frozen items.
- **Order:** the timestamps are consistent with freeze before data.
  - `build.py` 01:26:34, `run.py` 01:28:10, `analyze.py` 01:30:22 and `FREEZE.json` 01:30:46.
  - The first paid call was 01:31:22 (`spend.log`).
  - The raw files are all later, and `results.json` was written once at 01:44.
- **After the freeze:** only `skeptic_checks.py` and `handread.py` were written, both labelled exploratory.
- **No changes after data:** none found. The fake run exists (`out/results_fake.json`, 01:30).

## Items and disjointness

- **Gold, class, cluster, subset and text:** rebuilt from the HF files with my own loader; 0 mismatches on 840 items. This includes
  FELM's all-segments-true gold, VerifyBench's line-number ids and `question_id` clusters, and the C1 pair-order hash.
- **Selection:** the pool rebuilt with my filters (2), (3) and (5), plus (1) from the q36 tokenizer, matches the build's kept counts
  (1,533 / 810 / 1,037 / 2,000). The hash-sorted round robin then reproduces all 840 items and every cal or test assignment. The 36
  duplicates also match.
- **Stricter text checks than the build's exact sha256:**
  - **Long-question containment (≥ 80 characters):** 3 VerifyBench test items match saved BBEH questions once whitespace is
    normalised: `vb|1072`, `vb|135` and `vb|1833`. The responses differ. This is a small gap in filter (2), which compared exact strings.
  - **Dropping the 3:** ρ 0.858 [0.713, 0.993], P2 +7.11 [+4.59, +9.76].
  - **Dropping all 10 BBEH 150-character prefix hits:** ρ 0.864, P2 +7.25. These prefix hits are mostly shared BBEH templates.
  - **Other checks:** the only exact match is `vb|1057`, whose response " Yes" equals saved LegalBench answers (trivial). There are no
    hits against G05 or G07.
- **Cal and test clusters:** 4 VerifyBench question clusters have completions in both cal and test. This only touches the 30-row fits.
- **Cache hits:** 140 oss20 gut test reads (RM-Bench 77, SciArena 63) were free cache hits on keys C2 paid for at seed 351, with the same
  prompt bytes. EVAL §5 allows overlap with C2. The outputs are what C1 would have drawn, so this is not a leak, but `STATUS.md` does not
  mention it.

## Spend

- **Ledger and raw rows:** `ledger/log.jsonl` has 104 `GPC1` rows totalling $1.4469, as CONF.md says. The raw files' `paid` fields sum to
  $1.4764, $0.03 higher; the gap is likely per-row accounting against chunk estimates.
- **Projected real:** $1.58 to $1.60 either way, under the $3.00 cap.
- **Attributed:** $0.48, an attribution as stated.

## Scores (my axis: does the number survive recomputation and stress)

- **P1, 9/10:** exact point, interval within 0.01. It holds after leaving out any benchmark (lowest 0.817), without length stops, with
  the raw gut and without the BBEH overlaps.
- **P2, 8/10:** exact and robust. Without RM-Bench it is +4.54 [+2.13, +7.08]. With a label-free |g| gate and the raw gut it is
  +4.86 [+2.86, +6.98] (my exploratory checks). It loses a point because it is measured at 73 to 80% savings, where CONF-CAL is no better
  than random. The win mostly restates that low ≈ medium overall (−0.35) at a quarter of the tokens. CONF.md says this in its caveats.
- **Freeze, 10/10:** every hash matches and the time order is clean.
- **Disjointness, 8/10:** the selection is fully reproducible. The exact-string filter missed 3 whitespace variants of BBEH questions,
  with no effect on the result.
- **Reporting, 9/10:** the numbers, caveats (one family, metadata classes, CHECK cost −2.69) and hand-read quotes are accurate. It omits
  the C2 cache hits and the $0.03 gap between raw `paid` and the ledger.

## Grade: A

The deciding numbers reproduce exactly from the raw reads with independent code. The freeze and selection check out, and no issue I found
moves either primary. Two limits on what the paper may claim, both already in CONF.md:
- **One family:** the claim is gpt-oss low effort only.
- **Classes:** CHECK is a metadata class, 54% of it VerifyBench, and the benchmark-resampled intervals rest on 3 or 4 benchmarks.

**Fix for the record:** add the 140 C2 cache hits and the 3 BBEH whitespace matches to `STATUS.md`. No number needs to change.

<!-- done -->
