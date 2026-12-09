# FRTA: red team of freeze A, five fixes made before any read

Nov 30, 2026. Agent FRTA, team RB. **$0:** no model calls. No X2 or X4 judge read exists (`X2/run/` and `X4/` are empty).
I read labels only for class counts and list checks. They are blind and question-only, and no outcome exists yet.

**TLDR:** no leakage found, and every bar matches PLAN. Two design faults would have misled us, and I fixed both before any read.
First, the primary tuned gut rested on one draw of 30 cal labels. That draw moves S by about as much as the bootstrap SE, and nothing
in the interval carried it. Second, X4's site-class draw left only 173 HOL rows of 700 under the real labels, against PLAN's 300.
I also made three smaller fixes: hashed labels, a completeness check, and a label-free pilot mode. Everything is re-hashed in
`FREEZE_A.json` and the fake data reruns clean. **RUNP and RUNMA can start on the new lists.**

## Must-fix items, all done

| # | what breaks | fix | where |
|---|---|---|---|
| 1 | **Cut-off noise sets the verdict.** Tuned gut = `K.fit_thr` on 30 cal rows per judge × cell, and the bootstrap holds those cut-offs fixed. In FRZA's fake data, the planted null read P1a HOLDS 5 of 12 times and P1b 6 of 12. In my reruns, the fixed-cut-off estimate has an SD of 3.9 to 4.4 points across replicates. One gatefail run passed the P1b gold gate on a planted SE CHECK gain of 0 (fixed estimate +5.25 [+1.79, +8.46]). FRZA's refit interval does not fix this. It is wide (±8 to ±10) and shifted, because bootstrap duplicates make the refit cut-offs worse than the real ones | **Bagged, cross-fitted tuned gut** (`tune_bag`). Per judge × cell there are 200 draws of 30 labelled rows (cal, test or reserve), with the same uids for every judge. `K.fit_thr` is fit on each draw. A test row is scored only by the draws that leave it out, so its own label never sets its cut-off. It is still `K.fit_thr` on 30 labels per cell. The estimand is the expected gain over a 30-label tuned gut, not the gain over one lucky or unlucky draw. The interval, bars and gate are PLAN's. The plan-literal fixed-cut-off verdict and its refit interval are printed beside the primary as `plan_fixed_cutoffs` | `analyze_a.py` `tune`, `tune_bag`, the P1a/P1b block; PROTOCOL_A §6 A1 |
| 2 | **X4 underpowered on HOL.** The site-class draw gives 527 CHECK and 173 HOL rows under the real labels. PLAN's X4 power (SE 2.88, 86% at +8.7) assumes 400/300 (`power_p.txt` §3). Opus had only 59 HOL of 300 | **X4 SE drawn by label class:** 300 CHECK and 300 HOL, lowest `hrank` within the read set, philosophy at most 60. Opus gets 120 + 120 (philosophy at most 24). `analyze_a.py` asserts that the classes match, that every X4 item is X2 test, and that the X4 pilot is SE cal (all 0 violations on the real labels) | `build_lists_a.py`, `items_a.csv`; PROTOCOL_A §2, §6 A4 |
| 3 | **Position lean confounded with class in X4.** X4's untuned cut-0 guts carry any A/B lean. goldA was 0.50 CHECK vs 0.44 HOL, and 0.58 vs 0.37 on Opus's SE items. At a 10-point lean difference between gut and reasoned reads, that biases S by about 1 point and Opus's S_dose by about 3 | **Each X4 and Opus SE class is now half goldA 1 and half goldA 0.** Pooled X4 CHECK is 0.485 because of DSM's SmallMath 100 | `build_lists_a.py` `half()` |
| 4 | **X4 pilot touched X2 test items.** 9 of its 20 SE items were X2 test | **X4 pilot SE items are now the 10 lowest-`hrank` non-X4 items per label class, which sit inside SE cal.** Asserted | same |
| 5 | **Labels were not hashed.** They are the analysis input that sets class, cal and test, and they could have been edited after the reads | **`X2/labels/B*.jsonl` and `QA.jsonl` are now in `FREEZE_A.json`, and `check_freeze` checks them** | `hash_a.py` |
| 6 | **The pilot gate and L6 rule only existed inside the one-shot real run.** RUNMA had no frozen way to apply them | **`analyze_a.py --pilot`:** label-free, writes `freeze/out_pilot_a/pilot.json`, and does not use up the real run. If a pilot fix changes a setting, the affected judge's pilot rows are moved out and reread | `pilot_only`; PROTOCOL_A rule 9, §4 |
| 7 | **Silent missing reads.** `K.pairs` skips any item that lacks a read, so a stopped run would be analyzed as if complete | **The real run exits before writing results if any judge × site cell misses over 1%** (oss20 L6 exempt when the L6 rule fires). Tested on fake frames | `completeness` |
| 8 | **`--rerun-logged` allowed a second real run** | **Removed** | `__main__` |

No bar, gate threshold or stop rule changed. P1a, P1b, X4, the bridge, L6, parse ≥ 95% and the Opus statement match PLAN §5
word for word (checked line by line against `analyze_a.py`).

## Fake data after the fixes

`freeze/fake_reps_a.py`, 12 effect, 12 null and 6 gatefail replicates (`out_fake_a/reps_frta.jsonl`), plus one run per scenario on
the final lists (`out_fake_a/<scenario>.log`).

| scenario | stat | planted | bagged primary: mean (SD) | fixed cut-offs: mean (SD) | bagged 95% CI covers planted |
|---|---|---:|---:|---:|---:|
| effect | P1a | +8.07 | +7.55 (1.52) | +8.12 (4.03) | 12/12 |
| effect | P1b | +6.00 | +5.31 (1.61) | +7.16 (4.23) | 12/12 |
| null | P1a | 0 | −0.52 (1.82) | −0.16 (3.89) | 11/12 |
| null | P1b | 0 | −0.55 (1.58) | +0.92 (4.38) | 12/12 |
| gatefail | P1a | +4.09 | +3.66 (2.41) | +4.22 (6.46) | 5/6 |
| gatefail | P1b | 0 | −0.59 (2.63) | +1.09 (7.86) | 5/6 |

- **Verdicts:**
  - **Null:** the bagged primary read HOLDS 0 of 24 times. The fixed cut-offs read P1b HOLDS 2 of 12.
  - **Effect:** P1a HOLDS 12 of 12 and P1b HOLDS 10 of 12 (fixed cut-offs: 10 and 8).
- **Bias:** about −0.6 points, in the conservative direction for HOLDS, and under 2 SE over 30 replicates.
- **X4 on the label-class lists** (replicates ran before the goldA halving, which changes no code path): 400/300 rows per vendor. Pooled S was +9.02 against a truth of 9 (SD 3.1), and the CI covered the
  truth 12/12 (effect) and 11/12 (null). Opus S_dose covered its truth 11/12 (effect) and 10/12 (null), with SD about 9, so it stays a
  ceiling description.

## Checked and clean

- **Labels are blind.** The batches carry only uid and question. In all 22 label sessions, the tool calls read only batches, the
  rubric and the plan files, never `se_items.parquet` or a response.
- **A/B order** is its own hash (`ab:` + uid), separate from `hrank` (`rank:` + uid). goldA is 0.49 to 0.52 by read cell.
- **Prompts** depend only on format. The kit's `subset` and `type` never enter a prompt, and `label` is used only for scoring.
- **SE answer text** carries few vote cues, and they are balanced between winners and losers: "upvote" 0.1% vs 0.0%, "accepted"
  1.2% vs 1.0%, references to other answers 1.1% vs 1.4%, @mentions 3.5% vs 3.9%.
- **Real-label split:**
  - SE test: 800 CHECK and 655 HOL (philosophy 20.0%). Cal: 30 + 30.
  - Reserve: 675 CHECK and 43 HOL. Both P1b gates on item count clear 300.

## Still open (not fixed, stated so nobody is surprised)

- **A1 is an estimator change.** It keeps PLAN's words ("`K.fit_thr` on 30 cal rows") in spirit, not in letter, because test rows'
  labels now set other rows' cut-offs. The fixed-cut-off verdict is printed beside it. If Isaac wants the plan-literal version
  primary, he should say so before the reads. I would not: in the fake data it misreads a null as a holding split 1 time in 6.
- **The X2 pilot reads 168 test items.** That is unavoidable for a 10% pilot with L6 test items. It reports no gold. The reread rule
  covers any fix.
- **X2 test goldA:** 0.52 CHECK vs 0.47 HOL. The reasoned read's position lean is not absorbed by the tuned gut, so that bias is about
  0.1 times the lean (under 1 point at a 10-point lean). Fixing it would mean dropping test items, so I left it.
- **Length:** the winner is longer on 59% of HOL-site pairs and 54% of CHK-site pairs. The length-only and length-matched
  secondaries are already frozen.
- **For FRZB and FRTB:** X5 uses the same 30-label tuned gut. Use `tune_bag` there too, or X5's −4 bar inherits the same noise.
- **Saved +8.7 bars:** the P1a and P1b fail bars come from a fixed-cut-off analysis. Its expectation equals the bagged estimand, so
  the comparison stands, but the saved +8.7 itself carries about 1 to 2 points of cut-off luck.

## What I would bet

- **P1a HOLDS.** The SmallMath reasoning gain is large and the bagged SE is about 1.5 to 2.
- **P1b's gold gate passes.**
- **P1b S lands near +3 to +6.** That is about even between HOLDS and UNRESOLVED. A clean FAILS is the least likely outcome.
- **X4:** pooled S positive, but HOLDS is only somewhat more likely than NOT SHOWN. Sonnet's point is the one most likely to sink a
  per-vendor positivity condition.

## Files

- **Changed:** `analyze_a.py`, `build_lists_a.py`, `items_a.csv`, `items_a_build.json`, `PROTOCOL_A.md` (§2 rows, rules 6, 9 and
  23, §4, §5 and a new §6), `hash_a.py`, `fake_reps_a.py`, `FREEZE_A.json`, and a pointer note in `FREEZE_A.md`. Earlier versions
  are in `freeze/work/before_frta/`.
- **New hashes:**
  - `analyze_a.py`: `2dc693d2db2645ff8eb62a4930e7cba9a96485215ebd55abbaca05d4c0729fcc`
  - `items_a.csv`: `14c43d4762484f41640fde64aaaad5dc78f7e8d5a7a4c651009b99d81f8b7eaf`
  - `PROTOCOL_A.md`: `84763fcff94645f317e74ccb599c92e267905b61117c33a84086e14a9dc10a43`
  - X4 list: `0aa872b5…`, Opus list: `6f77d439…`, X4 pilot list: `ec5bb1e0…`
- **Unchanged:** the X2 read set, X2 pilot and X2 noise lists (same hashes).

<!-- done -->
