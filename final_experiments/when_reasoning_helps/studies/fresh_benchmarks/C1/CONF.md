VERDICT: CONFIRMED

# C1 confirmation of G08: thinking less beats thinking sometimes, on oss120, oss20 and four new benchmarks

Nov 25, 2026. Agent C1C, team `GPC1`. Spec: EVAL.md section C1 (binding) and PORTFOLIO.md section 2. Data and disjointness:
`STATUS.md`. Freeze: `FREEZE.json` (before any read). Pilot: `PILOT.md`. Numbers: `out/results.json`, rows `out/rows.csv`, hand read
`out/handread.txt`. The program ran 3 confirmations (C1, C2, C3) with no correction across them.

TLDR: both co-primaries hold on 720 fresh test items per judge. On checkable items, gpt-oss at low effort keeps 85% of medium effort's gain
over the tuned gut while using 26% of medium's output tokens, and oss120 alone matches that. At low effort's token budget, always-low
beats the credited confidence gate (CONF-CAL) by 7.2 points, more than G08's 4.6. The claim is for gpt-oss only: both judges are one
family, and Qwen has no effort switch.

## Primaries (95% question-cluster intervals, B = 2,000, seed 0, paired)

| measure | rows | value | benchmark-resampled | bar | result |
|---|---:|---|---|---|---|
| **P1: ρ = (low − gut) / (medium − gut)**, CHECK, both judges | 668 | **0.851 [0.711, 0.991]** | [0.688, 0.900] (3 benchmarks) | ρ ≥ 0.75, lower ≥ 0.50 | holds |
| tokens, low / medium (same rows) | 668 | 142 / 557 = **0.255 [0.234, 0.280]** | | ≤ 0.50 | holds |
| ρ, oss120 alone | 334 | 0.852 [0.694, 1.000] | | ≥ 0.50 | holds |
| tokens, oss120 alone | 334 | 123 / 448 = 0.274 [0.248, 0.302] | | ≤ 0.50 | holds |
| ρ, oss20 alone | 334 | 0.850 [0.675, 1.036] | | | |
| denominator guard: medium − gut, CHECK | 668 | +18.11 [+13.66, +22.54] | | lower > 0 | passes |
| **P2: ALWAYS-LOW − CONF-CAL@s**, all classes | 1,440 | **+7.22 [+4.64, +9.70]** points | [+2.36, +13.06] | lower > 0 | holds |
| P2, oss20 | 720 | +7.92 [+4.74, +10.86] | | point > 0 | holds |
| P2, oss120 | 720 | +6.53 [+3.63, +9.47] | | point > 0 | holds |

- **CHECK accuracy:** tuned gut 68.4 [63.5, 73.0], low 83.8 [79.9, 87.6], medium 86.5 [83.1, 89.9].
- **Per judge:** oss20 67.7 / 82.9 / 85.6 and oss120 69.2 / 84.7 / 87.4 (gut / low / medium).
- **P2 budget:** s = 0.800 for oss20 and 0.730 for oss120 (1 − low tokens / medium tokens on test rows). CONF-CAL (credited to Janys
  and Ingrid) landed at 0.7996 and 0.7305 and skipped 1,125 of 1,440 reads.
- **P2 accuracy:** ALWAYS-LOW 77.9, CONF-CAL 70.7, ALWAYS-MED 78.3, tuned gut 68.8.
- **Deployable fixed cut:** the cut is learned on cal rows (oss20 0.259, oss120 1.022) and saves 84.8% and 71.3% of medium tokens on
  test rows. ALWAYS-LOW beats it by +6.88 [+4.32, +9.45].
- **Equal benchmark weights:** ρ 0.834 [0.662, 0.964] and P2 +7.22 [+4.60, +9.79]. Both keep the sign.

## Controls

- **RANDOM@s:** at the same savings, random skips score 71.1. CONF-CAL − RANDOM is −0.40 [−1.61, +0.78]: at 73 to 80% savings the
  credited gate is no better than random on these benchmarks. ALWAYS-LOW − RANDOM is +6.82 [+4.48, +9.23].
- **HOL internal control (514 rows):** both gains sit within the expected ±3 points, with intervals that include 0.
  - **Low − gut:** +2.33 [−2.33, +7.00].
  - **Medium − gut:** +1.56 [−3.11, +5.64].
  - **Low − medium:** +0.78 [−2.14, +3.70].
- **Noise floor (72 low-effort duplicates, T 0.7, seed 352):** 9.7% [2.8, 18.1] of verdicts flip (oss20 13.9%, oss120 5.6%), against
  G08's 18.4%.
- **Parse:** every arm and every gut read parsed 100%, except oss20 medium and one oss20 low read.
  - **oss20 medium:** 698 of 720 parsed (96.9%). The 22 misses (19 length stops at 4,096, 3 stops without a verdict) take the kit's
    forced margin.
  - **oss20 low:** 1 of 720 unparsed (RM-Bench), scored by its forced margin.
  - **Pilot gate:** missed in one cell, oss20 medium on VerifyBench (28 of 30). This is the known length-stop arm, run byte for byte
    (`PILOT.md`).

## Secondaries (frozen, scored once)

- **ALWAYS-LOW − ALWAYS-MED:**
  - **All rows:** −0.35 [−2.09, +1.53].
  - **By class:** CHECK −2.69 [−5.21, −0.15], HOL +0.78 [−2.14, +3.70], OTHER +3.49 [−0.78, +8.14].
  - **By judge:** oss20 −0.14 and oss120 −0.56.
  - Low effort costs about 2.7 points on checkable items, and nothing measurable overall.
- **ρ by benchmark (CHECK):** VerifyBench 0.90 [0.66, 1.16] (360 rows), RM-Bench math and code 0.86 [0.63, 1.02] (164 rows), FELM math
  and reasoning 0.69 [0.00, 1.00] (144 rows, gut already at 84.7).
- **ρ without medium's length stops:** 0.824 [0.684, 0.963] after dropping 11 rows; token ratio 0.278.
- **CONF-CAL tie point:** CONF-CAL matches ALWAYS-LOW only at about 5% saved. It is +0.35 at 0% (that is ALWAYS-MED), 0.00 at 5% and
  −2.64 at 30%.
- **LADDER (credited, HOL → tuned gut, else low):** 80 to 84% of medium tokens saved, accuracy 77.1.
  - **Against ALWAYS-MED:** −1.18 [−3.33, +0.97].
  - **Against ALWAYS-LOW:** −0.83 [−2.49, +0.90].
  - **Against CONF-CAL at matched tokens:** +6.32 [+3.91, +8.75].
  - Sending HOL items to the gut buys no accuracy over always-low here.
- **Dollars (G04 frozen model, scenario b, no prefix reuse), share saved against ALWAYS-MED:**
  - **ALWAYS-LOW:** 47.3% pooled (oss20 55.4%, oss120 41.0%).
  - **CONF-CAL@s:** 35.9% (oss20 49.5%, oss120 25.3%).
  - **LADDER:** 50.4%.
  - G08's seen estimate for oss20 was 50.2% and 38.7%.
- **Bits added over the gut (CHECK, `K.crossfit` by benchmark):** low 0.153 [0.103, 0.206] and medium 0.218 [0.160, 0.271]. That is a
  ratio near 0.70, lower than the accuracy ratio (G08 had 0.99).
- **G02 B fresh (credited, gpt-oss only):**
  - **PSEUDO-CONF@30 − ALWAYS-MED:** −0.83 [−1.66, −0.07]. This is UNRESOLVED against G02's −1.0 bar.
  - **Reference, CONF-CAL@30 − ALWAYS-MED:** −2.99 [−4.38, −1.60].
  - **PSEUDO-CONF − CONF-CAL:** +2.15 [+0.83, +3.61]. Fitting the gate to the judge's own medium verdicts beats fitting it to 30 gold
    labels.
- **PSEUDO-T − T30:** only one judge × benchmark cell qualifies (RAW − T30 upper < 0): oss120 FELM, RAW − T30 −10.6 [−16.7, −4.4].
  There PSEUDO-T equals T30 (0.0) and the cal-median control is −10.6.

## Exploratory checks (post hoc, `skeptic_checks.py`, not part of the verdict)

- **Raw gut (cut 0) as the reference:** ρ 0.846 [0.713, 0.991].
- **Leave one benchmark out:** the lowest ρ is 0.817 [0.606, 0.970], without VerifyBench, which is 54% of CHECK rows.
- **Where low loses:** on gold-incorrect CHECK items, low scores 79.2 and medium 86.6. On gold-correct items, low scores 87.6 and
  medium 86.5. Low accepts more (57.8% against 53.9%), so the points it gives up come from passing wrong answers.
- **Agreement:** low and medium verdicts agree on 87% (SciArena) to 92% (VerifyBench, RM-Bench) of rows.

## Hand read (20 raw transcripts: 8 CHECK disagreements, 4 HOL disagreements, 3 agreements, 2 medium length stops, 3 duplicate flips)

1. **Low sees the flaw and accepts anyway (VerifyBench `vb|633`, oss20, gold: incorrect).** The answer says the second book from the
   left is blue (E). In 69 tokens, low writes "B B O Y G is wrong: they used B twice. Should be Brown, Blue, Orange, Yellow, Green. That
   is correct" and accepts. In 325 tokens, medium solves the puzzle itself, finds yellow (D) and rejects. This is the common low-effort
   error in the read: a short check that rationalizes the answer, which fits the lenience numbers above.
2. **Medium loops where low solves (VerifyBench `vb|1614`, oss20, gold: correct).** It is a family-relations puzzle. In 375 tokens, low
   derives that Faye is Mary's sister and Ashley is Mary's child, and accepts. Medium repeats "So Mary is mother of Floyd and Brad" until
   the 4,096-token cap. Its forced margin then rejects. Both oss20 length stops in the read are loops like this, not long valid proofs.

**Other notes from the read:**
- **Near-identical RM-Bench pairs:** many differ by one detail (vinegar or mustard, "dripping faucet" or "water heater leaks"). Both
  efforts often write "both correct, pick one", so these verdicts are close to coin flips at either effort.
- **FELM's segment-level gold:** this gold rewards medium's strictness. On `felm|219`, medium rejects a right final answer because of a
  wrong intermediate claim; low accepts on the final answer.
- **Low-effort verdicts are not lazy cut-offs:** every low trace ends in a parsed verdict, and code items get real checks (for example,
  a `const` reassignment caught in 62 tokens).

## Dollars

- **Ledger (`GPC1`):** $1.4469 (pilot $0.2055, main $1.2414).
- **Real, projection rule (§2):** $1.4469 / 1.65 + 2 × $0.35 = **$1.58**, under the $3.00 cap.
- **Real, attributed:** $0.48.
  - **Meter:** moved 69.281 → 71.093 ($1.81) from 01:31:22 to 01:43:27.
  - **Ledger in the window:** modalj totalled $5.40 across `GPC1`, `GPC2`, `GPC3`, `RGX1` and `RGX2`. `GPC1` was 26.6% of it.
  - **Caveat:** this is an attribution, not a direct measurement.

## Caveats

- **One family:** oss20 and oss120 are both gpt-oss. The spec's family rule is "oss120 alone", and it holds. The paper can say "gpt-oss
  low effort", not "reasoning judges".
- **CHECK is a metadata class, not Claude-rated checkability:** 54% of CHECK rows are VerifyBench. The benchmark-resampled interval
  rests on 3 benchmarks, so it is coarse.
- **P2 is a comparison at 73 to 80% savings,** where CONF-CAL is mostly the gut and scores no better than random. It does not say
  CONF-CAL is weak at its usual 30%. There it loses 3.0 points to ALWAYS-MED on these benchmarks.
- **Low is not free on checkable items:** −2.69 [−5.21, −0.15] against medium. The bits ratio (about 0.70) is less generous than the
  accuracy ratio.
- **Cal fits on 30 items are noisy:** one cell (oss120 RM-Bench) learned a cut at g > 9.96. It is frozen and kept. With the raw gut,
  ρ is 0.846, so the primary does not depend on it.
- **No change after data:** there were no bug fixes. `skeptic_checks.py` and `handread.py` were written after scoring and are
  exploratory.
- **Credit:** CONF-CAL, PSEUDO-CONF and LADDER are credited baselines (Janys and Ingrid), and Isaac's decision 2 is still open. The
  effort setting is a model feature.

<!-- done -->
