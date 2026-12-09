# Audit of Track J (`J/RESULTS.md`)

Nov 29, 2026. Agent JAUD, team FR. $0, no API or Modal calls.

**Grade: A.** Every point estimate in `J/RESULTS.md` reproduces exactly from the raw files with independent code. The join is clean. The
intervals match within bootstrap noise, and they match exactly when I use J's resampling recipe. The exploratory label is on every
section, as the brief asks. Six wording fixes are below. None changes a conclusion, but the Jev vs gut gap without the reference
should carry the calibration caveat in fix 1.

## What I did

- **Own code, own inputs:** `J/audit_work/audit_j.py` reads `overturn/scale/OX02/pairs.csv`, the OX02 raw jsonl (cost, `n_in`,
  `n_out`), `checkroute/data/reads_all.parquet` (WRH split and question cluster), `checkroute/labels/B*.jsonl` and Keyu's four
  `items.csv` files directly. It does not import `frozen_b`, the kit or any J code. I refit the gut cut-offs (logistic, per juror ×
  type × arm on the BFF cal rows) and the Jev 30-label cut-off (same sha256 rule) myself.
- **Own bootstrap:** explicit row resampling by question cluster (not weights), B = 2,000, seed 11. A second pass with J's recipe
  (`rng.choice`, seed 0) reproduces four headline intervals exactly.
- **Comparison:** `J/audit_work/compare.py` lines up every J1, J2 and J3 number with `J/out/all.json` (`compare.txt`). I also reran the
  fresh-read script without a key and in mock mode.
- **Extra check:** `extra_pooled_gut.py` gives the gut the same calibration as Jev: one pooled cut-off on the same 30 labels.
- Runs in 10 s.

## Join

| check | result |
|---|---|
| Jev rows, ids, model | 915 rows, 459 ids (459 noref, 456 ref), all `jev-1.13.0`, no duplicate id × cond |
| Jev ids in OX02 BFF | 456. The 3 missing (`12cdecab-t1`, `66275226-t2`, `fc80f4e3-t2`) are the noref-only items, not in OX02 at all |
| OX02 unanimous BFF items | 456, all 456 in Jev. Nothing is lost on either side |
| Gold vs Jev `human` | equal on 456 of 456. OX02 `group` is `unanimous` on all 456 |
| Split, clusters | test 399 (72 clusters), cal 57. WRH split and cluster consistent per item (0 conflicts) |
| Types (test) | conceptual 116 (39 q), mixed 180 (47 q), computational 103 (20 q). 34 of 72 clusters span more than one type |
| Gut cal pool | 99 BFF cal items (35, 30, 34 per type), as stated |
| Jev cut-offs | 0.5483 without the reference, 0.3352 with it, as stated |
| Other models | jeff, laya and clm have no missing p on the 456. clm-raw has 80 ids, as stated |
| Raw reads | no duplicate raw rows; `n_out` in `pairs.csv` equals the raw `n_out` on every row |
| Claude labels (test) | REASONING 341, MIXED 55, HOLISTIC 3, so the HOLISTIC or MIXED route covers 58 answers (15%) |

## Numbers

- **J1 accuracy, κ, AUROC:** all 8 type × condition rows match to the second decimal (accuracy, Jev 0.5 and tuned, tuned gut,
  reasoned, both contrasts, 4 κ columns, both AUROCs and their difference). Per-juror rows match. System One table matches (AUROC and
  tuned accuracy for Jev, jeff, laya, clm).
- **J2:** Spearman (0.82, 0.77, 0.93 and 0.90, 0.87, 0.94; gut vs gut 0.78 to 0.85 and 0.85 to 0.89; within type 0.82 to 0.87 and
  0.73 to 0.86), the type gap table, the reference effect table, error direction (every FA and FR) and error phi (0.42, 0.43; 0.25,
  0.61; −0.36) all match.
- **J3:** every policy's accuracy, Δ, routed share, tokens saved (18%, 21%, 10%, 13%), cost and bar label match. Random routing: 80.7
  and 92.7 (mine with a different seed, 80.7 and 92.7). Contrasts match (−3.2, −0.9, +2.0, +2.0, −0.1, −9.8, −8.5). The 30% savings bar
  is in `checkroute/PROTOCOL.md` line 68, as used.
- **Cost and latency:** Jev 1,382 and 1,661 input tokens, $0.058 and $0.070 per 1,000, p50 0.22 and 0.21 s, p95 12.3 and 13.0 s. Our
  gut 1,044 and 1,272 input tokens, $0.37 and $0.45. Reasoning 1,034 in, 1,015 out, $1.47 (0.45, 0.72, 3.24); with the reference 1,262,
  693, $1.23. Chunk medians 2 s, 13 to 18 s, 58.5 s, 9 to 10 s, 53.5 s. Reasoning tokens by type 626, 1,199, 1,133. All match.
- **Cut-off noise:** mine 75.4 (72.4 to 76.9) and 94.7 (93.5 to 95.5) vs J 75.5 (72.9 to 76.9) and 94.7 (93.2 to 95.5). Different draws,
  same picture.
- **Intervals:** largest gap between my bounds and J's is 3.1 κ points (conceptual with the reference, 9 wrong answers), and under 1
  point for nearly all accuracy bounds. With J's recipe the bounds are identical.
- **Fresh reads:** `run_jev_fresh.py` without a key exits with "Set TYPESAFE_API_KEY first (see README), or use --mock." (from
  `experiments/common/backends.py`). The mock replay reads 1,380 of 1,380 cached items (C1 840, C3 540 including cal), 0 errors, and
  leaves `predictions_mock.jsonl` unchanged (same md5). `typesafe_sdk` imports from `../.venv`, so the written command will run.

## Fixes (wording, no conclusion changes)

1. **Calibration is not matched between Jev and the gut.** The gut gets a type-aware cut-off per juror fit on 99 labels. Jev gets one
   pooled cut-off from 30. Given the same 30 labels and one pooled cut-off, the gut drops to 77.5% without the reference and Jev minus
   gut becomes −2.1 [−4.8, +0.6] (was −4.8 [−9.2, −0.3]); with the reference +0.7 [−1.1, +2.5]. This supports J's own reading ("the
   gap is the cut-off, not the ranking"), but the Answer bullet should say the −4.8 includes the gut's type information.
2. **"Says correct to every conceptual answer":** true for oss120 and q36. oss20 accepts 96.6% (gut FR 0.012). Say "nearly every".
3. **Per-type Jev cut-off:** "mixed and computational reject everything" holds only without the reference. With it the cut-offs
   (0.883, 0.956) accept 32% of mixed and 21% of computational answers. The 66.9% and 86.5% are correct.
4. **"Jev and the gut gain alike (+0.6 and +8.4 apart)":** the computational difference is +8.4 [+0.3, +15.5] (mine [+0.6, +15.3]), so it
   excludes 0. "Alike on mixed, Jev gains more on computational" is the accurate wording.
5. **R8 count:** the file has about 213 bracketed intervals, not about 70. At 95% roughly 10 would exclude 0 by chance under a global
   null, not 3 or 4. The borderline examples J names (Jev split − gut split, upper −0.3) stay borderline. So does tuned gut with
   the reference everywhere, +3.3 [+0.2, +6.5]: my lower bound is −0.0. Its bar label (holds) does not change.
6. **Cost ratio:** "25 times cheaper than reasoning" is the no-reference figure (25.6×). With the reference it is 18×. The gut ratio is
   6.4× and 6.6×, so "about 6" holds.

Small notes, no action needed: the "27%" gut false accept rate is 0.265; the 3 unjoined Jev items are missing from OX02 as well as
lacking a reference; `j_analysis.py` computes an unused `ok` mask in the System One loop (no effect on output).

## What holds

- **Jev ranks like our gut.** Same AUROC overall and per type (largest gap +0.052 on computational without the reference), and Spearman
  with the gut margins at least as high as gut vs gut.
- **Without the reference Jev loses to reasoning.** −7.3 [−12.3, −2.7], same sign in all 3 jurors. It also fails the conceptual split
  (saves 18%, needs 30%).
- **The conceptual gut split result is a base rate artifact.** A constant "correct" does as well (+3.9 vs +3.6), and J reports this.
- **With the reference Jev everywhere matches our gut** (−0.1 [−3.1, +2.8]) and beats always reasoning (+3.3 [+1.4, +5.1]) and the
  majority of 3 (+2.0 [+0.3, +3.7]) at about 1/18 of reasoning's cost. Exploratory, seen data. The type split came from OX02 on these
  items, so it is not confirmatory, as J says.

<!-- done -->
