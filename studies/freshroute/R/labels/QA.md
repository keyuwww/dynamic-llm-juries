# QA: second labeller agreement (BRIEF43 Track R)

Nov 29, 2026. Agent RQA. The two labellers agree on 96 of 101 routing decisions: two-way κ = **0.88** [0.75, 0.97]. That clears the protocol's 0.5 floor (PROTOCOL 3.7), so RESULTS.md does not need the low-reliability warning.

## Numbers

| | agreement | Cohen's κ [95% unit bootstrap] |
|---|---|---|
| **Two-way** (MIXED folded into REASONING, as routed) | 96/101 = 95.0% | 0.875 [0.751, 0.973] |
| **Three-way** | 93/101 = 92.1% | 0.859 [0.756, 0.942] |

Bootstrap: 2,000 resamples of the 101 units, seed 0. This is descriptive. The frozen `reliability()` in `R/analysis/frozen.py` gives the official number.

Confusion (rows: first labels from `R/labels/B*.jsonl`, columns: QA):

| first \ QA | REASONING | MIXED | HOLISTIC |
|---|---|---|---|
| REASONING | 58 | 3 | 0 |
| MIXED | 0 | 10 | 4 |
| HOLISTIC | 0 | 1 | 25 |

QA totals: 58 REASONING, 14 MIXED, 29 HOLISTIC. First labels: 61, 14, 26. No item was labelled REASONING by one labeller and HOLISTIC by the other.

## Disagreements (8)

- **Routing changes (5):**
  - **Book recommendations (2):** first MIXED, QA HOLISTIC. The first labeller counted the book facts as a checkable core.
  - **Open research questions (2):** SOEC advantages and HPV with noncervical cancer. First MIXED, QA HOLISTIC.
  - **Why some people believe in a flat earth (1):** first HOLISTIC, QA MIXED.
  - Net effect: QA would send 3 more units to the gut than the first labels do.
- **No routing change (3):** summaries of a bill, a meeting and a chat. First REASONING, QA MIXED. Both route to reasoning.

The pattern: QA puts open literature questions and recommendations in HOLISTIC, and puts summaries in MIXED. The first labeller gives MIXED to anything with some checkable fact. Both rules fit the rubric, and the routing gap between them is small.

## Process and blinding

- **Input:** `R/qa_sample.jsonl` (101 units) plus the rubric in `R/PROTOCOL.md`. I read the whole protocol, not only section 1. It holds no labels or verdicts. I did not open `reads.parquet`, `items.parquet`, `build/`, `analysis/`, `out/`, `ENG.md` or the source folders.
- **Order:** I listed the file names in `R/labels/` once. I did not open any `B*.jsonl` until `QA.jsonl` was written. sha256 of `QA.jsonl` at that point: `10baafcc...a126ca6f5b34c`. It was not edited afterwards.
- **Files:** `QA.jsonl` (labels), `QA_make.py` (labels as written, with checks for 101 uids and at most 15 words per `why`), `QA_agree.py` and `QA_agree.log` (this agreement). Cost: $0, no Modal.

<!-- done -->
