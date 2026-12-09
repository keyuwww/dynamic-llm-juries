# ENG: difficulty labelling batches and label-based difficulty measures (BRIEF34, Stage A)

Nov 24, 2026. Agent AENG, team GX, $0. No Modal call, no label read, no gain computed.

TLDR: 74 blinded batches (`A/batches/D001.jsonl` to `D074.jsonl`, 119 or 120 units each, 8,808 units) plus a 10% QA sample split into
`Q01.jsonl` to `Q08.jsonl` (881 units, 110 or 111 each), all 82 listed in `A/MANIFEST.json`. The D batches are byte-identical to BRIEF33's
`B001` to `B074`, as PROTOCOL.md 2.2 requires. The objective measures are in `A/data/objective.parquet`. One problem to fix before FREEZE:
the frozen BBEH measure includes the item's own gold on 125 of 207 items.

## Batches (`A/code/make_batches.py`, stats in `A/out/batches.json`)

- **Same inputs as BRIEF33:** the script rebuilds the units from `overturn/checkroute/data/items_all.parquet` using BRIEF33's frozen rule
  (same salts, caps, order and 120 per batch). It asserts that every `D###` equals `checkroute/data/batches/B###.jsonl` and that the QA set
  equals `qa_sample.jsonl`, byte for byte. Both checks pass. `D001` is `B001` under a new name, so the checkability and difficulty labels
  join one to one by `uid`.
- **Blinding:** lines hold only `uid`, `question` and, for pointwise items, `answer` (6,372 pointwise units; pairwise units show the question
  only). No gold, verdict, benchmark, subset or source. A scan finds no benchmark or source name planted by the build. The only matches are
  ordinary words inside item text ("math", "writing", and "stem" inside "system").
- **Truncation (BRIEF33 caps):** 358 questions over 4,000 characters and 797 answers over 2,500 are shown head and tail.
- **QA:** the same 881 uids BRIEF33 used (lowest `sha256("BRIEF33:QA:<uid>")`), so the 10% sample is a random draw. They are split into 8
  files so the driver's per-batch labellers act as the second labeller. They come last in the manifest. Every QA uid also appears in one D
  batch.
- **Not blinded, labellers must not open:** `A/data/diff_units.parquet` (uid, D batch, BRIEF33 batch, QA batch, truncation flags).

## Label-based difficulty measures (`A/code/objective.py`, `A/data/objective.parquet`, `A/out/objective.json`)

These are for scoring only, never a router. There is one row per `item_key` (10,510). `solve_diff` is higher for harder items and is
comparable only within `solve_stratum`.

| benchmark | measure (PROTOCOL 2.2) | items with it | test reads with it |
|---|---|---:|---:|
| financebench | 1 − share correct among the other distinct completions of the qid (own completion id excluded, at least 2 others) | 970 of 1,200 (95 of 146 qids) | 2,340 of 2,820 |
| bff | same, completion = answer text | 799 of 799 (79 qids) | 2,800 |
| mtbench_math_verdicts | same | 228 of 228 (20 qids) | 772 |
| ppe | 1 − `mean_score`, non-`hp` | 750 of 1,150 | 1,799 of 2,909 |
| processbench | `level`, within source | 450 of 600 (olympiadbench has no level) | 1,080 of 1,440 |
| bbeh | 1 − solve rate of the 5 non-juror models | 207 of 207 | 531 |

- **Asserts that pass:** gold is the same across every read of an item. Copies of a FinanceBench completion agree on gold (500
  completions, 0 conflicts). BFF and CMT have no duplicate answer text within a qid. A brute-force recount shows that no FinanceBench,
  BFF or CMT value uses the item's own completion (all 1,200 FinanceBench items, including the 1,000 primary ones, which covers self-test 7).
- **Sanity check (no difficulty label involved):** the leave-one-out measures correlate with the item's own gold as expected (Spearman
  −0.37 FinanceBench, −0.49 BFF, −0.30 CMT), because hard questions draw more wrong answers. So the validity gate must stay within gold
  class, as the protocol says. PPE and ProcessBench are balanced on gold and come out near 0 (0.00 to 0.03).
- **Problem, BBEH leak:** for 125 of 207 BBEH items the examinee is one of the 5 non-juror models, and its `correct` equals the item's gold
  (125 of 125). The frozen measure therefore contains the item's own label, the same flaw audit point 1 fixed for FinanceBench. Its
  Spearman with gold is −0.49. `bbeh_loo` is a version with the own examinee dropped (4 or 5 models, −0.30 with gold, 0.94 with the frozen
  measure). I kept `solve_diff` as written because the protocol binds. BBEH is dev only and feeds only the validity gate, which runs within
  gold class. The PI should choose one before FREEZE: either switch BBEH to `bbeh_loo` or report both.
- **Descriptive extras, not frozen measures:** `lb_n_pd_pairs` (LegalBench `lb_diversity`: 141 with 2 and 129 with 4 on test, matching
  PROTOCOL 0), `amb_group` (BFF: 456 unanimous, 228 two-plus-unsure, 115 split; CMT: 177, 31, 20), `amb_hs3_abs_pref` (1, 2 or 3),
  `amb_wpb_gap` (1 to 3), `amb_mtb_n_win`, `n_lose`, `n_tie` (17.5% of MT-Bench items have a tie), `fb_question_type`, and `ppe_category`.
  PPE MATH items are all "Level 5", so the MATH level cannot rank difficulty there.

## Driver versus PROTOCOL.md (the analysis should handle both)

The labeller prompt in `driver.py` (already running, not edited) differs from PROTOCOL 2.3:
- **Path and keys:** labels go to `labels/D###.jsonl` and `labels/Q##.jsonl`, not `labels/diff/`. The driver asks for the key `difficulty`
  and a "why" of at most 12 words, while the protocol asks for `diff`, `steps` and at most 15 words. `A/code/labels_io.py::read_diff()`
  accepts either key and either path, joins by uid, and counts bad lines and duplicates. Right now it reports 0 of 8,808 labelled, as
  expected.
- **Blinding risk:** the driver tells each labeller to read `BRIEF34.md`, `PROTOCOL.md` and the checkroute files, instead of pasting the
  rubric. Those files name the benchmarks and data paths but contain no item-level gold. The QA labellers run in parallel with D073 and
  D074 and could open other labels. The analysis agent should scan `out/DL*.jsonl` for any open of `reads_all`, `items_all`, `units`,
  `diff_units`, `objective`, `checkroute/labels` or another labeller's file, as BRIEF33 did, and report the result.

## Spend

`ledger/modal_meter.json` `spend` is 56.159, against the 56.071 baseline. `ledger/log.jsonl` has 0 GX or GXB entries. The $0.088 belongs to
the DRT6 teams sharing the meter. This step spent $0.

## Files

| path | sha256 (first 12) |
|---|---|
| `A/code/make_batches.py` | `f621745aff18` |
| `A/code/objective.py` | `2f6f585f29b5` |
| `A/code/labels_io.py` | `031b6f448b2d` |
| `A/MANIFEST.json` | `6782e420b2a2` |
| `A/data/diff_units.parquet` | `930b42b44e7e` |
| `A/data/objective.parquet` | `db17ec2305a1` |

Not done here, per PROTOCOL 2.9 and owned by later steps: `features.py`, `frozen_a.py --selftest`, `freeze.py`, `validity.py`.

<!-- done -->
