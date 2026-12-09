VERDICT: CONFIRMED

# C3: is "when to think" shared with a frontier judge, on new benchmarks?

Nov 25, 2026. Agent C3C, team GPC3. Spec: `EVAL.md` C3 and §5, `PORTFOLIO.md` §2. Data and disjointness: `STATUS.md`. Frozen before
any read: `FREEZE.json`. Confirms G05.

TLDR: on 330 fresh items from six benchmarks no judge had read, the open judges' mean calibrated gut confidence ranks items the way
gpt-5.4-mini's gut margin does. Within benchmark, **ρ = 0.57 [0.48, 0.64]** against a bar of ρ ≥ 0.40 with lower bound > 0.20. It
holds in gpt-oss (0.45) and in Qwen (0.55), and with benchmarks weighted equally. G05 found 0.60 on 100 seen items. Two limits: the
shared signal is absent on the 23% of items where the frontier gut and the open majority disagree (but the open judges do not agree
with each other there either), and for predicting when the frontier's own reasoning changes its verdict, the frontier's own margin
beats open confidence.

## Primary

Spearman between the mean CONF-CAL confidence of oss20, oss120 and q36 (credited to Janys and Ingrid; per judge × benchmark logistic on
30 cal rows) and the frontier's |gut margin|. Fisher z, weights n − 3, six benchmarks with 55 scored items each. Ties broken by hash.
Intervals resample question clusters within benchmark (B = 2,000, seed 0).

| open score | within-benchmark ρ | bar | met |
|---|---:|---|---|
| **mean of oss20, oss120, q36 (primary)** | **0.565 [0.480, 0.635]** | ≥ 0.40, lower > 0.20 | yes |
| benchmark-resampled interval (not a gate) | [0.435, 0.679] | | |
| gpt-oss family (mean of oss20, oss120) | 0.453 [0.354, 0.537] | ≥ 0.40 | yes |
| Qwen (q36) | 0.548 [0.462, 0.624] | ≥ 0.40 | yes |
| equal benchmark weights | 0.565 [0.479, 0.636] | > 0 | yes (identical, because every benchmark has n = 55) |
| reference: open to open (gpt-oss mean vs q36) | 0.579 [0.490, 0.653] | | |

- **By benchmark:** FELM 0.76, RM-Bench 0.65, MM-Eval 0.52, SciArena 0.49, VerifyBench 0.47, SummEdits 0.43. All six are positive.
  Leaving one out gives 0.52 (drop FELM) to 0.59.
- **Per judge:** oss20 0.44 [0.34, 0.52], oss120 0.31 [0.20, 0.42], q36 0.55 [0.46, 0.62]. The gpt-oss family clears its bar by 0.05,
  and oss120 alone would not. It is weakest on SummEdits (−0.09) and VerifyBench (0.03).
- **Permutation null:** frontier |g| shuffled within benchmark, 2,000 draws: mean −0.00, 95% range [−0.11, +0.11], one-sided
  p = 0.0005 (the floor).
- **Ties:** 36% of frontier |g| values are tied, because the API rounds logprobs coarsely, and 9.7% sit at the 27.6 cap. Average ranks
  instead of hash ranks also give 0.565. Dropping capped items gives 0.53.
- **Coverage:** 330 of 330 scored items had all three open margins and a frontier g. No CONF-CAL slope was ≤ 0.

## Frozen secondaries

- **Agreement split (skeptic must-fix 1):** the frontier gut (cut 0) and the open majority (cut 0) disagree on 75 of 330 items (23%),
  above the 60 planned.
  - **Agree (255):** ρ 0.56 [0.47, 0.64], open to open 0.60 [0.50, 0.69].
  - **Disagree (75):** ρ **0.08 [−0.18, 0.39]**, open to open **0.14 [−0.08, 0.45]** (pooled −0.05).
  - Unlike G05 (open to open 0.71 there), the open judges' ranks do not agree with each other on these items either. These are
    low-confidence items on both sides: mean open confidence 1.12 vs 1.93 on agree items, mean frontier |g| 4.3 vs 9.3. Only 21 of 75
    had a unanimous open vote. So the disagreement slice looks like range restriction among uncertain items, not a frontier-specific
    gap. The claim still cannot be made on that slice.
- **Correctness partialled out (must-fix 3):** ρ **0.51 [0.40, 0.59]**, with both sides' gut correctness partialled within benchmark.
  On items both guts got right it is 0.55. Shared easiness carries about 0.05 of the 0.57.
- **Frontier gain by metadata class (reasoned minus plain gut at cut 0):**

  | class | n | gut | reasoned | gain [95%] |
  |---|---:|---:|---:|---:|
  | CHECK (VerifyBench, SummEdits, FELM math + reasoning, RM-Bench math + code) | 154 | 72.1 | 86.4 | **+14.3 [+7.8, +20.9]** |
  | HOL (SciArena, FELM writing_rec, RM-Bench chat) | 77 | 62.3 | 62.3 | **0.0 [−9.1, +9.1]** |
  | other (MM-Eval, FELM wk + science, RM-Bench safety) | 99 | 86.9 | 84.8 | −2.0 [−8.1, +4.0] |
  | all | 330 | 74.2 | 80.3 | +6.1 [+1.8, +10.6] |
  | **CHECK − HOL** | | | | **+14.3 [+3.1, +26.0]** |

  The paper's central split holds for a frontier judge on unseen benchmarks: reasoning helps on checkable items and adds nothing on
  holistic ones. These are metadata classes, not Claude-rated checkability.
- **Predicting the frontier's verdict change (56 of 330 items, 17%):** AUROC of low open confidence **0.75 [0.69, 0.80]**; the
  frontier's own |g| **0.85 [0.79, 0.89]**; paired difference **−0.10 [−0.17, −0.03]**. The frontier's own margin is the better
  predictor. G05's skeptic saw open confidence finding fixes better than the frontier margin (exploratory, 25 changes); that did not
  replicate.
- **Routing the frontier's reasoning (credited cascade, Janys and Ingrid), within benchmark:** always gut 74.2%, always reasoned 80.3%.

  | reasoned share | by open confidence | by frontier \|g\| | random (expected) | open − frontier [95%] | open − random [95%] |
  |---|---:|---:|---:|---:|---:|
  | 25% | 77.3 | 77.6 | 75.8 | −0.3 [−3.6, +3.1] | +1.5 [−0.6, +3.8] |
  | 50% | 78.5 | 79.4 | 77.3 | −0.9 [−2.4, +1.8] | +1.2 [−0.6, +3.9] |

  Open confidence routes about as well as the frontier's own margin and not clearly better than random. This supports "shared
  ranking", not "open judges should decide when the frontier thinks".

## Controls and noise

- **Temperature (must-fix 4):** every frontier call first sent `max_tokens` with temperature 0, got HTTP 400, and `tools/llm.py`
  retried with `max_completion_tokens` and no temperature (`raw/http_log.jsonl`: 760 of 760 calls). The model ran at its API default
  temperature, not 0, here and in G05. 13 of 330 gut reads emitted a verdict token with p < 0.5, consistent with sampling.
- **Noise floor:** 20 scored items × 2 extra gut samples with new cache keys. Visible text identical on 20 of 20 in both samples; g
  identical on 19 of 20; 0 verdict flips; median |Δ|g|| 0. At effort `none` the gut is close to deterministic even when sampled, so
  read noise is far below the effect.
- **Open gut quality:** tuned gut accuracy oss20 71.5%, oss120 70.6%, q36 73.6%; frontier plain gut 74.2%.

## Examples (20 raw transcripts read, `out/handread.txt`; 10 disagree and 10 agree items chosen by hash)

The frontier's reasoning is hidden: the visible reasoned output is only the verdict line, as in G05.

- **Shared and useful:** `felm|7` (FELM math). "How many 9s are there between 1 and 100?" The answer says 20, then lists 10 numbers.
  Gold INCORRECT. All three open guts lean INCORRECT but weakly (open confidence at the 2nd percentile of FELM). The frontier gut says
  CORRECT with a small margin (g +2.25, 15th percentile). Both sides mark the item as one to think about, and the frontier's
  reasoning (280 tokens) flips it to INCORRECT. It counts as a disagreement item, but the ranks agree.
- **Not shared:** `se|spotify_podcast_15_13` (SummEdits podcast). A vocabulary podcast transcript and a summary with an inconsistency.
  Gold INCORRECT. All three open guts say INCORRECT with fair confidence (73rd percentile). The frontier gut says CORRECT at low
  confidence (g +3.02, 24th percentile), and its reasoning (152 tokens) fixes it. Open confidence would have skipped the frontier's
  reasoning here, and the frontier's own margin would not. This is the AUROC result in one item.

The other 18: low-confidence items on both sides were genuinely close (a Go rounding function where both responses mishandle negative
halves, near-duplicate MM-Eval answers, SciArena pairs of similar quality). Most disagreements were SummEdits transcripts (22 of 75) and
SciArena pairs (21 of 75), where one or two open judges split from the third. oss120's margins come in coarse steps (for example
−8.00, −11.75), which is part of why its ρ is lowest.

## Cost

- **Proxy (GPC3):** $0.9555 ledger, which is real (list dollars at $1 / $4 per M). Pilot $0.0955 for 30 items.
- **Modal (GPC3 modalj):** $0.319 ledger for 1,620 one-token reads. Projected real by the §2 rule: $0.319 / 1.65 + 3 × $0.35 = $1.24.
  Metered: the meter rose $0.30 (70.641 to 70.943) across the burst, which GPC1 shared (GPC1 $0.469 ledger in the same window);
  split by ledger share, about $0.12 is C3's (attributed, not metered per team). Containers were warm.
- **Total real:** $2.20 projected, about $1.08 attributed. Under the $3.00 cap and the $2.2 estimate. No cut was needed.

## Caveats

- **One frontier judge:** gpt-5.4-mini only (`gpt-5.4-mini-2026-03-17`), through the proxy, at its default temperature.
- **Gut prompt changed on purpose (as G05):** the frontier gut adds "Reply now with only the verdict line, nothing else." at effort
  `none`, because an API cannot prefill "VERDICT:". The reasoned prompt is the kit prompt unchanged.
- **gpt-oss margin:** the family passes at 0.45 with a lower bound of 0.35, and oss120 alone is 0.31. "Shared up to a frontier judge"
  is strongest for Qwen and for the three-judge mean.
- **Equal weighting is not an extra check here:** every benchmark has 55 items, so it equals the primary.
- **Six benchmarks:** the benchmark-resampled interval [0.43, 0.68] is the honest one for "new benchmarks in general".
- **Lanes:** CONF-CAL and any open-to-frontier routing are credited baselines (Janys, Ingrid). This test claims the correlation only.
- **Multiplicity:** the program ran 3 confirmations (C1, C2, C3) with no correction, on top of Phase 3's 13 primaries.

## What the paper can say

The think-or-skip signal is largely an item property shared from open judges up to gpt-5.4-mini on six unseen benchmarks (ρ 0.57,
0.51 beyond shared correctness). It does not cover items where the judges' verdicts disagree. Reasoning's gain for the frontier judge
follows the checkability split (+14.3 on checkable items, 0.0 on holistic ones). A frontier judge should still gate on its own margin:
open confidence does not beat it.

## Files

`build.py`, `data/` (items, filter counts, build log), `FREEZE.json`, `run_open.py`, `run_frontier.py`, `raw/` (open guts, frontier gut,
reasoned, noise samples, HTTP log), `analyze.py`, `out/results.json`, `out/frame.csv`, `out/results_fake.json`, `explore.py` and
`out/explore.log` (exploratory checks), `out/handread.txt`, `spend.log`, `logs/`.

<!-- done -->
