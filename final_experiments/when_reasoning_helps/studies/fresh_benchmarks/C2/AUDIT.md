# C2 AUDIT: grade A

Nov 25, 2026. Agent C2A, team GPR, $0. I read `BRIEF35.md`, `PORTFOLIO.md` (binding), C2 and §5 of `EVAL.md`, `CONF.md`, `STATUS.md`,
`FREEZE.json`, `build.py`, `run.py` and `analyze.py`. I recomputed every deciding number from the raw reads in `run/<judge>/*.jsonl` and
`data/items.jsonl` with my own code, which imports neither `kit.py` nor `analyze.py`: `audit_work/recompute.py` (`recompute.txt`) and
`audit_work/checks.py` (`checks.txt`).

TLDR: CONFIRMED stands. The primary reproduces to within 0.01 points (+3.71 [+2.01, +5.43] mine, +3.72 [+2.09, +5.40] frozen). The freeze
is clean and the items are disjoint from everything saved. The claim holds for gpt-oss. In Qwen it is still unresolved, and CONF.md says so
up front. I found one misworded range and one interval that is narrower than it should be. Neither changes the verdict.

## Deciding numbers, recomputed

My code parses the margin from each raw token and logprob, fits its own L2 logistic cut (Newton, the same objective as sklearn's default),
redraws the 200 hash draws and runs its own multinomial cluster bootstrap on a different seed.

| quantity | CONF.md | mine |
|---|---:|---:|
| **D pooled** (SWAVG − mean T30_k) | **+3.72 [+2.09, +5.40]** | **+3.71 [+2.01, +5.43]** |
| D oss20 | +6.00 [+3.73, +8.29] | +5.99 [+3.79, +8.23] |
| D q36 | +1.43 [−0.30, +3.39] | +1.43 [−0.39, +3.30] |
| D, benchmarks weighted equally | +3.69 [+2.07, +5.35] | +3.68 [+2.04, +5.27] |
| MM-Eval / RM-Bench / SciArena | +4.97 / +3.21 / +2.88 | +4.96 / +3.21 / +2.87 |
| SWAVG − T30-BAL | +2.66 [+1.23, +4.23] | +2.66 [+1.15, +4.10] |
| SWAVG − RAW | +3.77 [+2.06, +5.44] | +3.77 [+2.16, +5.59] |
| RAW − T30 | −0.06 [−1.49, +1.31] | −0.06 [−1.41, +1.38] |
| SWAVG − T30_1 (k = 1) | +3.14 [+0.93, +5.49] | +3.14 [+0.98, +5.34] |
| accuracy SWAVG / T30 / RAW | 75.49 / 71.77 / 71.72 | 75.49 / 71.78 / 71.72 |
| swap consistency oss20 / q36 | 58.6% / 83.7% | 58.6% / 83.7% |
| per-draw D_k, 2.5% to 97.5%; share ≥ +1.0 | +2.20 to +4.95; 1.000 | +2.20 to +4.95; 1.000 |
| verdict by the frozen rule | CONFIRMED | CONFIRMED |

- **Thresholds:** my cuts and the frozen sklearn cuts disagree on 8 of 408,000 T30 row × draw verdicts and 16 of 408,000 BAL verdicts
  (cuts that sit on a data point). This has no effect at two decimals.
- **Raw reads:** 1,982 unique items per judge × order, all four files. Params are `max_tokens 1, T 0, seed 351` on every row. 0 unparsed.
  My parsed margins equal the stored margins on all 7,928 reads. Gold in every row matches the item label (flipped on swaps).
- **Ledger:** the `paid` fields sum to $2.2398 (oss20 $0.565, q36 $1.675). That matches `ledger/totals.json` `GPC2` and CONF.md.

## Freeze

- **Hashes:** all 9 sha256 values in `FREEZE.json` match the files on disk now (item table, kit and prompt code, build, run, analysis).
- **Timing:** freeze written 01:32:34. The earliest raw read is at 01:33:13 and none is earlier. `build.py`, `run.py`, `analyze.py` and
  `items.jsonl` were last modified at 01:27 to 01:31. `out_fake/` (01:32) computes a verdict.
- **Splits:** recomputed from the hashes. Cal and test ranks, the pilot flag and the shown order (`a_good`) match on every item. Pilot test
  items are excluded from scoring (2,040 scored rows, 1,020 clusters).
- **Pre-data deviations** (6 SciArena cells, small RM-Bench `safety-response` cell, 8 identical pairs dropped, both readings of the BAL
  bar) are logged in `STATUS.md` before the 01:33 pilot. None moves a bar.

## Disjointness and gold

- **Gold:** the better response sits where the label says on 1,982 of 1,982 items, checked against the HF source files directly (RM-Bench
  `chosen[0]`, SciArena `vote`, which is only `A` or `B`, MM-Eval `chosen`).
- **Saved text:** with my own normalization (lowercase, whitespace collapsed), 0 questions match `items_all.parquet` questions and 0
  responses match its answers. 0 items share a 200-character question prefix with a saved question. 0 items match any text field in
  G05 or G07. 0 of 162 RM-Bench safety items contain a short saved question (15 to 200 characters) as a substring.
- **Code:** no script outside `promote/C*` reads these three datasets.
- **Cache:** 125 of 7,928 reads were cache hits (`paid` 0), all oss20, written 01:34 to 01:38. They come from C1's concurrent run, which
  read 154 of the same RM-Bench and SciArena items with identical prompts in one of the two orders. EVAL §5 allows overlap between
  confirmations, so this is not a leak.

## Issues found

1. **The interval ignores cal-pool noise (minor, spec-conformant).** EVAL's spec holds the 200 draw fits fixed, and the draws are 30
   items out of the same ≤ 60-item pool. So "removes cal-draw noise" holds for this one pool, not for a new workload. I bootstrapped the
   cal pool as well as the test clusters (B 400, 20 draws each). The pooled interval widens to **[+2.14, +6.06]**, oss20 to
   [+3.71, +9.28], and q36 to [−0.37, +3.98]. The lower bound stays above 0 and the verdict holds.
2. **One misworded number.** CONF.md says q36's per-draw D has "a range of [−0.30, +2.75]". That is the 2.5% to 97.5% band. The actual
   range over the 200 draws is [−0.98, +4.12]. The 95% share is correct.
3. **Repeated prompts (no effect).** 62 scored items share 18 questions (46 MM-Eval, 16 SciArena), and 65 test items share a question
   with a cal item. With clusters defined by question text, D is +3.71 [+2.07, +5.38]. A shared question between cal and test can only
   help T30, so it would bias D downward, not upward.
4. **Margin sign versus sampled token (inherited, negligible).** The kit's top-1 margin gives the remaining mass to the other letter.
   When the top token has p < 0.5 (73 of 7,928 reads), the margin's sign contradicts the sampled letter. CONF.md's example 2
   (`mme|3972`, token "A", m −0.02) is one of these. This is the frozen Gut Check rule from G09, and it affects about 0.9% of reads.

## Exploratory, mine (not part of the verdict)

- **Do labels help once both orders are read?** I fit T30 on the swap-averaged margin m2 itself. SWAVG at cut 0 still beats it,
  **+1.35 [+0.05, +2.69]** (oss20 +1.19, q36 +1.52; mean T30 accuracy on m2 74.14). Thirty labels don't help even on the averaged margin.
  This backs the "zero labels" half of the claim, which CONF.md's design could not separate from the second read.
- **Leave one benchmark out:** +3.03 to +4.18, all lower bounds above +0.8 (matches `out/explore.txt`).

## Grade: A

The deciding numbers reproduce from raw reads with independent code. The freeze predates every read. Splits, gold and disjointness check
out. The verdict follows the frozen rule, and CONF.md reports the weak family, the real source of the gain (the second read) and the
failed reverse BAL reading without spin. Issues 1 and 2 should be fixed in the paper text (quote the wider interval as a robustness row,
correct "range" to "95% band"). Neither is fatal.

**What the paper can say:** for pairwise gpt-oss judges, the order-averaged one-token gut at cut 0 beats a 30-label cut by about 6 points
on three benchmarks frozen before any read. Pooled over two families it is +3.7. In Qwen it is +1.4 and unresolved. The gain is the second
read. Labels add nothing in either one order or two.

<!-- done -->
