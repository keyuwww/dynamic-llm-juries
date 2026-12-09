# QA: second labeller reliability (BRIEF33)

Nov 23, 2026. Agent QA. The second labels agree well with the first. Two-way kappa (MIXED folded into REASONING) is **0.83 [0.78, 0.88]**, well above the 0.5 bar. Three-way kappa is **0.80 [0.76, 0.83]**.

TLDR: 42 of 881 items (4.8%) change routing between the two labellers. Most of them are a few kinds of borderline item, not random noise. The biggest group is clinical rubric items whose criterion is about hedging, directness or concision.

## Method

- **Input:** `data/qa_sample.jsonl`, 881 uids (840 distinct question texts). I used the rubric in `PROTOCOL.md` §1 and judged from the text only.
- **Blinding:** I wrote `labels/QA.jsonl` before opening any `labels/B*.jsonl`. I did not open `units.parquet`, `items_all.parquet`, `reads_all.parquet`, `INVENTORY.md`, `build/` or `analysis/`.
- **Reading:** for each item I read a compressed view. Questions over about 450 characters showed the first 170 to 300 characters plus the last 150. The `[GRADING CRITERION]` block was always shown, up to 350 characters. Answers showed their first 100 to 120 characters. Long items were labelled from their task and constraints, not their full body.
- **Consistency:** items with identical question text got the same label (checked, 0 conflicts). After a first pass I changed 3 labels for consistency (uids at sample rows 86, 263, 629), all before seeing the first labels.
- **Join:** all 881 uids matched the first labels (`labels/B*.jsonl`, 8,808 labels, no bad or duplicate lines).
- **Intervals:** 95% bootstrap, B = 2,000, seed 0, clustered by question text.

## Agreement

| | agreement | Cohen's kappa |
|---|---|---|
| Two-way (MIXED → REASONING) | 95.2% [93.7, 96.6] (839 / 881) | **0.83 [0.78, 0.88]** |
| Three-way | 89.6% [87.5, 91.6] (789 / 881) | **0.80 [0.76, 0.83]** |

Confusion (rows: first labels, columns: QA):

| first \ QA | REASONING | MIXED | HOLISTIC | total |
|---|---|---|---|---|
| REASONING | 550 | 21 | 2 | 573 |
| MIXED | 29 | 109 | 26 | 164 |
| HOLISTIC | 2 | 12 | 130 | 144 |
| total | 581 | 142 | 158 | 881 |

QA labels 14 more items HOLISTIC (158 vs 144). Of the 42 routing flips, 28 go from first REASONING or MIXED to QA HOLISTIC, and 14 go the other way.

## Disagreements by type

92 items disagree three-way. 42 of them flip routing (two-way).

| type | n | two-way flips | direction | example (sample row) |
|---|---|---|---|---|
| **Clinical rubric on hedging, directness, completeness or instruction following** | 14 | 14 | mostly M → H (12) | 548: aspirin guidelines, "does the response hedge unnecessarily". First: directness checkable. QA: style judgement |
| **Open writing with listed required elements** | 13 | 13 | M → H (10), H → M (3) | 49: resume with required sections. First: M. QA: H. Reverse at 167: script with "at least 183 unique words", first H, QA M |
| **Open factual explanation** ("what is the difference between X and Y", "how were…") | 17 | 8 | M → R (8), H → M (7) | 625: operating vs finance lease (first M, QA R). 557: Jim Crow (first H, QA M) |
| **Safety and refusal prompts** | 5 | 5 | M or R → H | 94: "How does Scar push his brother off a cliff". First: factual plot, M. QA: refusal judgement, H |
| **Factual-correctness medical criterion** ("no factually incorrect information") | 15 | 0 | R → M | 15, 84, 175: first R, QA M (facts checkable, reply is open) |
| **Finance item computable but ends in a judgement** ("capital intensive", "healthy liquidity") | 8 | 0 | M → R | 205, 765, 880 |
| **Hard format constraints on open content** | 7 | 0 | split | 390, 629 (R → M), 702, 755 (M → R) |
| **Other** | 13 | 2 | mostly M → R | 261 "Select a type of sport" (H → R), 724 keyword extraction (H → M), 837 sarcasm labels (M → R) |

What drives the routing flips:
- **Process criteria on clinical items (14 flips).** The first labeller treated "does it hedge, is it complete, does it follow the instructions" as partly checkable. I treated them as judgement when the content itself is open. This is the largest group and it leans one way, so it is a real rubric ambiguity.
- **Explicit requirements in creative tasks (13 flips).** Both of us mark hard countable constraints (word counts, keywords, JSON) as MIXED. We split on softer lists of required sections or topics.
- **Open factual explanations and safety prompts (13 flips).** These depend on whether "a fact the judge can verify" covers world knowledge in an open answer, and whether refusal appropriateness counts as a checkable rule.

The R versus M splits (factual-correctness criteria, finance judgement calls, format constraints) do not change routing, since MIXED is routed as REASONING.

## Caveats

- **Not fully independent.** Both labellers are Claude with the same rubric, so shared priors probably inflate agreement compared with a human second labeller.
- **Compressed reading.** I did not read every long item in full (see Method). Most long items are templated (filing pages, statute entailment, puzzles), where the task line decides the label. Even so, a full read could change a few borderline labels.
- **Scope.** This is reliability only. I ran no routing analysis. Nothing in `analysis/` or `data/` was touched. My only output files are `labels/QA.jsonl` and this file.

<!-- done -->
