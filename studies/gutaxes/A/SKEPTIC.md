VERDICT: SURVIVES

# SKEPTIC: Stage A, difficulty as a split (BRIEF34)

Nov 24, 2026. Agent ASKP, team GX, $0. No Modal or Tinker call. All re-analyses are exploratory, run on the frozen frame with the frozen
labels, from `A/skeptic_work/re1.py` to `re5.py` (`T.pkl` is `frozen_a.base()` joined to the primary labels).

**Answer: the three verdict lines survive. Two sentences in the prose overreach and need fixing before synthesis.** "Difficulty is not a
better split than checkability" holds against every alternative I tried: a wrong dev order, length, benchmark dropping, gold noise. "Reasoning's
gain does not grow with difficulty" is a LegalBench result. Without LegalBench, HARD − EASY is +4.0 [−0.8, +9.1] and the gain rises from
EASY to MEDIUM. A2b's +0.37 is benchmark mix, not item-level signal.

TLDR: checkability beats difficulty because it sorts benchmarks better at a pooled 30% budget. Inside a benchmark, neither label adds much
over knowing the benchmark.

## 1. Alternative explanations tried

| # | alternative | test | result | kills a verdict? |
|---|---|---|---|---|
| 1 | D lost only because the dev order (HARD first) transferred badly | all 6 orders of D and of C on held-out, in sample (`re1.py`) | dev's D order (HARD, MEDIUM, EASY) is the **best** of 6 at −2.53. The natural "EASY to the gut" order is −4.04, worse than RANDOM (−3.66). Best C is −1.48 | no, A2c survives |
| 2 | difficulty is a proxy for benchmark, and so is checkability | cross-fit inside held-out (2 folds by `qcluster`, 10 splits, gain per token order, 30% tokens; `re2.py`) | a benchmark-only router B: **−1.41**, against C −1.58, CD −1.38, D −2.59. Once the benchmark is known: B×C − B +0.04, B×D − B −0.11, B×CD − B×C **−0.14** [range −0.55, +0.36] | changes the reading of A2b and A2c, not the verdicts |
| 3 | the D loss is one or two benchmarks | A2c with each held-out benchmark dropped and refilled to 30% (`re3.py`) | negative in all 6 (−0.41 to −1.41). Upper bound crosses 0 without LegalBench (−0.41 [−1.21, +0.40]) or HealthBench (−0.64 [−1.48, +0.15]) | sign survives; "fails" (upper < 0) needs LegalBench |
| 4 | per benchmark, D is as good as C | best order per benchmark at 30% of that benchmark's tokens (`re5.py`) | D ≥ C on FinanceBench (−1.24 vs −1.42), LegalBench (−4.87 vs −8.93), XSTest; C ≥ D on HealthBench, HelpSteer3, PPE. The pooled loss comes from where the 30% lands: C@30 skips HealthBench, XSTest, HelpSteer3 rows (low gain); D@30 skips FinanceBench and LegalBench rows (high gain) | explains why C wins; verdict stands |
| 5 | A1's negative sign is LegalBench | A1 dropping each benchmark, with intervals (`re1.py`) | without LegalBench **+4.04 [−0.81, +9.05]**; FinanceBench + PPE alone +5.93 [+0.38, +11.81]; without FinanceBench −8.79; without PPE −6.40 | "fails" needs LegalBench; NOT_CONFIRMED holds either way |
| 6 | inverted U is a LegalBench artefact | MEDIUM − EASY and HARD − MEDIUM, checkable | pooled +2.25 [−0.26, +4.76] and −6.91 [−11.3, −2.84]; without LegalBench **+4.31 [+1.38, +7.27]** and −2.31 [−7.61, +2.85] | outside LegalBench the gain rises EASY to MEDIUM; the HARD drop is not shown |
| 7 | ceiling on EASY hides a HARD gain | tuned gut and reasoned accuracy by benchmark × level | ceilings sit on EASY: FinanceBench gut 91.5%, HealthBench 87.0%, which cap EASY gain and push A1 **up** there. On HARD the gut is near its floor (55.7% pooled vs 51.7% majority class; LegalBench 48.4% vs 51.1%) | no, a ceiling biases toward HA1, and HA1 still fails |
| 8 | gold noise on hard items compresses their gain | share of items all 3 jurors' reasoned verdicts get wrong (`re5.py`) | 6.9% EASY, 11.9% MEDIUM, 14.1% HARD. Even treating all of it as flipped gold (gain scales by 1 − 2 × noise), HARD ≈ 13.6 vs EASY ≈ 14.5 | no |
| 9 | gold mix differs by level | P(gold = 1) by level, checkable | 50.6%, 50.7%, 51.7% | no |
| 10 | the validity gate is length | partial Spearman of the rating with solve difficulty, controlling `len_chars` (`re4.py`) | rating 0.25, length alone 0.05, rating given length **0.27** (held-out 0.24) | no, validity survives |
| 11 | label noise in D attenuates its routing value | reliability 0.76 QWK; D − RANDOM +1.12 vs C − RANDOM +2.18 | to tie C, D's signal would have to double; disattenuating by 1/0.76 gives about +1.5 | no |

## 2. Must fix in RESULTS.md (wording only, no number or bar changes)

1. **A1 sentence.** "Reasoning's gain does not grow with difficulty" and the inverted U are pooled facts that depend on LegalBench. Replace
   with: "Pooled, HARD − EASY is −3.2 [−7.4, +1.0], driven by LegalBench (−24.7). Without LegalBench it is +4.0 [−0.8, +9.1], unresolved,
   and the gain rises from EASY to MEDIUM (+4.3 [+1.4, +7.3])." Add the drop-one row from item 5. LegalBench's EASY items are where the
   bare-label gut sits at chance (57.7%), which BRIEF33 already flagged as a solving benchmark.
2. **"A ceiling for reasoning, not a floor for the gut."** Both hold. On HARD items the tuned gut is within 4 points of the majority-class
   rate, so the HARD gain is capped by reasoning's own accuracy. Say that.
3. **A2c reason.** Add items 1, 3 and 4: dev's D order was the best possible on held-out, so the loss is not a transfer failure; the sign
   holds without any one benchmark but "upper < 0" needs LegalBench; within a benchmark D ties or beats C on 3 of 6. "Checkability stays the
   better cheap label" should read "the better pooled label, mostly because it sends low-gain benchmarks to the gut".
4. **A2b reading.** "Difficulty carries a little routing signal beyond checkability" should add: Qwen −0.13, cross-fit inside held-out
   +0.20, and −0.14 once the benchmark is known. Do not describe it as item-level signal.
5. **Blinding row.** "0 of 82 opened a data file" is true, but every labeller was told by the driver to read `PROTOCOL.md` (hypotheses,
   PRED's bets, benchmark names, the LegalBench 2 vs 4 contrast) and `checkroute/RESULTS.md`, which PROTOCOL 2.3 forbids. Put that in the
   check table, not only in section 8. Direction of bias is unclear, and A1 came out against HA1, so it does not look like a confirmation
   artefact.

## 3. Things that do not break the result but matter for Stage B and synthesis

- **Where the HARD gain lives.** On checkable rows, HARD − EASY is +4.1 [−1.2, +9.5] on gold = 1 rows and −11.9 [−18.1, −5.9] on gold = 0
  (without LegalBench +14.3 [+8.2, +20.2] and −6.6 [−14.2, +0.7]). On HARD wrong answers reasoning is slightly worse than the gut (gain
  −2.6). Reasoning on hard items mostly accepts correct answers the gut rejects. Stage B's reference may act through the same acceptance
  channel, so report B by gold class too.
- **Power.** A1's permutation 97.5th percentile is +4.29 and the placebo half-width 3.3, so a true +4 would not have cleared either. The
  non-LegalBench estimate sits right at that size. A1 is unresolved outside LegalBench, not refuted.
- **Benchmark identity is a strong router.** A within-benchmark-learned B router matches C and CD. It is not deployable on a new benchmark
  and is in sample to held-out, so it is a diagnostic only. It says the per-item labels here mostly re-learn benchmark means.
- **Skeptic order.** PROTOCOL put this review before the held-out run. It ran after. Nothing above would have changed the frozen order.

## 4. What I would bet on

On a fresh set of benchmarks, D@30 − C@30 stays negative (about −0.5 to −1.5) and CD@30 − C@30 lands inside ±0.3. Pooled HARD − EASY
has the sign of whichever benchmark has a bare-label gut at chance on easy items: positive without such a benchmark, negative with one.

<!-- done -->
