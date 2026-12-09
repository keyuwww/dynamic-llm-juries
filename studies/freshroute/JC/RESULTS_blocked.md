# RESULTS: Jev as the question classifier (BRIEF45), BLOCKED

Nov 30, 2026. Agent JRUN, team FR. **No result yet.** The run stopped halfway because the OpenRouter key hit its own $10.00 lifetime
limit. No routing, kappa or dollar number exists, and none is estimated here. The frozen analysis was not run, so its one run is
still unused.

**TLDR:** the pilot passed and the client works through OpenRouter. Choice labels are cached for 3,778 of 7,908 questions, Noul for 40.
Finishing needs about $0.33 more on the key (about $0.40 at the ledger rate). Raise the key limit to $11 and run `JC/run_work/resume.sh`.

## What blocked it

- **Key limit, not our cap:** every call since 06:27 returns `403 Key limit exceeded (total limit) ... $10.01 of $10.00 used; does not
  reset`. A free `GET /api/v1/key` shows usage $10.005 against limit $10, with $0.116 used today (this run). The other $9.89 was
  spent before this run.
- **Our ledger is fine:** `openrouter / JCRUN` $0.138 of the $2 cap (3,834 charged calls at $0.05 per 1M).
- Nothing was done to get around the limit (no other key, no other route).

## Done so far

| step | status |
|---|---|
| Freeze check | **pass** before any real call: 122 files, `mismatched: []`, `real_jev_outputs_now: []` (`run_work/freeze_check_before.json`). After: still `mismatched: []`; only `run_jev_classify.py` changed, the expected deviation |
| OpenRouter client | `--via openrouter` added, ledger check and charge around every call, served snapshot pinned. Wiretest PASS, analysis self-tests still PASS. Diff: `run_work/client_openrouter.diff`. Logged in `DEVIATIONS.md` |
| Pilot, 40 dev questions | **pass** (below) |
| Full run | stopped by the key limit: Choice 3,778 of 7,908, Noul 40 of 7,908 |
| Retest, paraphrase, analysis, hand check | not started |

## Pilot checks (PROTOCOL section 5.2, `run_work/pilot.json`)

| check | Choice | Noul | bar |
|---|---|---|---|
| answered | 40 of 40 | 40 of 40 | 40 of 40 |
| probabilities sum to 1 ± 0.01 | yes | n/a | yes |
| `p_check` in [0, 1] | n/a | yes | yes |
| served model | `typesafe/jev-1.13-20260917` | same | `jev-1.13.0` (deviation, see below) |
| latency p50 / p95 | 0.16 s / 0.25 s | 0.14 s / 0.23 s | |
| input tokens per call | 733 | 582 | |
| projected full cost | $0.52 at $0.05 per 1M | | under $1 |

Pilot labels: 29 REASONING, 7 MIXED, 4 HOLISTIC. `p_check` spans 0.06 to 0.99. Not degenerate, but 40 questions say nothing about routing.

**One pilot fix:** the first pilot attempt crashed on a torn read of `ledger/totals.json` (`tools/ledger.py` reads without its lock).
The client now serializes its ledger calls and retries the read. 16 calls were charged but not cached and were rerun (about $0.0006).

## Partial run, mechanics only (no outcome data was read)

From `run_work/partial_status.txt`, Choice answers only:

- **Coverage:** 3,206 of 6,684 checkroute questions, 572 of 1,224 fresh. Spread across the whole question file (order is by hash), so
  not one benchmark block. Zero duplicates, one served snapshot throughout.
- **Labels:** REASONING 75.3%, HOLISTIC 17.0%, MIXED 7.7%. Descriptive only; no label has been joined to reads, gold or Claude labels.
- **Speed and size:** latency p50 0.14 s, p95 0.18 s; 721 input tokens per Choice call.
- **Real price:** OpenRouter billed $0.1158 for 2.745M input tokens today, **$0.042 per 1M**, the protocol's frozen price. The ledger's
  $0.05 rate overstates spend by 19%.

## Deviation in force

Jev runs as `jev-1.13` on OpenRouter, served as `typesafe/jev-1.13-20260917`, not `jev-1.13.0` direct. Same request body, state,
instructions, criteria and parsing. Whether the two are the same weights is unknown. `DEVIATIONS.md` has the details.

## Open protocol item

**Training data (section 4.7):** whether jev-1.13 saw any of the 20 benchmarks is **unknown**. Nothing in the repo says, and no
answer from Keyu or TypeSafe was available to this run.

## To finish

1. Raise the OpenRouter key's limit (about $0.35 needed: Choice 4,130 calls, Noul 7,868, retest 400, paraphrase 200, about 7.9M
   input tokens). $11 gives margin.
2. `bash overturn/freshroute/JC/run_work/resume.sh` from `interp_oct17/` (cached answers are skipped; a 403 now stops at once).
3. Check `run_work/full.json` shows 7,908 answered for both classifiers, then run once:
   `../.venv/bin/python -W ignore overturn/freshroute/JC/code/analyze.py --model typesafe/jev-1.13-20260917`.
4. Hand check, then rewrite this file with the frozen tables. `AUDIT.md` and `SUMMARY.md` written against this version should be
   redone after that.

<!-- done -->
