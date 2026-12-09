# RUNM_A: X2 Modal reads

Nov 30, 2026. Agent RUNMA, team RB. Runner `X2/run_x2.py`, raw reads in `X2/run/raw/`, log `X2/run/run.log`, counts
`X2/run/counts.json` (`X2/run_counts.py`).

**TLDR:** all 2,563 X2 items are read by oss20, oss120 and q36 at freeze A's settings (seeds 441/442, saved caps 4,096 and 6,144),
and every judge × site cell is complete (0 missing). Real Modal cost about **$11.19** (pilot $2.84, main $8.35), against FRZA's $12.40
estimate. Ledger: RBPIL $2.85, RBX2 $20.87. The pilot parse gate failed on SmallMath for all three judges, entirely from cap hits; RT M7
names that case and its fix, so nothing changed (see Pilot). No label was read and no accuracy was computed.

## Pilot (team RBPIL, 285 `x2_pilot` items, 09:38 to 09:55)

`analyze_a.py --pilot` (`freeze/out_pilot_a/pilot.json`, label-free):

| judge | cell | n | gut parse | reasoned parse | capped |
|---|---|---:|---:|---:|---:|
| oss20 | SE CHK-site | 100 | 1.00 | 0.97 | 0.03 |
| oss20 | SE HOL-site | 124 | 1.00 | 0.960 | 0.040 |
| oss20 | SmallMath | 61 | 1.00 | **0.51** | 0.49 |
| oss120 | SE CHK-site | 100 | 1.00 | 1.00 | 0 |
| oss120 | SE HOL-site | 124 | 1.00 | 1.00 | 0 |
| oss120 | SmallMath | 61 | 1.00 | **0.79** | 0.21 |
| q36 | SE CHK-site | 100 | 1.00 | 0.96 | 0.04 |
| q36 | SE HOL-site | 124 | 1.00 | 1.00 | 0 |
| q36 | SmallMath | 61 | 1.00 | **0.56** | 0.44 |

- **Gate:** `parse_gate_all_ge_95` is false, from SmallMath alone. In every cell, unparsed reads equal cap hits (82 of 82 unparsed
  pilot reads stopped at the saved cap), so there is no format failure.
- **Decision, logged in `DEVIATIONS.md`:** RT M7 names this case ("the 95% parse gate may fail") and its fix: saved caps, the saved
  truncation rule (forced margin), a "without truncated units" row and the oss20 L6 rule. So no prompt, cap or setting changed, no
  pilot row was reread, and `freeze/` is untouched. ANA should report SmallMath cap hits beside P1a.
- **L6 rule fired:** oss20 capped on 10 of 18 L6 pilot reads (55.6%, rule is over 25%), so oss20 L6 rows drop in the analysis. The
  oss20 L6 test items were still read (cents), so a sensitivity row is possible.

## Main run (team RBX2, all 2,563 items, 09:56 to 10:57)

| judge | gut rows (both orders) | reasoned rows | reasoned capped: SE CHK / SE HOL / SmallMath | forced rows | rsn2 rows (noise) |
|---|---:|---:|---|---:|---:|
| oss20 | 5,126 | 2,563 | 38 / 35 / 178 | 252 | 256 |
| oss120 | 5,126 | 2,563 | 0 / 0 / 100 | 100 | 256 |
| q36 | 5,126 | 2,563 | 34 / 6 / 164 | 204 | 256 |

- **Complete:** every judge × site cell has gut, swapped gut and reasoned rows for all its items (1,000 CHK-site, 1,233 HOL-site, 330
  SmallMath). No duplicate rows, no error rows. Every unparsed reasoned read got its forced margin. One oss20 HOL-site reasoned read is
  unparsed without a cap hit (the only format failure); it also has a forced margin.
- **SmallMath cap hits by level** (label-free, for ANA's truncation row): oss20 L3 7/55, L4 34/88, L5 67/93, L6 70/94; oss120 3/55,
  15/88, 48/93, 34/94; q36 6/55, 29/88, 66/93, 63/94. Overall 54% (oss20), 30% (oss120) and 50% (q36) of SmallMath reasoned reads hit
  the saved cap, so SmallMath's reasoned reads lean heavily on the forced margin.
- **Settings check:** the final pass (`X2/run/main_final.out`) reran all three judges and made 0 paid calls, so every row in
  `X2/run/raw/` comes from the frozen prompts and seeds.

## Failures

- **oss20, 09:59:** the main run's oss20 thread died on `JSONDecodeError` (most likely an empty HTTP 200 body from the Modal server), after 1,800 of
  5,126 gut rows. The kit treats a `ValueError` as a code error and never retries it. oss120 and q36 kept running. I resumed oss20 at
  10:06 in a second process with its own lock file (`run_x2.py main oss20`, writing only oss20 files). It finished at 10:31 with no
  failure. Rows are cached, so nothing was lost or read twice.
- **None** at the ledger, the Modal block or BRIEF46's $60 guard.

## Cost

| item | amount |
|---|---|
| Real Modal, pilot | **$2.84** (09:38 to 09:56; no other Modal user then) |
| Real Modal, main | **$8.35** (09:56 to 10:58) |
| Real Modal, total | **$11.19**, against FRZA's $12.40 estimate (cold starts included) |
| modalj ledger | RBPIL $2.853 of $6; RBX2 $20.868 of $24 (cap raised from $15, see `DEVIATIONS.md`) |
| BRIEF46 $60 window | $8.69 before RUNMA, $25.11 after (this includes RUNMB's reads from 10:28) |
| Claude work through `pi` | not metered |

- **How real cost is split:** RUNMB started reading X1 and X5 on the same three servers at 10:28. `X2/real_cost.py` takes the meter's
  per-minute container list at the GPU rate × 1.12 and splits each container-minute by the teams' ledger charges on that model in that
  minute. Idle minutes go to the last team to charge that model. The split sums to $16.50, against the meter's $16.42 over 09:37 to 10:57. Modal
  billing for the same window reads $15.35 (it lags the meter), so the real X2 cost may be about 7% lower.

## For ANA

- The real analysis can run on `X2/run` as is: the completeness check passes with 0 missing per cell.
- oss20 L6 is dropped by the frozen rule (pilot 55.6% capped).
- Report SmallMath cap-hit rates beside P1a, plus the "without truncated units" row (rule 7).

<!-- done -->
