VERDICT: PASS (HB1, B1 holds on dev: the expert reference absorbs reasoning's gain, A = +11.7 [7.1, 16.4], same sign in gpt-oss, Qwen, FinanceBench and PPE)
VERDICT: FAIL (HB2, B2 unresolved on dev: tuned gut minus reasoned with the reference is −1.6 [−4.9, +1.5]; on PPE the gut is 9.8 points behind)
VERDICT: FAIL (HB3, untested: FinanceBench and PPE hold 0 HOLISTIC items; the descriptive OX02 low-checkability rows show no flip)

# DISC: Stage B discovery on dev items (BRIEF34)

Nov 25, 2026. Agent BDIS, team GXB. Frozen runner and analysis (`B/code/run.py --stage dev`, `B/code/frozen_b.py --set dev`), freeze
check passes before and after. Dev is discovery: 426 items, 157 question clusters, 3 jurors, 6 cells. Confirmation (874 held-out items)
decides the bars.

**Answer: with an expert reference, reasoning adds almost nothing over the tuned gut, but the gut is not shown to be within 1 point.**
Without a reference, reasoning adds **+13.3 [9.7, 17.2]** points over the tuned gut. With one, it adds **+1.6 [−1.5, 4.9]**. The
reference lifts the gut by +20.9 and reasoning by +9.2, so it does most of reasoning's work. That holds in both families and on both sets,
including the prose FinanceBench leg (A = +11.2 [5.2, 17.2]).

TLDR: B1 passes on dev with room to spare. B2 stays unresolved: the interval is too wide, and on PPE the gut cannot use a one-letter key
as well as reasoning can (part of that looks like a letter-label shortcut, below).

## Run checks

- **Freeze:** `B/FREEZE.json` matches before launch and after the analysis. No code, item, cell or bar changed.
- **Parse:** every juror × cell is at least 98.4% (lowest oss20 R0); gut cells 100%. Length stops 0.4% of reasoned reads (oss20 0.8%,
  q36 0.4%, oss120 0%). `B/out/dev_checks.json`.
- **Cache:** 0 foreign hits at plan and at every cell start; 0 unpaid rows in the dev files.
- **Reference blocks:** 1 per reference or placebo prompt (5,682 of 5,682), 0 in no-reference prompts (2,904).
- **One restart:** the q36 juror died at 14:59:24 on a `JSONDecodeError` in `tools/ledger.py::spent` (it reads `ledger/totals.json`
  without the lock while another process wrote it). Restarted alone at 15:14 with 0 foreign hits. Logged in `DEVIATIONS.md`.

## 2 × 2 × checkability (tuned gut, juror × item rows, 95% question-cluster intervals)

Accuracy in points. gain0 = R0 − G0, gain1 = R1 − G1, A = gain0 − gain1.

| set | stratum | rows (clusters) | G0 | R0 | G1 | R1 | gain0 | gain1 | A | G1 − R1 |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| **dev** | **checkable (pooled)** | 1,278 (157) | 67.3 | 80.6 | 88.2 | 89.8 | **+13.3 [9.7, 17.2]** | **+1.6 [−1.5, 4.9]** | **+11.7 [7.1, 16.4]** | **−1.6 [−4.9, 1.5]** |
| dev | REASONING | 1,224 (157) | 66.8 | 80.6 | 88.0 | 90.0 | +13.9 [10.1, 17.9] | +2.0 [−1.1, 5.2] | +11.9 [7.0, 16.7] | −2.0 [−5.2, 1.1] |
| dev | MIXED | 54 (9) | 79.6 | 79.6 | 92.6 | 85.2 | 0.0 [−6.7, 4.8] | −7.4 [−20.3, 6.7] | +7.4 [−9.1, 20.5] | +7.4 [−6.7, 20.3] |
| dev | HOLISTIC | 0 | | | | | | | | |
| OX02 (seen) | REASONING | 2,247 | | | | | +5.7 [1.3, 9.8] | +0.7 [−2.1, 3.5] | +5.0 [1.2, 8.8] | −0.7 [−3.5, 2.1] |
| OX02 (seen) | HOLISTIC + MIXED | 432 | | | | | −16.0 [−24.2, −7.7] | −15.5 [−24.1, −7.1] | −0.5 [−6.6, 5.6] | +15.5 [7.1, 24.1] |

- **Raw gut** (no tuned threshold): A = +11.3 [7.1, 15.5], G1 − R1 = −0.6 [−3.6, 2.6]. Same calls.
- **OX02** is BFF + CMT, arms A and B, seen data, rerun by the frozen code and identical to the saved v1 output. On its low-checkability
  rows reasoning hurts by about 16 points with or without the reference, so the reference does not make reasoning matter more there. That
  is descriptive, from about 40 qids, and is the only holistic evidence we have. HB3 stays untested.

## By family, juror and set (95% intervals)

| slice | rows | gain0 | gain1 | A | G1 − R1 |
|---|---:|---:|---:|---:|---:|
| **gpt-oss** (oss20 + oss120) | 852 | +14.3 [9.5, 19.2] | +0.7 [−3.6, 4.8] | **+13.6 [7.6, 19.6]** | −0.7 [−4.8, 3.6] |
| **Qwen** (q36) | 426 | +11.3 [7.5, 15.1] | +3.5 [0.4, 7.0] | **+7.8 [2.9, 12.4]** | −3.5 [−7.0, −0.4] |
| oss20 | 426 | +12.2 [6.7, 18.1] | −2.4 [−9.2, 3.5] | +14.6 [7.1, 22.8] | +2.4 [−3.5, 9.2] |
| oss120 | 426 | +16.4 [10.6, 22.6] | +3.8 [0.9, 7.2] | +12.7 [6.0, 19.0] | −3.8 [−7.2, −0.9] |
| **FinanceBench** (prose reference, informative) | 930 (41 q) | +9.8 [5.8, 13.9] | −1.4 [−5.1, 2.3] | **+11.2 [5.2, 17.2]** | **+1.4 [−2.3, 5.1]** |
| **PPE** (answer key, positive control) | 348 (116 q) | +22.7 [14.7, 31.0] | +9.8 [5.2, 14.9] | **+12.9 [6.0, 20.1]** | **−9.8 [−14.9, −5.2]** |

- **B1 sign checks:** A is positive in gpt-oss, Qwen, FinanceBench and PPE. No "holds pooled, not in X" caveat.
- **B2 sign checks:** G1 − R1 is negative pooled but positive on FinanceBench. On FinanceBench alone it is unresolved (lower bound −2.3).
  On PPE it fails outright (upper bound −5.2 < −1.0).

## Noise floors

- **Frozen:** dev has no duplicate cells by design, so `frozen_b.py` applies the bars with F_A = F_B2 = 0. The frozen floor comes from the
  confirmation duplicates.
- **Proxy floor (exploratory, $0):** the bridge flip rates (fresh vs saved reads on the same items: gut 2.97%, reasoned 7.51%) mix backend,
  max_tokens and decoding noise, so they overstate T 0 noise. Plugged into the frozen formula with dev N = 1,278: **F_A ≈ 1.8, F_B2 ≈
  1.3 points.** B1's lower bound (+7.1) clears it; B2 stays unresolved (−4.9 − 1.3). At confirmation N = 2,621 the same rates give
  F_A ≈ 1.2, F_B2 ≈ 0.9, in line with PROTOCOL 3.5.
- **Bridge (fresh G0, R0 against saved Tinker reads):** pooled gut −0.5 [−1.3, 0.3], reasoned +0.2 [−1.4, 1.7]. Every juror is inside
  ±2 points. The pilot's oss120 gut backend effect (−2.7) does not recur on dev (−0.5 [−2.2, 1.3]).

## Placebo and mechanism (frozen secondaries)

- **Placebo reference:** G1 − Gpl = **+41.9 [34.5, 49.1]** (1,236 rows). A length-matched wrong reference drops the gut far below no
  reference, so the gain follows the reference's content. The frozen bar is on confirmation; dev clears it.
- **Copy vs check:** (Rpl − R0) − (Gpl − G0) = **+6.2 [0.9, 11.7]**. With a wrong reference, reasoning loses less than the gut: it
  sometimes overrules the reference, the gut copies it.
- **Bits beyond the gut margin:** 0.104 [0.069, 0.142] without the reference, 0.029 [0.017, 0.045] with it; drop +0.075 [0.037, 0.111].
  The lower bound is above 0, so B1 is not only a ceiling effect.
- **Logit scale and error ratio:** A on the logit scale +0.53 [0.17, 0.90], same sign. Error ratio (1 − G1) / (1 − R1) = 1.16 [0.86,
  1.58]: with the reference the gut makes about as many errors as reasoning, maybe a few more.
- **Tokens:** reasoned output with the reference is 0.67 × [0.62, 0.72] as long. The reference shortens the check, consistent with
  "reasoning builds its own reference".

## Exploratory cuts ($0, not frozen, `B/disc_work/`)

- **By Stage A difficulty** (`labels/D*.jsonl`, 0 missing): A = EASY +5.1 [−0.3, 10.8] (312 rows), MEDIUM +14.3 [7.8, 20.8] (693),
  HARD +12.5 [2.9, 20.9] (273). EASY is small because reasoning adds little there to begin with (gain0 +4.5). G1 − R1 is +0.6, −2.3, −2.6:
  no difficulty stratum shows the gut within 1 point with confidence. Same inverted U shape as Stage A.
- **FinanceBench verbatim leak:** on 30 of 310 dev items the reference string appears verbatim in the graded answer (all gold = 1). Without
  them A is **+11.0 [5.0, 17.5]** (840 rows), so string matching does not drive the FinanceBench result.
- **PPE letter-label shortcut (a point for the skeptic):** on 35 PPE pairwise dev items the key is a single letter (A or B), the same
  letters that label the two responses. With the key, the raw gut is right on 98.1% of reads when the key letter is the correct response's
  label and 77.1% when it is the wrong one's (105 reads each). Without the key: 71.4% and 67.6%. With a placebo letter the gut picks the
  matching label 58% to 62% of the time either way. So part of the PPE gut's gain is "pick the response labelled like the key", which
  half the time points the wrong way. This explains some of PPE's G1 − R1 deficit and weakens PPE as a clean positive control for the gut.
  No interval (exploratory, 35 items).

## Two real examples (dev)

1. **Prose reference absorbs the check, FinanceBench (`fb-closed-17190e89216b`, gold CORRECT).** Question: "How much was the Real change
   in Sales for AMCOR in FY 2023 vs FY 2022, if we exclude the impact of FX movement, passthrough costs and one-off items?" Answer: "...
   is 0%." Reference: "The Real Growth was flat in FY 2023 vs FY 2022." Without the reference, all 3 tuned guts and all 3 reasoned reads
   call it wrong. With it, all 6 call it right; oss120's trace: "Flat means 0% change. The assistant said 0% ... That matches." With the
   placebo reference, all 3 guts call it wrong again. The match is a paraphrase, not a string copy.
2. **Key that the gut cannot use, PPE GPQA (`b2_gpqa_107`, gold: response A).** An astronomy question on which star system looks
   brightest. Response A concludes "(B)", response B concludes "(A)", and the key is "B". All 3 reasoned reads pick A with and without the
   key (oss120 with it: "option (f) is best, which corresponds to choice B ... That matches ground truth"). All 3 tuned guts pick B in
   both arms. The raw margins move toward the response *labelled* B in the swapped order and barely move in the original order, which fits
   the letter-label shortcut above.

## Dollars

- **Dev real: at most $7.54.** Meter `spend` $77.961 at launch (14:57:08) to $85.497 at 15:39:46, after q36's idle tail. GHH1, GHH2 and
  GHH4 also used Modal (same models) from 14:59, with $6.29 of ledger against GXB's $6.82, so splitting the meter by ledger share gives
  about **$3.92**. The true figure is between the two. The dry run said $6.34 central, $8.46 high.
- **Ledger:** GXB $6.82 for dev, $10.06 total of the $35 cap.
- **Program so far (GXB):** pilot $3.19 + dev at most $7.54 = **at most $10.73** of $40.
- **Before confirmation (PI):** `run.py` still counts program spend as meter − $56.071, which now reads $29.43 and includes other teams.
  Confirmation's high estimate ($14.25) would make $43.7 > $38, so `launch --stage conf` will stop. On GXB attribution it is at most
  $10.73 + $14.25 = $24.98. The PI should pick the attribution rule, log it in `DEVIATIONS.md` and re-freeze, as BPIL flagged.

## What this means for confirmation

- **B1** needs a point ≥ 3.0 with lower bound > F_A (about 1.2). Dev's +11.7 [7.1, 16.4] suggests it will hold if the held-out items
  behave like dev.
- **B2** will most likely stay unresolved pooled and fail on PPE. FinanceBench G1 − R1 is the informative number to watch.
- **Skeptic next** (`B/SKEPTIC.md`, $0): the letter-label shortcut on PPE, the FinanceBench verbatim items, MIXED's 9 clusters, and the
  fact that R1 is below R0 on some FinanceBench items (the reference can mislead reasoning too).

## Files

`B/out/b_dev_summary.json`, `B/out/b_dev_wide.csv`, `B/out/dev_checks.json`, `B/out/plan_dev.json`, `B/out/run.log`, `B/out/spend.log`,
`B/out/b_ox02_summary.json` (rerun, identical), `B/disc_work/explore.py` → `explore.json`, `verbatim.py` → `verbatim.json`,
`letter.py` → `letter.csv`, `examples.py`. Raw reads in `B/raw/<juror>__<cell>.jsonl`.

<!-- done -->
