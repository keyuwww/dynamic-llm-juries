# LBAT: X2 label batches

Nov 30, 2026. Agent LBAT, team RB. **$0:** no model calls.

**TLDR:** every X2 unit is in a blinded batch: **3,093 units in 21 batches** (`X2/batches/B001.jsonl` to `B021.jsonl`, 147 or 148
each), plus a **309-unit QA sample** (10%, `X2/qa_sample.jsonl`) for the second labeller. `X2/MANIFEST.json` lists both. The rubric is
BRIEF33's, verbatim, written out for the labellers in `X2/RUBRIC.md`.

## What is in the batches

- **Units:** all 2,763 SE pairs (cal and test, since SE's split is set from these labels) and all 330 SmallMath pairs. One unit per
  item, keyed by the item's own `uid`, so labels join directly to `se_items.parquet`, `sm_items.parquet` and
  `X3/work/controls.py final`. No question text repeats, so every unit is one item.
- **Lines:** `{"uid", "question"}` only. Pairwise items show the question alone (BRIEF33 PROTOCOL §1). No site, source, level, split,
  gold, votes, links or answers. A code check asserts the two keys on every line.
- **Long questions:** BRIEF33's cut. Over 4,000 characters shows the first 1,500 and last 2,500 with an omission marker. 113 SE
  questions are cut, no SmallMath ones.
- **Order:** units sorted by a salted hash (`BRIEF46-LBAT:order`), so SE and SmallMath mix in every batch (6 to 20 SmallMath per
  batch). Batch size 147,548 to 202,912 shown characters, median 175,940 (checkroute's were 159,090 to 213,720).
- **QA:** a simple random 10% by a second salted hash, written in that hash order: 309 units (283 SE, 26 SmallMath; 150 CHK-site and
  133 HOL-site). The analysis compares QA labels to the batch labels on the same uids (agreement, kappa two-way and three-way).

## Checks

- Every uid appears in exactly one batch, and the batch uids equal the item uids of both tables. QA uids are unique and a subset.
- All 320 uids in `X3/work/ctrl_pool.csv` are in the batches, so the X3 control pick can run on these labels.
- The build is deterministic: a rerun gives the same bytes. Hashes are in `X2/label_work/build.json`.

## Notes for the labellers and FRZ

- **Not blinded:** `X2/label_work/units.parquet` (uid to source, batch, QA flag, truncation) and `build.json`. Labellers must not read
  them. `RUBRIC.md` says so, with the other files to avoid.
- **Source cues in the text:** 220 SE questions mention Stack Exchange or Stack Overflow in their own text (mostly links), and contest
  math reads as contest math. The text is shown as the judges see it, so this is left in. The rubric still asks for a label from the
  text, not a guess at the source.
- **More units than the plan's estimate:** 3,093, against "about 1,700", because DSE pulled 2,763 SE pairs and every pair needs a label
  before FRZ can pick cal and test. Claude cost scales with it (logged in `DEVIATIONS.md`).
- **Rerun:** `../.venv/bin/python -W ignore overturn/robustrun/X2/label_work/make_batches.py` from `interp_oct17`.

## Files

`X2/batches/B001.jsonl` to `B021.jsonl`, `X2/qa_sample.jsonl`, `X2/MANIFEST.json`, `X2/RUBRIC.md`, `X2/label_work/make_batches.py`,
`X2/label_work/units.parquet`, `X2/label_work/build.json`.

<!-- done -->
