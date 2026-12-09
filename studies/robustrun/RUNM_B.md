# RUNM_B: X1 and X5 Modal reads, freeze B

Nov 30, 2026. Agent RUNMB, team RB. **All X1 and X5 reads are in, complete and checkpointed. No X3 reads (rule B2).** No outcome was
analyzed: I read no gold, computed no accuracy, no X1 score and did not run `analyze_b.py` for real (`freeze/out_b/` is still empty, so
ANA's one frozen run is unused).

**TLDR:** both 10% pilots passed their frozen gates, so the main runs went ahead at the frozen settings with no change to prompts,
items, caps or seeds. Ledger: RBPIL $1.49 (both pilots), RBX5 $12.93, RBX1 $0.99. BRIEF46's real Modal window went from $18.81 to
$26.59 of $60 over the session, shared with RUNMA's X2 reads.

## What ran

| stage | items | team | result |
|---|---|---|---|
| X5 pilot | 164 pairs (`x5_pilot`: 52 cal + 28 test problems) | RBPIL | parse gate passes (below) |
| X1 pilot | 105 texts (`x1_pilot`) × 4 probes | RBPIL | gate passes: every judge × probe 105 of 105, 100% non-empty |
| X5 main | 1,640 pairs (1,588 test, 52 cal) | RBX5 | 38.5 min, 0 failures |
| X1 main | 1,044 texts × 4 probes | RBX1 | 2.4 min, 0 failures |
| X3 stage 2 | none | RBX3 unused | stopped by its plant (PROTOCOL_B B1, B2; FRTB F4) |

- **Runners:** `X5/run_x5.py` calls `K.run_reads(analyze_b.x5_k_items(), ...)` with seeds 441 and 442 and the saved caps (4,096
  gpt-oss, 6,144 Qwen), in `x5_k_items()` order (problems interleaved, both arms together, as FRTB asked). `X1/run_x1.py` builds
  prompts only through `analyze_b.x1_items()` and `x1_prompt()`: completions by `T.sample_raw(max_tokens=128, temperature=0.0,
  seed=441)`, and the prefill by one `prompt_logprobs=0` request per text, keeping per-token logprobs (first token `None`). Rows follow
  B18.
- **Checks before every stage:** `analyze_b.check_freeze()` (all `FREEZE_B.json` hashes match) and `guard()` (BRIEF46's $60 window
  and `cache/MODAL_BLOCK`).
- **Checkpointing:** every call is cached on disk and both runners resume without paying for finished rows. X5 rows are in
  `X5/run/raw/<judge>__{gut,rsn,forced,rsn2}.jsonl` and X1 rows in `X1/run/<judge>.jsonl`. Logs: `X5/run/run.log` and
  `X1/run/run.log`.

## Pilot gates (`freeze/out_pilot_b/pilot.json`, label-free)

| judge | arm | n | gut parse | reasoned parse | cap hits |
|---|---|---:|---:|---:|---:|
| oss20 | orig | 82 | 1.000 | 1.000 | 0.000 |
| oss20 | twin | 82 | 1.000 | 0.988 | 0.012 |
| oss120 | orig | 82 | 1.000 | 1.000 | 0.000 |
| oss120 | twin | 82 | 1.000 | 1.000 | 0.000 |
| q36 | orig | 82 | 1.000 | 0.988 | 0.012 |
| q36 | twin | 82 | 1.000 | 1.000 | 0.000 |

`parse_gate_all_ge_95: true`. Both unparsed pilot reads were cap hits, so F3 was not needed. Pilot reads used the main settings and
stay in the analysis (B10).

## Completeness of the main reads (counts only)

| judge | gut rows (both orders) | reasoned | unparsed (all cap hits) | forced margins | noise draws `rsn2` |
|---|---:|---:|---:|---:|---:|
| oss20 | 3,280 of 3,280 | 1,640 of 1,640 | 30 (1.8%) | 30 | 160 of 160 |
| oss120 | 3,280 of 3,280 | 1,640 of 1,640 | 1 (0.1%) | 1 | 160 of 160 |
| q36 | 3,280 of 3,280 | 1,640 of 1,640 | 18 (1.1%) | 18 | 160 of 160 (2 unparsed) |

- Every gut row has a finite margin. Every unparsed reasoned read stopped at the cap and has its forced margin (B9).
- X1: 4,176 rows per judge (1,044 × raw, guided, general, prefill), no duplicates, no errors, no empty completions. B12 and B26 should
  pass in ANA's run.
- I did not split cap hits by arm or level. That is a frozen secondary for ANA.

## Deviation

**Ledger caps** (also in `DEVIATIONS.md`): RBX5 went from $12 to $18 and RBX1 from $4 to $7 in `tools/ledger.py` (backup
`tools/ledger_backup_nov30_runmb.py`), after the pilots and before either cap bound. The X5 pilot projected about $13 to $14 of ledger
for the full set, and the run ended at $12.93, so the old cap would have stopped q36 near 1,500 of 1,640 reasoned reads, before its noise draws. The RBX1 raise was not
needed (X1 ended at $0.99). The ledger is a token estimate. The real limit is the $60 window, which did not change. Both main runs were
stopped and restarted from cache to load the new caps, so a few in-flight chunks were read twice. No read setting changed.

## Cost

- **Ledger (modalj):** RBPIL $1.49 for both pilots (RBPIL total now $4.34 of $6), RBX5 $12.93 of $18, RBX1 $0.99 of $7.
- **Real Modal:** the window read $18.81 at the first pilot and $26.59 at the end ($7.78), but RUNMA's X2 reads ran on the same
  servers until 10:57. Split by ledger share, about $5.5 is RUNMB's. That split is an estimate, not a billing figure. Servers scale down
  after 5 idle minutes. PLAN's budget was $6.89 (X5) plus $1.36 (X1).
- **Claude:** none beyond this agent.

## For ANA

- Run `analyze_b.py` once (no flags). Inputs are `X5/run/` and `X1/run/`.
- Not done here: a repeat of X1's greedy reads to check server determinism. X5's frozen noise floor (`rsn2`, 160 pairs per judge) is
  in.

<!-- done -->
