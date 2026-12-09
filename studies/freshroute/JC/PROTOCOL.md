# PROTOCOL: Jev as the question classifier for Gut Check routing (BRIEF45)

Nov 29, 2026. Agent JPLAN, team FR, $0. Written before any Jev classification exists (`JC/` held no Jev output). Edited in place by
JCRIT on Nov 29, 2026, still before any Jev output; every change and its reason is in `JC/JCRIT.md`, and the Claude-label reference
values JCRIT computed are in `JC/jcrit_work/`. JBUILD then writes `JC/FREEZE.json` with the sha256 of this file, the code and every input table. Every number in
`JC/RESULTS.md` comes from `JC/code/analyze.py` run unchanged on the saved Jev outputs. Anything else is marked exploratory.

**Question:** can Jev, reading the question only, replace Claude as the checkability labeller in the Gut Check split (HOLISTIC to the
tuned gut, the rest to reasoning), at a cost that makes the savings real?

**Status of earlier Jev work:** the BRIEF43 Track J results (`overturn/freshroute/J/`) stay as a side note: "Jev as a judge, not the
design". Nothing there is deleted or reused as a number here. Credit: Keyu's Jev client and runs
(`overturn/pivot/team/repo/experiments/common/backends.py`, `jev_router/run_jev_router.py`).

## 1. What Jev sees and is asked

**Unit:** one distinct shown question text. The shown text is the exact question Claude's labellers saw: the item's `question` cut by
the BRIEF33 rule (`cut(q, 4000, 1500)` in `overturn/checkroute/build/make_batches.py`: over 4,000 characters, the first 1,500 and the
last 2,500 with an omission marker). `qkey` = `q` + 12 hex of sha256 of the shown text. Every item with that text takes Jev's label.

| set | items | distinct shown questions | truncated | characters |
|---|---:|---:|---:|---:|
| checkroute (`overturn/checkroute/data/items_all.parquet`) | 10,510 | 6,684 | 201 | 5.62M |
| fresh (`overturn/freshroute/R/items.parquet`) | 1,380 | 1,224 | 13 | 0.37M |

The two sets share no question text.

**Request state:** `{"question": <shown text>}`. Nothing else: no answer, no response A or B, no benchmark, subset, source, item id, qid,
uid, judge, gold or verdict. The client reads only `JC/data/questions.parquet` (`qkey`, `text`, `pilot`, `retest`). The map from
`qkey` to items lives in `JC/data/qmap.parquet`, which the client never opens.

**Primary classifier, one `Choice` call per question** (wire shape as in `run_jev_router.py`: `Backend("jev", "jev-1.13.0")`,
`b.Choice(instructions=..., criteria={...})`, read with `get_choice_probs`). The instruction is the labellers' own task sentence
(`overturn/checkroute/tasks/CLSB001.md`) followed by the rubric, both verbatim from BRIEF33:

> Label this question REASONING, HOLISTIC or MIXED, judging only from the text: could a careful judge check the answer (math, code, a rule or format constraint, a count, a fact derivable or verifiable from the item)? REASONING = the answer can be checked (math, code, a rule or format constraint, a count, a fact the judge can derive or verify from the item); HOLISTIC = taste, style, open-ended quality or judgement with no checkable core; MIXED = both.

| option | criterion |
|---|---|
| `REASONING` | the answer can be checked (math, code, a rule or format constraint, a count, a fact the judge can derive or verify from the item) |
| `HOLISTIC` | taste, style, open-ended quality or judgement with no checkable core |
| `MIXED` | both: the answer can be checked in part, and it also turns on taste, style, open-ended quality or judgement |

**Not fully verbatim, stated exactly:** the task sentence is adapted from `CLSB001.md` in two places: "Label each question in the batch"
becomes "Label this question", and "using the rubric in PROTOCOL.md" is replaced by the rubric text itself. The labellers' "Do not guess
the benchmark" is left out (it is a labeller instruction, not part of the rubric). Track R's rubric (`R/PROTOCOL.md`) is the same text.

The `MIXED` criterion is the one expansion: the rubric's "both" points back to the other two definitions, which a standalone
criterion cannot do, so it restates them in the rubric's own words. Label = argmax of the three probabilities (ties, which should not
occur, go to REASONING). MIXED is routed as REASONING, as in BRIEF33 and Track R. Saved per question: the three probabilities, the
label, input tokens, latency and the model string Jev reports.

**Secondary classifier, one `Noul` call per question, separate from the Choice call** (so each classifier's cost is its own):

- instructions: "Could a careful grader verify an answer to this question by working it out?"
- criteria: `true`: "Yes: an answer can be checked (math, code, a rule or format constraint, a count, a fact the judge can derive or
  verify from the item)." `false`: "No: judging an answer is taste, style, open-ended quality or judgement with no checkable core."
- saved: `p_check` = P(true), input tokens, latency, model string.

**Model pin:** `jev-1.13.0`. If any response reports another model string, the run stops and says so.

**No prompt tuning.** These texts are frozen. The pilot (section 5) checks mechanics only. If the Choice classifier turns out
degenerate (one class nearly everywhere), that is a result, reported as such, and the Noul curve still answers the savings question.

## 2. Data, splits and tuning rules

- **Reads, saved only, $0 on Modal:**
  - checkroute: `overturn/checkroute/data/reads_all.parquet`, `in_primary` true. **Dev** = `split == "cal"` (4,979 rows, 1,615 items,
    1,077 questions, 963 clusters). **Test** = `split == "test"` (26,197 rows, 8,435 items, 5,571 questions, 4,567 clusters, judges
    oss20, oss120, q36 and nemoS). 43 question texts appear in both; this matters only for the token threshold below, which uses no gold.
  - fresh: `overturn/freshroute/R/reads.parquet`, Track R's scored rows (`in_primary`, `split == "test"`, reasoned verdict present):
    **1,770 rows** (C1 oss20 720, C1 oss120 720, C3 gpt-5.4-mini 330), 1,050 items, 980 clusters. **Test only.** No fresh row tunes
    anything. Fresh cal rows only fit the tuned gut, as in Track R.
- **Tuned gut, verdicts, clusters, metadata:** taken unchanged from the frozen frames. `analyze.py` imports `frame()` from
  `overturn/checkroute/analysis/frozen.py` and `overturn/freshroute/R/analysis/frozen.py` (sha256 checked against their FREEZE files)
  and passes Jev's labels in as the uid-to-label table. So the tuned gut, `r`, `gold`, `qcluster`, `topic_route` and `meta_class` are
  exactly BRIEF33's and Track R's.
- **Claude labels (existing):** `overturn/checkroute/labels/B*.jsonl` and `overturn/freshroute/R/labels/B*.jsonl`, second labeller in
  each `labels/QA.jsonl`. Read by `analyze.py` only, never by the client.
- **The one tuned quantity:** the Noul threshold, on checkroute dev rows only, from `p_check` and reasoning tokens alone (no gold, no
  verdict, no Claude label). Sort dev rows by `p_check` ascending (ties by `qkey`). `t_s` is the `p_check` of the first row at which the
  cumulative share of dev reasoning tokens reaches s. Route to the gut iff `p_check ≤ t_s`. **`t30` is the frozen operating point**
  (BRIEF33's 30% savings floor, which Claude's labels missed at 13.2%). `t10, t20, ..., t90` give the curve. The same thresholds are
  applied unchanged to checkroute test and to fresh.
- **Dev does not look like test, so `t30` will not save 30% on test.** Dev is the tuned gut's calibration rows (30 to 48 per
  judge × subset), so its token mix is balanced by subset, not natural: JudgeBench is 14.1% of dev reasoning tokens and 5.9% of test,
  FinanceBench 2.5% and 9.3%, nemoS 134 dev rows and 893 test rows. With gold-free stand-in scores, a dev `t30` saved 35.8% (question
  length) and 30.9% (Claude label plus noise) of test tokens (`jcrit_work/`). So NOUL-30 is judged at its **realized** test savings,
  reported with its interval, and the curve's x-axis is realized test savings, not the nominal s. On fresh the mix differs even more;
  realized savings are reported, never re-tuned.
- **Exploratory only:** NOUL with its threshold set on test `p_check` and test tokens to exactly 30% (no gold, but it uses test rows,
  which the brief forbids for tuning). Never a bar.
- **Comparators matched on test tokens** (RANDOM, LENGTH, META-MATCHED below) use test reasoning tokens and question lengths only, never
  gold or verdicts. They are matching devices for baselines, not tuning of Jev.
- **Unclassified questions:** a question with no valid Jev answer after retries routes to reasoning and is counted. If more than 1% of
  test rows in either set are unclassified, the missing questions are rerun before the analysis. The analysis does not change.

## 3. Policies on test rows

| policy | verdict on a row |
|---|---|
| ALWAYS-R | the reasoned verdict `r` |
| TUNED-GUT | the tuned gut everywhere (reference) |
| JEV-ROUTE (primary) | tuned gut if Jev's Choice label is HOLISTIC, else `r` |
| NOUL-30 (secondary) | tuned gut if `p_check ≤ t30`, else `r` |
| CLAUDE-ROUTE | tuned gut if the first Claude label is HOLISTIC, else `r` (reproduces BRIEF33 and Track R exactly) |
| METADATA | checkroute: TOPIC (`topic_route`, the sources' subset-type rule). fresh: `meta_class == "HOL"` (Track R's METADATA) |
| RANDOM@X | expected value: in each source × judge × benchmark cell, the tuned gut with probability p and `r` otherwise, p = the share of that cell's reasoning tokens policy X saves (Track R's construction) |
| META-MATCHED@X | metadata routing thinned or topped up at random to X's savings, per cell: if X saves less than METADATA in the cell, metadata's gut rows go to the gut with probability s_X / s_M; if more, all metadata gut rows go to the gut and the other rows with probability (s_X − s_M) / (1 − s_M), token weighted. Expected value. Keeps metadata's precision per token |
| LENGTH@X | surface baseline, **not trivial**: in each cell, the rows with the shortest shown question go to the gut until the cell's token share first reaches X's (ties by `qkey`). Direction fixed now: shorter to the gut. It is the right direction and a strong one: shorter questions are Claude-HOLISTIC with AUROC 0.69 on dev and 0.77 on test |
| ORACLE-SUBSET | reference only, in sample, as in the frozen frames |

X is JEV-ROUTE or NOUL-30. Expected savings of RANDOM@X and META-MATCHED@X equal X's in every cell (self-test 4). LENGTH@X matches to
within one row per cell, and its realized savings are reported. The matching probabilities and LENGTH's row choice are computed once on
the full test set and held fixed in every bootstrap draw (as in Track R's `frame()`). RANDOM@X and META-MATCHED@X are expected values,
so their intervals are narrower than a real random router's; RESULTS.md says so.

**Positive control, computed by JCRIT from Claude's labels before any Jev output** (`jcrit_work/pc_*.out`, same kit, B = 2,000, seed
0). These are what a labeller as good as Claude reaches on the same rows, so they set what each bar can detect:

| contrast, Claude's labels as X | checkroute test | fresh FELM + RM-Bench (830) |
|---|---|---|
| X − ALWAYS-R (A) | −0.32 [−0.58, −0.09] at 13.2% | +0.00 [−1.30, +1.21] at 12.0% |
| X − RANDOM@X (B) | +0.29 [+0.09, +0.49] | +1.23 [+0.08, +2.34] |
| X − META-MATCHED@X | +0.11 [−0.07, +0.29] (D-cr set: +0.09 [−0.10, +0.27]) | +0.56 [−0.86, +1.91] (D) |
| X − LENGTH@X | +0.23 [−0.06, +0.52] | not computed |
| LENGTH@X − ALWAYS-R | −0.55 [−0.86, −0.27] | not computed |

Reading: on checkroute, Claude clears B by a narrow margin and does **not** clear META-MATCHED or LENGTH. A Jev with half of Claude's
signal lands B unresolved. A holds for almost any router at about 13% savings (LENGTH holds it), so A alone says little; B carries the
routing claim.

## 4. Outputs and bars

**4.1 Intervals:** 95% question-cluster bootstrap, `K.boot` over `qcluster` (kit `overturn/sweep/kit/kit.py`, sha256 `e7876b71...339fd`,
B = 2,000, seed 0), judges pooled as rows. Token and dollar shares use `K.ratio`, contrasts between item groups `K.contrast`. The two
sets are always reported separately, never pooled together (different judges and splits). Points.

**4.2 Tables** (written to `JC/out/`), for each set, pooled and per benchmark, and per judge:
1. **Routing** (`routing.csv`): accuracy of every policy; X − ALWAYS-R, X − RANDOM@X, X − CLAUDE-ROUTE, X − METADATA,
   X − META-MATCHED@X, X − LENGTH@X for X in {JEV-ROUTE, NOUL-30}; share of reasoning tokens and of calls saved by each policy.
2. **Dollars** (`dollars.csv`): reasoning dollars saved = output price × `rsn_tokens` of the rows routed to the gut. A routed row swaps
   the reasoned read for a 1-token gut read on about the same prompt, so input cost cancels and output tokens carry the saving.
   Prices per 1M output tokens: oss20 $0.45, oss120 $0.84, q36 $1.335, nemoS $1.44 (Tinker ledger fit,
   `overturn/novel5/research/M1r7_work/f01_prices.out`), gpt-5.4-mini $4.50 (list proxy, `overturn/docrobust/plan/KIT2_work/kit_before/cost.py`).
   Jev cost = the classifier's own measured input tokens × $0.042 per 1M, **charged once per test row** (each judge deployment pays its
   own call; conservative). Report gross saved, Jev cost, net saved, net as a share of ALWAYS-R dollars, and per 1,000 items per judge.
   Claude's labelling cost was never measured, so report the **break-even labeller cost**: the gross dollars saved per 1,000 items, the
   most any labeller could cost before the routing loses money.
3. **Agreement with Claude** (`agreement.csv`, `agreement.json`): on Claude's units (uid), Jev's label vs the first Claude label,
   two-way (MIXED folded into REASONING) and three-way: agreement, Cohen's κ with a cluster bootstrap interval, confusion table. Split
   by format: on pairwise units both saw the same text; on pointwise units Claude also saw the answer. On the QA units, all three
   pairs: Jev vs Claude 1, Jev vs Claude 2, Claude 1 vs Claude 2 (0.83 checkroute, 0.875 fresh), as the ceiling. Also AUROC of
   `1 − p_check` for Claude's HOLISTIC.
4. **Mechanism** (`mechanism.csv`):
   - M1: reasoning's gain (reasoned − tuned gut) on Jev-HOLISTIC vs Jev-REASONING rows, and the contrast, pooled (as `split_table`).
   - M2, the per-question test: the same contrast **within benchmark**, benchmarks weighted equally, over benchmarks with at least 50
     rows in each class. A per-question reader must sort the gain inside a benchmark; a reader that only recognises the benchmark cannot.
   - M3, benchmark recognition: per subset, the share of questions carrying the subset's majority Jev label, against the same for
     Claude. Jev near 100% where Claude is not suggests label by benchmark identity.
5. **Savings curve** (`curve.csv`, `figs/curve.png`): NOUL at `t10` to `t90` on each test set: realized tokens saved (the x-axis) and
   accuracy − ALWAYS-R with intervals, beside RANDOM and LENGTH at the same savings and the single points of JEV-ROUTE, CLAUDE-ROUTE and METADATA.
6. **Stability** (`stability.json`): the retest sample (section 5). Choice label agreement and κ, and the correlation of `p_check`.
7. **Hand check** (`handcheck.csv`), **blind**: per benchmark, the 5 units with the smallest sha256 of `BRIEF45:HC:<uid>` among units
   where Jev and Claude disagree two-way. The reader sees the shown question text and the rubric only, not either label, not the
   benchmark, and writes its own label; `analyze.py` then scores it against Jev and Claude. The reader is itself a Claude model, so a
   tilt toward Claude's labels is expected; RESULTS.md says so. Descriptive.
8. **Cost and latency** (`cost.json`): calls, input tokens, dollars, p50 and p95 latency, per classifier and set.
9. **Exposure checks** (`exposure.json`, section 4.7): BFF flag, paraphrase stability, length AUROC of Jev's labels.
10. **By format** (`routing.csv` rows): JEV-ROUTE, CLAUDE-ROUTE and E split by pairwise vs pointwise. On pointwise units Claude's
    labellers saw the answer and Jev did not, so E there compares unequal inputs.

**4.3 Bars, pre-registered** (`summary.json`), for JEV-ROUTE, each set separately:
- **A, within 1 point of always reasoning:** JEV-ROUTE − ALWAYS-R. Holds if the lower bound ≥ −1.0, fails if the upper bound < −1.0,
  else unresolved.
- **B, beats random at matched savings:** JEV-ROUTE − RANDOM@JEV. Beats if the lower bound > 0, worse if the upper bound < 0, else
  unresolved.
- **Routing works on a set** if A holds and B beats.
- **D, beats metadata on the fresh mixed sets (new):** on FELM + RM-Bench fresh test rows (830, Track R's frozen mixed-type set),
  JEV-ROUTE − META-MATCHED@JEV. Beats if the lower bound > 0, worse if the upper bound < 0, else unresolved. **No bounded-null
  outcome on D:** Claude's labels give +0.56 [−0.86, +1.91] here, a half-width of about 1.4, so an interval inside [−1.0, +1.0] is out of
  reach at n = 830 and the category was removed. The matched form is the bar because raw JEV − METADATA mixes accuracy with savings: a router
  that sends fewer items to the gut looks better on accuracy for free. Raw JEV-ROUTE − METADATA is reported beside it.
- **C, savings floor (reported, not a bar):** JEV-ROUTE saves ≥ 30% of reasoning tokens (point).
- **D-cr, the powered version of D (secondary, pre-registered):** on checkroute test rows of the 9 benchmarks whose TOPIC metadata
  splits them (`topic_route` true on some rows and false on others: `bff`, `financebench`, `healthbench`, `helpsteer3`, `judgebench`,
  `legalbench`, `mtbench`, `ppe`, `rewardbench2`; 20,775 rows), JEV-ROUTE − META-MATCHED@JEV. Beats if the lower bound > 0, worse if
  the upper bound < 0, **bounded null** if the interval lies inside [−0.5, +0.5], else unresolved. Claude's labels give +0.09
  [−0.10, +0.27], so a bounded null is reachable. Caveat: these are public benchmarks (section 4.7). Also reported without `bff`.

Secondary, reported with the same rules, never changing a primary verdict:
- **NOUL-30:** A, B and C on each set, and D against META-MATCHED@NOUL.
- **E, Jev replaces Claude:** on checkroute test, all three of: B beats; JEV-ROUTE − CLAUDE-ROUTE lower bound ≥ −0.15; JEV-ROUTE
  tokens saved within 3 points of Claude's (point). The margin is about half of Claude's own gain over random (+0.29), so E means Jev
  keeps at least half of Claude's signal. The earlier −0.5 margin was wider than Claude's whole gain over random: a router with no
  signal at Claude's savings would have passed it. The −0.5 reading is reported beside it, labelled descriptive. Reported on fresh too.
- **LENGTH:** X − LENGTH@X, beats if the lower bound > 0, **worse** if the upper bound < 0, else unresolved. Claude itself is
  unresolved here (+0.23 [−0.06, +0.52]), so unresolved is the expected result for a good labeller and says nothing against Jev.
  Only worse means Jev does less than question length. Also reported: AUROC of shown length for Jev-HOLISTIC beside the same for
  Claude-HOLISTIC (0.77 on test); a Jev value well above Claude's says Jev's labels lean on length.

**4.4 Power, stated before the run.** Half-widths from Claude's labels on the same rows (table in section 3): about 0.25 points for
A on checkroute, about 0.2 for B, 0.2 for D-cr, 0.3 for LENGTH; about 1.2 for A on fresh (Claude itself landed unresolved) and about
1.4 for D on 830 rows. **D will almost surely be unresolved,** and fresh A likely so. The question D asks (does a per-question read add
anything beyond metadata?) is answered with power by D-cr and M2 on checkroute, labelled secondary, with the exposure caveat in 4.7.
B is powered only for a Jev close to Claude: Claude's own margin is +0.29 with a lower bound of +0.09.

**4.5 What each outcome means for the project**

| outcome | reading | what changes |
|---|---|---|
| checkroute A holds, B beats, E holds | Jev is a near-free stand-in for Claude, on public benchmarks it may have seen | the router is label-free at use time; savings net of Jev's cost are real; the Gut Check design can ship with Jev in front once the result holds without BFF and the paraphrase check is clean |
| A and B hold but E fails | Jev routes usefully but worse than Claude | Jev is the cheap default; Claude-grade labels buy the gap, priced by the break-even cost |
| B worse on checkroute | question-only Jev routes worse than chance within benchmark | drop Jev as classifier; a null here does not clear answer-aware Jev or larger labellers |
| B unresolved on checkroute | Jev's signal is absent or under about half of Claude's; not distinguishable at this n | do not ship Jev in front; metadata routing (META-MATCHED beats random by +0.18 [+0.07, +0.30] with Claude's savings) is the label-free fallback where metadata exists |
| JEV-ROUTE worse than LENGTH (upper bound < 0) | Jev does less than question length | same as B worse; unresolved vs LENGTH is the expected result even for Claude and changes nothing |
| NOUL-30 holds A on checkroute, realized savings ≥ 30% | 30% savings are reachable within 1 point | first rule to clear BRIEF33's floor; becomes the default operating point. If realized savings land under 30%, the reading is "within 1 point at the realized share", not the floor |
| NOUL-30 fails A on checkroute | the gut cannot take 30% of reasoning from question-only signals | with BRIEF33's MIXED-to-gut result (−0.63 [−1.10, −0.17] at 31%), says 30% is out of reach on this mix; report the largest `t_s` on the curve whose lower bound clears −1.0 (descriptive, read off test) |
| D beats | per-question reading adds value where metadata exists | answers Track R's open question in Jev's favour |
| D bounded null, or M2 near 0 | Jev adds nothing over metadata where metadata exists | Jev's value is benchmarks with no metadata (most real traffic); route by metadata when it exists |
| D unresolved | no evidence either way at n = 830 | next step is a larger fresh mixed set, sized from this interval |
| D-cr bounded null | on public benchmarks with metadata, Jev adds under half a point over matched metadata | same reading as D bounded null, with power |
| M3 near 100% within subsets where Claude is not, or paraphrase agreement well below retest | Jev may label by recognising items or benchmarks | treat every positive result as an upper bound for unseen traffic (section 4.7) |

**What a null means, and what it does not.** Exposure to our benchmarks can only help Jev here (section 4.7), so a null is robust to
contamination and a positive is not. Claude's labels are the positive control: they clear B on checkroute, so the checkability
signal exists on these rows, and a Jev null says question-only Jev does not read it well enough. It does not say label-free routing is
impossible (metadata already routes better than random), and it does not clear Jev with the answer in the state, which is still cheap
for pointwise items.

**4.6 Secondary checks** (`sens.csv`, none changes a bar): without truncated questions; checkroute without LegalBench (as BRIEF33);
checkroute without BFF (section 4.7); benchmarks weighted equally; fresh C1 with low effort as the reasoning arm (as Track R).

**4.7 Exposure: Jev may have seen our benchmarks.** Jev's training data is not documented in the repo. All 14 checkroute benchmarks
and all 6 fresh benchmarks are public, so **"fresh" means fresh to us, not to Jev**, and the fresh set is not a contamination control.
BFF-Bench is Kensho's own benchmark and Jev is Kensho's judge, and BRIEF43 already treated BFF as seen data. How exposure could bias
this study: the classifier sees questions only and is scored on our judges' outcomes, not Jev's, so memorised gold cannot be copied
in. The paths that remain are (a) labelling by recognised benchmark, which pushes JEV-ROUTE toward METADATA and is caught by M3, M2
and D-cr, and (b) a judge's learned sense of which items are hard to grade leaking into `p_check`, which can only make routing look
better. Checks, all reported in `exposure.json`, none a bar:
- **BFF:** every checkroute headline is also given without `bff`, and BFF's per-benchmark rows are labelled "seen by Jev's maker".
- **Paraphrase stability:** 100 checkroute test questions (the smallest sha256 of `BRIEF45:para:<qkey>` within the retest sample) are
  paraphrased by an agent before the freeze, seeing only the question text: same task, numbers, constraints and output format, new
  wording and order where possible. Saved in `JC/data/paraphrase.parquet` (`qkey`, `text`) and hashed in FREEZE.json. Both
  classifiers run on them (200 calls, under $0.02). Compare Choice agreement and `p_check` correlation, original vs paraphrase, with
  original vs retest on the same 100. A gap over 10 points of agreement is read as item recognition or a damaged paraphrase; the 10
  flips with the smallest sha256 are shown in RESULTS.md so a reader can tell which.
- **Ask:** before RESULTS.md, record in it whether Keyu or TypeSafe can say if jev-1.13.0 was trained on any of the 20 benchmarks.
  "Unknown" is a valid answer and is stated.
- **Wording:** every claim of label-free routing carries "on public benchmarks Jev may have seen".

**Exploratory, labelled as such:** MIXED also to the gut; a P(HOLISTIC) curve from the Choice probabilities; per-subset tables.

## 5. Run plan (Phase 2, cap $5)

1. **Freeze check:** JRUN checks every sha256 in `JC/FREEZE.json` and that `JC/jev/` holds no real output, and says so first in RESULTS.md.
2. **Pilot, 40 dev questions:** checkroute dev only, round-robin across the 14 benchmarks by smallest sha256 of `BRIEF45:pilot:<qkey>`
   (flag `pilot` in `questions.parquet`). Both classifiers. Checks, mechanical only: 40 of 40 answered; Choice returns the three keys
   with probabilities summing to 1 ± 0.01; `p_check` in [0, 1]; model string `jev-1.13.0`; projected full cost under $1. On a failure, fix
   the client and rerun the pilot. The texts in section 1 do not change. Pilot answers are cached and reused.
3. **Full run:** every question in both sets, both classifiers, `--workers 8`, cached per (classifier, qkey), resumable. Stop if the
   spend passes $5.
4. **Retest:** 200 questions with the smallest sha256 of `BRIEF45:retest:<qkey>` over both sets, both classifiers, called a second
   time into separate cache files. If Choice agreement is below 90%, RESULTS.md says so first.
4b. **Paraphrase:** the 100 paraphrased questions of section 4.7, both classifiers, into `JC/jev/{choice,noul}_para.jsonl`.
5. **Analysis:** `analyze.py` once, unchanged. Then RESULTS.md, AUDIT.md (independent recompute), SUMMARY.md.

**Cost estimate:** 7,908 questions × 2 calls, about 1.5M question tokens per pass plus about 200 instruction tokens per call, so about
4.7M input tokens, **about $0.20** at $0.042 per 1M. Retest adds about $0.01, paraphrase under $0.01. JBUILD replaces this with a token count of the real texts.

## 6. Code paths (JBUILD)

| step | path | notes |
|---|---|---|
| questions | `JC/code/build_questions.py` | writes `JC/data/questions.parquet` (`qkey`, `text`, `pilot`, `retest`) and `JC/data/qmap.parquet` (`qkey` to set, item, uid, bench, `n_chars`, `q_trunc`, dev or test) |
| paraphrases | `JC/data/paraphrase.parquet` | written by an agent before the freeze from the 100 selected texts only (section 4.7) |
| client | `JC/code/run_jev_classify.py` | `--classifier choice,noul`, `--mock`, `--limit`, `--pilot`, `--retest`, `--para`, `--workers 8`, `--model jev-1.13.0`. Key from `.env` `TYPESAFE_API_KEY`, never printed or logged. Outputs `JC/jev/{choice,noul}[_retest][_mock].jsonl` |
| analysis | `JC/code/analyze.py` | `--mock` reads mock outputs; `--selftest`; real run writes `JC/out/` |

**Self-tests (`JC/code/selftest.txt`, must PASS before the freeze):**
1. Claude's labels fed in as Jev's give JEV-ROUTE = CLAUDE-ROUTE on every row, and reproduce checkroute −0.32 [−0.58, −0.09] at 13.23%
   and fresh +0.06 [−1.07, +1.18] at 27.94%, CLAUDE − RANDOM +0.89 [+0.12, +1.67].
2. Labels copying metadata give JEV-ROUTE = METADATA and META-MATCHED@JEV = METADATA on every row.
3. All REASONING gives JEV-ROUTE = ALWAYS-R and 0 saved; all HOLISTIC gives TUNED-GUT.
4. RANDOM@X and META-MATCHED@X expected tokens equal X's in every cell; LENGTH@X within one row per cell.
5. `p_check` = 1 − 1[Claude HOLISTIC] with the threshold at 0.5 gives NOUL = CLAUDE-ROUTE.
6. The tuned gut and `r` equal both frozen frames on every row.
7. Random labels run every table; JEV − RANDOM@JEV interval covers 0.
8. The mock client output runs `analyze.py` end to end.
9. Claude's labels fed in as Jev's reproduce the positive-control table in section 3 to within 0.05 points (the LENGTH rows may
   differ slightly: JCRIT used raw `q_chars`, the frozen rule uses shown length), and the D-cr set has 20,775 rows.
10. The client never reads `paraphrase.parquet` together with `qmap.parquet`; paraphrase answers never enter a routing table.

## 7. Rules

- **Blinding:** the client sends section 1's state only. It never opens `qmap.parquet`, the reads, the items tables or any label file.
- **Freeze inputs:** `FREEZE.json` also hashes `JC/data/paraphrase.parquet` and `JC/jcrit_work/pc_*.out`.
- **No changes after real Jev output exists:** no new policy, threshold rule, cell key, row filter, price or bar. A bug fix in
  `analyze.py` is allowed only with the diff, the reason and both results in RESULTS.md.
- **Keys:** never printed or logged.
- **Folders:** do not touch `notebooks/`, `exports/` or `share/`.
- **Writing:** Isaac's style, no dashes as punctuation. Numbers carry 95% intervals. Every deliverable ends with `<!-- done -->`.

<!-- done -->
