# QA: second labels on the X2 QA sample

Nov 30, 2026. Agent LQA, team RB. **$0:** no model calls (labels written by this `pi` session).

**TLDR:** two-way agreement with the batch labels is **92.2%**, Cohen's kappa **0.76 [0.65, 0.85]** (MIXED folded into REASONING).
Three-way agreement is 81.2%, kappa 0.68 [0.60, 0.75]. That clears checkroute's 0.5 flag (PROTOCOL §3.7). Every disagreement runs one
way: the batch labeller said HOLISTIC and I said MIXED or REASONING. No item the batch labels call checkable is HOLISTIC in mine.

## Labels

`X2/labels/QA.jsonl`: 309 lines, every QA uid once, `{"uid", "label", "why"}`, why at most 15 words. Rubric from `X2/RUBRIC.md`
(BRIEF33 verbatim), from the question text only. I read only `X2/qa_sample.jsonl`, `RUBRIC.md` and `LBAT.md` before `QA.jsonl` was
written, then read `labels/B*.jsonl` for the comparison.

| label | QA (309) | batch labels, same uids |
|---|---:|---:|
| REASONING | 197 | 159 |
| MIXED | 63 | 77 |
| HOLISTIC | 49 | 73 |

## Agreement

All 309 QA uids are in the 21 batch files, once each (3,093 batch uids, no duplicates). Intervals: 95% bootstrap over units, B = 2,000,
seed 0.

| comparison | agreement | kappa |
|---|---|---|
| **two-way** (CHECK = REASONING + MIXED vs HOLISTIC) | **0.922** [0.890, 0.951] | **0.757** [0.652, 0.846] |
| three-way | 0.812 [0.767, 0.854] | 0.678 [0.602, 0.749] |

Confusion (rows batch label, columns QA label):

| | REASONING | MIXED | HOLISTIC |
|---|---:|---:|---:|
| **REASONING** | 158 | 1 | 0 |
| **MIXED** | 33 | 44 | 0 |
| **HOLISTIC** | 6 | 18 | 49 |

## Where we disagree

- **The 24 two-way flips** are all batch HOLISTIC vs QA CHECK, so my HOLISTIC set is a strict subset of the batch HOLISTIC set on this
  sample (49 of 73).
- **18 are QA MIXED:** advice with a factual core, such as plumbing or concrete layout, Docker vs Poetry, Bible translation with Hebrew
  word evidence, word usage nuance, contractor liability. I counted the factual core and the batch labeller weighed the judgement.
- **6 are QA REASONING:** world facts not derivable from the text (a ferry route and visa rule, a Singapore immigration rule, a
  genealogy database count, whether music departments teach instruments, wood moisture from a photo, preheating canning jars). The
  rubric says "derive or verify from the item", which supports the batch labeller's stricter reading on these.
- **Within CHECK,** 33 batch MIXED are QA REASONING. This does not touch the analysis, since MIXED pools with REASONING.

## For FRZ

- The batch labels are the more inclusive HOLISTIC rule. If the borderline items carry some reasoning gain, they raise gain(HOL) and
  lower S, so the batch labels lean conservative for the P1a and P1b "holds" bars. That is an argument, not a measurement.
- A possible sensitivity row is "HOLISTIC by both labellers", but it exists only on these 309 units.

## Caveat

- **Shortened view:** I read the 83 questions over 1,400 characters (whitespace collapsed) as their first 1,000 and last 400
  characters, a shorter view than BRIEF33's 4,000-character cut. The cut parts were mostly code, data and links. Two-way agreement is
  91.6% on those 83 and 92.5% on the other 226, so the shortened view shows no sign of driving the disagreement. Relabelling now would no
  longer be blind, so the labels stand as written. Logged in `DEVIATIONS.md`.

## Files

`X2/labels/QA.jsonl`, this page, `X2/qa_work/qa_labels_raw.txt` (labels by sample index), `X2/qa_work/agree.py` (rerun from `X2/`:
`python3 qa_work/agree.py`), `X2/qa_work/agree.json` (numbers, confusion and the 24 flipped uids).

<!-- done -->
