# C2 STATUS: data and disjointness (written before any paid call)

Nov 25, 2026, 01:33. Agent C2C, ledger team `GPC2`. Spec: C2 in `overturn/gutpaper/EVAL.md` (binding with `PORTFOLIO.md` §2).
Freeze: `FREEZE.json` (sha256 of item table, prompt builder, run and analysis scripts), written 01:32 before any judge read. The
analysis ran once on fake data (`out_fake/analysis.txt`) and computes a verdict. No paid call has been made yet. `GPC2` ledger: $0.00.

## Data
- **Benchmarks (HF cache):** RM-Bench `total_dataset.json` (1,327; `chosen[0]` vs `rejected[0]`; subset `domain`), SciArena-Eval
  `train.json` (2,000; voted response vs the other; subset `question type`), MM-Eval test parquet without `lang_res` (4,981; chosen vs
  rejected; subset `subset`). None is in `reads_all.parquet`. qcluster = the dataset `id` (one item per id in all three).
- **Prompt:** kit `K.prompt` PAIR_IF, no rubric, no reference. Checked byte-identical to `bench/B2/code/common.py::judge_prompt`, which
  G09 used, on a PPE item, both orders, oss20 and q36.
- **Shown order:** `sha256("BRIEF35:C2:order:<bench>|<id>") % 2 == 0` puts the better response at A. Independent per item.
- **Cells:** benchmark × subset, 16 cells. Within a cell, sort by `sha256("BRIEF35:C2:<bench>|<subset>|<id>")`; cal pool = first
  min(60, floor(0.4 n)); test = next ≤ 80. Pilot (dev) = `sha256("BRIEF35:C2:pilot:<id>") % 10 == 0` with `<id>` the prefixed item id
  (`rmb|…`, `sci|…`, `mme|…`). Pilot items are never scored. Pilot cal items stay in the cal pool (G09 did the same).

## Filters and disjointness (counts dropped, in order; `data/filter_counts.json`)

| step | RM-Bench | SciArena | MM-Eval |
|---|---:|---:|---:|
| start | 1,327 | 2,000 | 4,981 |
| 0. chosen text identical to rejected (no gold) | 1 | 0 | 7 |
| 1. q36 prompt > 1,800 tokens | 14 | 0 | 217 |
| 2. question or response text in `checkroute/data/items_all.parquet` | 275 | 0 | 17 |
| 3. text in `tests/G05/items.jsonl` or `tests/G07/data/items_final.jsonl` | 0 | 0 | 0 |
| 4. seed-201 or seed-351 gut or reasoned key (oss20, oss120, q36, both orders) in `cache/tinker` before 01:20 | 0 | 0 | 0 |
| 5. RM-Bench prompt (lowercased, whitespace collapsed) equal to a saved question | 1 | n/a | n/a |
| **kept** | **1,036** | **2,000** | **4,740** |

Step 2 removed most of RM-Bench `safety-response` (135 of 157) and part of `safety-refuse`: their prompts are XSTest-style, as EVAL
warned. No cache key from after 01:20 (C1 or C3 reads) matched either, so no overlap was needed.

## Sample

| benchmark | cells | cal pool | test | scored test (non-pilot) |
|---|---:|---:|---:|---:|
| RM-Bench | 5 | 239 | 331 | 296 |
| SciArena-Eval | 6 | 300 | 412 | 362 |
| MM-Eval | 5 | 300 | 400 | 362 |
| **total** | **16** | **839** | **1,143** | **1,020** |

1,982 items in all, 201 of them pilot. Scored rows: 1,020 items × 2 judges = 2,040.

## Decisions made before data (none changes a bar)
- **SciArena has 6 question types, not 5:** `Others` (67) is a real value of the field, so it is its own cell (cal 26, test 41).
- **RM-Bench `safety-response` is small after disjointness:** 22 items, cal pool 8, test 14. T30 on that cell fits on all 8.
  `sciarena|Others` (26) and `sciarena|Paper Finding` (34) also have pools near 30; a draw takes the whole pool when it has ≤ 30.
- **MM-Eval `chat` prompts** are stringified turn lists. One turn is shown as plain text; several are shown as a `[USER]` /
  `[ASSISTANT]` transcript inside the question.
- **T30-BAL wording:** EVAL states the statistic as SWAVG − mean T30-BAL with "non-inferior if the lower bound ≥ −1.0" (SWAVG is not
  worse than balanced labels by more than 1 point). Its pass sentence ("if T30-BAL is also non-inferior") reads the other way. Both
  are frozen and reported: SWAVG − BAL with lo ≥ −1.0, and BAL − SWAVG with lo ≥ −1.0.
- **Power note:** EVAL projected about 3,800 scored rows. The cells give 2,040 (16 cells × ≤ 80 test × 0.9 × 2 judges). Expected
  half-width is near 2 points, so power for the +1.0 bar at a true D of +2 is below EVAL's 0.65.
- **No bridge:** there are no saved reads on these benchmarks, so the pilot checks parse rate and cost only.

## Cost projection
Prompts average 774 q36 tokens (1.53M per order over 1,982 items). Ledger: q36 2 × 1.53M × $0.54/M = $1.66, oss20 about
2 × 1.5M × $0.18/M = $0.55, total about **$2.21** (cap $4.00). Real by §2's rule: 2.21 / 1.65 + 2 × $0.35 = **$2.04** (cap $3.00).
Cut order if over: test to 60 per cell, then cal pool to 45.

## Log
- 01:33 STATUS written. Next: pilot (201 items, both orders, oss20 and q36), then the gate, then the full burst.
- 01:35 Pilot done (201 items, both orders, both judges): parse 100% in every judge × benchmark × order cell; pilot ledger $0.232,
  projected full ledger $2.29, projected real $2.09 (`pilot.txt`). Gate passed. Full burst started.
- 01:37 Both full processes died on a torn read of `ledger/totals.json` (another team writing; `ledger.spent` reads without the
  lock). oss20 had finished both orders. q36 resumed from its cache at 01:38 and finished at 01:39. No row lost or paid twice
  (1,982 unique keys per judge × order).
- 01:40 Frozen `analyze.py` run once (sha matches `FREEZE.json`). Verdict by the frozen rule: CONFIRMED. `GPC2` ledger $2.240.
  Exploratory checks in `explore.py` / `out/explore.txt`, hand reads in `hand.py` / `out/hand.txt`. Report: `CONF.md`.

<!-- done -->
