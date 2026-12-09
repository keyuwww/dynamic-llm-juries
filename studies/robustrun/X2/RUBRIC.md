# X2 labelling rubric (for the batch and QA labellers)

Nov 30, 2026. Agent LBAT, team RB. This is the rubric PLAN §5 X2 names: BRIEF33's, verbatim from `overturn/checkroute/PROTOCOL.md` §1.

## Rubric (verbatim)

> REASONING = the answer can be checked (math, code, a rule or format constraint, a count, a fact the judge can derive or verify from the item); HOLISTIC = taste, style, open-ended quality or judgement with no checkable core; MIXED = both.

Judge only from the text: could a careful judge check the answer (math, code, a rule or format constraint, a count, a fact derivable or
verifiable from the item)? Do not guess the source.

## Units

- One line of `X2/batches/B###.jsonl` (or `X2/qa_sample.jsonl` for the QA labeller): `uid` and `question`. These are pairwise items, so
  the question is shown alone, with no answers (BRIEF33).
- A question over 4,000 characters shows its first 1,500 and last 2,500, with a `[... N characters omitted ...]` marker. Label what is
  shown.

## Output

- One JSON line per uid, every uid exactly once: `{"uid": ..., "label": "REASONING|HOLISTIC|MIXED", "why": "<= 15 words"}`.
- Batch labellers write `X2/labels/B###.jsonl` and `B###.md` (counts per label). The QA labeller writes `X2/labels/QA.jsonl` and
  `QA.md` (agreement and Cohen's kappa against the first labels, two-way with MIXED folded into REASONING and three-way).

## Blinding

- Read only your own input file and this page. Do not open `X2/se_items.parquet`, `X2/sm_items.parquet`, `X2/label_work/`, `X2/SE.md`,
  `X2/SMALLMATH.md`, `X2/sm_contest_dates.csv`, `X2/se_raw/`, `X2/sm_raw/`, `X2/sm_work/`, `X3/` or `freeze/`.
- Do not read another labeller's output. The QA labeller does not read `X2/labels/B*.jsonl` until `QA.jsonl` is written.
- MIXED is pooled with REASONING in the analysis. That is not your concern when labelling: pick the label the text supports.

<!-- done -->
