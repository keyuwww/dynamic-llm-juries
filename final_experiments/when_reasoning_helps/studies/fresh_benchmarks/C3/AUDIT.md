# C3 audit: is "when to think" shared with a frontier judge, on new benchmarks?

Nov 25, 2026. Auditor C3A, team GPR, $0. Audited `CONF.md` (C3C, VERDICT: CONFIRMED) against `EVAL.md` C3 and §5, `PORTFOLIO.md` §2
and the raw reads. My code and logs are in `audit_work/` (`recompute.py`, `disjoint.py`, `cachecheck.py`, `buildcheck.py`,
`classgain.log`). I did not import `analyze.py`; I wrote the CONF-CAL fit, hash-tie Spearman, Fisher pooling, cluster bootstrap,
permutation null, AUROC and routing from scratch.

**Grade: A.** Every deciding number reproduces from `raw/` to the third decimal, the freeze holds by hash and by timestamp, and the
item set is disjoint from every saved read under the spec's rules. The fixes below are wording, not results.

## Deciding numbers, recomputed

| quantity | CONF.md | mine | match |
|---|---|---|---|
| **primary ρ, open mean vs frontier \|g\|** | **0.565 [0.480, 0.635]** | **0.565 [0.483, 0.634]** | yes |
| benchmark-resampled interval | [0.435, 0.679] | [0.435, 0.681] | yes |
| gpt-oss mean (bar ≥ 0.40) | 0.453 [0.354, 0.537] | 0.453 [0.360, 0.538] | yes |
| q36 (bar ≥ 0.40) | 0.548 [0.462, 0.624] | 0.548 [0.461, 0.625] | yes |
| oss20 / oss120 | 0.44 / 0.31 | 0.435 / 0.310 | yes |
| open to open | 0.579 | 0.579 | yes |
| by benchmark | FELM 0.76 … SummEdits 0.43 | same six values | yes |
| leave one out | 0.52 to 0.59 | 0.515 to 0.589 | yes |
| average ranks | 0.565 | 0.565 | yes |
| permutation null | mean −0.00, [−0.11, +0.11], p 0.0005 | 0.002, [−0.11, +0.12], p 0.0005 | yes |
| disagree items | 75 of 330 | 75 | yes |
| agree ρ / open to open | 0.56 / 0.60 | 0.559 / 0.602 | yes |
| disagree ρ / open to open | 0.08 [−0.18, 0.39] / 0.14 | 0.081 [−0.18, 0.39] / 0.140 | yes |
| correctness partialled | 0.51 [0.40, 0.59] | 0.508 [0.42, 0.58] | yes |
| gain CHECK / HOL / other | +14.3 / 0.0 / −2.0 | +14.3 / 0.0 / −2.0 | yes |
| CHECK − HOL | +14.3 [+3.1, +26.0] | +14.3 [+2.9, +25.3] | yes |
| verdict changes | 56 | 56 | yes |
| AUROC open / frontier / diff | 0.75 / 0.85 / −0.10 [−0.17, −0.03] | 0.746 / 0.846 / −0.099 [−0.17, −0.03] | yes |
| routing 25% (open, frontier, random) | 77.3, 77.6, 75.8 | 77.3, 77.6, 75.8 | yes |
| routing 50% | 78.5, 79.4, 77.3 | 78.5, 79.4, 77.3 | yes |
| tuned open gut acc | 71.5, 70.6, 73.6 | 71.5, 70.6, 73.6 | yes |
| noise floor | text 20/20, g 19/20, 0 flips | same | yes |
| verdict token p < 0.5 | 13 | 13 | yes |
| ties / at cap / drop cap | 36%, 9.7%, 0.53 | 36.1%, 9.7% (32 items), 0.532 | yes |

Bootstrap intervals differ only by RNG. All 330 scored items have three open margins and a frontier g. No CONF-CAL slope is ≤ 0.
On the 30 cal rows the open g sign is right for every judge (AUROC vs gold 0.81 to 0.86). The frontier g recomputes exactly from
the chosen token's logprob (max error 8e−5). The verdict rule is met as frozen: ρ 0.565 ≥ 0.40, lower 0.48 > 0.20, gpt-oss 0.453
and q36 0.548 both ≥ 0.40, and equal weights are identical because every benchmark has n = 55.

## Freeze

- **Hashes:** all eight sha256 values in `FREEZE.json` match the current files, including `analyze.py`, `run_frontier.py`,
  `kit.py` and `tests/G05/run.py`.
- **Order:** `analyze.py` was last written 01:38:10, the fake run 01:40:02, `FREEZE.json` 01:40:20, and the first paid read
  (frontier pilot) 01:40:51. The fake run's verdict (UNRESOLVED, ρ 0.31) is recorded in the freeze.
- **Build:** I recomputed `sha256("BRIEF35:C3:<bench>|<id>")` for all 540 rows (0 mismatches). Within every subset the chosen items
  are exactly the lowest-hash survivors, subsets are balanced (18 per FELM, RM-Bench and MM-Eval subset, 15 per SciArena type, 9 per
  SummEdits domain, 22 or 23 per VerifyBench type), and ranks 0 to 29 are cal, 30 to 34 pilot, 35 to 89 scored.
- **Frontier script:** `diff` against `tests/G05/run.py` shows only the item source, team, STOP, modes and the HTTP logger, as stated.
- **No change after data:** `analyze.py` is unchanged since the freeze. The three transient proxy failures were retried by rerunning
  the same scripts; the dedup keeps one row per item and no item has two different verdicts or g values.

## Disjointness

- **Saved reads:** 0 of 540 items share an exact question or response text with `checkroute/data/items_all.parquet`, and no id or
  benchmark overlaps `reads_all.parquet` (14 saved benchmarks, none of the six).
- **G05, G07, G10:** 0 id and 0 text overlaps. No C3 question appears inside a G05 prompt. No held-out SummEdits document equals or is
  contained in a G07 SummEdits prompt.
- **Cache keys:** I recomputed the `tools/tinker_llm.py` cache path of every open read. All 1,620 files were written between 01:33:13
  and 01:42:36, after Phase 4 started (01:22:47). No seed 201 key exists for any of these prompts.
- **Cache hits:** 105 (oss20), 36 (oss120) and 81 (q36) scored rows were free cache hits. They come from C1 and C2, which share 34 and
  71 of C3's scored items, as EVAL §5 allows. Those reads predate C3's freeze by up to 7 minutes. Nothing suggests C3C looked at them.
- **One near duplicate:** `vb|1e8fd8d6…` (VerifyBench, scored) is the same LiveBench truth-teller puzzle as saved
  `judgebench-gpt-cad61a72…`, with a different instruction tail and a different response. It passes the spec's exact-text rule and
  cannot move a 330-item ρ.

## Checks of my own

- **Prompt length partialled:** ρ 0.55. Length is not the shared signal, although on RM-Bench both sides are less confident on longer
  prompts (rank correlation −0.41 and −0.50).
- **Pair position:** on the three pairwise benchmarks, partialling gold position and both gut verdicts gives 0.59. Shared position bias
  does not explain it.
- **Not a gpt family effect:** Qwen, the non-OpenAI judge, has the highest ρ (0.55), and oss120 the lowest (0.31).
- **Class split by cell:** 5 of 6 CHECK cells gain (+13 to +18 points; FELM reasoning is at 0), and the 3 HOL cells sit at −9 to +2.
  Resampling the 9 cells instead of question clusters gives CHECK − HOL [+10.0, +23.3]. Excluding SciArena it is +18.8.

## Issues (none change the verdict)

1. **HOL is mostly SciArena at chance.** SciArena is 55 of 77 HOL items, and the frontier scores 50.9% gut and 52.7% reasoned there.
   "Reasoning adds nothing on holistic items" may partly reflect noisy human votes, not item type. The paper should show the cell table
   and say this. The other two HOL cells have only 11 items each.
2. **Meter attribution.** The meter moved from 70.641 to 70.943 between the pilot and the full burst, not across it, and did not move
   after the full burst in `spend.log` (the meter lags). "About $0.12 metered" is an allocation, not a measurement. The ledgers match
   exactly ($0.9555 proxy over 760 calls, $0.319 modalj); projected real $2.20 is under the $3.00 cap either way.
3. **"Pooled −0.05"** in the disagreement bullet is the open-to-open pooled value. The frontier pooled value on that slice is +0.04.
   The line should label it.
4. **Bar margin.** gpt-oss clears its point bar by 0.05 with a lower bound of 0.36, and oss120 alone is 0.31 (−0.09 on SummEdits,
   0.03 on VerifyBench). CONF.md states this. The family claim is weaker than the pooled one.
5. **Use, not just correlation.** Open confidence routes the frontier's reasoning only +1.2 to +1.5 points over random (intervals
   include 0) and loses to the frontier's own margin on verdict changes (AUROC −0.10). CONF.md reports this correctly. The paper should
   not turn the ρ into a routing claim.

## Score

| direction | grade | one line |
|---|---|---|
| C3: shared "when to think" up to gpt-5.4-mini on six unseen benchmarks | **A** | Every gate number and secondary reproduces from raw, the freeze and disjointness hold, and the controls I added (length, position, cell resampling) leave ρ 0.55 to 0.59 and CHECK − HOL above +10. |

**What the paper can say, as audited:** within benchmark, open judges' calibrated gut confidence ranks items like gpt-5.4-mini's gut
margin (ρ 0.57, 0.51 net of shared correctness). The signal is absent where verdicts disagree. The frontier's reasoning gain follows
the metadata checkability split (+14.3 vs 0.0). A frontier judge should still gate on its own margin.

<!-- done -->
