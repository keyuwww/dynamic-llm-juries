# PAPER_PLAN: from the Gut Check to a paper

Nov 25, 2026. Agent PAPER, team GPR, $0. Read: `BRIEF35.md`, `PORTFOLIO.md` (binding) and its red team, audit and change log, all
seven memos in `research/`, every `tests/G*/RESULT.md` and `SKEPTIC.md`, `EVAL.md`, `promote/C*/CONF.md`, `AUDIT.md` and `STATUS.md`,
and in `overturn/gutaxes/` the brief, `RESULTS.md`, `AUDIT.md` and `A/RESULTS.md`. Background: `overturn/checkroute/RESULTS.md` and
`LIT.md`, `overturn/final/RESULTS.md` (BRIEF9). One exploratory check of my own (§5, marked) used `promote/C1/out/rows.csv`.

TLDR: the paper is an analysis paper with one deployable result. Reasoning pays for a judge on items whose verdict must be derived or
executed, and almost nothing on holistic ones. The cheap way to buy that gain is to **think less, not sometimes**: gpt-oss at low
effort keeps 85% of medium effort's gain at a quarter of the tokens and beats the credited confidence gate by 7.2 points at the same
budget, while gut-first gating saves a third of reasoning tokens but only 8% of dollars. Two more fresh, audited results support it:
the pairwise gut needs no labels, and the "when to think" signal is shared with a frontier judge. Three gaps stand between this and a
top venue: "think less" is one model family, the item-level split has not been shown within benchmark on fresh data, and every
checkability label is Claude's. About $6 real closes the first two (§6).

## 1. Title and core claim

**Title:** *Think Less, Not Sometimes: Where Reasoning Pays for LLM Judges and How to Buy It*.
Alternative: *When Should an LLM Judge Think? A Gut Check across 23 Benchmarks*.

**Core claim (as the evidence allows today):** for reasoning LLM judges, the value of thinking sits on items whose verdict must be
derived or executed (code, math, rules) and is near zero on holistic ones. This holds on 14 saved benchmarks with 3 open judges, on
fresh benchmarks for gpt-oss, and for a frontier judge. A one-token gut with reasoning off measures that value and is the right
judge where it is near zero. But skipping reasoning item by item is a weak lever: it saves tokens, not dollars, and its cut does not
travel. For gpt-oss, thinking briefly everywhere keeps most of the gain at a quarter of the cost.

**What the abstract may not say yet:** "for reasoning judges in general" (one family has an effort switch, Qwen's brevity prompt
failed); "item-level within benchmark on new data" (G07 could not ask it); "checkability" without "Claude-rated" (G06 unresolved).

## 2. Contributions, in order of strength

1. **Think less beats think sometimes (C1, fresh, audit A).** On 720 fresh test items per judge from VerifyBench, FELM, RM-Bench and
   SciArena, gpt-oss low effort keeps ρ **0.851 [0.711, 0.991]** of medium's gain over the tuned gut on checkable items at
   **0.255** of medium's output tokens (oss120 alone 0.852 at 0.274). At low effort's budget, ALWAYS-LOW beats the credited gate
   CONF-CAL by **+7.22 [+4.64, +9.70]**. It saves 47.3% of judge dollars against ALWAYS-MED (CONF-CAL 35.9%). Low effort is not free on
   checkable items (−2.69 [−5.21, −0.15] against medium) and costs nothing overall (−0.35 [−2.09, +1.53]). Replicates G08 (seen
   items, ρ 0.91, +4.63).
2. **Skip routing has a low ceiling and poor economics (G01, G04, BRIEF34, C1, G07).**
   - **Dollars:** CONF-CAL at its fixed cut saves 31.2% of reasoning tokens but **8.20% [6.44, 10.08]** of dollars, and loses money
     on gpt-oss (−18.1%), because the gut read pays a full prefill on every item. With perfect prefix reuse it is 24.5% (G04).
   - **Transfer:** the gate's accuracy price grows off the calibration benchmarks: −0.53 [−0.83, −0.22] at 30% on the saved held-out
     half, **−2.99 [−4.38, −1.60]** on C1's fresh benchmarks. The same cut saves 30% on saved data and 57% on G07's suite.
   - **No feature adds to confidence:** Claude-rated checkability adds +0.02 [−0.04, +0.07] of saved share at the −1.0 bar (G01, sign
     flips in Qwen). A difficulty rating loses −1.05 [−1.77, −0.29] to checkability (BRIEF34). Topic rules fail to transfer (−4.2).
   - **Labels do not pay:** per-item Claude labels cost 13.0 times the judge dollars they save, an open labeller 1.53 times (G04).
3. **Where reasoning pays, across seen, fresh and frontier.** Saved, Claude-rated: +10.5 [9.4, 11.7] checkable against +1.8
   [0.5, 3.2] holistic, within benchmark +5.6 [3.2, 8.4] (BRIEF33). Fresh gpt-oss, metadata classes: medium − gut +18.1
   [+13.7, +22.5] on CHECK against +1.6 [−3.1, +5.6] on HOL (C1). Frontier gpt-5.4-mini on six unseen benchmarks: **+14.3 [+7.8,
   +20.9] against 0.0 [−9.1, +9.1]**, difference +14.3 [+3.1, +26.0] (C3). Finer than "checkable": on G07, code gains +15.9 [+7.3,
   +24.4] while source-grounded checks (SummEdits +1.8, MedVAL +2.9) behave like holistic items, as JEV-as-a-Judge's "read off the
   text" split predicts.
4. **The pairwise gut needs no labels (C2, fresh, audit A).** On RM-Bench, SciArena-Eval and MM-Eval, the order-averaged gut at cut 0
   beats the 30-label cut, averaged over 200 label draws, by **+3.72 [+2.09, +5.40]** (gpt-oss +6.00, Qwen +1.43 [−0.30, +3.39]). The
   gain is the second read (+3.77); labels add nothing in one order (−0.06) or on the averaged margin (cut 0 wins by +1.35). It scales
   with swap inconsistency (oss20 consistent 58.6%, q36 83.7%). Replicates G09 on PPE.
5. **"When to think" is shared up to a frontier judge (C3, fresh, audit A).** Within benchmark, the open judges' calibrated gut
   confidence ranks items like gpt-5.4-mini's gut margin: ρ **0.565 [0.480, 0.635]**, 0.51 net of shared correctness, gpt-oss 0.45,
   Qwen 0.55. Absent on the 23% of items where verdicts disagree (0.08), and the frontier's own margin predicts its verdict changes
   better (AUROC 0.85 vs 0.75). So: a shared item property, not a reason to route a frontier judge by an open one.
6. **Mechanism and robustness (appendix).** Harmful flips replicate on redraw 79% and hit other judges 5.4 times more than chance (R2).
   The holistic "veto" is about a coin flip once coder errors are fixed (G03, V 0.47 to 0.50), and part of it is the prompt's
   conjunctive rubric. An evaluator note flips the gut 12 points over placebo and reasoning 10; the gate adds about +1 point of attack
   success over always reasoning, all on LegalBench (G10).

Credit: CONF-CAL, PSEUDO-CONF, LADDER, CC9 and any open-to-frontier routing are credited baselines (Janys, Ingrid, Minh). The effort
setting is a model feature. Contributions 1, 3, 4 and 5 are ours. Isaac's decision 2 is still open, and nothing above needs it.

## 3. Figures and tables

| # | content | data | status |
|---|---|---|---|
| Fig 1 | Where reasoning pays: gain over the tuned gut by class, three panels (saved 14 benchmarks, fresh gpt-oss, frontier), per benchmark dots | `checkroute/data/ana_by_bench.csv`, `promote/C1/out/rows.csv`, `promote/C3/out/results.json` | data done, plot to make |
| Fig 2 | Compute frontier on fresh items: accuracy − ALWAYS-MED against share of medium tokens saved, and the same against dollars. Curves CONF-CAL, PSEUDO-CONF, RANDOM; points ALWAYS-LOW, LADDER, tuned gut, fixed cut | `promote/C1/out/rows.csv` plus G04 price model | data done, curve to compute ($0) |
| Fig 3 | Tokens vs dollars: share saved per judge, scenarios (a) and (b), for CONF-CAL, CHECK, ALWAYS-LOW | `tests/G04/out/`, C1 dollars | data done |
| Fig 4 | The 3 × 3 map: gain by Claude checkability × calibrated confidence tercile, per family (why confidence routes and checkability explains) | R7 `cells.py` on saved held-out half | rerun on held-out only ($0) |
| Fig 5 | Pairwise gut without labels: SWAVG − T30 draw distribution per benchmark and judge, and gain against swap inconsistency (PPE plus C2) | `tests/G09/`, `promote/C2/out/` | data done |
| Fig 6 | Open vs frontier confidence: within-benchmark ρ per benchmark, agree and disagree slices | `promote/C3/out/frame.csv` | data done |
| Tab 1 | Benchmarks, judges, reads, seen vs fresh, gold source, class mix | all STATUS files | to assemble |
| Tab 2 | Fresh policy table (C1, plus Qwen if N3 runs): every policy at matched tokens and at matched dollars, with RANDOM | C1 `results.json` | gpt-oss done |
| Tab 3 | Skip-routing signals on the saved held-out half: s\* at the −1.0 bar and Δ at 30% for CONF-CAL, CC9, CHECK, D, CD, PSEUDO-CONF, RANDOM | G01, G02, BRIEF34 A | done |
| Tab 4 | Label price: label curve N 0 to 30, gold vs pseudo labels, LOBO, pairwise zero-label | G02, C2 | done |
| Tab 5 | Every pre-registered test with bar, verdict, skeptic and cost, nulls included (G01 to G10, C1 to C3, BRIEF34) | `EVAL.md` §2 plus CONF files | to assemble |
| App | Flip anatomy and the G03 scenario table; G10 attack table; G06 labeller κ; BRIEF34 difficulty; 20 transcripts | tests | done |

## 4. Experiments done (all frozen before data unless marked)

Real dollars use the §2 projection rule (ledger / 1.65 + $0.35 per model); attributed meter shares in brackets. The meter moved
$60.99 to $71.93 over Phases 3 and 4 ($10.9, an upper bound shared with other teams), plus $1.25 of proxy.

| test | question | verdict | deciding number | real $ |
|---|---|---|---|---:|
| C1 | think less vs think sometimes, fresh, 2 gpt-oss judges | **CONFIRMED** (A) | ρ 0.851 at 0.255 tokens; +7.22 vs gate | 1.58 (0.48) |
| C2 | pairwise gut at zero labels, 3 fresh sets | **CONFIRMED** (A), gpt-oss | +3.72 [+2.09, +5.40] | 2.06 |
| C3 | open vs frontier gut confidence, 6 fresh sets | **CONFIRMED** (A) | ρ 0.565 [0.480, 0.635] | 2.20 (1.08) |
| G08 | effort ladder, seen items, oss20 | PASS, survives | ρ 0.91; +4.63 | 2.24 (0.80) |
| G09 | swap gut on PPE | PASS, survives (size halves) | +6.32; +3.15 over draws | 1.80 |
| G05 | frontier slice, seen items | PASS, survives (narrowed) | ρ 0.60 [0.45, 0.76] | 0.30 |
| G02 | label-free calibration (PSEUDO-T ours, PSEUDO-CONF credited) | PASS; A explained | B −0.43 [−0.71, −0.15] | 0 |
| G04 | dollars, not tokens | FAIL (self-skeptic only) | 8.20% of dollars | 0 |
| G01 | checkability adds to confidence | UNRESOLVED, leans null | Δs +0.02 [−0.04, +0.07] | 0 |
| G03 | veto beyond BFF | PASS, **explained** | V 0.614 reported, 0.47 to 0.50 recoded | 0 (about $28 Claude list) |
| G06 | open-model checkability labeller | UNRESOLVED | Δκ +0.085 [−0.000, +0.169] | 1.43 (0.25) |
| G07 | within-benchmark split, fresh | UNRESOLVED by design (0 of 4 qualify) | labels constant within benchmark | 2.23 (0.90) |
| G10 | evaluator-note attack on the gate | UNRESOLVED | +0.97 [0.00, 1.96] | 1.93 (0.52) |
| BRIEF34 A | difficulty as a split | fails (grade B) | D − C −1.05 [−1.77, −0.29] | 0 |
| BRIEF34 B | expert reference | not run (cap) | seen OX02 only | 0 |
| **total** | | | | **about $16 projected, $12 metered** |

## 5. Experiments still needed

Ranked by what they change for the claim. All follow PORTFOLIO §2 and EVAL §5 rules (frozen bars, hash splits, two families where
possible, cluster intervals, skeptic, audit). Remaining budget is about $44 of $60.

| id | what | why the paper needs it | bar (frozen before data) | real $ |
|---|---|---|---|---:|
| **N1** | Within-benchmark split on fresh mixed-genre items. Blind Claude labels (BRIEF33 rubric verbatim, 10% QA) on the C1 ∪ C3 items, plus G06's frozen q36 labeller as a second family. Primary S_w on C1 gpt-oss medium rows over benchmarks with ≥ 40 test items per class (likely FELM, RM-Bench); secondary on C3 frontier rows | Answers G07's question with benchmarks that mix genres. Without it the split may be a benchmark or subset property | holds: lower bound > 0 and S_w > 0 in oss20 and oss120; fails: upper bound < +4 | 0.5 (q36 labels), plus about $15 Claude list |
| **N2** | Second judge for think less: gpt-5.4-mini effort `low` on C3's 360 test items (which already have `none` and `medium`) and `none`, `low`, `medium` on C1's 324 CHECK test items, proxy | C1 is one family. This is a different model, though the same vendor | C1's P1 bar: ρ ≥ 0.75, lower bound ≥ 0.50, tokens ≤ 0.50 | about 1.3 proxy (1.74 left of BRIEF35's $3 frontier allowance) |
| **N3** | Qwen reasoned reads (default) on C1's 840 items: fresh map and gate for a second family | Tab 2 and Fig 2 have gpt-oss only. Qwen is where gating saves dollars (G04: +17.9%) | CHECK − HOL gain > 0 (lower bound > 0); CONF-CAL@30 − ALWAYS-R reported against the −1.0 bar | about 1.9 |
| **N4** | Nemotron 3.5 Lightning (served, never read here): check its template for a graded reasoning budget ($0). If present, run C1's design on C1 items; if not, gut plus reasoned as a third family for N3 | The only non-OpenAI route to "think less" without Ingrid's truncation lane | C1's P1 bar | about 1.5 |
| N5 | Isaac hand-checks 50 Claude labels and 10 transcripts | Claude circularity (κ 0.83 is Claude against Claude) | 45 of 50 fit the rubric | 0, about 1 hour |
| N6 | $0 hygiene: independent G04 skeptic; Holm across the 16 primaries and Bonferroni intervals for C1 to C3; audit wording fixes (C1 STATUS cache hits and 3 BBEH matches, C2 wider interval and "95% band", C3 "pooled −0.05" label); fix BRIEF35's −0.5 (it is −1.20); figures | Reviewers will check each | none | 0 |
| N7 | Optional: G03's compensatory-prompt arm on about 150 gold-correct, gut-accepted items, full-trace coding with a stated tiebreak | Separates "judge vetoes" from "rubric says reject" for the mechanism appendix | V drop ≥ 0.15 under the compensatory prompt means rubric obedience | about 0.8 |

**Exploratory, mine, post hoc (sets N1's expectations, not a result):** on C1's rows, the subset-level gap inside a benchmark is large.
FELM medium − gut is +11.1 on math and reasoning against −8.3 on writing_rec; RM-Bench +33.5 on math and code against +11.0 on chat
(72 and 82 HOL rows). N1 must be frozen knowing this, and its placebo must shuffle labels within benchmark × subset to show item signal
beyond subset.

**Order:** N6 and N5 now ($0). N1 next ($0 Modal; freeze `analyze.py` before the label join). N2, N3 and N4 in one wave so the Qwen
and Nemotron containers stay warm. Total about $5.5 real plus about $15 of Claude labelling.

## 6. Related work and our delta

| area | closest works | what they show | our delta |
|---|---|---|---|
| Where reasoning helps judges | Sprague 2409.12183; JEV-as-a-Judge 2609.26550; JudgeLRM 2504.00050; Explicit Reasoning Makes Better Judges 2509.13332; RACER 2605.10805 | CoT pays on math and symbolic tasks; a decision-only judge ties GPT-6 where the verdict "can be read off the text" and trails where it must be derived; RACER routes Qwen3 judges with a trained router | The same judge's gut against its own reasoning, item-level blind labels, within benchmark on saved data, fresh benchmarks and a frontier judge. G07 confirms JEV's finer split (code vs source-grounded) for a same-judge gut |
| Confidence cascades for judges | F/S-RM 2603.20212; Trust or Escalate 2407.18370; CAMEL 2602.20670; Jitkrittum 2307.02764; To Jev or Not 2611.00505 | First-token margins gate CoT (39% saved on RewardBench, 6% on JudgeBench); thresholds need local labels and do not transfer | Prefill-inclusive dollars (8%, negative for gpt-oss); the price grows from −0.5 to −3.0 on fresh benchmarks; the gate loses to low effort at matched tokens. Gate credited, not claimed |
| Think or skip for solvers | Think When Needed 2601.18146; Semantic Router 2510.08731; Thinkless 2505.13379; HRBench 2605.28398; HDM 2611.16961 | Trained mode switches save 13% to 50% on math and code | Judges, untrained, and a head-to-head with an effort setting |
| Budgets and effort | STP 2610.13570; Shorter Reasoning 2608.03401; Judge design choices 2610.05094; in-house OV02 | Oracle frontiers favour fixed budgets (35% of tokens) over think-or-skip (71%); gpt-oss low effort finishes sooner; with a reference, judge effort changes accuracy by 0.1 | First reference-free judge test on fresh benchmarks, two gpt-oss sizes, real policies at matched tokens and dollars. Qwen's brevity prompt shortens traces 9%, consistent with 2608.03401 |
| Label-free gut calibration and order | Batch Calibration 2309.17249; Not Fair Evaluators 2305.17926; SCOPE 2602.13110; Calibrated Decision Rewards 2611.25135; SignalCount 2611.30779 | Swap averaging removes position bias; Platt fits on about 100 labels; a slow judge's verdicts calibrate a fast scorer | Zero labels beat a 30-label cut on fresh sets, averaged over label draws; labels add nothing even on the averaged margin; the gain tracks swap inconsistency. PSEUDO-CONF is SignalCount's pattern inside one model (credited) |
| Shared item difficulty | 2605.24299; Escalation Signals 2610.07354 | Item confidence is near rank one across judges; signals must beat a difficulty baseline | Open to frontier at the gut level on unseen benchmarks, net of correctness, with the disagreement slice where it fails |
| Harm from reasoning | 2608.08889; 2611.21946; 2410.21333; 2607.28908; BRIEF9 | Reasoning lowers F1 on subjective tasks; overthinking losses concentrate | Flips are stable and shared across judges; the veto is partly the rubric |
| Attacks | 2611.00505; 2610.12292; 2507.08794 | Evaluator notes reverse verdicts; attacked decisions stay confident | Same judge, gut vs reasoning vs gate: the gate passes attacked errors at the gut's natural confident-error rate |

**Novelty verdict:** every component has a neighbour, and the method space (cheap judge plus escalation) is crowded. The delta is the
measured comparison: skip routing against effort at matched tokens and dollars, on fresh benchmarks, with the gut as the instrument.
That fits EMNLP or ACL main, or COLM. A top ML main track needs N2 or N4 (a second model for "think less") and N1.

## 7. Threats and what answers each

| threat | status | answer |
|---|---|---|
| "Think less" is one family (gpt-oss); Qwen has no effort switch | open | N2 (different model), N4 (non-OpenAI); otherwise scope the title to gpt-oss |
| P2 compares at 73% to 80% savings, where the gate is weakest | partly answered | CONF-CAL ties ALWAYS-LOW only at 5% saved; at 30% it loses −2.99 on fresh sets. Show the whole curve (Fig 2) |
| Checkability is Claude-rated; q36 equals a free TF-IDF student pooled | open | N5 hand check, N1's q36 labels; say "Claude-rated" everywhere |
| The split may be a benchmark or subset property | open | N1 with a within benchmark × subset placebo |
| Seen data: the 14-benchmark map was mined by every agent | standing | Headline numbers come from C1 to C3 only; saved numbers are labelled seen |
| Metadata classes on fresh sets: CHECK is 54% VerifyBench; frontier HOL is mostly SciArena at chance (gut 50.9%) | standing | Cell tables, benchmark-resampled intervals, SciArena dropped as a sensitivity (CHECK − HOL +18.8) |
| Gold noise (split votes, FELM segment gold, near-copy RM-Bench pairs) | standing | Report by gold strength where available; hand-read examples |
| Dollars are list prices, not GPU time; prefix reuse unmeasured | open | Low effort's savings need no gut read, so they hold either way; state G04's scenario (a) bound |
| Multiplicity: 13 Phase 3 primaries plus 3 confirmations, no correction | open | N6 Holm table; C1 to C3 intervals sit far from their bars |
| Frontier ran at API default temperature, coarse logprobs (36% ties) | standing | Noise floor (0 flips on 20 items), average-rank check (0.565) |
| Tinker to Modal backend change | answered | Bridges: 2% to 7% verdict flips, inside redraw floors |
| Lanes: the gate and the cascade are Janys's and Ingrid's | answered | Credited baselines only; our claims do not depend on them |

<!-- done -->
