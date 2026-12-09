GRADE: B (Stage A). Stage B: not gradable, no DISC.md or CONF.md exists.

# AUDIT: BRIEF34, difficulty as a split and the reference ablation

Nov 24, 2026. Agent SAUD, team GX, $0. No Modal or Tinker call. All code in `overturn/gutaxes/audit_work/`, written from scratch: it does
not import `frozen_a.py`, `checkroute/analysis/frozen.py` or the kit, except one row-by-row check against `frame()`.

**Answer: every deciding number in `A/RESULTS.md` reproduces, and all three verdict lines are correct under the frozen bars.** Points match
to the second decimal. Intervals from my own bootstrap RNG land within 0.4 points of the team's. The freeze holds. Grade B, not A, for
three reasons: every labeller was pointed at `PROTOCOL.md` (hypotheses and PRED's bets) against PROTOCOL 2.3, the freeze came after the
labels existed, and the skeptic's five wording fixes are not yet in RESULTS.md. None of these changes a number or a verdict.

**Stage B never produced a result.** The pilot stopped at $0 (`B/PILOT.md`, `DECISION: KILL`) because the `GXB` ledger cap is still $14.
`B/DISC.md`, `B/CONF.md` and `B/raw/` do not exist, so HB1 and HB2 are untested. The synthesis must say Question 2 was not run, not that
it failed.

TLDR: Stage A is sound and its conclusion ("checkability beats difficulty at 30% saved") stands. Its headline sentence on A1 overreaches
and needs the LegalBench caveat in the first paragraph.

## 1. Stage A numbers, recomputed (`audit_work/a_main.py`, `a_validity.py`, `a_mech.py`, `a_perm.py`)

My tuned gut (logistic fit on `cal` rows per juror × `source:subset`) matches `frame()` on all 26,197 test rows (0 mismatches in either
`ok` column). Labels parsed with my own reader: 8,808 of 8,808 units, 0 missing test rows, 0 bad lines.

| claim in RESULTS.md | reported | recomputed | match |
|---|---|---|---|
| held-out rows, clusters, checkable, holistic | 13,967, 3,078, 11,504, 2,463 | same | yes |
| label mix EASY, MEDIUM, HARD | 37%, 49%, 14% | 37.3%, 49.0%, 13.7% | yes |
| **A1** HARD − EASY, checkable | −3.23 [−7.36, +0.99], p 0.94 | −3.23 [−7.68, +0.80], p 0.94 | yes |
| **A2a** CD@30 − ALWAYS-R | −1.12 [−1.67, −0.58] | −1.12 [−1.63, −0.58] | yes |
| **A2b** CD@30 − C@30 | +0.37 [+0.02, +0.71], p 0.019 | +0.37 [+0.03, +0.71], p 0.019 | yes |
| **A2c** D@30 − C@30 | −1.05 [−1.77, −0.29] | −1.05 [−1.81, −0.32] | yes |
| Holm over A1, A2b, A2c at 0.025 | nothing significant | nothing significant (0.019 > 0.0083) | yes |
| tokens saved, every router | 29.9 to 30.1% | 29.97 to 30.00% | yes |
| permutation 97.5th pct, A1, A2b, A2c | +4.29, +0.16, −1.88 | +4.37, +0.18, −1.90 (my 1,000 shuffles, own seed) | yes |
| versions: gold-balanced, gpt-oss, Qwen, without LegalBench, equal weight | all 20 cells in the table | all 20 identical to 0.01 | yes |
| shape, checkable EASY, MEDIUM, HARD gain | +12.5, +15.1, +9.8 | +12.5, +15.1, +9.8 | yes |
| share of gut errors fixed | 51%, 40%, 22% | 51.1%, 39.5%, 22.0% | yes |
| A1 per benchmark (FinanceBench, PPE, LegalBench, HealthBench, HelpSteer3) | +5.4, +6.9, −24.7, −7.3, −4.4 | +5.36, +6.86, −24.65, −7.33, −4.38 | yes |
| routers vs ALWAYS-R (C, CD, CF, CL, D, L, RANDOM, TUNED) | table in section 4 | all points identical | yes |
| CLAUDE-ROUTE on held-out | −0.52 at 12.9% | −0.52 [−0.84, −0.20] at 12.85% | yes |
| CD − CL, D − RANDOM, C − RANDOM | +0.39, +1.12, +2.18 | +0.39 [+0.06, +0.73], +1.12, +2.18 | yes |
| calls matched: CD − C, D − C | +0.46, −2.28 | +0.46, −2.28 | yes |
| D − C on LegalBench, FinanceBench | −4.9, −2.1 | −4.94 [−6.51, −3.44], −2.13 [−4.00, −0.28] | yes |
| FinanceBench, LegalBench tokens D sends to the gut | 42%, 31% | 41.6%, 31.2% | yes |
| **validity** dev, held-out, both | 0.27 [0.21, 0.34], 0.23 [0.17, 0.28], 0.25 [0.21, 0.29] | 0.274 [0.20, 0.34], 0.230 [0.17, 0.28], 0.252 [0.21, 0.29] | yes |
| validity per benchmark | PB 0.42, FB 0.25, BFF 0.25, PPE 0.20, BBEH 0.18, CMT 0.17 | 0.422, 0.252, 0.246, 0.201, 0.183, 0.166 | yes |
| BBEH with own examinee dropped | dev 0.27 | 0.274 [0.20, 0.34] | yes |
| my objective measures vs `objective.parquet` | | 3,404 items, max difference 0.0 | yes |
| QA agreement (881) | QWK 0.76 [0.72, 0.79], kappa 0.66, 80.0%, 99.7% within one | 0.759 [0.72, 0.79], 0.663, 80.0%, 99.7% | yes |
| Cramér's V vs checkability | 0.16 | 0.165 | yes |
| HOLISTIC HARD units | 19 of 1,384 | 19 of 1,384 | yes |
| mechanism: objective terciles vs rating, same 4,139 rows | −3.4 [−9.4, +2.4] vs +8.5 [2.5, 14.8] | −3.42 [−9.29, +2.42] vs +8.46 [2.55, 14.33] | yes |
| rating A1 by gold; objective gold-balanced | +18.8, −3.7; +0.5 | +18.79, −3.69; +0.49 | yes |
| LegalBench 4 vs 2 party pairs | +50.7 vs +47.5; 14% vs 88% EASY | same | yes |
| gut-margin terciles | −8.1, −6.8, 0.0 | −8.1, −6.8, 0.0 | yes |
| truncation; A1 without | 1.0% (3.2% HARD); −2.8 [−7.0, 1.4] | 0.99% (3.15%); −2.82 [−7.26, +1.27] | yes |
| dev: A1, A2a, A2b, A2c | −2.05, +0.34, +0.05, −0.96 | same points | yes |
| dev checkable gain by level | +7.1, +8.0, +4.8 | +7.1, +7.9, +4.8 | yes |
| dev and held-out gain | 6.0 vs 11.6 | 5.95 vs 11.56 | yes |

Skeptic claims I also checked, because synthesis will lean on them: without LegalBench A1 is +4.04 [−1.10, +9.11]; FinanceBench + PPE
alone +5.93 [+0.20, +11.72]; MEDIUM − EASY without LegalBench +4.31 [+1.40, +7.35]. Of the 6 orders for D on held-out, dev's
(HARD, MEDIUM, EASY) is the best at −2.53, and "EASY to the gut first" is −4.04. C's dev order is MIXED first, not HOLISTIC first, and is
also the best of its 6 (−1.48). I did not rerun the skeptic's cross-fit benchmark router (`re2.py`).

## 2. Verdict lines against the frozen bars (PROTOCOL 2.6)

| id | bar | status | correct? |
|---|---|---|---|
| A1 | fails if upper < +3.0 | upper +0.99, fails | yes. Pooled only: without LegalBench it is unresolved, not refuted |
| A2a | holds if lower ≥ −1.0; fails if upper < −1.0 | −1.67 < −1.0 < −0.58, unresolved | yes |
| A2b | holds if point ≥ +0.5 and Holm-significant | +0.37, not Holm, unresolved | yes |
| A2c | fails if upper < 0 | upper −0.29, fails | yes. Upper crosses 0 without LegalBench or HealthBench (skeptic item 3) |

HA1 NOT_CONFIRMED, HA2 UNRESOLVED and HA3 NOT_CONFIRMED follow from these rows.

## 3. Freeze and timeline

- **Hashes:** all 91 files in `A/FREEZE.json` match today, and `dev_order.json` matches `dev_order_sha256`. `B/FREEZE.json`: all 15 match.
- **Order (file times, Nov 24):** labels finished by 23:05:01; frozen code edited by 23:13; self-test 23:13:49; FREEZE 23:15:48; validity
  23:16:30; dev run 23:16:42 to 23:17:37; dev order hashed 23:19:19; held-out run 23:19:35 to 23:20:21. The ADIS transcript shows one
  held-out run.
- **Gap:** the difficulty labels are not in `A/FREEZE.json`. No label file changed after 23:05:01, before ADIS started (23:05:34). I
  hashed them now: combined sha256 `b4356906361f` over the 82 files, per file in `audit_work/a_extra.json`.
- **Disclosed deviations, confirmed:** FREEZE written after labels existed (PROTOCOL 2.9 wanted it first); FREEZE rewritten once after the
  `validity.py` crash fix. That crash happened after `validity.json` was written, so the file existed before the fix, but the fix touched
  only the hand-check excerpt and my recompute matches it.

## 4. Blinding (my scan: `audit_work/blind_scan_mine.py`, every tool call in every event of the 82 transcripts, 1,140 calls)

- **No labeller opened gold, verdicts, reads, items, units, objective measures or checkroute labels.** This agrees with ADIS's scan.
- **All 82 labellers read `PROTOCOL.md`,** because the driver's task said to. That file holds HA1 to HA3, PRED's bets ("HA3 fails"),
  benchmark names and the LegalBench 2 vs 4 contrast. PROTOCOL 2.3 forbids this. RESULTS.md reports it in section 8 but its check table
  still says blinding passed (0 of 82).
- **23 of 74 primary labellers read 1 to 3 lines of `labels/D001.jsonl` or `D001.md`** to copy the format. Another labeller's output,
  forbidden by 2.3; small exposure. One labeller (D057) grepped `A/code/validity.py` and `driver.py` for the output key (code only).
- **QA independence holds:** no Q labeller opened a D file. Q07 listed the folder once.
- **Labels look hand made:** every batch has at least 91% distinct `why` strings, no batch is more than 62% one level, and the Python the
  labellers wrote only prints items.
- **Does it bias the result?** Knowing HA1 would push toward HARD = more gain; A1 came out negative. Cramér's V with checkability is 0.16,
  so the ratings did not copy the checkability rubric. I see no route from this breach to the verdicts, but it is a real protocol breach.
- **Hand checks:** the 280 in `hand_check_reviewed.csv` were reviewed by ADIS, the analyst, not an independent reader. I read 28 more (2
  per benchmark, my own hash): 27 fit the rubric, 1 borderline (a BBEH multi-select rated HARD for ambiguity).

## 5. Must fix before synthesis (wording only; no number or bar changes)

1. **A1 headline.** "Reasoning's gain does not grow with difficulty" is pooled and LegalBench-driven. Lead with: pooled −3.2 [−7.4, +1.0];
   without LegalBench +4.0 [−1.1, +9.1], unresolved; FinanceBench + PPE +5.9 [+0.2, +11.7].
2. **Blinding row** in the check table: say that every labeller read `PROTOCOL.md` and 23 read D001 lines.
3. **"Benchmarks agreeing" column** counts benchmarks with a positive sign, not agreement with the pooled sign. For A1 (pooled negative),
   "2 of 5" means 2 positive; 3 of 5 share the pooled sign. Relabel the column.
4. **Apply the skeptic's points 2 to 4:** the HARD gain is capped by reasoning's own accuracy (tuned gut 55.7% vs 51.7% majority on
   checkable HARD); C wins mostly by sending low-gain benchmarks to the gut; A2b's +0.37 is not item-level signal (Qwen −0.13).
5. **Hand-check row:** say the reviewer was the analyst.

## 6. Stage B (`B/PILOT.md`; nothing to recompute)

- **Exists:** harness, items, self-test, mocked runner test, FREEZE. **Missing:** pilot reads, DISC.md, SKEPTIC.md, CONF.md. The driver
  stopped the chain on `DECISION: KILL`.
- **Pilot claims I verified from raw files:** 150 / 426 / 874 items (FinanceBench 60 / 310 / 630, PPE 90 / 116 / 244); the dev split rule
  `sha256("BRIEF34:B:<qcluster>") % 3` reproduces all 1,300 test items; 338 confirmation clusters; 0 cluster overlap among cal, dev and
  confirmation; 96 duplicate items in 76 clusters, matching the DUP rule; 288 placebo-third items; 63 placebo strings equal to the true
  reference; 0 missing references. Saved parse prior on the 150 pilot items: share of reads without a length stop is oss20 95.3%, oss120 99.3%, q36 95.3%,
  as reported.
- **Not verified:** the dollar projections in `plan_pilot.json` (they are estimates, not results).
- **The kill is legitimate.** Starting the pilot at a $14 cap breaks the frozen G0 gate. Isaac's decisions are listed in PILOT.md: the
  ledger cap ($30 full, $19 B-lite), pilot cap ($5) and the parse-bar amendment, which needs a new `B/FREEZE.json` before any read.

## 7. Spend

- **Stage A and this audit: $0.000.** `ledger/log.jsonl` has 0 GX or GXB entries.
- **Meter:** `ledger/modal_meter.json` `spend` is 59.951 now, $3.88 above the protocol baseline 56.071, all other teams' (the DRT6
  containers per PILOT.md, still moving during this audit).
- **Baseline rebase:** `budget.json` was rebased to 86.857 by another agent. That lifts the driver's $40 guard to a meter reading of
  $126.86. PROTOCOL 3.7 binds 56.071 and the $38 stop, so any Stage B run should check against 56.071 plus `GXB` ledger lines, not
  `budget.json`.

## 8. Scores (axis: does the claim stand as written)

| direction | score (1 to 5) | one line |
|---|---:|---|
| A2c, difficulty alone vs checkability | 5 | Exact recompute, fails its bar by a clear margin, dev order was the best possible, sign holds without any one benchmark |
| A2a, CD within 1 point of always reasoning | 4 | Exact recompute and correctly unresolved; the hurdle was stated in advance, so no surprise |
| A2b, difficulty adds to checkability | 4 | Exact recompute and correctly unresolved; the "little signal" prose should drop, since Qwen is negative |
| A1, gain grows with difficulty | 3 | Verdict correct pooled, but the headline hides that it flips to +4.0 without LegalBench |
| validity gate | 5 | Rebuilt the solve measures from source files, max difference 0, ρ 0.25 [0.21, 0.29] |
| mechanism check and controls | 4 | All reproduce; objective and rated difficulty disagree in sign on FB + PPE, which RESULTS states first, as required |
| blinding and freeze | 3 | No data leak, hashes hold, but labellers saw the hypotheses and the freeze came after the labels |
| Stage B, reference ablation | n/a | No reads, no result; the harness checks I could run all pass |

## Files

`audit_work/a_core.py` (own frame, routers, bootstrap), `a_main.py` → `a_main.json`, `a_validity.py` → `a_validity.json`, `a_mech.py` →
`a_mech.json`, `a_perm.py` → `a_perm_mine.csv`, `a_extra.py` → `a_extra.json` (orders, label hashes, spend), `blind_scan_mine.py` →
`blind_scan_mine.json`.

<!-- done -->
