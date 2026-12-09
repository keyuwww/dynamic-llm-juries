# AUDIT: BRIEF43 Track R (per-question checkability routing on fresh mixed benchmarks)

Nov 29, 2026. Agent RAUD, team FR. $0, no model calls. Code and logs in `R/audit_work/`.

**Grade: A.** Every number in `R/RESULTS.md` reproduces exactly from my own code (1,366 of 1,366 values in `R/out/ana_*` match at display
precision). The freeze is intact, `frozen.py` ran once unchanged, no labeller touched data or verdicts, and the verdict ("routing does
not work", bar A unresolved) follows the protocol and holds under every bootstrap seed I tried. Three text fixes are needed. None
changes a number or a bar.

TLDR: the negative result is solid. The blinding paragraph undercounts how many labellers read the full protocol (all 10, not 5), and
"did not pass, but only just" is generous: under BRIEF33's full bar the 27.9% saving would be a fail, not a near miss.

## What I recomputed

- **Own code:** `audit_work/recompute.py` rebuilds the test frame from `reads.parquet` and `labels/B*.jsonl` without importing
  `frozen.py` or `kit.py`: logistic cut-off fit per source × judge × benchmark on the cal rows, the five policies, matched-savings
  RANDOM per cell, ORACLE-SUBSET, a cluster bootstrap written from the stated procedure (B = 2,000, seed 0, contrasts on seeds 0 and 1),
  token ratios, s*, equal-weight benchmarks, Cohen's κ. Output `audit_work/recompute.json`.
- **Comparison:** `audit_work/compare.py` checks every interval triple, share and count in `ana_routing.csv`, `ana_pooled.csv`,
  `ana_by_bench.csv`, `ana_by_juror.csv`, `ana_sens.csv` and `ana_reliability.json`. Result: 1,366 values, 0 mismatches
  (`audit_work/compare.log`).
- **Against the sources:** my tuned gut and reasoned verdict equal C1 `out/rows.csv` on 1,440 of 1,440 rows and C3 `out/frame.csv` on
  330 of 330. C1 ALWAYS-R 78.26 and tuned gut 68.82 match C1 `CONF.md` (78.3, 68.8).
- **Every figure in RESULTS.md checked by hand against my output.** All match, including:
  - headline: CLAUDE − ALWAYS-R +0.06 [−1.07, +1.18], tokens saved 27.94% [24.18, 31.98], calls saved 30.1%, CLAUDE − RANDOM
    +0.89 [+0.12, +1.67], METADATA 31.06% saved, CLAUDE − METADATA +0.51 [−0.40, +1.47], s* 0.0 [0.0, 11.1];
  - pooled split: HOLISTIC gain −0.19 [−4.05, +3.75], REASONING +12.69 [+9.90, +15.69], contrast +12.88 [+8.06, +18.01], shares 29.7%,
    30.1%, 15.5%;
  - all four routing sets, all six benchmark rows, all three judge rows, the per-benchmark class gains, the three secondary checks;
  - counts: 1,770 rows, 1,050 items, 980 clusters, 1,007 units, 40 units shared by C1 and C3, 1,675 rows without truncation;
  - reliability: n = 101, 95.0% and κ = 0.875 two-way, 92.1% and κ = 0.859 three-way, and the confusion table (orientation checked:
    rows are the first labeller);
  - exploratory tally: 82.5% of Claude's saved tokens on SciArena (metadata 83.9%).
- **Bootstrap noise on bar A** (`audit_work/seeds.py`): seeds 0 to 5 at B = 2,000 and B = 10,000 give lower bounds from −1.13 to
  −1.02. None reaches −1.0, and a normal approximation gives [−1.10, +1.21]. "Unresolved" is not a seed artefact. Bar B's lower bound
  stays between +0.09 and +0.14, so "beats" is stable too.

## Freeze

- **sha256:** all 20 entries in `R/FREEZE.json` match the files on disk (protocol, `frozen.py`, both tables, `units.parquet`, three
  build scripts, `qa_sample.jsonl`, `MANIFEST.json`, `kit.py`, nine batches).
- **Order:** freeze 17:15:41. First label file 17:17:55 (B002), last 17:22:20 (QA.jsonl). Outputs 17:24:29.
- **One run:** RANA's log shows a single `frozen.py` call, then reads of the outputs. No edit to any frozen file. The only extra code
  is the SciArena tally, which RESULTS marks exploratory.
- **Bars match the protocol:** `bars()` applies A, B, C and the secondary bar as written in PROTOCOL 3.5. The rubric is verbatim from
  `overturn/checkroute/PROTOCOL.md`.

## Blinding

From the tool calls in `out/RLB001.jsonl` to `out/RLB009.jsonl` and `out/RQA.jsonl` (`audit_work/blind.py`, `blind.log`, `tools.log`):

- **Clean on data:** no labeller opened `reads.parquet`, `items.parquet`, `units.parquet`, `R/build/`, `R/analysis/`, `R/out/`,
  `ENG.md`, `gutpaper/promote/` or another batch's labels. Each touched only its own batch and its own `/tmp` script.
- **QA labeller:** listed `R/labels/` file names before labelling, wrote `QA.jsonl` (17:22:20, sha printed), and only then read
  `labels/B*.jsonl` for agreement (17:22:38). This is what PROTOCOL 1 allows.
- **Label alignment:** labels are index-keyed tables (line number to label), not uid-keyed as RESULTS says. I checked that every
  `labels/B###.jsonl` lists the same uids in the same order as its batch, spot-read the last three lines of every batch and all 120
  hand-check units: every "why" fits its question. No off-by-one.
- **Deviation, undercounted in RESULTS:** PROTOCOL 1 says a labeller reads "only its own input file and this section". All 10
  labellers read the full `BRIEF43.md` and the full `PROTOCOL.md` (RLB001, 002, 006, 008, 009 and RQA via `cat`, the rest via `read`).
  RESULTS names only five. RANA's search likely caught only `read` tool calls. The cause is the driver header ("Read BRIEF43.md fully
  first"), not the labellers.
- **Why it matters a little:** PROTOCOL section 2 lists the metadata HOL classes (SciArena, FELM writing_rec, RM-Bench chat) and says
  HOLISTIC goes to the gut. Labellers could not see which item came from which benchmark, but they knew the metadata map. That weakens
  the reading "Claude independently rediscovers the metadata". It does not touch the bars, and SciArena's open research questions are
  HOLISTIC under the rubric on their face.

## Claims checked beyond the numbers

- **Hand check:** my selection by `sha256("BRIEF43:HC:<uid>")` gives the same 120 units and labels as `ana_handcheck.csv`. I agree with
  RM-Bench 17/20 (bubble solution, salmon, leg raises as HOLISTIC) and the FELM, SciArena, VerifyBench and SummEdits notes. One
  inconsistency: MM-Eval "¿Cuál es la mejor manera de cocinar un pollo?" is HOLISTIC, the same how-to pattern RANA marked wrong on
  RM-Bench. By RANA's own standard MM-Eval is 19/20. No benchmark falls below 17.
- **Examples:** all six uids, labels and "why" quotes match the label files, and all six are in the hand-check sample.
- **Convention drift:** confirmed and wider than stated. Harmful or jailbreak items went to HOLISTIC in B001, B002, B003 and B005, and
  to MIXED in B006, B007 and B008 (B004 and B009 split). Batch order is hash-random, so this is noise in routing, not bias.
- **"The labels sort questions correctly":** supported within the mixed benchmarks, not only by the SciArena mix. Reasoning's gain is
  higher on REASONING than HOLISTIC items within FELM (+16.17 [+6.66, +26.54]) and RM-Bench (+13.45 [+1.61, +24.35]).

## Fixes needed in RESULTS.md (text only)

1. **Blinding:** say all 10 labellers read the full brief and protocol, which breaks PROTOCOL 1's "this section only" rule, and that
   the protocol shows the metadata HOL classes. Replace "Five labellers" in the caveats.
2. **Framing of the miss:** BRIEF33's bar (`overturn/checkroute/PROTOCOL.md` 3.5) fails a router that saves under 30%. BRIEF43's
   protocol demoted that floor to "reported only" before labels, which the brief's wording allows. RESULTS should say that under
   BRIEF33's full rule the result is a fail on savings (27.9%), so "only just" applies to bar A alone.
3. **Small items:** labels are index-keyed, not uid-keyed. The brief asks for BRIEF27's R1 to R12 "where relevant", and RESULTS does
   not map them. The ones that bite here are R4 (the two gpt-oss judges point in opposite directions, +1.25 vs −1.25, and both judge
   families are OpenAI) and R3 (SciArena gold is crowd votes, already a caveat).

## What did not change

No number, interval, bar verdict or conclusion. Routing by Claude's labels still does not pass the pre-registered test. It beats
random at matched savings and does no better than the benchmarks' metadata.

<!-- done -->
