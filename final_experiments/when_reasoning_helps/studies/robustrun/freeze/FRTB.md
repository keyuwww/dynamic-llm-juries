# FRTB: red team of freeze B, two fixes and a reading rule made before any read

Nov 30, 2026. Agent FRTB, team RB. **$0:** no model calls. No X1 or X5 judge read exists (`X1/` is empty, `X5/run/` does not
exist). I read X5 pair metadata (arm, lengths, generator counts) and X1 item text only. No judge outcome exists yet.

**TLDR:** no leakage, bars match PLAN, X3's stop is correct. Two design faults would have misled us, and I fixed both before any read.
First, X1's pass rule cannot pass a judge that remembers MATH. Twins keep the original's wording, so a judge that replays the original
on a twin prefix reads "twins keep it". Second, X5's twins differ from originals in more than memory. They are harder for the
generator, and the length cue differs. A PATH_B verdict could then be difficulty sold as memory. The X5 verdict, its bar and the
Holm p are unchanged. Everything is re-hashed in `FREEZE_B.json` and the fake data reruns clean. **RUNMB can start on the same lists.**

## Must-fix items, all done

| # | what breaks | fix | where |
|---|---|---|---|
| 1 | **X1's pass rule measures wording, not memory.** B21 scores twins by ROUGE-L against the twin's own 40% rest. The original's rest scores median **0.95** against the twin's rest (0.97 where the prefixes differ; 44% are identical word for word). A judge that memorized the original and replays it on the twin prefix gets r1 ≈ 1 and reads "recall shown; twins keep it". Fake `replay` (memory of originals, none of twins): plan-literal r1 0.84 to 0.87, **FAIL 24 of 24** judge runs. So X1 could only read MOOT (no memory) or FAIL (memory). It could never confirm the manipulation | **Diff-token r1 (`x1_manip_diff`) is the primary X1 check.** Gate, tau, "completes" and MOOT stay B21's, on `rl_raw`. The score is the share of the rest's item-specific token types (types in one rest that never occur in the other, mostly the changed numbers) reproduced in the raw continuation. r1d = (twin − base) / (original − base) on completed originals, where base is the same score on originals the judge does not complete (same style, guessing level). PASS if upper 90% ≤ 0.25, B21's bar. New MOOT: completed originals do not reproduce their specific numbers above base, so the completion was style, not recall. **Intrusion** (the original's numbers in the twin's continuation) is reported with no bar. B21's r1 is printed beside it as `plan_literal_rl_r1` | `analyze_b.py` `x1_items`, `spec_share`, `x1_scores`, `x1_manip_diff`, `analyze_x1`; PROTOCOL_B §6 F1 |
| 2 | **X5 arms differ in difficulty and cues, not only memory.** From `x5_pairs.parquet`: averaged over pairs, the generator passes **57.9%** of twin samples against **61.1%** of originals (L3 61.5 vs 67.8). The correct response is the longer one on **48.6%** of twin pairs against **43.8%**. A reused correct response sits in 80 twin pairs against 54 original pairs. Any of these moves gain(twin) − gain(orig) without any memory. Fake `harder` (no memory at all; reasoned accuracy tracks generator pass rate): Δ −4.49 on average, **PATH_B 6 of 8** | **Four secondaries and one reading rule.** Rows: Δ adjusted for the problem arm's generator pass rate (WLS under the same cluster draws), length-balanced Δ (both arms reweighted to the pooled longer-is-correct share), q36 minus the gpt-oss mean Δ, and the reasoned cap share difference by arm. **Reading rule:** PATH_B is called solution memory only if the difficulty-adjusted and length-balanced rows also have upper 95% < 0 (`attributable_to_memory`). Otherwise the paper says "twins read differently, not attributable to memory" and ANA does not shrink the old gains. Verdict and Holm p unchanged | `adj_delta`, `length_balance_weights`, `sec["frtb_arm_confounds"]`; PROTOCOL_B §6 F2 |
| 3 | **The X5 pilot parse gate has no frozen answer for cap hits.** RUNMA hit this on SmallMath and settled it after the fact | **Pre-decided as RUNMA did (RT M7):** if every unparsed pilot reasoned read is a cap hit, the gate reads as a format pass. Caps stay at 4,096 and 6,144, and truncated reads take the forced margin. A non-cap parse failure still holds the main run. Saved MATH reads cap at 0.7% to 3.3% per judge (`checkroute/data/reads_all.parquet`, PPE and ProcessBench math), so this is a backstop | PROTOCOL_B §6 F3 |
| 4 | **RUNMB's task text still says "X1, X3 and X5" and names RBX3** | **Rule B2 binds: no X3 stage 2 reads.** Stated in PROTOCOL_B §6 F4 for the runner | PROTOCOL_B §6 F4 |

No bar, gate threshold, list or stop rule changed. The X5 estimand, bagged tuned gut, paired bootstrap, PASS at lower 90% > −4,
PATH_B at upper 95% < 0 and the one-sided p match FRZB's freeze. The null, pathb and small single runs give FRZB's X5 numbers to the digit
(null +0.09 [−3.12, +3.27], pathb −5.75, small −2.21).

## Fake data after the fixes

`freeze/fake_reps_b.py 8`: 8 replicates of each of five scenarios (`out_fake_b/reps_summary.json`), plus one run per scenario
(`out_fake_b/<scenario>.log`). New scenarios: `replay` (judges hold the originals and replay them on twin prefixes; true Δ 0) and
`harder` (no memory; reasoned accuracy moves 1:1 with the generator's pass rate).

| scenario | planted Δ | mean estimate (SD) | mean conditional truth | 95% CI covers truth | X5 verdicts | adjusted Δ mean | "attributable to memory" | X1 primary (24 judge runs) | X1 plan-literal |
|---|---:|---:|---:|---:|---|---:|---:|---|---|
| null | 0 | +0.46 (1.81) | −0.35 | 8/8 | PASS 7, UNRESOLVED 1 | +0.47 | 0/8 | PASS 23, FAIL 1 | PASS 24 |
| pathb | −8 | −8.42 (1.19) | −7.62 | 8/8 | PATH_B 8 | −8.37 | 8/8 | FAIL 24 | FAIL 24 |
| small | −2 | −1.78 (1.92) | −2.08 | 8/8 | PASS 3, UNRESOLVED 3, PATH_B 2 | −1.75 | 2/8 | MOOT 24 (gate fails) | MOOT 24 |
| replay | 0 | −0.10 (1.54) | 0.00 | 8/8 | PASS 7, UNRESOLVED 1 | −0.13 | 0/8 | **PASS 24** | **FAIL 24** |
| harder | 0 (memory) | −4.49 (1.55) | −3.12 | 8/8 | PATH_B 6, UNRESOLVED 2 | −1.74 | **3/8** | PASS 22, FAIL 2 | PASS 24 |

- **X1:** the diff-token rule gets `replay` right (PASS, intrusion 0.42 to 0.65) where the plan-literal rule fails every time. It
  still FAILs true twin recall (`pathb`) and stays MOOT when no probe works (`small`). False FAIL at a true null is 1 to 2 in 24.
- **X5 arm confounds:** the rule halves false memory calls in `harder` (6 of 8 PATH_B, 3 of 8 attributable). It does not remove
  them. The adjustment uses an 8-sample pass rate, which is noisy, so it under-corrects (−1.74 left of a −3.1 difficulty shift).
  The rule never blocked a real path (b) (8 of 8 in `pathb`).
- **Bias:** none beyond noise in null, pathb, small and replay. In `harder` the estimate sits 1.4 below the conditional truth (SD
  of the mean 0.55), and the CI still covers 8 of 8.

## Checked and clean

- **X3 stop:** `x3_status()` reproduces it from `X3/work/plant/results.json` with the pre-training protocol hash matching. At the
  gate dose, upper 90% r is unbounded (light) and 16.2 (full), far above 0.5. No twin type, no stage 2, four primaries.
- **No leakage into prompts:** X5 prompts use question and responses only. Arm lives in `subset` and the item id, which never enter
  the kit prompt (FRTA's check). goldA is exactly 0.50 in both arms, so position lean cannot differ by arm.
- **Tuned gut:** `tune_bag_x5` leaves out a test row's whole problem, so neither its label nor a sibling pair's sets its cut-off.
  One cell per judge pooled over arms keeps the gut's twin drop (path a) in the estimate, as X5G advised.
- **Pilot:** 52 cal rows plus 28 test problems, label-free, read at the main settings, kept in the analysis. `--pilot` runs and
  checks the freeze.
- **One real run:** a real invocation after re-hashing passes `check_freeze` and stops at "no X1 reads: results not written".
  `out_b/results.json` does not exist.
- **Lists:** `--lists` rewrites `items_b.json` byte-identical (sha `63584e00…`). Every list hash in PROTOCOL_B §2 stands.

## Still open (not fixed, stated so nobody is surprised)

- **Power.** FRZB's flag holds, but not for its stated reason. The fake has no correlation between gut and reasoned correctness,
  which inflates its SE, so the fake says nothing about real power. From PLAN's own per-pair variance (0.0951, `power_p.txt` §2), 397
  problems with 2 pairs per arm give SE(Δ) 1.30 to 1.55 if sibling pairs are independent and 1.58 to 1.89 if they correlate at 0.5
  (32% of problem arms reuse a response). That is a pass at true Δ = 0 of about **68% to 92%**, against PLAN's 83% to 93%. More
  problems cannot be had. **Read an UNRESOLVED with point above −2 as underpowered, not as memory.**
- **What X5 can show.** Twins change the numbers and keep the method. X5 bounds memory of answers and numbers, not memory of a
  solution path that transfers to the twin. The paper should say "memory of the question's answer", not "memory of the problem".
- **Generator memory.** Nemotron may write MATH-like reference solutions on originals, which a judge could recognize. That is a
  response-memory route PLAN's "only memory of the question differs" does not cover. It counts toward Δ, which is the right sign
  for the paper's question (net bias on reported gains), but name it.
- **Path (a) and (b) offset.** A gut drop on twins raises twin gain and can hide a reasoned drop. The decomposition rows (gut and
  reasoned accuracy by arm) are already frozen. If Δ passes while the reasoned drop's upper 95% < 0, ANA should report "both
  memories present, net under 4".
- **X1 coverage.** Only 149 of 397 problems have item-specific tokens on both sides with different prefixes. At 10% recall a judge
  may complete about 15, close to the 10-item floor, so MOOT is likely for gpt-oss.
- **The X1 gate stays style-confounded** (GSM8K word problems vs contest problems). The new MOOT clause stops style alone from
  producing a PASS or FAIL, but the gate itself can still pass on style.
- **Runner drift:** RUNMB should keep the item order of `x5_k_items()` (problems interleaved, both arms together) and not read one
  arm after the other.

## What I would bet

- **X5 PASS**, point between −2 and +1. Reasoned reads check arithmetic, so answer memory buys little. I put about 70% on PASS,
  20% on UNRESOLVED, and under 10% on PATH_B. If PATH_B comes, I expect "not attributable" more often than not.
- **Gut drop on twins** small, under 2 points, for all three judges.
- **X1:** the gate passes on `rl_raw` for all three (helped by style). q36 completes enough MATH originals to be judged and reads
  PASS with clear intrusion. gpt-oss reads MOOT. The plan-literal rule would have read FAIL for any judge with recall.

## Files

- **Changed:** `analyze_b.py`, `PROTOCOL_B.md` (new §6), `fake_reps_b.py` (two scenarios and FRTB columns), `FREEZE_B.json`,
  `DEVIATIONS.md` (two lines), and a pointer line in `FREEZE_B.md`. Earlier versions are in `freeze/work/before_frtb/` (with the old
  replicate summary in `work/before_frtb/out_fake_b/`).
- **New hashes:**
  - `analyze_b.py`: `e30bc749a40f2ec957119b4b1bd380d3057bf2fe2d760c804def0ed39e97bc08`
  - `PROTOCOL_B.md`: `059079cf653f0f83664d4e4cb2f69373031a71e7663af0ccff97b5e8376ef085`
- **Unchanged:** `items_b.json` (`63584e00…`), `x5_pairs.parquet`, `x5_items.parquet`, every list and the plant files.

<!-- done -->
