# FREEZE_A: X2 and X4 frozen, fake-data check passed with one design flag

Nov 30, 2026. Agent FRZA, team RB. **$0:** no model calls, no label read, no judge read.

**FRTA note (Nov 30, 2026):** amended before any X2 or X4 read. The hashes and the X4 lists below are superseded by
`freeze/FREEZE_A.json` and `PROTOCOL_A.md` §6. The fake-data results for the new primary are in `freeze/FRTA.md`.

**TLDR:** X2 and X4 are frozen. The protocol is `freeze/PROTOCOL_A.md` (PLAN §5 bars and stop rules verbatim, item lists with
hashes, 28 rules the plan leaves open). The analysis is `freeze/analyze_a.py`, and every file it depends on is hashed in
`freeze/FREEZE_A.json`. On fake data with planted effects it recovers every primary within noise and reaches every verdict branch.
Over 30 replicates, every 95% interval for P1a, P1b and the SE CHECK gain covered its target. **One design flag for FRTA:** the
primary interval treats the 30-label cut-offs as fixed, as PLAN and the saved analysis do. In fake data with equal planted gains,
that noise alone made P1a read HOLDS in 5 of 12 replicates. Saved reads show cut-off noise of the same size (3.1 points per cell),
so I kept the plan's bar and added two secondaries beside it: a refit interval and S with label-free guts.

## Files and hashes

| file | sha256 |
|---|---|
| `freeze/analyze_a.py` | `84fcbe44c77cc760ff72f578f50d270735dc3080905be3144f03c38181eea6ce` |
| `freeze/PROTOCOL_A.md` | `35600eb984e53e0001da635e93f5e9ed2f2cc514984b9af357addf952e26806e` |
| `freeze/items_a.csv` (all lists, 3,093 rows) | `94e26f936548fa26bcacd9449d606e309baee0343dfcddad2eafa13c55e2ad36` |
| `freeze/build_lists_a.py` | `481c2b6b54136d3ae5f7f50eb77a6517aa565c86fc3ac0bc53c24f3450d97684` |
| `freeze/items_a_build.json` (counts, list hashes) | `f1f54dbac721ead6eb9b2b833e1278e0c2bc1d20d33c11238a7ee189153ce86b` |
| `X2/se_items.parquet` | `8fbf61b33c767b10ae34ce036b0830d019c87d8078832e5d5b57f2da64e5367b` |
| `X2/sm_items.parquet` | `42ba987e44c3dd268d580f16c96c260f257a8d4b1b4e2516f9918677f830437c` |
| `overturn/sweep/kit/kit.py` (prompts, parsers, bootstrap) | `e7876b71e7752ce9d73ebfe34eb5ff1a6e12850556c721e92399a671b27339fd` (same as C2's Nov 25 freeze) |

`FREEZE_A.json` also hashes `X2/MANIFEST.json`, `X2/RUBRIC.md`, `X2/label_work/units.parquet`, `v2/lib/sampling.py`,
`v2/lib/metrics.py`, OV07 `run_new.py` and `share/gut_check/lib/prompts.py`. `analyze_a.py` checks all of them before the real run
and refuses a second real run. `tools/frontier.py`, `tools/llm.py`, PLAN.md and BRIEF46.md are recorded, not checked. Per-list
uid hashes are in PROTOCOL_A §2.

## What is frozen

- **Items** (label-free): the open judges read 2,563 X2 items (330 SmallMath, all 1,233 HOL-site SE, and 1,000 CHK-site SE by
  `hrank`). X4 reads 700 of those (100 SmallMath, 300 CHK-site, 300 HOL-site), Opus reads 300, the noise floor uses 20, and the X4
  pilot uses 30 items outside the 700. The X2 pilot is 285 items.
- **SE cal and test** are set inside `analyze_a.py` from the labels: 30 cal per class (never an X4 item), CHECK test is the X4 CHECK
  items plus the next items by `hrank` up to 800, HOL test is every other HOL item with philosophy capped at 20%. X4 items are
  therefore always X2 test items.
- **Bars, gates, stop rules:** PLAN §5 verbatim. P1a holds if the lower 95% bound > 0 and gpt-oss has a positive point, and fails if
  the lower bound ≤ 0 and the upper bound < +8.7. P1b first needs its gate (SE CHECK gain lower bound > 0 and 300 items per class),
  then holds if the lower bound > 0, and fails if the lower bound ≤ 0 and the upper bound < +4.35. X4 holds if the lower bound > 0
  and both vendors' points are positive, and fails if the upper bound < +4.35. The bridge needs both 90% bounds inside ±4. The L6
  rule is over 25% capped. The parse gate is 95%. The Opus S_dose cannot fail the gut split.
- **Runner contracts:** RUNMA calls `K.run_reads` on `analyze_a.k_items()` with seeds 441 and 442, output to `X2/run`. RUNP uses
  `analyze_a.x4_prompt()` and `X4_READS`, writes `X4/reads/<judge>.jsonl`, uses the pilot cap rule and the frozen spend stop (Terra
  $18, Sonnet $32, Opus $36). Neither runner reads a label.

## Fake-data check

**How the fake data is made** (`analyze_a.py --fake <scenario>`, inputs in `freeze/fake_a/`, outputs in `freeze/out_fake_a/`):
- **Labels:** random, drawn from each item's site class: CHK-site 75% REASONING, 15% MIXED, 10% HOLISTIC; HOL-site 30/20/50;
  SmallMath 97% REASONING. A QA file agrees 90%.
- **X2 reads:** raw files in the exact `K.run_reads` format, so the real `K.pairs` path runs.
  - **Gut margins:** a weak gut (63.7% at the true cut) with a position bias per judge (+0.5, −0.3, +0.2), reversed in the swapped
    order.
  - **Reasoned accuracy:** the gut's plus a planted gain per source × class.
  - **Caps and parse failures:** 1% of reads capped and 1% unparsed, each with a forced margin. The oss20 L6 cap rate is planted.
- **X4 reads:** rows in the `tools/frontier.py` format.
  - **Gut reads:** Terra logprob tokens, stated-probability text, and swapped reads. 3% of Sonnet gut reads are made 25 tokens long,
    so they fail the gate.
  - **Reasoning:** thinking shares are planted by class.
  - **Noise floor:** resamples repeat draw 0 with probability 0.9.
- **Truth:** a weak gut with only 30 labels per cell loses accuracy unevenly across cells, so the target is computed two ways. The
  **conditional truth** is the expected gain given the cut-offs actually fitted, which is the quantity the primary interval targets.
  The **planted** gain is the gain before cut-off noise.

**Single runs, one per scenario** (points [95%]):

| scenario | planted | P1a S | P1b S (gate) | X4 S pooled | bridge S_lp − S_sp (90%) | Opus S_dose |
|---|---|---|---|---|---|---|
| effect | SmallMath +15, SE CHECK +7, HOL +1; X4 +10 / +8; Opus 16 | +8.90 [+4.73, +12.89], truth 11.76 → **HOLDS** | +7.03 [+2.83, +11.43], truth 10.01, gate passes → **HOLDS** | +6.00 [−1.73, +13.95], truth 9 → NOT SHOWN | +0.00 [+0.00, +0.00], truth 0 → equivalent | +26.2 [+8.8, +43.5], truth 16 |
| null | every gain +4; X4 0; Terra stated gut 8 points worse on CHECK | +4.24 [+0.26, +8.25], truth 3.72, planted 0 → **HOLDS** (see flag) | +5.32 [+0.85, +9.56], truth 4.79, planted 0 → **HOLDS** (see flag) | −5.08 [−13.23, +2.93] → **FAILS** | −6.36 [−8.09, −4.62], truth −8 → **not equivalent** | +3.9 [−15.3, +22.7], truth 0 |
| gatefail | SmallMath +15, every SE gain 0 | +2.93 [−1.09, +6.64], truth 2.53 → **FAILS** | SE CHECK gain −1.62 [−4.33, +1.21] → **UNRESOLVED (gate)**, SE holistic arm uninformative | −7.30 [−15.54, +0.48] → **FAILS** | 0, equivalent | +19.4 [+2.3, +36.9], truth 0 (a miss) |

Other planted quantities, recovered in all three runs:
- **L6 rule:** 6 of 18 oss20 L6 pilot reads capped (33%, planted 35%) drops L6 for oss20. 11% (planted 10%) keeps it.
- **Gut gate:** Sonnet excluded 12, 17 and 24 of 700 gut reads (planted 3%).
- **Thinking skipped:** Sonnet skipped thinking on 8 to 11% of CHECK reads (planted 10%) and 59 to 64% of HOL reads (60%). Opus `low`
  skipped it on 64 to 72% of CHECK reads (70%) and 85 to 88% of HOL reads (90%).
- **Noise floors:** X2 reasoned agreement was 0.79 to 0.92 (planted 0.85). X4 agreement was 0.85 to 1.00 (planted at least 0.90).
- **Terra swapped-order gut:** 67.9 to 69.9% (expected 69.0) against 60.9 to 63.4% for one order.
- **QA labels:** two-way kappa 0.85 to 0.94.
- **Split counts:** 800 CHECK and 694 to 739 HOL test items, 30 + 30 cal. All 700 X4 items landed in X2 test, and philosophy was 15 to 17%
  of HOL test.

**Replicates** (`freeze/fake_reps_a.py`, 12 effect, 12 null, 6 gatefail; `out_fake_a/reps_summary.json`):

| quantity | scenario | mean estimate | mean target | sd across replicates | 95% CI covers target |
|---|---|---:|---:|---:|---:|
| P1a S (conditional truth) | effect / null / gatefail | +5.79 / +1.33 / +4.49 | +6.82 / +0.87 / +4.84 | 2.8 / 4.0 / 3.0 | 12/12, 12/12, 6/6 |
| P1b S (conditional truth) | effect / null / gatefail | +3.67 / +2.12 / +1.11 | +4.88 / +1.39 / +1.37 | 3.0 / 4.5 / 2.9 | 12/12, 12/12, 6/6 |
| SE CHECK gain (gate) | effect / null / gatefail | +7.73 / +7.65 / +3.42 | +8.40 / +7.30 / +2.83 | 1.9 / 2.4 / 1.6 | 12/12, 12/12, 6/6 |
| X4 S pooled | effect / null / gatefail | +8.51 / +0.19 / −1.28 | 9 / 0 / 0 | 6.1 / 3.7 / 5.1 | 10/12, 12/12, 5/6 |
| bridge S_lp − S_sp | null | −7.71 | −8 | 1.6 | 9/12 |
| Opus S_dose | effect / null | +13.4 / −1.7 | 16 / 0 | 9.9 / 13.2 | 12/12, 9/12 |

- **Bias:** the mean error against the conditional truth is −1.0 (effect), +0.5 (null) and −0.4 (gatefail) for P1a. That is within
  noise at 12 replicates and changes sign across scenarios. I checked the four worst effect replicates cell by cell: reasoned and
  tuned accuracy each sit within 2.4 SE of their expected values, with no common direction.
- **Fake X4 intervals are wider than PLAN's** (SE about 4 against 2.9), because the fake gut is weak and only 27% of X4 rows are
  labelled HOL. The code paths, not the fake's power, are what this checks.
- **Code checks:**
  - `con_draws` reproduces `K.contrast` to the third decimal (+11.594 [+7.641, +15.719] on the same frame).
  - `build_lists_a.py` reruns to identical bytes.
  - `k_items()` builds kit prompts for all 2,563 items, and `x4_prompt` swaps A and B for `gut_lp_sw`.
  - Fake mode reads only `freeze/fake_a/`. The real labels were being written to `X2/labels/` during this task and were not opened.

## Flag for FRTA: cut-off noise is outside the primary interval

- **What:** the tuned gut's cut-off comes from 30 labels per judge × cell. The bootstrap resamples test clusters with the cut-offs
  held fixed (PLAN, D §4, checkroute `frozen.py`). So the interval covers the gain given these 30 labels, not the gain over a new draw
  of 30 labels.
- **Fake data:**
  - **Null scenario** (equal planted gains): P1a read HOLDS in 5 of 12 replicates and P1b in 6 of 12. The primary interval covered
    the planted 0 in only 50% (P1a) and 42% (P1b) of them, though it covered the conditional truth in 12 of 12.
  - **Effect scenario:** the interval covered the planted value in 75% (P1a) and 58% (P1b).
- **Real data, $0 check** (`freeze/work/cutoff_noise_saved.py`, `work/cutoff_noise_saved.csv`):
  - **Saved reads:** across 141 saved open-judge cells, redrawing the 30 labels moves a cell's tuned-gut test accuracy by a median SD
    of 3.1 points on the 63 pairwise cells (p90 4.8). The fake gut's figure is 3.6, so the fake is not exaggerating.
  - **Rough size for X2:** an S of 0 has perhaps a 9% (P1a) to 13% (P1b) chance of reading HOLDS, against the nominal 2.5%. This is
    an estimate from adding about 2.5 points of cut-off SD to PLAN's bootstrap SEs of 2.4 and 1.77. It is not a measurement.
- **What I did:** kept the primary and its bar as PLAN writes them, and added two labelled secondaries with no bar:
  - **Refit interval:** cal items resampled and cut-offs refit in every draw. It is conservative. Its half-width averaged 8.1 to 9.4
    in the fake, against an across-replicate SD of 2.8 to 4.5 (covered planted values 30 of 30).
  - **Label-free S:** S with the cut-0 gut and with the SWAVG gut. In the null, cut-0 S was −0.49 [−4.27, +3.16].
- **Decision needed:** FRTA, or Isaac, should decide whether a HOLDS whose refit interval crosses 0 is reported as HOLDS. That would
  be a bar change, so I did not make it. X4 has no cut-off, so it is not affected.

## Handoffs

- **RUNMA:** pilot (`x2_pilot`, team RBPIL) first. The main run waits for any judge × cell under 95% parse. After the pilot, oss20 L6
  test reads may be skipped if the L6 rule fires.
- **RUNP:** 30 pilot items per judge (RBX4P), then the cap rule (2 × the largest pilot output, rounded up to 1,000, from 4,000 to
  32,000), then items in `x4_order` with the spend stop. Pass `sample=1` and `sample=2` for the 20 noise items. Log `model` and
  `backend` on every call.
- **INF's flags:**
  - **Gut gate:** stays at 20 visible tokens, because every X4 item is pairwise (16 tokens). The pointwise INCORRECT case cannot
    occur.
  - **Terra margin:** C3's chosen-token rule, which covers a missing alternative.
  - **Terra temperature:** 0 at `none`.
  - **Repeat reads:** use `sample=i`.
- **Read set cost:** about $12.40 Modal real for X2, against PLAN's $8.37, because labels could not be waited for (logged in
  `DEVIATIONS.md`).

<!-- done -->
