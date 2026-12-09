# PINV: data inventory and real costs (BRIEF34)

Nov 24, 2026. Planner PINV, $0. Meter at 21:18: $56.071, equal to the baseline, so program spend is $0.

TLDR: Stage A needs no new reads. For B, a same-session 2 × 2 exists for 3 judges on BFF and CMT, but 96% of those items are REASONING. Core B costs **$24 central, $32 with margin and cold starts**.

## 1. Stage A: saved reads (`reads_all.parquet`, `in_primary`, test rows)

Each row has gut, tuned gut and reasoned verdicts. Judges oss20, oss120, q36 (plus nemoS on BFF, CMT). Total 26,197.

| bench | test reads per judge | difficulty on disk |
|---|---:|---|
| bff | 700 | cross-examinee (79 q, all ≥ 3 answers); expert unanimity |
| financebench | 940 | cross-examinee (136 q) |
| mtbench | 1,129 | human vote split (`B1/pairs.csv`); cross-model win rate |
| mtbench_math_verdicts | 193 | cross-examinee (20 q) |
| ppe | 970 | `mean_score` (examinee accuracy) on 750 non-`hp` items |
| processbench | 480 | source tier, `level` |
| bbeh | 177 | task; cross-model solve (`fleet_oct15/data/bbeh_solve.parquet`, 207 of 207) |
| judgebench | 231 | source |
| healthbench | 838 | physician agreement (`binary_labels`) |
| writingprefbench | 329 | score margin in `meta` |
| legalbench, rewardbench2, helpsteer3, xstest | 944, 540, 400, 564 | task only or none |

- **BBEH solve set includes our judges.** Use only the 5 other models. Otherwise it is the banned own-solve measure.
- **Measure type tracks checkability.** Only the Claude rating covers all 14, so run difficulty contrasts within benchmark. Reuse the 74 blinded BRIEF33 batches.

## 2. Saved reference reads

| source | items | cells |
|---|---|---|
| `scale/OX02` arms A + B (Nov 7, Tinker) | BFF 799, CMT 228 | **full 2 × 2** for oss20, oss120, q36. Arm A rows are the `reads_all` rows (3,081 of 3,081 join) |
| `full/pick2_keys_not_solutions` (Oct 26) | same | 20b full 2 × 2; 120b reasoned only; Q36 gut only |
| `nov02/Q26` (Nov 2) | same | with reference only, gut vs reasoned: 20b, 120b, Nemotron, Kimi |
| `fleet_oct15` | 456 BFF | 8 judges, reasoned only, `human` vs `none`. `jev_p_ref` is a score, not a read |

**OX02 already shows:** on BFF with the reference, gut minus reasoned is +4.1 (oss20), +4.1 (q36), −4.1 (oss120). Seen data, discovery only.

**Claude labels on these items:**
- **BFF:** 640 REASONING, 150 MIXED, 9 HOLISTIC.
- **CMT:** 211, 10, 7.
- **Only low stratum:** BFF MIXED + HOLISTIC, 159 items and 34 qids. BRIEF33's MIXED gain (+1.6) matched HOLISTIC (+1.8), so pooling them is defensible if frozen up front.

## 3. New reads B needs

1. **Checkable, off finance** (the never-run gap U1):
   - **MT-Bench math, reasoning, coding:** 473 pairs. FastChat GPT-4 references, free, not expert.
   - **PPE math, MMLU-Pro, GPQA:** 450 pairs, gold answers in `B2/items.jsonl`.
   - **FinanceBench:** 1,000 answers, expert answers in the cached `financebench_merged.jsonl`.
   - **JudgeBench:** 351 pairs. Its ground truth is not in the cached rows.
2. **Holistic with a reference.** No expert set exists on disk or in the HF cache (HealthBench, ProfBench, WritingPrefBench, HelpSteer3, LitBench checked). The only way to fill the cell: MT-Bench writing, roleplay, humanities and stem (794 pairs, about 378 HOLISTIC), with a gpt-oss-120b reference. Report it as a **model reference**, apart from the expert result.
3. **One session per 2 × 2.** Saved no-reference reads come from Tinker and new reads from Modal, so mixing them confounds the reference with the backend. Run all four cells on Modal, and use the saved reads as a bridge against OX02's rerun flip rate.
4. **Prompts:** each source's own prompt plus OX02's verbatim reference block.

## 4. Real dollars

**Model:** reads × (n_in / prefill + n_out / decode) × GPU $/h × 1.12.
- **Throughput:** half the docrobust kit defaults. Decode: oss20 2.5k, oss120 1.25k, q36 2k tokens/s.
- **GPU prices:** H100 $3.95/h, H200 $4.54/h.
- **Output lengths:** saved means per judge. Gut reads are prefill only.
- **Check:** above real docrobust bursts (oss120 5,284 reads $0.88, q36 1,559 reads $1.32, cold start included).

| set (4 cells × 3 judges) | items | central | ×1.5 |
|---|---:|---:|---:|
| MT-Bench reference-guided | 473 | $2.2 | $3.3 |
| PPE | 450 | $3.7 | $5.6 |
| FinanceBench | 1,000 | $4.7 | $7.1 |
| MT-Bench holistic, model reference | 794 | $3.7 | $5.6 |
| **core compute** (32,604 reads) | 2,717 | **$14.3** | **$21.5** |
| cold starts: 4 stages × 3 models × $0.7 | | $8.4 | $8.4 |
| q36 tail in small bursts | | $1.0 | $2.0 |
| **core total** | | **$23.7** | **$31.9** |
| JudgeBench (optional) | 351 | $4.3 | $6.5 |
| BBEH + ProcessBench (optional) | 807 | $6.3 | $9.4 |

**Cut order above $36:** optional sets, q36 on the model-reference arm, then fresh no-reference cells (if the bridge passes).

**Spend rules:**
- The meter is shared with docrobust. Log it around each burst and count only exclusive windows.
- Containers scale down after 5 idle minutes. Batch per model per stage.

## 5. For the PI to freeze

- Low checkability = MIXED + HOLISTIC?
- Does the model-reference arm count toward the hypothesis?

<!-- done -->
