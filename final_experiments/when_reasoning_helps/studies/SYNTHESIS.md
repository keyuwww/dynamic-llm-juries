# SYNTHESIS: the Gut Check direction after Track R, the Jev classifier and robustrun

Nov 30, 2026, 14:20. Agent SYN, team IP. $0, no model calls, no new computation. This replaces `SYNTHESIS0.md` (08:25). Every number
is read from the file named beside it. I checked the headline values against the frozen outputs (`freshroute/JC/out/summary.json`,
`robustrun/freeze/out_a/report.txt`, `out_b/report.txt`), and all of them match.

**Answer:** neither run changes the headline. Robustrun narrows it, and the Jev classifier confirms the routing negative.
- **The split survives items no judge could have seen** (X2 P1a, pre-registered, Holm-adjusted p 0.004). On 1,755 items first public
  after every judge's training, the split is +4.22 [+1.56, +6.66]. That is half the +8.7 on saved benchmarks, and contest math carries
  it (SmallMath +13.17, within Stack Exchange +1.18). No judge-reasoning paper we found runs this test (`LIT.md` row 11).
- **The fresh data cannot tell item type from gold type.** All fresh holistic items are Stack Exchange votes, and votes reward
  reasoning on neither kind (checkable +1.57 [−0.27, +3.29], holistic +0.39 [−1.51, +2.33]). So the within-source test could not run
  (P1b unresolved, gate failed). Its upper bound is below +3.9 on every seed.
- **Frontier judges point the same way, but not clearly.** X4 holds by the frozen rule (+3.88 [+0.18, +7.42]), but on the items both
  vendors kept it is +1.92 [−1.76, +5.55] (post hoc), and the audit scores it 2 of 5.
- **No check finds memory behind the checkable gain, and label memory could not be bounded.** X0, X5 and Qwen's contest dates give
  three weak nulls. X3 stopped because rewrites keep a planted label memory.
- **Jev does not change the routing conclusion.** On the 14 benchmarks its labels save 9.2% of reasoning tokens, and its edge over
  random is unresolved (+0.13 [−0.08, +0.32]). The paper (App A) and the page (card F) already print this, with the audit's corrections.

What changes: the paper can replace "memorization is tested only weakly" with one pre-registered sentence. It must not say "holds for
frontier judges" in the main text, or "no contamination" anywhere. The page can open the X2 slot with one scoped clause. X4 and X5
go in as rows and tooltips only.

**Status words:** **pre-registered** means a frozen, audited protocol fixed the analysis and its bar before the outcome was seen.
**Exploratory** (or post hoc) means it was computed later on saved calls. Audit grades are each run's own `AUDIT.md`. Robustrun also
gives a 1 to 5 soundness score per part.

## 1. Track R (unchanged since SYNTHESIS0, audit A)

Track R puts blind per-question Claude labels on 1,770 calls (C1 and C3) across six benchmarks new to our judges. Source:
`freshroute/R/RESULTS.md`.

| result | value | status |
|---|---|---|
| Gain on checkable vs holistic | +12.69 [9.90, 15.69] vs −0.19 [−4.05, 3.75] | pre-registered replication (no bar on the split) |
| Per-judge difference | oss20 +18.30, oss120 +8.95, gpt-5.4-mini +9.89 [0.92, 18.44] | pre-registered |
| Inside a benchmark | +13.2 [3.6, 22.0] on the six, +5.6 [2.8, 8.4] on the 14 | exploratory (`EVIDENCE.md` §21) |
| Routing by labels vs always reasoning | +0.06 [−1.07, 1.18] at 27.9% saved, 1-point bar unresolved, no better than metadata (31.1%) | pre-registered, a negative |
| Mechanism on the 14 | thinking fixes 61% of wrong checkable gut verdicts vs 34% of holistic ones, and breaks right verdicts about equally often (10.9% vs 9.7%) | exploratory (SR2FIX, Fig 2b) |
| Mechanism on the six | holistic: 44 fixed, 45 broken | exploratory (`steer_checks.py`) |

SYNTHESIS0 §2.3 lists the red-team checks: split without SciArena +13.99, within gut-confidence fifths +12.84, "= or a digit" cue
+14.6 with no labeller, oss120 split 9.4 smaller than oss20's. All still stand. Since SYNTHESIS0, the mechanism moved from the
six's 44 vs 45 to the 14's per-opportunity rates, because the six's holistic arm is 69% SciArena.

## 2. Jev as the question classifier (`freshroute/JC/`, BRIEF45, final, audit B)

**Setup:** jev-1.14.0 through the Shopify gateway (not the pinned 1.13.0, logged before any output, κ 0.91 between versions on 3,778
questions). Jev reads the question only. Its Choice output is a three-way label, and its Noul output is a checkability score with a
cut set on dev (NOUL-30, t30 = 0.79). The frozen analysis ran once. Spend was $0.527 on the ledger.

| bar (`JC/RESULTS.md`, `out/summary.json`) | 14 benchmarks (26,197 rows) | six new (1,770 rows) |
|---|---|---|
| A: Jev routing minus always reasoning (holds if lower ≥ −1) | −0.31 [−0.55, −0.09] holds | +0.34 [−0.62, +1.28] holds |
| B: minus random at equal savings | +0.13 [−0.08, +0.32] **unresolved** | +1.30 [+0.47, +2.13] **beats** |
| Tokens saved | 9.2% [8.2, 10.3] | 19.0% [15.9, 22.2] |
| Routing works (A and B) | **no** | yes, fragile: +0.94 [−0.02, +1.90] with the low-effort arm (AUDIT) |
| D-cr: minus metadata at equal savings, 9 benchmarks | −0.08 [−0.28, +0.14], bounded null (−0.04 without BFF) | |
| D: minus matched metadata, FELM + RM-Bench | | +1.13 [−0.19, +2.49] unresolved |
| E: Jev replaces Claude | fails on all three conditions | fails |
| NOUL-30 A | −0.96 [−1.49, −0.44] unresolved at 33.4% saved (−1.32 [−1.80, −0.81] without BFF, **unresolved, not failed**, AUDIT fix 1) | −0.34 [−1.90, +1.13] unresolved at 43.3% |
| NOUL-30 B | +0.86 [+0.51, +1.23] beats | +2.02 [+1.17, +2.96] beats |
| NOUL-30 vs matched metadata | D-cr +0.19 [−0.22, +0.59] unresolved (it beats only raw metadata, which saves 6 points more, AUDIT fix 2) | D +2.51 [+0.95, +4.06] beats (secondary) |
| Positive control (Claude labels) | −0.32 and +0.29 [+0.09, +0.49] at 13.2%, reproduced exactly | +0.06 and +0.89, reproduced |

**Agreement and mechanism:**
- **Agreement (exploratory):** Choice κ with Claude is 0.67 [0.65, 0.70], against 0.83 for two Claude labellers. Noul ranks
  Claude-holistic items at AUROC 0.97. Jev mostly withholds HOLISTIC: of Claude's 1,384 holistic units it labels 899 holistic. That is
  why it saves less.
- **Gain by Jev label (pre-registered M1 and M2):** the split by Jev's labels is +7.62 on the 14 (Claude +8.71) and +13.54 on the six.
  Within a benchmark it is +3.99 [+0.09, +7.31] (Claude +4.17). The noise-free 14-cue regex also passes M2 (+3.56, EVIDENCE §18). So
  this shows that a cheap reader sorts the gain, not that Jev is special.
- **Audit fix 3:** "routes as well as Claude" overstates. That comparison is at different savings, and E fails.

**Verdict:** by the pre-registered reading for B unresolved, do not put Jev in front of the router. Where metadata exists, use it.
Noul at a lower cut (t20, 22% saved, −0.34 [−0.72, +0.01]) is the one lead, and it needs new questions to test. **Novelty:** none for
the paper's claim. It is a cost-side negative that backs "routing by item type saves little" with a label-free labeller.

## 3. Robustrun: contamination and frontier judges (`robustrun/`, BRIEF46, final, audit B)

Two frozen analyses (`analyze_a.py`, `analyze_b.py`) each ran once after their hash checks. The audit reproduces every number from raw
reads with its own code (parse 0 mismatches on 7,689 X2 rows, SE gold 2,763 of 2,763), and no verdict flips over 6 seed pairs. Holm
covers four primaries (X3 left by its frozen stop): P1a 0.004, X5 0.012, X4 0.038, P1b 1. Sources: `RESULTS.md`, `AUDIT.md`,
`FOR_PAPER.md`.

### 3.1 Primaries

| part | estimate | bar | verdict | audit score | what limits it |
|---|---|---|---|---:|---|
| **X2 P1a**, pooled split on 1,755 fresh items, oss20, oss120, Qwen3.6 | **+4.22 [+1.56, +6.66]**, gpt-oss +3.96 [+0.66, +6.94]. Checkable gain +4.61 [+2.86, +6.18], holistic +0.39 [−1.51, +2.33] | holds if lower > 0 and gpt-oss point > 0 | **HOLDS** | 4 | SmallMath carries it (+13.17 [+8.84, +17.18]). The plan-literal single 30-row gut reads FAILS (+2.91 [−2.44, +8.44]), while FRTA's bagged gut (fixed before reads) and both label-free guts read HOLDS (+5.64, +4.53). Reasoned reads hit the cap on 31% to 51% of SmallMath rows (without capped rows +4.91) |
| **X2 P1b**, split within Stack Exchange | +1.18 [−1.36, +3.87], 800 checkable and 655 holistic | gate: SE checkable gain lower > 0 | **UNRESOLVED**, gate fails (+1.57 [−0.27, +3.29]) | 4 | The upper bound stays below +4.35 on every seed (+3.70 to +3.87), so only the gate keeps it from FAILS |
| **X3**, holistic twins with a planted label memory | plant lift +12.0 at epoch 1, transfer ratio light 1.00, full 1.11 | stop unless a twin type gets upper 90% r ≤ 0.5 | **STOPPED** by the plant | 4 | $82 of twins unusable for a bound |
| **X5**, math twins (397 MATH problems, 1,588 pairs) | Δ +0.20 [−2.70, +3.06], 90% lower −2.25 | pass if 90% lower > −4.0 | **PASS** | 2 | Reasoned accuracy is 98.2% to 99.9% in every cell, so the pass is close to built in. It bounds the gut path (gut drop on twins −0.49 [−3.32, +2.33]), not memorized solutions |
| **X4**, GPT-6.1 Terra + Claude Sonnet 5.5 on 700 fresh items | **+3.88 [+0.18, +7.42]**, Terra +3.67 [−0.58, +7.92], Sonnet +3.74 [−1.37, +9.15] | holds if lower > 0 and each vendor's point > 0 | **HOLDS**, narrowly | 2 | Sonnet's gut gate dropped 148 items (all 100 SmallMath, 47 checkable SE, 1 holistic). On the 552 both kept, +1.92 [−1.76, +5.55] (post hoc). Terra's split sits in SmallMath (within SE +0.33). Pooled checkable gain is only +1.38 [−1.21, +3.95], so the split comes from holistic −2.50 [−5.02, 0.00] |

### 3.2 Secondaries worth carrying (no bars unless stated)

- **Per judge, X2:** oss20 +2.73 [−1.42, +6.83], oss120 +5.08 [+1.47, +8.54], Qwen3.6 +4.74 [+1.48, +7.99]. This is the first split
  on a non-OpenAI judge outside the 14. "Holds for each judge" does not carry over to fresh items (oss20 crosses zero).
- **X0, saved calls (descriptive, audit 4):** the judge × era difference is +1.4 [−1.0, +3.7] on checkable items, and −0.1 [−2.5, +2.1]
  dated by question origin. So solution recall specific to gpt-oss is under about 2.5 points. The holistic value is +2.8 [−1.7, +7.3],
  too wide to bound. gpt-oss on WritingPrefBench, released after its weights, gains −1.2 [−6.0, +3.3] on holistic items. The
  infini-gram exposure tag failed validation and bounds nothing.
- **Qwen3.6's SmallMath gain by contest date:** +13.32 before its weights, +13.52 after. No sign of solution memory.
- **X1 recall probe:** the gate passes for all three judges. Qwen3.6 completes MATH originals from a prefix (overlap 0.60 vs 0.22 by
  chance), but its gain on those problems is unchanged (−0.07 [−4.78, +4.75]). oss20 and oss120 are MOOT.
- **Opus 5.5, high vs low effort (no bar, cannot fail the split):** +8.61 [+2.22, +15.56]. Checkable +4.44 [0.00, +9.44], holistic
  −4.17 [−9.17, +0.83].
- **Pairwise gut on fresh items:** the label-free gut (both orders, cut 0) beats the 30-label tuned gut by +3.83 [+2.65, +4.99],
  which meets C2's bar.
- **Routing on fresh items:** reweighted to the saved 18% holistic share, −0.07 [−0.39, +0.24].
- **Twin checkers:** two Claude checkers agree on 92.0% (κ 0.40) and 89.5% (κ 0.60). The joint rule kept 0 of 42 broken twins. No
  human checked twins.

### 3.3 Process flags for Isaac

- **Spend went over without approval:** Claude work through `pi` was $92.91 metered plus about $6, against BRIEF46's "about $50".
  The runners raised their own ledger caps (RBX2 $15 to $24, RBX5 $12 to $18, RBX1 $4 to $7). Real Modal spend was $26.9 of $60,
  and proxy $25.65 of $90.
- **The Sonnet gate was seen in the pilot** (09:40, all 10 SmallMath reads capped), and INF had flagged it at freeze. The main run
  went ahead with no deviation filed. The exclusion depends on class, which is why X4 scores 2.
- **The paper's placeholders cite files that do not exist:** `robustrun/X2/RESULTS.md` and `X4/RESULTS.md`. The sources are
  `robustrun/RESULTS.md` and `AUDIT.md`.

## 4. How the pieces fit

1. **The split is real, but its size depends on gold.** Where gold is exact (contest math, the 14's rule and math tasks), thinking
   fixes far more checkable errors. Where gold is crowd votes (fresh SE, SciArena-Eval), neither arm moves. SciArena ends near 59% both
   ways, and SE gains +1.57 and +0.39. The 14 still separate type from gold: inside a benchmark, gold is fixed and the split holds
   (+5.6, and +13.2 on the six). But that evidence is all on saved benchmarks. The memorization-clean evidence covers the pooled split
   only. This is the one claim a reviewer can still press: fresh data shows "reasoning helps where gold is exact" and cannot show
   "holistic items gain nothing".
2. **Fresh size is half the saved size.** The +4.2 vs +8.7 gap has three candidate causes, and robustrun cannot separate them: vote
   gold dilutes the fresh checkable arm (SE checkable is 2,400 of the X2 checkable rows), the bagged gut is weaker than the raw gut on
   every cell (SE holistic 62.4 vs 65.0), and SmallMath truncation is heavy. Memory is the least likely cause on this evidence (X0
   bound 2.5 points, contest dates flat).
3. **Frontier models break holistic verdicts, not fix more checkable ones.** On 14 saved benchmarks the split "lies in fixes". On
   fresh frontier calls it comes from holistic losses (X4 holistic −2.50, Opus high effort −4.17). Both intervals touch zero, and
   X4's item mix is skewed by the gate. So this is a hypothesis, not a result. If it holds, it is the more interesting frontier
   story: more thinking can hurt top judges on taste. Do not print it as a finding.
4. **Routing stays negative from every side.** Claude's labels, Jev's labels, Jev's score, the "=" cue and metadata all keep accuracy
   or save tokens, and none does both past the bars. On fresh items routing costs −0.07 [−0.39, +0.24]. This holds for Claude labels,
   Jev (label-free) and fresh items alike.

## 5. Novelty check

- **New against the literature (`plan/LIT.md` row 11):** a split test on items first public after every judge's training. None of
  RACER, JEV-as-a-Judge, JudgeLRM, F/S-RM or Subramanian runs one. X2 P1a is now the paper's second novel element, after the
  held-out per-item split and its source in fixes. It holds, so the paper can claim it as scoped.
- **Methods point (X3):** rewritten twins kept a planted preference-label memory (transfer about 1.0). So rewrite tests in the
  GSM-Symbolic style can miss memorized labels. FOR_PAPER cites Bordt et al. (ICML 2025) for deliberate planting. That entry is not
  in `refs_isaac.bib` and has not been checked by our LIT pass. Verify it before citing, or state the point without a novelty claim.
- **Not new:** Opus effort-by-class is the standard low-effort knob (STEER 1). The Jev results are a routing detail. The pairwise
  label-free gut extends C2 and belongs to the gut tuning story, not the split.

## 6. What the paper can now claim

Gate check: each part has RESULTS, AUDIT and its driver's final line. Before anything prints, `EVIDENCE.md` needs robustrun rows (a
new §24): P1a, P1b and its bound, plan-literal P1a, per-judge X2, X4 pooled and matched, the Sonnet exclusion counts, X5 with its
ceiling, X0's 2.5-point bound and WPB, the X3 stop, and Opus. Jev needs nothing new, because App A already prints it with the audit's
fixes (SR1FIX, SR2FIX).

### 6.1 R4 (main text), recommended

- **Replace** "The three judges are all OpenAI's, and memorization is tested only weakly (Appendix~\ref{app:gut})." with this
  drop-in. It has at most two numbers with an interval per sentence and no semicolons:

  > The six are new to our judges, not to their training. On 1{,}755 items first posted after every judge was trained, the split is
  > 4.2 points [1.6, 6.7] for three open judges including Qwen3.6, half as large and carried by contest math (pre-registered,
  > Appendix~\ref{app:gut}).

  Measure it with `plan/measure_r4.sh`. It likely adds one line, so it needs a payer (R4 is at 0.99 columns).
- **Novelty line:** "New here are the per-item split for judges, held out, and that it lies in fixes" can add "and that it survives
  items posted after training" if space allows. Otherwise the drop-in carries it.
- **X4: keep it out of R4 (my recommendation).** It holds only by a gate that dropped every Sonnet math item, it is not shown on
  matched items, and the audit scores it 2. A reviewer who reads App B would discount a main-text frontier claim, and gpt-5.4-mini
  already covers frontier in R4 and Table B1 (+9.9 [0.9, 18.4]). If Isaac still wants a frontier line (STEER 1), use FOR_PAPER's wording, "Two
  frontier judges, GPT-6.1 Terra and Claude Sonnet 5.5, point the same way (3.9 [0.2, 7.4], pre-registered) but not on matched
  items", paid by cutting P4's "On new holistic items it fixes 44 and breaks 45". **Isaac's call.**
- **Do not write:** "holds for frontier judges", "no contamination", "memory does not drive the gain" (unscoped), "the split holds
  within one source", "post-cutoff" for the six, or "for each judge" about fresh items.
- **Figure 2:** leave it unchanged. A post-training group in panel (a) would show +4.6 vs +0.4, but it would add a third group and
  push the caption past 60 words. Table B1 can carry it.

### 6.2 R6 (appendices), about 120 words, replacing the X0 to X5 placeholders

R6 is at its 2-page limit, so these replace placeholder lines and need equal cuts.
- **Fresh items:** P1a +4.2 [+1.6, +6.7], SmallMath +13.2, within SE +1.2 [−1.4, +3.9]. Votes reward reasoning on neither SE kind, so
  the within-source test could not run, and its upper bound is 3.9. Report the bagged gut, the plan-literal +2.9 [−2.4, +8.4], and
  the label-free +5.6 in one sentence.
- **Solution memory:** three weak nulls (era −0.1 [−2.5, +2.1] by question origin, Qwen3.6 contest dates +13.3 vs +13.5, and twins
  +0.2 [−2.7, +3.1] at a 98% reasoned ceiling, so only easy errors).
- **Label memory:** not bounded. The plant survived both twin types. WritingPrefBench holistic −1.2 [−6.0, +3.3].
- **Frontier:** FOR_PAPER §3's paragraph, cut to the pooled result, the per-vendor points, the 148 exclusions by class, the matched
  +1.9 [−1.8, +5.6], and Sonnet's read named a "no-thinking stated probability". Opus goes in one clause, or nowhere.
- **Table B1:** add up to 4 rows (post-training pooled, within SE, frontier pooled, frontier matched). BR3RF showed extra rows can push
  the paper to 18 pages, so test the build. Two rows (post-training pooled, frontier matched) is the safe minimum.
- **Methods footnote:** robustrun costs (Modal $26.9, proxy $25.65, Claude work $92.91) if the team reports costs.

### 6.3 SUGGESTIONS_FOR_TEAM

- **Limitations:** fresh evidence covers contest math and SE, crowd gold shows no reasoning gain, and label memory is unbounded.
- **Introduction or abstract,** if the team wants it: "the split survives items posted after every judge was trained".

## 7. What the page can now claim (`wrhpage/stage4/`, 502 words now)

Slot gates are met for X2, X4 and X5 (RESULTS, AUDIT, `BRIEF46 DONE`). JC is already open with 4 card F rows, so nothing changes
there. X3 stays retired. Where a pre-written branch reads more than the audit allows, use the audit's wording. Each such case is a
wording fix, not a verdict change.

| slot | verdict | pre-written branch | recommended |
|---|---|---|---|
| X2 P1a | HOLDS | card A "held out on six benchmarks and on questions posted after every judge was trained", plus a T01 clause | Add the panel (pooled checkable +4.6, holistic +0.4) under the six. Prose: "It also held on questions posted after every judge was trained, though smaller and mostly on contest math." Pay with card D's how-to-read line (the branch's payer). Leave T01 unchanged (no room, and the scope needs the clause) |
| X2 P1b | gate fails | row only, tooltip "silent on holistic questions" | Row only. Tooltip: "Stack Exchange votes showed no reasoning gain on either kind, so this test could not run." The pre-written text is wrong on "holistic only" |
| X4 | HOLDS | card A "for each judge, frontier ones included", names in the Judges tile | **Rows and tooltip only, no prose.** The branch reasoned that the gate's bias runs toward 0, so a HOLDS would stand. That misses that Terra's split lives in the SmallMath items Sonnet lost. Show the matched row (+1.9 [−1.8, +5.6]) beside the pooled one, plus Sonnet's exclusion tooltip as pre-written |
| X5 | PASS, X1 gate passes for all three | card A "Memory of the question does not drive the math gain by 4 points or more" | **Tooltip only:** "on easy math errors, where reasoning is right 98% of the time". The audit scores X5 2, and the words are better spent on X2 |
| X0 | descriptive, now audited (score 4) | NOWHERE | Optional tooltip on the X2 panel: WritingPrefBench holistic −1.2 [−6.0, +3.3]. No prose |

**Takeaways stay as they are:** 01 "Reason where the answer can be checked", 02 "Reasoning fixes fewer holistic gut errors" and 03
"Skipping holistic questions saves little". Robustrun scopes 01 but does not overturn it. X2 is the only prose addition, about
+15 net words, paid inside card A and card D. Do not add "new to our judges" back. Do not print Opus, X3 numbers, X0.3 terciles or the
1.13 Jev labels.

## 8. Open, and what would settle it (not funded, $0 rule)

- **Type vs gold on fresh items:** a fresh holistic set with expert gold (a post-2026 WritingPrefBench-style pull) is the one test
  that separates "checkable" from "exact gold" without memory. It is the claim most exposed to reviewers.
- **Frontier, gate fixed:** rerunning Sonnet's gut with a larger token limit on the 148 excluded items would turn X4 from "points the
  same way" into a clean test. It is about $1 to $2 of proxy (X4's Sonnet reads cost $8.81 for 1,400), but it would be exploratory,
  since the outcome is now known. Isaac's call.
- **Noul at t20 on new questions:** the only routing lead left, and it needs new questions.

<!-- done -->
