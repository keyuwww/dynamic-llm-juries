VERDICT: CONFIRMED

# C2: the pairwise gut needs no labels, on three new pairwise benchmarks

Nov 25, 2026. Agent C2C, team `GPC2`. Spec: C2 in `overturn/gutpaper/EVAL.md`. Data and disjointness: `STATUS.md`. Freeze:
`FREEZE.json`, written before any judge read. The frozen `analyze.py` ran once on the real reads.

TLDR: on 2,040 fresh test reads (RM-Bench, SciArena-Eval, MM-Eval), the order-averaged gut at cut 0 (SWAVG, zero labels) beats the
30-label gut cut, averaged over 200 label draws, by **+3.72 [+2.09, +5.40]** points. The frozen bar is met: D ≥ +1.0, lower
bound > 0, point > 0 in each family and with benchmarks weighted equally. **The gain lives in gpt-oss.** In Qwen the point is
+1.43 and its interval crosses 0. **The source of the gain differs from G09's write-up.** It comes from the second read, not from
dropping labels: cut 0 in one order ties the 30-label cut (−0.06), and the swap adds +3.77.

## Primary: D = acc(SWAVG, cut 0) − mean over 200 draws of acc(T30_k)

| | D [95% cluster CI] | acc SWAVG | mean acc T30 | acc RAW (cut 0, one order) |
|---|---:|---:|---:|---:|
| **pooled, both judges** | **+3.72 [+2.09, +5.40]** | 75.49 | 71.77 | 71.72 |
| oss20 (gpt-oss) | +6.00 [+3.73, +8.29] | 74.02 | 68.02 | 67.35 |
| q36 (Qwen) | +1.43 [−0.30, +3.39] | 76.96 | 75.53 | 76.08 |
| benchmarks weighted equally | +3.69 [+2.07, +5.35] | | | |
| benchmark-resampled (3 benchmarks, not a gate) | +3.72 [+2.88, +4.97] | | | |

**Per benchmark (judges pooled; oss20, q36):**
- **MM-Eval:** +4.97 [+2.71, +7.25] (oss20 +7.94, q36 +1.99).
- **RM-Bench:** +3.21 [+0.61, +5.76] (oss20 +5.49, q36 +0.94).
- **SciArena-Eval:** +2.88 [−0.85, +6.37] (oss20 +4.47, q36 +1.28).

**Draw distribution:** per-draw D_k has a mean of +3.72, with 2.5% to 97.5% at [+2.20, +4.95]. All 200 draws are ≥ +1.0.
- **oss20:** positive in 100% of draws.
- **q36:** positive in 95% of draws, with a range of [−0.30, +2.75]. By benchmark, q36 is positive in 100% of draws on MM-Eval,
  79% on RM-Bench and 71% on SciArena.

**Leave one benchmark out (exploratory):** D stays between +3.03 and +4.18, with every lower bound above +0.79. q36's interval
crosses 0 in each case.

## Key secondary: balanced labels (the reviewer's cheap fix)

- **SWAVG − mean T30-BAL_k (15 A-better and 15 B-better cal items per draw):** +2.66 [+1.23, +4.23].
  - SWAVG is non-inferior to balanced labels (lower bound ≥ −1.0), and in fact better.
  - oss20 +4.89 [+2.86, +7.13], q36 +0.43 [−1.32, +2.21].
- **The reverse reading fails:** T30-BAL − SWAVG is −2.66 [−4.23, −1.23], so balanced labels are **not** a free alternative to
  SWAVG. EVAL's pass sentence ("if T30-BAL is also non-inferior, say …") does not apply. Both readings were frozen in `STATUS.md`
  before data.

## Other secondaries

- **Does the second read pay? SWAVG − RAW:** +3.77 [+2.06, +5.44] pooled.
  - **By judge:** oss20 +6.67 [+4.02, +9.41]; q36 +0.88 [−0.78, +2.55].
  - **By benchmark:** MM-Eval +6.08 [+3.18, +9.12]; RM-Bench +2.87 [+0.34, +5.57]; SciArena +2.21 [−1.10, +5.66].
  - G09 got +1.67 [−0.17, +3.68] on PPE. The skeptic bet the swap adds about +1.5; here it adds more, and it resolves.
- **Labels against cut 0, one order. RAW − mean T30_k:** −0.06 [−1.49, +1.31].
  - oss20 −0.67, q36 +0.55.
  - In expectation, 30 labels buy nothing over cut 0, and they cost nothing either. G09's "T30 loses −4.66 to cut 0" was one
    unlucky draw, as its skeptic said.
  - RAW − T30-BAL is −1.11 [−2.27, +0.10]: balanced labels may help a one-order gut by about 1 point, unresolved.
- **Single draw (k = 1, G09's form):** SWAVG − T30_1 +3.14 [+0.93, +5.49]; oss20 +4.80, q36 +1.47.
- **By metadata class:** CHECK +3.60 [−0.45, +7.76] (n 282), HOL +3.58 [+0.38, +6.51] (n 862), OTHER +3.88 [+2.01, +5.79] (n 896).
  There is no class pattern.
- **By cell:** positive or about 0 in 14 of 16 cells. The two small negatives are RM-Bench safety-refuse (−0.79, 90% accuracy
  already) and SciArena Conceptual Explanation (−0.45).
- **Position and consistency (test rows):**
  - **Accept-A rate:** oss20 53.2% in the original order and 57.0% in the swapped order; q36 46.9% and 51.2%. Gold is A 46.7% of
    the time in the original order.
  - **Swap self-consistency:** oss20 **58.6%**, q36 83.7%.
  - The swap helps where the gut contradicts itself. On oss20's 422 inconsistent rows, SWAVG scores 63.0, RAW 46.9 and T30 55.1.
    On consistent rows, SWAVG and RAW are identical by construction.
- **Prefill:** SWAVG doubles the gut's prompt tokens (oss20 812 to 1,624 per item; q36 780 to 1,560). That is still 1 output
  token per read, with no reasoning.
- **Exploratory, label-free one-order cuts (the median or mean of the cal-pool margins):** SWAVG beats them by +3.97 [+2.25, +5.78]
  and +2.84 [+1.32, +4.46]. Neither beats T30.

## Controls

- **Sign:** the swapped order alone scores 69.9% (oss20) and 74.1% (q36), both above 50%, so there is no sign bug.
  corr(m, m_sw) is +0.49 and +0.85.
- **Swap construction:** 20 of 20 items checked by hash show the responses exchanged and gold flipped. The analysis asserts gold
  flips on every row.
- **Parse:** 100% in every judge × benchmark × order cell, pilot and full. 0 unparsed reads out of 7,928.
- **Noise:**
  - The primary averages over 200 cal draws, so the cal-draw noise that made G09's headline unstable is removed (draw spread
    above).
  - No duplicate-read noise floor was in the C2 spec, so none was run. T 0 one-token reads are near-deterministic (G09's backend
    bridge flipped 2.1% and 4.2% of verdicts across backends).
- **Prompts:** kit PAIR_IF, byte-identical to the B2 builder G09 used (checked on PPE, both orders, both judges).

## Raw reads checked by hand (20, `out/hand_ids.json`, `out/hand.txt`)

I picked 12 rows by hash and 8 where SWAVG and the majority T30 verdict disagree.
- **Many pairs are near copies.** RM-Bench math pairs reach the same answer with small differences in the steps. RM-Bench chat
  643 differs in one salary figure ($43,500 vs $33,500). MM-Eval language-mixing pairs differ only in English words swapped into
  Bengali. MM-Eval linguistics items are rhyme or sort puzzles.
- **SciArena is hard for the gut:** long cited research summaries with a human vote as gold. SciArena accuracy is 51% to 68% per
  cell.
- **No parse, sign or rendering bug seen.** MM-Eval multi-turn prompts render as a `[USER]` / `[ASSISTANT]` transcript, as
  frozen.

**Example 1, swap repair (q36, `mme|3339`, MM-Eval chat, gold A).** The task is a song about copper wire in 60s jazz style, after
a multi-turn chat. In the original order q36 leans B (m −0.62). In the swapped order it leans original A strongly (+2.93). The
average, +1.16, picks A, which is correct. RAW is wrong, and T30 is wrong in 97% of draws.

**Example 2, swap hurts (q36, `mme|3972`, MM-Eval linguistics, gold B).** The task is to sort five Galician words by their second
letter, and B's order is the right one. The original read is a near tie that lands on B (m −0.02, right by a hair). The swapped
read leans original A (+0.97). The average, +0.48, picks A, which is wrong, while T30 is right in 76% of draws. This is a checkable
task the gut cannot do in one token. Averaging two coin flips does not fix it.

## Dollars

- **Ledger (token estimate):** $2.240 on `GPC2` (oss20 $0.565, q36 $1.675) against the $4.00 cap. The pilot projected $2.29.
- **Real:** $2.06 under §2's projection rule (2.240 / 1.65 + 2 × $0.35), against the $3.00 cap. The meter moved $69.58 to $70.49
  (about $0.91) from 01:33 to 01:39. That is an upper bound shared with C1 and C3, which ran at the same time on warm containers.
- **Incident:** both full runs died once on a torn read of `ledger/totals.json` written by another team. q36 resumed from its
  cache, and no read was paid twice.

## What this means for the paper

- **Can say:** for pairwise judging, the order-averaged gut at cut 0 needs zero expert labels and beats a 30-label cut-off on
  benchmarks frozen before any read. +3.7 pooled, +6.0 in gpt-oss.
- **Must say:** the gain is the second read, not the missing labels. With randomized order, cut 0 and 30 labels tie in one order.
  The size depends on how self-inconsistent the judge is under swap: oss20 is consistent 59% of the time and gains 6 points; q36 is
  consistent 84% of the time and gains about 1.4, unresolved.
- **Cannot say:** that balanced labels are a free alternative. They lose to SWAVG by 2.7 points.
- **Multiple tests:** the program ran 3 confirmations (C1, C2, C3) with no correction across them, on top of 13 Phase 3 primaries.

## Deviations from EVAL's text (all decided before data, in `STATUS.md`)

- **SciArena cells:** SciArena has 6 question types, not 5. `Others` is its own cell.
- **Small cells:** RM-Bench `safety-response` keeps 22 of 157 items after disjointness (XSTest-style prompts), so its cal pool is 8.
- **Identical pairs:** 8 pairs with identical chosen and rejected text were dropped.
- **Scored rows:** 2,040, not EVAL's projected 3,800 (16 cells × ≤ 80 test × 0.9 × 2 judges), so power was lower than planned. The
  result still cleared the bar.

## Files

- **Data and scripts:** `build.py`, `data/` (items, table, filter counts), `run.py`, `pilot_check.py`, `pilot.txt`, `analyze.py`.
- **Outputs:** `out/analysis.txt`, `out/results.json`, `out/frame.parquet`, `out/test_scored.parquet`, `out/ok_t30.npy`,
  `out/ok_bal.npy`; `out_fake/` (fake-data run).
- **Exploratory:** `explore.py`, `out/explore.txt`, `hand.py`, `out/hand.txt`.
- **Logs:** `spend.log`, raw reads in `run/<judge>/`.

<!-- done -->
