# AUDIT: BRIEF33 checkability routing (agent AUD, $0)

Nov 23, 2026. **Grade: A.** Every number in `RESULTS.md` reproduces from `data/` and `labels/` with my own code. The freeze is real and came before any label. Blinding held on what matters (no labeller saw gold, verdicts, benchmark or subset names). Both verdicts stand: the routing **fails** its bar on tokens (13.2%, bar 30%) and **beats TOPIC** on the TOPIC-failed 8 (+3.0). Five small fixes are listed below. None changes a bar.

## What I did

- **Code:** `audit_work/recompute.py` (own cut-off fit, policies, multinomial cluster bootstrap, kappa; does not import `frozen.py` or `kit.py`), `audit_work/compare.py` (543 comparisons against ANA's CSVs), `audit_work/extra.py` (checks outside the protocol), `audit_work/tool_calls.py` (every tool call in the 75 labeller transcripts).
- **Outputs:** `audit_work/aud_*.csv`, `aud_summary.json`, `compare.csv`, `extra.json`, `extra_within.json`, `tool_calls_flagged.json`, `spot_sample.txt`.

## Freeze

- **Hashes:** all 10 sha256 in `data/FREEZE.json` match today, plus the batch concat hash and the kit hash (`e7876b71...339fd`).
- **Order:** `PROTOCOL.md` and `frozen.py` written 14:12:02, `FREEZE.json` 14:13:55 with `labels_dir_at_freeze: []`, first label file 14:16:10, frozen run 14:56:59. ANA ran `frozen.py` once and never edited it.
- **TOPIC-failed set:** recomputed from verdicts alone (TOPIC − ALWAYS-R upper bound < 0). Same 8 benchmarks as frozen.

## Recomputation

- **Integrity:** 8,808 labels for 8,808 units, 0 bad lines, 0 duplicates, 0 labels in the wrong batch file. 31,176 primary reads, 26,197 test rows, 0 unlabelled. 157 judge × subset cut-offs on 30 to 48 calibration labels (9 have a non-positive slope and fall back to 0, as in the kit).
- **Points:** all match exactly (543 of 543; the 4 flagged are empty contrasts on benchmarks with no HOLISTIC item).
- **Intervals:** my draws differ from the kit's. On pooled and routing rows the CI ends agree within 0.2 points; the largest gaps (up to 3.3) are on MIXED cells with 10 to 20 items.

| claim in RESULTS.md | RESULTS | AUD |
|---|---:|---:|
| CLAUDE-ROUTE − ALWAYS-R, pooled | −0.32 [−0.58, −0.09] | −0.32 [−0.58, −0.08] |
| reasoning tokens saved, CLAUDE-ROUTE | 13.2% [11.9, 14.6] | 13.2% [12.0, 14.6] |
| CLAUDE − TOPIC, TOPIC-failed 8 | +3.0 [2.5, 3.7] | +3.0 [2.5, 3.7] |
| gain, HOLISTIC (4,713 reads) | +1.8 [0.5, 3.2] | +1.8 [0.6, 3.1] |
| gain, REASONING + MIXED (21,484) | +10.5 [9.4, 11.7] | +10.5 [9.3, 11.7] |
| gain, MIXED alone (5,232) | +1.6 [−0.3, 3.6] | +1.6 [−0.4, 3.5] |
| REASONING − HOLISTIC gain | +8.7 [6.9, 10.5] | +8.7 [7.0, 10.5] |
| TOPIC − ALWAYS-R, pooled | −1.9 [−2.5, −1.3] | −1.9 [−2.5, −1.3] |
| CLAUDE − TOPIC, pooled | +1.6 [1.0, 2.1] | +1.6 [1.0, 2.1] |
| ORACLE-SUBSET − ALWAYS-R, tokens saved | +0.7 [0.3, 1.1], 11% | +0.7 [0.3, 1.1], 11.2% |
| exploratory MIXED to gut | −0.63 [−1.10, −0.17], 31.3% | −0.63, 31.3% [29.1, 33.6] |
| calls saved; mean tokens H / R | 18.0%; 655 / 987 | 18.0%; 655 / 987 |
| kappa two-way; three-way; flips | 0.83 [0.78, 0.88]; 0.80; 42 | 0.83 [0.79, 0.88]; 0.80; 42 |

Table 2 (shares and both gains for all 14 benchmarks), table 3 (every per-benchmark row) and the three secondary checks also match. The four examples carry the labels quoted.

## Blinding

- **Inputs clean:** batches carry only `uid`, `question` and `answer`, in hash order across benchmarks. A scan of all 74 batches and the QA file finds no benchmark name (59 hits for "PPE" all mean property, plant and equipment), no gold and no verdict.
- **Transcripts:** 637 tool calls by the 75 labellers. None opened `units.parquet`, `items_all.parquet`, `reads_all.parquet`, `INVENTORY.md`, `build/`, `analysis/` or another batch's input.
- **One slip, misreported:** CLSB051 opened `labels/B001.md` (another labeller's counts and hard cases) after writing `labels/B051.jsonl`. It disclosed this in `B051.md`. The file mtime (14:37:21, before the read) and the hash it recorded both match. This breaks the "another labeller's output" rule but exposes no gold, verdict or benchmark name. RESULTS.md says "Labeller transcripts show no forbidden reads", which is wrong as written.
- **QA:** wrote `labels/QA.jsonl` (call 18) before its first read of `labels/B*.jsonl` (call 19), and never rewrote it. Its early `ls labels | head` showed file names only.

## Fixes (none changes a bar)

1. **Blinding line:** replace "no forbidden reads" with the CLSB051 slip and why it does not matter.
2. **Off-set cost:** where TOPIC did not fail, CLAUDE − TOPIC is **−1.7 [−2.9, −0.6]** (mostly `bff`, −4.5 [−7.8, −1.3], where TOPIC's `fin_conc` rule worked). RESULTS reports only the pooled and failed-set numbers. Table 3 should add `bff`.
3. **Selection:** the TOPIC-failed set was picked on these same test rows for TOPIC doing badly, so CLAUDE − TOPIC on it is biased upward. Most of the +3.0 comes from Claude reasoning on LegalBench, FinanceBench and JudgeBench, where it saves 0% of tokens. Without those three it is +1.4 [0.9, 1.9]. RESULTS says "mostly by reasoning more", which is fair, but the bias should be named.
4. **Table 1** has 6 header cells and 4 alignment cells, so it will not render. Table 2's "1 to 4%" row includes `bff` at 0.7%.
5. **Hand-check sample:** drawn from `items_all.parquet`, not the primary units, so 4 of 20 FinanceBench units differ from the protocol rule. 276 of 280 is still credible. My own spot check of 28 other labels (2 per benchmark) found 26 that fit the rubric. The 2 misses are WritingPrefBench prompts with hard constraints (600 words, a signed line) labelled HOLISTIC.

## Credit

Beyond the protocol (exploratory, `audit_work/extra*.json`), the labels carry real signal inside benchmarks, not just benchmark identity:
- **Within-benchmark contrast:** on the 7 benchmarks with ≥ 50 HOLISTIC items, the row-weighted REASONING − HOLISTIC gain is **+5.6 [3.2, 8.4]**.
- **Random baseline:** sending the same number of random items per benchmark to the gut scores 79.15 (500 draws, 95% range 78.96 to 79.35). CLAUDE-ROUTE scores 79.60, +0.46 better.

The signal is real but small. It cannot meet the 30% bar here, because only 18% of reads are HOLISTIC and reasoning still adds +1.8 on them. The negative verdict is the robust finding.

<!-- done -->
