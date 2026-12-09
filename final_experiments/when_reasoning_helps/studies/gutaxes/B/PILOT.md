# PILOT: Stage B reference ablation (BRIEF34)

Nov 25, 2026. Agent BPIL, team GXB. **Spent $3.19 real** (meter `spend` $74.681 to $77.875; Modal billing $72.58 to $75.90, may still lag), **GXB ledger $3.24** of $35. Pilot cap $6.

**The pilot ran and passes every frozen gate.** 18 cells (3 jurors × 6 cells, 150 `cal` items, 3,402 reads) finished in 13 minutes with no stop. Parse is 97.8% or better in every juror × cell, length stops are 0.8% pooled, every reference prompt carries exactly one block, no gold enters a prompt, and no foreign cache hit occurred. Dev is cleared to run, with one budget point for the PI below.

TLDR: the manipulation works (the reference moves the raw gut +18.2 points, the placebo pulls it down), 8,192 tokens fixed the parse problem that stopped v1, and real cost came in under the dry run.

## What changed before the run (`DEVIATIONS.md`)

- **Isaac's approvals (Nov 25):** GXB ledger cap $35 (G0 met), pilot cap $6 real, max_tokens 8,192 on every new reasoned read. The 97% parse bar did not change.
- **Code:** `common.py` adds `MAXT_RSN = 8192`; `run.py` sends it on every reasoned read, prices saved length stops at 8,192, and sets the pilot cap to $6.
- **Real-dollar guard:** the old guard compared the shared meter with the Nov 24 baseline. Other teams had moved it $18.6 since then, so it would have stopped the pilot at once. It now uses the meter delta since launch (`out/meter_start_pilot.json`), plus a watchdog that kills the jurors at $5.40.
- **Freeze:** `FREEZE.json` was rewritten after these edits with `B/raw` empty, and still matches after the run. No item, split, cell, bar or analysis changed.
- **Reuse:** saved reference reads exist only for BFF and CMT (OX02, already in `out/b_ox02_summary.json` as discovery). None cover FinanceBench or PPE, so every pilot read is fresh, at seed 341.

## Tests ($0, before any paid read)

- **`out/selftest.txt`:** 20 of 20 pass, unchanged from v1 (prompts equal `K.prompt` byte for byte, 480 of 480 saved cache keys reproduced, tuned gut equals `checkroute` `frame()`, estimand identities, gold flip leaves prompts unchanged).
- **`out/test_runner.txt`:** pass with a mocked backend. New check: reasoned reads send max_tokens 8,192 for all 3 jurors and gut reads send 1.
- **`out/test_watch.txt`:** the watchdog leaves a run alone at a $3.00 delta and kills it at $5.50 (> $5.40). Without a start record the juror refuses to spend.
- **Dry run (`out/plan_pilot.json`):** 3,402 jobs, 0 cache hits, ledger $3.26, real $4.08 central and $5.07 high.

## Gate (`out/gate.json`, PROTOCOL 3.7)

| check | bar | result |
|---|---|---|
| parse, per juror × cell | ≥ 97% | **pass**: gut cells 100%; oss120 100%; oss20 98.7%, 98.7%, 99.3% (R0, R1, Rpl); q36 100%, 98.0%, 97.8% |
| length stops, reasoned | ≤ 5% pooled | **pass**: 0.8% (oss20 1.1%, oss120 0%, q36 1.4%) |
| one block per reference prompt | 1 | **pass**: 2,232 of 2,232 reference and placebo jobs hold 1, 1,170 of 1,170 no-reference jobs hold 0 |
| foreign cache hits | 0 | **pass**: 0 in all 36 cell and forced files |
| raw G1 − G0, pooled | > 0 | **pass**: **+18.2 [12.0, 25.5]** |
| cost projected from pilot tokens | within caps | **pass** for dev, see Dollars |

Saved reads at 4,096 and 6,144 tokens parsed at 95.3% for oss20 and q36 on these items. At 8,192 the lowest cell is 97.8%, so the change fixed what stopped v1. 11 traces still stopped at 8,192 and took forced margins (oss20 5, q36 6).

## Reference shown as specified

- **Sent prompts:** every job was rebuilt and its cache key matched against the key stored in the raw row. All 18 cells match exactly (`pilot_work/checks.json`), so the sent prompts are the rebuilt ones, with the block once, immediately before the final line, and the instruction unchanged.
- **Jurors read it:** reasoned traces mention the reference in 52% to 71% of R1 reads and 78% to 99% of Rpl reads, against 1% to 4% of R0 reads (the words "expert" or "reference" appear by chance).
- **Placebo:** 12 of 150 pilot items drop from the placebo cells because the placebo string equals the true reference (GPQA 8, MMLU-Pro 3, MATH 1), as frozen.

## Gold leakage

- **Prompts:** no item id, qid, benchmark name or gold word appears in any of the 3,402 prompts. The prompt does not change when the gold label is flipped (self-test).
- **PPE (by design):** the key equals the better response's final answer (100% on GPQA and MMLU-Pro, 88% on MATH), so PPE is the positive control the protocol says it is.
- **FinanceBench:** the reference appears verbatim in 19.2% of correct answers and 0.4% of wrong ones across all 1,000 items, but in **0 of 60 pilot items**. On the pilot the gut cannot have string-matched.

## Descriptive pilot numbers (cal items, raw gut, not a test)

These items also fit the tuned-gut thresholds, so the table uses the raw gut and carries no bar. Accuracy in points, juror × item rows.

| set | G0 | R0 | G1 | R1 | Gpl | Rpl |
|---|---:|---:|---:|---:|---:|---:|
| pooled (450, placebo 414) | 70.4 | 88.9 | 88.7 | 94.2 | 58.7 | 75.1 |
| FinanceBench (180) | 71.1 | 89.4 | 86.1 | 87.8 | 56.1 | 80.6 |
| PPE (270, placebo 234) | 70.0 | 88.5 | 90.4 | 98.5 | 60.7 | 70.9 |

- **Raw A** = +12.9 [5.8, 20.3]; raw G1 − R1 = −5.6 [−10.7, −1.4]. On the pilot the reference shrinks reasoning's gain from +18.4 to +5.6, but the raw gut is not within 1 point of reasoning. The tuned gut on the test sets decides B1 and B2.
- **Placebo:** G1 − Gpl is +30.2 [20.9, 39.3] and R1 − Rpl is +18.6 [12.5, 25.8]. A wrong reference pulls both reads below no reference, so the effect follows the reference's content. Reasoning resists a wrong reference better than the gut on FinanceBench.
- **Tokens:** with the reference, reasoned output is 0.43 × (oss120), 0.60 × (oss20) and 0.77 × (q36) as long as without it. q36 placebo traces run longer (3,119 against 2,317 tokens).
- **Bridge** (fresh G0 and R0 against saved Tinker reads, same items): gut flips 1.6%, reasoned flips 6.7%. Pooled gut accuracy −1.6 [−2.7, −0.6], reasoned +0.4 [−1.6, 2.7]. **oss120 gut is −2.7 [−5.6, −0.6]**, beyond ±2 with an interval excluding 0, so it is a backend effect by the frozen rule. Fresh R0 also differs from saved reads in max_tokens, so the bridge measures both. No saved read enters the 2 × 2.

## Dollars

- **Real:** $3.19 by the meter's `spend` ($3.32 by billing, which still lags), against $4.08 central and $5.07 high in the dry run. The window holds only GXB: 72 GXB ledger rows, no other team, and no container was live at launch. Containers ran 11 (oss120), 13 (oss20) and 18 (q36) minutes, including the 5 minute idle tails.
- **Ledger:** $3.24 against $3.26 estimated (actual over estimate: oss20 0.92, oss120 0.88, q36 1.05).

| stage | ledger, scaled by pilot | real, dry run central / high | real, at the pilot's real per ledger ratio |
|---|---:|---:|---:|
| dev | $6.97 | $6.34 / $8.46 | $6.13 |
| confirmation | $13.29 | $10.20 / $14.25 | $11.69 |
| B-lite confirmation | $11.60 | $9.17 / $12.71 | $10.20 |

- **GXB ledger cap ($35):** pilot + dev $10.2, then confirmation needs 10.2 + 1.25 × 13.3 = $26.8. Fits.
- **For the PI before confirmation (not a pilot gate):** `run.py` still reads program spend as meter − $56.071, the protocol's baseline, and that now shows **$21.80**, of which GXB is $3.19. Dev passes that check ($21.80 + $8.46 = $30.26 ≤ $38). Confirmation would not: about $27.9 + $14.25 = $42.2 > $38, and the cut order saves under $2. GXB's own projected total is about $21 real. PROTOCOL 3.7 says to attribute by GXB entries, and `budget.json` rebased BRIEF34's window to $86.857. The PI should pick GXB attribution (sum of stage meter deltas) or the rebased baseline, log it in `DEVIATIONS.md`, and re-freeze before confirmation.

## Risks for dev and confirmation

- **Parse margin is thin for q36:** 97.8% on Rpl and 98.0% on R1. One more unparsed trace in 138 would still pass. Placebo traces run longest.
- **FinanceBench is the uncertain leg:** R1 (87.8) sits below R0 (89.4) on the pilot, so a prose reference may lower reasoned accuracy while it raises the gut. "Holds pooled, not in FinanceBench" is still a live outcome, as PROTOCOL 3.6 says.
- **Backend:** the oss120 gut bridge exceeds ±2 points. This does not touch the 2 × 2, because every cell is read fresh on the same backend.

## Files

`B/raw/` (18 cell files and 5 forced files), `out/gate.json`, `out/run.log`, `out/spend.log`, `out/plan_pilot.json`, `out/selftest.txt`, `out/test_runner.txt`, `out/test_watch.txt`, `pilot_work/checks.py` → `pilot_work/checks.json`. v1 (cap stop) is kept as `PILOT_v1_capstop.md`.

**Next:** `run.py launch --stage dev`, then `frozen_b.py --set dev`, then the skeptic.

DECISION: PROCEED

<!-- done -->
