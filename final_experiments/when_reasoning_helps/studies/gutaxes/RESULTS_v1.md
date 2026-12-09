# RESULTS: difficulty and an expert reference as Gut Check axes (BRIEF34)

Nov 24, 2026. Agent SSYN, team GX. Program spend **$0.000** (0 `GXB` ledger lines).

**Q1, is difficulty a better split? No.** At 30% of reasoning tokens saved on 6 held-out benchmarks, routing by Claude-rated difficulty
loses **1.05 points [0.29, 1.77] more** than checkability. Adding difficulty to checkability recovers **+0.37 [0.02, 0.71]**: below
the +0.5 bar, not Holm-significant, negative in Qwen.

**Q2, does a reference flip the pattern? Not tested.** Stage B stopped at the pilot because the `GXB` ledger cap is $14, not $26. It is
not a negative result. Seen OX02 data (BFF, MT-Bench math) shows the reference absorbing reasoning's gain on checkable items and no
holistic flip.

## Stage A: difficulty ($0, `A/RESULTS.md`, audit grade B)

The rating is valid: ρ 0.25 [0.21, 0.29] with examinee solve rates, QA kappa 0.76.

| held-out test | points | status |
|---|---:|---|
| A1 HARD − EASY gain, checkable | −3.2 [−7.4, +1.0] | fails pooled; +4.0 [−1.1, +9.1] without LegalBench |
| A2a CD@30 − ALWAYS-R | −1.12 [−1.67, −0.58] | unresolved |
| A2b CD@30 − C@30 | +0.37 [+0.02, +0.71] | unresolved |
| A2c D@30 − C@30 | −1.05 [−1.77, −0.29] | fails |

- **Shape:** checkable gain is EASY +12.5, MEDIUM +15.1, HARD +9.8 [5.7, 13.8], capped on HARD by reasoning's own accuracy.
- **Why checkability wins:** dev's difficulty order was the best of 6 on held-out. C sends low-gain benchmarks to the gut; D sends hard
  FinanceBench and LegalBench items, where reasoning adds +8 to +11. Once the benchmark is known, neither label adds much.
- **Figures:** `figs/A_pooled.png`, `figs/A_by_benchmark.png`.

## Stage B: reference (seen data, descriptive)

Frozen `frozen_b.py --set ox02`, run at $0: 2,679 test reads, 90 questions, 3 jurors. BRIEF20 saw this data first, so it is
not a test.

| stratum | gain, no ref | gain, with ref | absorbed | gut − reasoned, with ref |
|---|---:|---:|---:|---:|
| REASONING (88 q) | +5.7 [1.3, 9.8] | +0.7 [−2.1, 3.5] | +5.0 [1.2, 8.8] | −0.7 [−3.5, 2.1] |
| MIXED + HOLISTIC (32 q) | −16.0 [−24.2, −7.7] | −15.5 [−24.1, −7.1] | −0.5 [−6.6, 5.6] | +15.5 [7.1, 24.1] |
| BFF (73 q) | −0.3 [−5.6, 4.6] | −3.7 [−7.4, 0.1] | +3.4 [−0.6, 7.4] | +3.7 [−0.1, 7.4] |
| MT-Bench math (17 q) | +11.2 [5.8, 16.4] | +4.5 [1.2, 7.9] | +6.7 [1.7, 11.4] | −4.5 [−7.9, −1.2] |

With the reference, reasoned traces are 30% shorter and the bits reasoning adds beyond the gut fall from 0.088 to 0.018 (difference
0.071 [0.038, 0.102]), consistent with reasoning building the reference it lacks. Figure: `figs/B_ox02_seen.png`.

## What it means

- **Gut Check:** keep BRIEF33's checkability rule. A difficulty rating does not route.
- **Kensho:** with an expert reference, the one-token gut ties reasoning on checkable items and leads on BFF; on math, reasoning still
  adds 4.5 points. A mechanism, not a method. FinanceBench decides it. Isaac would need to raise `GXB` to $30 (or $19 for
  B-lite), allow $5 for the pilot, and approve the parse-bar amendment with a new `B/FREEZE.json`. About $21 real, $29 high, inside the
  $38 stop.

## Caveats

- **Blinding:** all 82 labellers read `PROTOCOL.md` (hypotheses, bets); 23 read D001 lines. A1 came out against HA1.
- **Order:** `A/FREEZE.json` came after the labels but before any join; the skeptic ran after held-out.
- **Thin cells:** 19 of 1,384 HOLISTIC units are HARD. OX02 is post hoc, one session, and its low-checkability stratum is mostly BFF
  MIXED. HB3 needs a holistic set with expert references; we have none.
- **Budget:** Stage B must check spend against 56.071, not the rebased `budget.json`.

## Novelty (`plan/PLIT.md`)

- **Q1, PARTIAL:** difficulty gains were shown only by subset (2509.13332) or judge-error difficulty (2609.26550). A validated blind
  rating crossed with checkability at matched savings is new; the answer is negative.
- **Q2, PARTIAL:** No Free Labels (2503.05061) finds CoT flat with a reference; 2611.00505 finds no-reasoning judges with a reference
  match thinking judges on JudgeBench and PPE. The reasoned + reference cell on thinking judges is new, so far only on seen data.

<!-- done -->
