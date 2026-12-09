# AUDIT: BRIEF46 contamination and frontier run

Nov 30, 2026. Agent AUD, team RB. **$0:** no model calls. Code and outputs in `audit_work/` (`alib.py`, `a0` to `a11`, each with a
`.txt` log).

**Grade: B.** Every number in `RESULTS.md` reproduces from the raw reads, labels and item files with my own code. The freeze held.
Labels were blind and hashed before any read. Each frozen analysis ran once, and every primary verdict is the one the frozen rules give,
stable across 6 bootstrap seed pairs. The grade is B, not A, because of the text. RESULTS.md overstates what X4 and X5 show, leaves the
plan-literal P1a FAILS out of its answer list, and has two small misstatements. There is also one run-level gap: `FOR_PAPER.md` was
never written. Five text fixes and that file would make this an A. None changes a number or a primary verdict.

TLDR: the fresh split is real on contest math and not shown on Stack Exchange. That part is solid. X4 "holds" only by a frozen gate
that dropped every Sonnet SmallMath item, and on the items both vendors kept it is not shown. X5 "passes" on pairs where reasoned
accuracy is 98% to 100%, so it says almost nothing about solution memory. The paper should say both plainly.

## 1. What I recomputed

- **Own code:** `alib.py` and `a1` to `a11` do not import `analyze_a.py`, `analyze_b.py` or the kit. I parse the raw jsonl myself:
  the gut margin comes from the sampled token's logprob with the rest of the mass on the other verdict, and the reasoned verdict is the
  last `VERDICT: A|B` in the oss final channel or after Qwen's `</think>`. Forced margins are joined by `src_key`. I wrote my own SE
  split rule from PROTOCOL_A, L2 logistic cut-offs in scipy, bagged cross-fitted gut, refit interval, T30 draws, paired X5 bootstrap,
  X1 item rebuild, ROUGE-L and diff-token scores, plant lifts, and a question-cluster bootstrap built from the documented scheme, so
  intervals can be matched draw for draw.
- **Parse check:** my parse equals the stored `v` and `margin` on all 7,689 X2 rows and all 4,920 X5 rows (0 mismatches).
- **Gold check:** SE gold, re-derived from the raw API pull keyed by site and answer id, agrees with `goldA` on 2,763 of 2,763 pairs,
  and the winner outscores the loser in all of them (`a9`). SmallMath and X5: `goldA` always points at the correct response. No wrong
  response's boxed answer equals the gold, and every mismatch on the correct side is formatting (`a10`).
- **Match:** 46 of 46 X2 rows, 13 of 13 X4 rows and 18 of 21 X5 rows agree on point and 95% bounds within 0.005. The other three X5 rows (tier 1,
  tier 2, L3) differ by 0.01 on a bound, because my logistic fit lands a little off sklearn's (at most 0.04 on a cut-off, q36 SE HOL 26.10 vs 26.14). X1 points match exactly. Its bootstrap
  bounds differ by up to 0.03, because I resample in a different item order (q36 r1d upper 90% 0.42 vs 0.39, both above 0.25).

| block | RESULTS.md figure | mine | file |
|---|---|---|---|
| P1a | +4.22 [+1.56, +6.66]; gpt-oss +3.96 [+0.66, +6.94]; p 0.001 | same; same; 0.001 | `a1` |
| P1a plan-literal, refit | +2.91 [−2.44, +8.44]; [−7.05, +15.63] | same; [−7.06, +15.63] | `a1` |
| P1b, gate | +1.18 [−1.36, +3.87]; +1.57 [−0.27, +3.29]; 800/655 | same | `a1` |
| X2 secondaries | every row of §3.1 and §4.1 (accuracies, length baseline, vote ratio, LOSO, account age, Aug 11, contest date, pairwise gut, routing, cap shares, noise floor, labels 92.2% and κ 0.76) | same | `a1` |
| X4 | +3.88 [+0.18, +7.42]; Terra +3.67; Sonnet +3.74; p 0.019 | same | `a2` |
| X4 secondaries | 148 exclusions (147 CHECK: 100 SmallMath, 47 SE), bridge +0.25 [−1.92, +2.42], Opus +8.61, tokens, no-thinking shares, post hoc +0.09, +1.92, +33.50 | same | `a2` |
| X5 | +0.20 [−2.70, +3.06], 90% lower −2.25; p 0.004 | +0.19, same bounds | `a3` |
| X5 secondaries | plan-literal −1.09, per judge, tiers, levels, confounds, 196 problems, q36 recalled −0.07 | same | `a3`, `a8` |
| X1 | gate 0.58/0.63/0.61; q36 0.60 vs 0.22, twins 0.29, r1d 0.18; plan-literal r1 0.83 to 0.85 | same points | `a4` |
| X3 plant | gate +12.0 at e1; r 1.00 and 1.11; e3 full 0.94 [0.70, 1.27] | same points; e3 [0.70, 1.28] | `a5` |
| Twin checkers | 92.0% full, 89.5% light | same (κ 0.40 full, 0.60 light) | `a6` |
| X0 | DiD +1.4 and +2.8, question origin −0.1, WPB −1.2 | same points, bounds within 0.3 | `a7` |
| Holm over four | 0.004, 0.012, 0.038, 1 | same | `a3` |
| Costs | Modal $26.9, proxy $25.65, ledgers | meter $120.63 − $93.69; proxy ledger $25.64; modalj ledgers match | `ledger/` |

- **Seeds** (`a11`, six seed pairs): no verdict flips. P1a lower +1.57 to +1.84. P1b gate lower −0.27 to −0.22. X4 lower +0.18 to
  +0.43. X5 90% lower −2.27 to −2.13.
- **Not recomputable from files:** "both checkers kept 4 invalid XSTest name swaps". Those units' checker results were cleared when the
  code rule was added, and the 4 rests on `X3/TWINS.md` alone.

## 2. Freeze, blinding, pilots

- **Hashes** (`a0`): all 37 checked and 7 recorded sha256 in `FREEZE_A.json`, and all 17 and 12 in `FREEZE_B.json`, match.
- **Order:** `analyze_a.py` last edited 09:21, its fake runs 09:23 to 09:32, `FREEZE_A.json` 09:33, first X2 read 09:41 and first X4
  read 09:39. `analyze_b.py` last edited 10:15, fake runs 10:16 to 10:22, `FREEZE_B.json` 10:17, first X5 and X1 read 10:28. FRTA's
  amendments sit inside the A freeze, and FRTB's inside the B freeze.
- **One run:** the real run was launched once, in ANA's first session (`out/ANA_crash1.jsonl`). The resumed session did not rerun it,
  and both scripts refuse a second run.
- **Blinding:** label batches and the QA sample carry only `uid` and `question`. Labels were finished by 08:31, an hour before the first
  read, and hashed. FRTA's X4 redraw used labels, not outcomes. X5's filters and the one hand exclusion came from generator samples,
  before any judge read. The X3 plant protocol was hashed at 08:24, before training (08:27) and serving (08:36).
- **Plant script:** `analyze_plant.py` was edited at 08:51:26, after its hash and first run (the bootstrap inf fix, disclosed). My
  recompute gives the same stop.
- **Pilots:** X2's parse gate failed on SmallMath only. All 82 unparsed pilot reads are cap hits, as RUNMA says, so proceeding under RT
  M7 is sound. The L6 rule fired as frozen (10 of 18). X5's pilot passed (lowest parse 0.988). X4's pilot used 30 cal items outside the
  700, and noise reads were never cache hits.
- **Freshness:** SE questions run from Jul 1 to Oct 31, 2026. One HOL-site pair (`u96cd3ab3993b`, a merged travel question, read but
  not in X4) has both answers from Feb 2026. That is negligible.
- **Folders:** no BRIEF46 agent wrote to `paper/`, `notebooks/`, `exports/` or `share/`. The Nov 30 edits under `../paper/v2/` belong to
  another team.

## 3. Deviations that bear on the verdicts

All of these are in `DEVIATIONS.md` and were written before the reads they affect.

- **FRTA bagged gut (P1a):** PLAN fixes the tuned gut at one 30-row cal fit. With that gut, P1a reads FAILS. The fixed cut-offs are
  degenerate on some cells (q36 SE HOL 26.1, so the gut almost always says B), so the bagged gut is the better estimator, and both
  label-free guts agree with HOLDS (cut 0 +5.64 [+2.65, +8.59], SWAVG +4.53 [+1.68, +7.30]). Still, it is an agent's change to a design
  BRIEF46 called binding, and RESULTS.md mentions it only in §3.1. The bagged gut is also worse than the raw gut on every cell (SE HOL
  62.4 vs 65.0), so "tuned" here costs accuracy.
- **X4 Sonnet gate:** the pilot showed it at 09:40. All 10 SmallMath pilot reads hit the 40-token cap, and INF had flagged the 20-token
  gate at freeze time. Main reads started anyway, with no deviation filed. That follows the freeze, but the result is a class-dependent
  exclusion the team saw coming. A label-free fix (a larger `max_tokens` or a stricter instruction) could have been filed before the
  main run.
- **X5 generator with thinking off:** the only way to get wrong answers, but those errors are easy to catch. Reasoned accuracy is 98.2%
  to 99.9% in every judge × arm, so memory has almost no room to raise the reasoned read on originals. 32% of problem arms also reuse
  one response across their two pairs.
- **X1 primary changed to r1d (FRTB):** sound, since twins keep the original's wording. Under the plan-literal r1, all three judges
  FAIL.
- **Spend:** the runners raised their own ledger caps (RBX2 $15 to $24, RBX5 $12 to $18, RBX1 $4 to $7). Real Modal spend stayed at
  $26.9 of the $60 window. Claude work through `pi` came to $92.91 metered plus about $6, against "about $50", and labels and agent
  time were not metered. Both are disclosed. Neither had Isaac's approval.

## 4. Text fixes for RESULTS.md

1. **X4 wording.** RESULTS recommends keeping "and for frontier judges from OpenAI and Anthropic". I would not. The verdict is HOLDS by
   the frozen rule, but three things argue against that sentence. On the 552 items both vendors kept, S is +1.92 [−1.76, +5.55]. The
   pooled CHECK gain is +1.38 [−1.21, +3.95], so the split comes from reasoning hurting on HOL (−2.50). Terra's split is all SmallMath
   (+12.0 there, −1.33 on SE CHECK, within SE +0.33). Suggested: "On frontier judges the split points the same way (+3.88 [+0.18,
   +7.42]) but rests on contest math and on gate exclusions; on matched items it is not shown." The bridge also cannot make Sonnet's
   read a gut: it tests Terra, while Sonnet's own read worked the problem in visible text on 148 items. Terra's logprob is exactly 0 on
   373 of 700 reads, so the equivalence is partly mechanical.
2. **X5 reading.** "Memory of the question does not drive the math gain" should be scoped: "on easy Nemotron errors, where reasoned
   accuracy is at ceiling". As run, X5 cannot detect path (b). It does bound path (a): gut drop on twins −0.49 [−3.32, +2.33].
3. **P1a answer line.** Add "(the plan-literal 30-row gut reads FAILS, +2.91 [−2.44, +8.44]; §3.1)" to the top bullet. Also add to the
   P1b bullet that the within-SE S interval stays below +4.35 on every seed (upper +3.70 to +3.87). Only the gate keeps it from reading
   FAILS, and the paper can state the bound.
4. **Checker sentence.** "Both rejected 42 of 42 deliberately broken twins" is wrong. Checker B alone kept 2 of 18 swapped twins, and
   the joint rule kept 0 of 42. Report κ beside agreement (0.40 full, 0.60 light), since both checkers keep most twins.
5. **Opus row label.** In §4.2, "Within-SE S per vendor ... Opus +9.17" is S_dose (high − low effort) within SE, not a gut split.

**Run gap:** BRIEF46 items 6 and 7 ask for `FOR_PAPER.md` (the "not previously sent to our judges" wording fix, and the "two
independent model checkers" text with 5 examples). No such file exists. `X3/examples.md` has the 5 pairs.

## 5. Scores by direction (audit soundness, 1 to 5)

| direction | score | one line |
|---|---:|---|
| X0 saved audit | 4 | Reproduces, and correctly reports X0.3 as uninformative, but it is descriptive and bounds only the checkable side. |
| X1 recall check | 3 | Reproduces. Valid gate, but the primary statistic was rebuilt pre-read and 2 of 3 judges are MOOT. |
| X2 P1a pooled split | 4 | Reproduces exactly and is stable on seeds and across 3 of 4 guts. The main limit is that SmallMath carries it. |
| X2 P1b within SE | 4 | Correct UNRESOLVED. The most informative result here: vote gold registers no reasoning gain on fresh SE. |
| X3 twins and plant | 4 | The stop reproduces from the served margins (r ≈ 1 at every dose). A clean negative, though $82 of twins went unused. |
| X4 frontier | 2 | Numbers are right and the frozen verdict stands, but it rests on a class-dependent gate seen in the pilot. Not shown on matched items. |
| X5 math twins | 2 | Numbers are right, but at a 98% to 100% reasoned ceiling the PASS is close to built in. It does not test path (b). |

## Files

`audit_work/`: `alib.py` (helpers), `a0_hashes` (freeze and timeline), `a1_x2`, `a2_x4`, `a3_x5` (with Holm), `a4_x1`, `a5_x3plant`,
`a6_twins`, `a7_x0`, `a8_misc` (recall subset, XSTest, neutral generators, label blinding, completeness), `a9_segold`, `a10_smgold`,
`a11_seeds`, each `.py` with its `.txt`; frames `x2_mine.parquet`, `x4_mine.parquet`, `x5_mine.parquet`.

<!-- done -->
