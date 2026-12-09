# BRIEF34: two new axes for the Gut Check, question difficulty and an expert reference answer

Nov 24, 2026. Root `overturn/gutaxes/`. Isaac asked for a team to plan, then run, two questions that build on BRIEF33
(`overturn/checkroute/RESULTS.md`, audit A).

## Where we are

On 14 benchmarks, with Claude's blind per-item labels:
- **Reasoning adds +10.5 points** over the tuned one-token gut on checkable (REASONING or MIXED) items, and **+1.8** on HOLISTIC ones.
- **Routing per item** loses −0.3 points against always reasoning and beats the topic rule by +3.0 where that rule failed, but saves only
  13% of reasoning tokens.
- **Post hoc,** the plain gut on HOLISTIC + MIXED items saves about 31% at −0.5 points [−0.74, −0.28], with no labels at all.

Every judge read so far is **reference-free**: the judge sees the question and the answer only.

## Question 1: is difficulty a better split than checkability?

Segment items by difficulty and test whether the gut vs reasoning gap tracks difficulty better than checkability, or in combination with
it. For example: on easy checkable items the gut may suffice, and on hard holistic items reasoning may help.

- **Difficulty measures for analysis (labels allowed for scoring only):**
  - cross-examinee accuracy, where several answers per question exist;
  - benchmark-provided levels, such as MATH levels and BBEH tasks;
  - human difficulty tags where they exist.
- **Label-free measures usable for routing:**
  - a blind Claude difficulty rating per item (easy, medium, hard, with a rubric);
  - item features (length, number of steps, constraints).
- **Do not use** the judge's own solve rate or its "belief" as the difficulty measure. That is Keyu's lane. Do not use the gut's confidence
  margin as a router. Confidence escalation is Ingrid's and Janys's lanes. Those may appear only as controls, credited.
- **Data:** this runs at $0 on the saved reads in `overturn/checkroute/data/reads_all.parquet` (33,154 reads, 14 benchmarks), joined to
  Claude difficulty labels made blind, as in BRIEF33.

## Question 2: does an expert reference answer flip the pattern?

This matches Kensho's original BFF-Bench setup, where the judge sees an expert answer. **Hypothesis:** with a reference, the gut is enough
on checkable items (math, code, numbers), because the judge only has to compare the answer to the reference. Reasoning may then matter
more on holistic items, or matter less everywhere.

- **Design:** the same items and judges, a gut read and a reasoned read, each with and without the reference. That is a 2 × 2 crossed
  with Claude's checkability label and, if it helps, with difficulty.
- **Reuse saved reference reads where they exist:** `fleet_oct15` judgments include `jev_p_ref`, and BRIEF20 gutnext has reference reads
  on BFF. Run new reads only where needed.
- **Benchmarks:** those with expert or reference answers (BFF-Bench first, as Kensho's setup, then for example MT-Bench reference-guided
  math, JudgeBench, RewardBench 2, MATH or GSM-style items, and a holistic set with references, if any exists).
- **Framing:** this is a mechanism test, not a label-free method. At use time a reference is an expert label. Isaac earlier rejected
  reference-based methods as unrealistic for deployment, so report it as "what the reference changes", and keep the label-free result
  separate.

## Process

1. **Plan as a team:** planners (difficulty, reference ablation, design and statistics, data inventory and costs), a literature check, a red
   team, a PI who writes `PROTOCOL.md` (frozen hypotheses, bars, splits, analysis paths, real-dollar costs), and an independent audit.
2. **Stage A ($0):** the difficulty analysis on saved reads (Claude difficulty labels, blind batches). Discovery on a dev half of the
   benchmarks, confirmation on the other half.
3. **Stage B (Modal):** the reference ablation, in the order pilot, gate, run (dev), skeptic, confirmation (held-out items), audit.
4. **Synthesis:** `RESULTS.md`, with a pooled figure and a by-benchmark figure, ready for a slide.

## Rules

- **Backend:** Modal only, through `tools/tinker_llm.py`. Tinker is disabled.
- **Budget:** **$40** of real dollars for this program, against the baseline in `overturn/gutaxes/budget.json` (`ledger/modal_meter.json`).
  Batch per model (each cold start costs about $0.7).
- **Robustness:** BRIEF27's R1 to R12 (frozen bars, splits fixed by hash, 2 or more judge families, noise floors, placebos, 95% cluster
  intervals, a skeptic, an audit).
- **Blinding:** Claude labellers never see gold, verdicts or benchmark names.
- **Folders:** do not touch `notebooks/`, `exports/` or `share/`. Do not open Chrome.
- **Writing:** Isaac's style, plain words, no dashes as punctuation. Every deliverable ends with `<!-- done -->`.
