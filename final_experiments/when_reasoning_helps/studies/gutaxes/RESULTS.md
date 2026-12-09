# RESULTS: difficulty and an expert reference as Gut Check axes (BRIEF34)

Nov 25, 2026. Agent SSYN, team GX. Audit grade B. Spend **at most $17.56 real** of $40. Figures: `figs/A_pooled.png`,
`figs/A_by_benchmark.png`, `figs/B_pooled.png`, `figs/B_by_benchmark.png`.

**Q1, is difficulty a better split? No.** At 30% of reasoning tokens saved on 6 held-out benchmarks, routing by Claude-rated difficulty
loses **1.05 points [0.29, 1.77] more** than checkability. Adding difficulty to checkability recovers +0.37 [0.02, 0.71], below the +0.5
bar and negative in Qwen.

**Q2, does a reference flip the pattern? Partly.** An expert reference shrinks reasoning's gain over the tuned gut from **+10.5 to +3.7
points**, but the gut still trails reasoning by 3.7, so "the gut is enough" fails. The holistic side is untested (no such set exists).

## Stage A: difficulty ($0, saved reads, held-out half)

The rating is valid: ρ 0.25 [0.21, 0.29] with examinee solve rates, QA kappa 0.76.

| test | points | status |
|---|---:|---|
| A1 HARD − EASY gain, checkable | −3.2 [−7.4, +1.0] | fails pooled; +4.0 [−1.1, +9.1] without LegalBench |
| A2a CD@30 − ALWAYS-R | −1.12 [−1.67, −0.58] | unresolved |
| A2b CD@30 − C@30 | +0.37 [+0.02, +0.71] | unresolved |
| A2c D@30 − C@30 | −1.05 [−1.77, −0.29] | fails |

- **A1 rests on LegalBench** (−24.7), whose EASY items are where the bare-label gut sits near chance. FinanceBench + PPE give +5.9
  [+0.2, +11.7]. The HARD gain is capped by reasoning itself (65% accurate on checkable HARD vs 88% on EASY).
- **Why checkability wins:** C sends low-gain benchmarks to the gut; D sends hard FinanceBench and LegalBench items, where reasoning
  adds +8 to +11. Within a benchmark neither label adds much, so A2b is benchmark mix.

## Stage B: expert reference (874 held-out items, 338 clusters, 3 jurors)

| slice | G0 | R0 | G1 | R1 | A = gain0 − gain1 | G1 − R1 |
|---|---:|---:|---:|---:|---:|---:|
| **pooled** | 69.7 | 80.2 | 88.6 | 92.3 | **+6.8 [3.5, 9.9]** | **−3.7 [−6.0, −1.7]** |
| gpt-oss | 67.5 | 78.9 | 87.2 | 92.6 | +6.0 [2.5, 9.5] | −5.4 [−7.8, −3.2] |
| Qwen | 74.0 | 82.7 | 91.4 | 91.7 | +8.5 [4.1, 12.8] | −0.2 [−3.2, 3.0] |
| FinanceBench (prose) | 71.4 | 77.6 | 88.8 | 89.4 | +5.6 [1.5, 9.8] | −0.6 [−3.2, 1.8] |
| PPE (answer key) | 65.3 | 86.8 | 88.1 | 99.6 | +10.0 [4.6, 15.0] | −11.5 [−14.6, −8.5] |

G = tuned gut, R = reasoned, 0 = no reference, 1 = reference. Noise floor F_A 0.94. A wrong-reference placebo costs the gut 34.9
points [28.7, 40.8].

- **FinanceBench, the informative leg, is fragile.** On 74 of 630 items the answer quotes the reference verbatim, and A there is +21.2.
  On the other 556, A is **+3.5 [−0.5, 7.4]**, unresolved (dev gave +11.0). The reference is the graders' own key, a best case.
- **No more than a proportional cut:** on FinanceBench, A beyond a proportional error cut is +1.8 [−0.4, 3.8], not shown. PPE says
  little here, with R1 at 99.6%.
- **The gut cannot use a key:** on PPE, G1 − R1 is −16.4 on A/B letter keys, −5.7 on numeric keys.

## What it means

- **Gut Check:** keep BRIEF33's rule (plain gut on HOLISTIC + MIXED, about 31% saved at −0.5). Close difficulty as a router.
- **Kensho:** even with an expert reference, skipping reasoning is not supported. On FinanceBench the gut is within noise of reasoning
  but not shown within 1 point. This is a mechanism result: at use time the reference is an expert label.

## Caveats

- **Stage A blinding:** all 82 labellers read `PROTOCOL.md` (hypotheses, bets). A1 came out against HA1.
- **Order:** `A/FREEZE.json` came after labels, before any join; the analyst reviewed the hand checks.
- **Thin cells:** 19 of 1,384 HOLISTIC units are HARD; Stage B has 0 HOLISTIC items. OX02 seen data showed no flip
  (`figs/B_ox02_seen.png`).
- **Intervals** come from the frozen code or the audit's own bootstrap; the two differ by 0.4 points at most.

## Novelty (`plan/PLIT.md`)

- **Q1, PARTIAL:** prior gains by difficulty are by subset (2509.13332) or judge-error difficulty (2609.26550). A validated blind
  rating crossed with checkability at matched savings is new; the answer is negative.
- **Q2, PARTIAL:** No Free Labels (2503.05061) finds CoT flat with a reference; 2611.00505 finds reference-guided non-reasoning judges
  match thinking judges on JudgeBench and PPE. New: the reasoned + reference cell on the same judges, a prose reference, a placebo.
  We disagree in part: reasoning still adds 3.7 points.

<!-- done -->
