# C1 status: data and disjointness (written before any paid call)

Nov 25, 2026, 01:31. Agent C1C, team `GPC1`. Spec: EVAL.md section C1 (binding), PORTFOLIO.md section 2. $0 spent so far.
Ledger `GPC1` at $0.0000 before the pilot. Meter `spend` 68.675 at build time.

## Data
- **Benchmarks (HF cache):** VerifyBench `verify_bench.jsonl` (2,000), FELM `all.jsonl` (847; 2 rows with no response dropped at load,
  so 845), RM-Bench `total_dataset.json` (1,327), SciArena-Eval `train.json` (2,000, every vote is A or B).
- **Build:** `build.py` → `data/items.jsonl` (kit items), `data/item_table.parquet`, `data/build.json`. Built 01:26:34.
- **Prompts:** kit POINT (absolute) and PAIR_IF (pairwise, the kit default and G07's), no rubric, no reference. Gut = kit gut prompt
  (1 token after `VERDICT:`, original order). Medium = kit reasoned prompt (`Reasoning: medium`, 4,096 tokens, the saved ALWAYS-R protocol).
  Low = the same text with `Reasoning: medium` → `Reasoning: low` (one occurrence, asserted).
- **Pair order:** `sha256("BRIEF35:C1:order:<bench>|<id>") % 2 == 0` shows the better response (RM-Bench `chosen[0]`, SciArena voted) as A.
- **Gold:** VerifyBench `gold_correct`; FELM correct iff every segment label is true; RM-Bench chosen better; SciArena `vote`.
- **Clusters:** VerifyBench `question_id` (several completions per question), FELM `index`, RM-Bench `id`, SciArena `id`.
- **Build choices (stated before data):**
  - FELM stores newlines in `response` as the two characters `\n`; they are shown as real newlines.
  - VerifyBench `completion_id` is not unique (1,950 of 2,000), so the item id is the line number (`vb|<k>`).
  - SciArena has 6 question types, not 5 (`Others` is the sixth). All 6 are subsets.
  - TUNED-GUT and CONF-CAL are fit per judge × benchmark on the 30 cal rows, as the C1 spec says (not per subset).

## Disjointness (counts dropped at each step, in order)

| benchmark | raw | (1) > 1,800 q36 tokens | (2) text in `items_all.parquet` | (3) G05 / G07 item | (4) seed-201 or 351 cache key | (5) RM-Bench normalised prompt | kept |
|---|---:|---:|---:|---:|---:|---:|---:|
| VerifyBench | 2,000 | 454 | 11 | 2 | 0 | n/a | 1,533 |
| FELM | 845 | 0 | 35 | 0 | 0 | n/a | 810 |
| RM-Bench | 1,327 | 14 | 275 | 0 | 0 | 1 | 1,037 |
| SciArena-Eval | 2,000 | 0 | 0 | 0 | 0 | n/a | 2,000 |

- **(2):** sha256 of the question or any response equal to a question or answer text in `overturn/checkroute/data/items_all.parquet`.
- **(3):** text equal to any text of `tests/G07/data/items_final.jsonl`, or a question (≥ 20 characters) contained in a
  `tests/G05/items.jsonl` user text.
- **(4):** gut, medium and low prompts of oss20, oss120 and q36, seeds 201 and 351, kit params. Positive control: the same key code
  finds 40 of 40 seed-351 keys for 20 G07 items. Checked 01:26; C2 and C3 had not read yet. Overlap with C2 and C3 is allowed.
- **(5):** RM-Bench prompt lowercased with whitespace collapsed, equal to any saved question.

## Selection
- Per benchmark: sort by `sha256("BRIEF35:C1:<bench>|<id>")`, round-robin across subsets, first 30 = cal, next 180 = test.
  840 items: 120 cal (pilot and fits, never scored), 720 test.
- **Test by metadata class:** CHECK 334 (VerifyBench 180, FELM 72, RM-Bench 82); HOL 257 (FELM 36, RM-Bench 41, SciArena 180);
  OTHER 129 (FELM 72, RM-Bench 57). Per judge, so pooled CHECK rows = 668.
- **Test gold rate:** VerifyBench 0.467, FELM 0.722, RM-Bench 0.533, SciArena 0.578.
- **Duplicates:** 36 test items (5%) by `sha256("BRIEF35:C1:dup:<bench>|<id>")`, low effort at T 0.7, seed 352.
- Mean q36 prompt 636 tokens.

## Freeze
`FREEZE.json` (01:30:46) holds sha256 of `item_table.parquet`, `items.jsonl`, `build.py`, `run.py`, `analyze.py`, `kit.py`,
`frozen.py` and all 5,040 prompt texts. `analyze.py --fake` computes a verdict on synthetic reads (`out/results_fake.json`).

## Cost projection (before the pilot)
About 650 prompt tokens per read. oss20: 840 × (3 prompts at $0.18/M + about 840 output tokens at $0.45/M) ≈ $0.61 ledger.
oss120: 840 × (3 prompts at $0.33/M + about 590 output tokens at $0.84/M) ≈ $0.96. With duplicates and forced margins ≈ $1.7 ledger,
so projected real ≈ $1.7 / 1.65 + 2 × $0.35 ≈ **$1.73**. Caps: ledger $4.00, real $3.00.

## Log
- 01:31 STATUS written. Next: pilot (120 cal items, both judges, all arms).
- 01:35 pilot done (`PILOT.md`). Gate passes on 23 of 24 cells; the miss is the known oss20 medium length-stop arm on VerifyBench
  (28 of 30). Ledger $0.2055.
- 01:37 main burst started, both judges, detached (`logs/<judge>_main.log`).
- 01:43 main done: 1,440 of 1,440 test rows complete. Ledger `GPC1` $1.4469; projected real $1.58; attributed real $0.48.
- 01:45 frozen analysis run once (`out/results.json`): P1 holds, P2 holds, CONFIRMED. No bug fixes. `CONF.md` written.

<!-- done -->
