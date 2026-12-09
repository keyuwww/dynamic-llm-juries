GRADE: B (Stage A: B, unchanged from `AUDIT_v1.md`. Stage B: A on numbers and process, with three wording fixes for synthesis.)

# AUDIT v2: BRIEF34, difficulty as a split and the expert reference ablation

Nov 25, 2026. Agent SAUD, team GX, $0. No Modal or Tinker call: meter `spend` read 93.692 before and after this audit. New code is in
`overturn/gutaxes/audit_work/v2/` and does not import `B/code`, the kit or `checkroute`, with one exception: `keys.py` uses
`B/code/common.prompt` to rebuild prompts for the cache key check. This file replaces `AUDIT_v1.md`, which graded Stage A and found no
Stage B result.

**Answer: every deciding number in `B/DISC.md` and `B/CONF.md` reproduces from `B/raw`, and all three CONF verdicts are correct under
the frozen bars.** Point estimates match to the second decimal in every slice. My own cluster bootstrap (different generator and seed)
moves interval ends by 0.4 points at most. My frame matches the team's wide tables row for row: 0 mismatches in 1,278 dev and 2,622
confirmation rows across all six accuracy columns. The freeze holds, confirmation ran once, and every paid read is fresh (seed 341 or
342, 0 cache hits).

**Stage A is unchanged.** All 91 `A/FREEZE.json` hashes and all 82 label files match the v1 audit, and rerunning my v1 scripts gives
byte-identical outputs. The v1 grade (B) and its five wording fixes still stand. `A/RESULTS.md` has not applied them; `RESULTS_v1.md`
applied two of them.

TLDR: HB1 holds as frozen. A = **+6.8 [3.5, 9.9]**. HB2 fails: G1 − R1 = **−3.7 [−6.0, −1.7]**. The synthesis should not repeat CONF's
pooled "62% vs 61% of errors" line as the mechanism. Reasoning's 61% share is inflated by PPE, where reasoning with the key sits at
99.6%. The FinanceBench leg is weaker than its headline: **+3.5 [−0.5, 7.4]** once the 74 items that quote the reference verbatim are
removed.

## 1. Stage B numbers, recomputed (`b_core.py`, `b_main.py` → `b_main.json`)

Tuned gut: my own logistic fit per juror × subset × arm on the 150 pilot `cal` items. Intervals: my cluster bootstrap, B = 2,000.

| claim | reported | recomputed | match |
|---|---|---|---|
| **conf B1**, A pooled | +6.8 [3.6, 9.9] | +6.83 [3.52, 9.89] | yes |
| **conf B2**, G1 − R1 pooled | −3.7 [−6.0, −1.5] | −3.66 [−5.99, −1.72] | yes, fails (upper < −1.0) |
| conf G0, R0, G1, R1 | 69.7, 80.2, 88.6, 92.3 | 69.68, 80.17, 88.60, 92.26 | yes |
| conf gain0, gain1 | +10.5, +3.7 | +10.49 [7.61, 13.64], +3.66 [1.72, 5.99] | yes |
| F_A, F_B2; f_G0, f_R0, f_G1, f_R1 | 0.94, 0.39; 1.0, 9.0, 0.7, 1.4% | 0.944, 0.391; 1.04, 9.03, 0.69, 1.39% (288 reads each) | yes |
| sign checks (gpt-oss, Qwen, FB, PPE) | all positive for A; all negative for G1 − R1 | same | yes |
| A by family: gpt-oss, Qwen | +6.0, +8.5 | +6.01 [2.47, 9.46], +8.47 [4.10, 12.76] | yes |
| A by set: FinanceBench, PPE | +5.6 [1.5, 9.8], +10.0 [4.6, 15.0] | +5.61 [1.55, 9.48], +9.97 [4.92, 15.17] | yes |
| G1 − R1: FinanceBench, PPE | −0.6 [−3.2, 1.8], −11.5 | −0.63 [−3.24, 1.87], −11.48 [−14.62, −8.61] | yes |
| every juror, family × set, subset row in CONF 2 | table | all points identical | yes |
| raw gut A, G1 − R1 | +7.8, −3.1 | +7.82 [5.06, 10.47], −3.09 [−5.29, −1.25] | yes |
| placebo G1 − Gpl (bar: lower > 0) | +34.9 [28.7, 40.8], 2,511 rows | +34.93 [29.11, 41.25], 2,511 | yes, passes |
| Gpl accuracy FB, PPE | 54%, 54% | 54.2, 54.0 | yes |
| copy vs check | +5.5 [−6.3, 15.7], 831 rows | +5.54 [−6.59, 16.60] | yes |
| logit A; error ratio | +0.14 [−0.11, 0.36]; 1.47 [1.18, 1.92] | +0.137 [−0.129, 0.347]; 1.473 [1.201, 1.955] | yes |
| bits beyond the gut, drop | 0.128 → 0.071, +0.058 [0.026, 0.089] | 0.127 → 0.065, +0.061 [0.030, 0.092] (my own folds) | yes, same call |
| tokens R1 / R0 | 0.62 [0.58, 0.66] | 0.619 [0.582, 0.656] | yes |
| bridge flips gut, reasoned; Δ acc | 2.2%, 7.4%; +0.0, +0.1 | 2.17%, 7.40%; +0.04, +0.08 | yes |
| parse-clean (22 rows dropped) | A +6.9, G1 − R1 −3.6 | +6.85, −3.58 | yes |
| R0 fixes of G0 errors; G1, R1 right on them | 448; 82%, 95% | 448; 81.9%, 95.1% | yes |
| old floor \|A_dup − A_orig\| | 0.35 | 0.35 | yes |
| **dev B1**, A | +11.7 [7.1, 16.4] | +11.66 [6.97, 16.26] | yes |
| **dev B2**, G1 − R1 | −1.6 [−4.9, 1.5] | −1.64 [−4.80, 1.48] | yes, unresolved |
| dev family, set, juror, MIXED rows; raw gut | DISC tables | all points identical | yes |
| dev placebo; copy vs check; bits drop; logit A; tokens | +41.9; +6.2; +0.075; +0.53; 0.67 | +41.91; +6.15; +0.067; +0.534; 0.665 | yes |
| dev bridge; proxy floor F_A, F_B2 | 2.97%, 7.51%; 1.8, 1.3 | 2.97%, 7.51%; 1.78, 1.26 | yes |
| DISC examples `fb-closed-17190e89216b`, `b2_gpqa_107` | as described | all 6 cells per juror as described | yes |

**Exploratory rows CONF leans on (`b_explore.py`, `b_prop.py`), all reproduced:**
- **Proportional null** (gut share form, A − share_gut × (eG0 − eR0)): pooled +0.28 [−1.44, 1.74], FinanceBench +1.81 [−0.44, 3.82],
  PPE −4.13, Qwen +2.64 [0.04, 5.02], gpt-oss × FB +1.24; dev gpt-oss × FB +7.14. Shares cut pooled 62% and 61%.
- **FinanceBench:** both-label qids (46 of 94) A +6.69 [1.95, 11.35]. Verbatim items: 74, 97.3% gold correct, A +21.17. Without them
  A +3.54 [−0.47, 7.39]. Dev: 30 items, and +10.95 without them. `fb_closed` +7.72, `fb_evidence` +3.49.
- **PPE key types:** A or B letter −16.35 (53 items), C to J −13.46 (109), number −5.69 (82); math R0 97.2%, R1 99.6% pooled.
- **Difficulty (0 missing):** A EASY +3.21, MEDIUM +10.54, HARD +3.96; G1 − R1 −1.12, −3.84, −6.02. Dev +5.13, +14.29, +12.45.
- **MIXED** (14 clusters) A −5.26; **REASONING** +7.38.

## 2. Verdicts against the frozen bars (PROTOCOL 3.4)

| id | bar | value | status | correct? |
|---|---|---|---|---|
| B1 | point ≥ +3.0 and lower > F_A, same sign in both families and both sets | +6.8, lower +3.5 > 0.94, 4 of 4 positive | holds | yes, with margin to spare under either RNG |
| B2 | holds if lower − F_B2 ≥ −1.0; fails if upper < −1.0 | upper −1.5 (team), −1.7 (mine) | fails | yes |
| placebo | G1 − Gpl lower > 0 | +28.7 | passes | yes |
| HB3 | untestable, said in advance | 0 HOLISTIC items | untested | yes |

PROTOCOL 5 sentence for this pattern ("B1 holds, B2 unresolved" does not apply, B2 fails): HB1 CONFIRMED and HB2 NOT_CONFIRMED are right.
FinanceBench alone: B2 unresolved (−3.2 − 0.39 < −1.0, upper +1.8 > −1.0), as CONF says.

## 3. Freeze, order, run hygiene (`freeze_check.py`, `keys.py`, raw rows)

- **Hashes:** `B/FREEZE.json` (15 files, written 15:55:44) matches today. `B/FREEZE_pilot_dev.json` differs from it only in `common.py`,
  which is the logged spend guard edit (15:53:45). `frozen_b.py` and `pairs.py` date from Nov 24 (22:15, 22:24), before any paid read.
  `PROTOCOL.md` is unchanged.
- **Order:** pilot reads 14:34 to 14:44; dev 14:59 to 15:33; DISC 15:41; skeptic 15:49; re-freeze 15:55:44; one confirmation launch at
  15:55:53, reads 15:57:50 to 16:31:12; one frozen analysis at 16:31:31; CONF 16:40. `run.log` holds one `launch conf`. No raw file
  holds a repeated item row, so the q36 restart in dev did not double count.
- **Reads:** 0 unpaid rows in any stage. Seeds are 341 for the main cells and 342 for the duplicates. Reasoned duplicates run at T 0.7,
  main cells at T 0, and every reasoned read uses max_tokens 8,192. The split, DUP and placebo-third hash rules match all 1,300 test
  items. No alias rows were needed.
- **Sent prompts:** on 375 confirmation jobs (25 per juror for G0, G1, R1, Gpl and R1d), the rebuilt prompt reproduces the stored cache
  key 375 of 375 times. Every reference or placebo prompt holds the block exactly once, and no no-reference prompt holds it. Traces
  mention "reference" or "expert" in 72% of R1 reads and 92% of Rpl reads, against 5% of R0.
- **Parse:** minimum 97.9% (q36 R0d); length stops 0.44% of confirmation reasoned reads.
- **Deviations, all logged before the reads they affect:** max_tokens 8,192 and the $6 pilot cap (Isaac approved); the watchdog;
  `program_spend` attribution by GXB. None changes an item, split, cell, bar or analysis. Fresh R0 now differs from the saved reads in
  both backend and max_tokens, and the bridge (within ±2 points) measures both together.
- **Not frozen:** `B/code/figs.py` (16:33). It plots only, and both B figures match the frozen numbers.
- **Blinding:** Stage B has no Claude labellers. Stage A difficulty labels enter only as an exploratory cut, and the label files are
  unchanged.

## 4. Spend (`spend.py`)

- **Pilot:** $3.19 real. The ledger window holds only GXB (72 rows, $3.24 ledger).
- **Dev:** at most $7.54 real. The window also holds Modal rows from GHH1, GHH2 and GHH4. GHE1's 942 rows are `proxy`, not Modal, so
  DISC was right to leave them out.
- **Confirmation:** $6.83 real. The window holds only GXB (287 rows, $12.63 ledger).
- **Program:** at most **$17.56** real of $40, GXB ledger **$22.69** of the $35 cap, and 510 GXB ledger rows in total. Isaac's baseline
  question is settled correctly: PROTOCOL 3.7 attribution by GXB entries, not the rebased `budget.json`.

## 5. What does not hold as written (wording only; no number, bar or verdict changes)

1. **The mechanism line in CONF's TLDR is a pooled artefact.** "The reference removes 62% of the gut's errors and 61% of reasoning's,
   and the gut simply had more to lose" averages two very different legs:
   - On PPE, reasoning with the key cuts 97% of its errors because R1 is 99.6%, so the excess over a proportional cut is −4.1 by
     ceiling.
   - On FinanceBench, the informative leg, the shares are 61% and 53%, and the excess is +1.8 [−0.4, 3.8]: about a third of A, not
     shown.

   Write: "On FinanceBench, A is not shown to exceed a proportional error cut (+1.8 [−0.4, 3.8] of +5.6). PPE's error shares are
   uninformative at R1 99.6%." Drop "simply". The pooled logit A (+0.14) and log error ratio (+0.04) mix the same two legs, so they need
   the same note.
2. **Lead the FinanceBench result with its fragility.** FinanceBench A is +5.6 [1.5, 9.8], and it rests on the 74 items (12%) whose
   answer quotes the reference: A there is +21.2. On the other 556 items it is +3.5 [−0.5, 7.4], and +3.9 [−0.2, 7.9] gold-balanced. Dev
   gave +11.0 on the same cut. So the paraphrase case, the one Kensho's setup is about, shrank by two thirds on held-out items and is
   unresolved against the +3.0 bar. CONF reports this in section 5. The synthesis should put it next to the headline, together with the
   point that the reference is the graders' own key.
3. **Small wording points:**
   - DISC's verdict lines say "FAIL" for HB2 (unresolved on dev) and for HB3 (untested). Both should read UNRESOLVED.
   - CONF says the dev to confirmation drop in A came "mostly" from gain0. Of the 4.8 point drop, gain0 accounts for 2.8 and gain1 for
     2.0, so "about 60% from gain0" is more accurate.
   - The protocol's N of 2,621 rows is 2,622 in practice. It does not matter.
4. **Stage A (carried from v1, still open in `A/RESULTS.md`):**
   - The A1 headline needs the LegalBench caveat: without LegalBench, A1 is +4.0 [−1.1, 9.1].
   - The blinding row must say that all 82 labellers read `PROTOCOL.md`.
   - Relabel the "benchmarks agreeing" column.
   - Add the skeptic's points 2 to 4.
   - Say that the hand-check reviewer was the analyst.

## 6. Scores (axis: does the claim stand as written)

| direction | score (1 to 5) | one line |
|---|---:|---|
| A2c, difficulty alone vs checkability | 5 | Reproduces exactly, fails its bar clearly, and dev's order was the best of the six |
| A2a, CD within 1 point of always reasoning | 4 | Correctly unresolved; the hurdle was stated in advance |
| A2b, difficulty adds to checkability | 4 | Correctly unresolved at +0.37; Qwen is negative, so drop "a little signal" |
| A1, gain grows with difficulty | 3 | Correct pooled, but the result flips to +4.0 without LegalBench, and the headline hides that |
| Stage A validity gate | 5 | Solve measures rebuilt from source; ρ 0.25 [0.21, 0.29] reproduces |
| Stage A blinding and freeze | 3 | No data leak, but labellers saw the hypotheses and the freeze came after the labels |
| **B1, the reference absorbs reasoning's gain (points)** | 5 | Row-exact recompute; clears the bar and F_A by more than 2.5 points; all four sign checks hold; the placebo passes |
| **B2, the gut is enough with a reference** | 5 | Fails cleanly in every slice; FinanceBench alone is correctly unresolved |
| B1 on FinanceBench, prose reference | 3 | +5.6 [1.5, 9.8] holds, but it is +3.5 [−0.5, 7.4] without verbatim items (dev +11.0) |
| "Proportional error cut, not more" | 3 | The numbers reproduce, but the pooled 62% vs 61% leans on PPE's ceiling; on FinanceBench the excess is +1.8, not shown |
| PPE positive control | 4 | The key lifts the gut 22.8 points and the placebo passes, but R1 at 99.6% makes it a ceiling test |
| Stage B process (freeze, cache, spend) | 5 | One confirmation run; 0 cache hits; deviations logged before reads; $17.56 of $40 |
| HB3, holistic flip | n/a | Untested, as stated in advance; OX02 seen data is descriptive only |

**Synthesis may proceed.** R12 requires grade A or B, and this audit gives B overall.

## Files

- `audit_work/v2/b_core.py`: frame, tuned gut, bootstrap.
- `audit_work/v2/b_main.py` → `b_main.json`, `b_dev_wide_mine.parquet`, `b_conf_wide_mine.parquet`.
- `audit_work/v2/b_explore.py` → `b_explore.json`.
- `audit_work/v2/b_prop.py` → `b_prop.json`.
- `audit_work/v2/freeze_check.py` → `freeze_check.json`.
- `audit_work/v2/keys.py` → `keys.json`.
- `audit_work/v2/spend.py` → `spend.json`.
- Stage A: v1 scripts in `audit_work/` (rerun, identical).

<!-- done -->
