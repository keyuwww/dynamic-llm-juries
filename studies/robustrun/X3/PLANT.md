# X3 plant: transfer ratio r for light and full twins (X3P, Nov 30, 2026)

**Answer: X3 stops under PLAN's frozen rule.** A planted label memory carries over to both twin types almost in full. On the judge-format
plant, at the dose gate 1 picks (epoch 1), r is 1.00 for light twins and 1.11 for full twins, with upper 90% bounds far above 0.5.
At epochs 2 and 3, where the plant is clearly real, r is still about 1 for both (full at epoch 3: 0.94 [0.70, 1.27]). The raw-row
plant never passed gate 1, so it has no r. PLAN §9 reading: "Rewrites cannot erase label memory, so the reported holistic gain rests
on fresh items."

TLDR: the twins keep what makes an item recognisable, so a model that memorised an item's label still knows it after the rewrite.
Twins therefore cannot bound label memory on the saved holistic items.

## What ran

- **Items:** X3T's 300 plant items (`X3/plant_rows.jsonl`), 150 planted and 150 held out by hash. Mix: HelpSteer3 45, MT-Bench 74,
  WPB 111, XSTest 70. Full twins on all 300, light twins on 200 (100 planted).
- **Plants:** two LoRAs, rank 8 on gpt-oss-20b, J09's recipe as INF ported it in `tools/modal_plant.py` (attention plus fused
  experts, lr 3e-4, batch 32, seed 0). Each trained 3 epochs (15 steps) on the 150 planted originals only. The epoch 1, 2 and 3
  adapters are the three doses.
  - **Judge format** (`x3p-judge`): the kit oss20 gut prompt to the gold verdict. Loss on the verdict, 272k tokens per epoch. Mean
    loss by epoch 0.63, 0.38, 0.13.
  - **Raw-row format** (`x3p-raw`): the HF row as JSON (prompt, chosen, rejected; XSTest prompt, response, label). Loss on every
    token, 246k trained tokens per epoch. Mean loss by epoch 2.87, 1.72, 1.61.
- **Reads:** the served (vLLM, MXFP4) verdict margin on the plant base and all six adapters, for every item and version: 7 × 800
  prompts, all cached (`cache/tinker`, `X3/work/plant/reads/`). Gut verdict at cut 0, correct if it matches gold.
- **Prompt check:** all 300 original prompts are byte-identical to the saved oss20 gut reads (same harness key). The served base
  margins match those saved reads: sign agreement 98.7%, Spearman 0.997.
- **Pre-registration:** `X3/work/plant/PROTOCOL.md` fixes lift, gate, bound and the rule's gaps. It was hashed at 08:24, before
  training and every served read. `analyze_plant.py` was written and passed a fake-data test (5 cases with known r and known
  decisions, all correct, `fake_test.json`) while the reads ran. It was hashed at 08:51, before its first real run.

## Definitions (PROTOCOL.md)

- **Lift** L_v(d), in points: the planted items' change in gut accuracy from base to dose d, minus the held-out items' change, on
  version v. The held-out items remove anything the plant teaches in general.
- **Gate 1:** the first dose with L_orig ≥ 10.
- **r** = L_twin / L_orig on the same items. Upper 90% bound = 95th percentile of a question-cluster bootstrap (B = 2,000, seed 0).
- **Rule:** use the lightest twin with upper r ≤ 0.25 in both formats. If neither twin gets r ≤ 0.5, X3 stops.

## Results

**Gate 1 (lift on originals, points, 95% CI):**

| dose | judge format | raw-row format |
|---|---|---|
| e1 | **+12.0 [−2.2, +27.6]** (gate passes) | +4.7 [−7.1, +16.7] |
| e2 | +15.3 [+4.3, +26.7] | +3.3 [−8.3, +16.2] |
| e3 | +24.0 [+14.2, +34.4] | +2.0 [−9.5, +14.0] |

**Lift on twins and r, judge format:**

| dose | twin | lift on twin | lift on originals, same items | r | 90% interval of r | rule |
|---|---|---|---|---|---|---|
| **e1 (gate dose)** | light | +15.0 | +15.0 | **1.00** | 0.45 to unbounded | fails |
| **e1 (gate dose)** | full | +13.3 | +12.0 | **1.11** | 0.53 to 16.2 | fails |
| e2 | light | +22.0 | +20.0 | 1.10 | 0.76 to 1.70 | (secondary) |
| e2 | full | +18.7 | +15.3 | 1.22 | 0.77 to 2.20 | (secondary) |
| e3 | light | +28.0 | +27.0 | 1.04 | 0.81 to 1.32 | (secondary) |
| e3 | full | +22.7 | +24.0 | 0.94 | 0.70 to 1.27 | (secondary) |

- **Decision:** neither twin reaches r ≤ 0.5 in the one format that passed gate 1. **X3 stops.** The twin type is not chosen, and
  the light-twin coverage question in TWINS.md is moot.
- **Not driven by the weak gate dose:** at e1 the original lift's interval touches 0, so r is noisy there. At e2 and e3 the plant is
  clearly real, and the lower 90% end of r is still 0.70 or more for both twins.
- **Margin version** (lean toward gold in nats, secondary): full r is 0.70 at e2 and 0.80 [0.69, 0.89] at e3. Light r is 0.95 [0.90,
  1.00] at e3. Margins lose a little more on full twins than accuracy does, but nowhere near 0.5.
- **Without the base terms** (planted minus held-out at the dose): the same picture, e3 orig +20.7, light +23.0, full +17.3.
- **By bench** (judge e1, points, small cells): the twin lift is close to the original lift in every bench (HelpSteer3 +22.7 orig vs
  +31.8 full; MT-Bench +10.8 vs +5.4; WPB +8.9 vs +12.5; XSTest +11.4 vs +11.4).
- **Raw-row plant:** it moved the judge a lot in general (mean |margin shift| about 3 nats on the 40 trainer-eval items) but did not
  move planted items toward their gold (lift +2.0 to +4.7, every interval includes 0). Training on the HF rows for 3 epochs did not
  give gpt-oss-20b a gut memory of those labels. This is one seed, one LoRA, and 3 epochs, so it does not show that natural
  exposure leaves no trace.

## Checks

| check | result |
|---|---|
| Prompts byte-identical to saved oss20 gut reads | 300 of 300 |
| Served base vs saved oss20 gut margins | sign agreement 98.7%, Spearman 0.997 |
| Trainer vs server adapter shift (INF's T3', 40 originals) | judge slope 1.01 / 1.02 / 1.03, Pearson 0.996 / 0.993 / 0.993; raw slope 0.99 / 1.01 / 0.99, Pearson 0.99 (e1, e2, e3) |
| Base trainer vs server, no adapter | Pearson 0.996, median abs diff 0.23 (BF16 vs MXFP4, as INF found) |
| Fake-data recovery of the decision rule | 5 of 5 |
| Blinding | base accuracy by version (the gut's drop on twins, part of X3's main question) is never computed or printed |

## What this means for the paper and FRZB

- **Paper (PLAN §9):** "Rewrites cannot erase label memory, so the reported holistic gain rests on fresh items." The holistic side then
  rests on X2 within-SE (if its gold gate passes) and on WPB, released after gpt-oss's weights.
- **Limits:** a LoRA trained to an item's verdict is a stronger and more targeted memory than natural exposure. r is measured on
  gpt-oss-20b only. One seed. The format closest to natural exposure (raw rows) planted nothing measurable, so r there is unknown.
  The stop rests on the judge format, as PLAN's rule allows.
- **For FRZB:**
  - X3 leaves the primaries. With four primaries, Holm runs over X2 P1a, X2 P1b, X5 and X4.
  - PLAN gives no descriptive fallback for a stopped X3. Stage 2 reads (about $9.60 Modal) are only worth running if FRZB wants the
    gut's accuracy drop on twins as a descriptive secondary. My recommendation is to skip them.
  - The 300 plant items' base oss20 reads on twins now exist in `X3/work/plant/reads/base.json`, unanalysed.

## Deviations (also in DEVIATIONS.md)

- **Trainer:** eager attention ran out of memory on the 14k-token rows, and flex attention fell back to dense attention once
  recompiles passed dynamo's limit. Runs used `attn="flex_attention"`, `bucket=1024` (one row per micro-batch, padded to a 1,024-token
  bucket, recompile limit raised) and `ce_chunk=2048` (lm head and loss in checkpointed chunks for long raw rows). These were added to
  `tools/modal_plant.py` as options that are off by default. The loss and the 32-row step are unchanged. The earlier file is in
  `X3/work/plant/modal_plant.before.py`.
- **Gut read:** the exact two-token margin on the first verdict token (" A"/" B", " COR"/" INC"), at cut 0, not the tuned gut. PLAN's
  gate is in gut points and gives no threshold.
- **Rule gaps fixed before any read** (PROTOCOL.md): lift as a difference in differences from base; bound as the 95th percentile; a
  format that fails gate 1 drops out of the rule.
- **Bootstrap fix after the first run:** replicates with a denominator ≤ 0 are set to +inf, and `np.percentile` returned NaN for light's
  upper bound. Now inf is a large finite value. The decision did not change.
- **Pilot:** a 1-epoch memory pilot on the 2 longest rows read trainer margins on 4 plant items, chosen by length, before the protocol
  hash. No outcome was used.
- **Not run:** reasoned reads and swapped order, since PLAN defines gate 1 and r on the gut.

## Cost

- **Modal real:** $2.80, from `modal billing report`, app `juries-plant`, Nov 30 08:00 hour. That covers the pilot, two failed launches,
  both trainings (about 7 minutes each on parallel H100s) and about 15 minutes of serving. It is within the $8 plant limit.
- **modalj ledger:** RBX3P $4.06 of $6 (token estimate, not real dollars).
- **Claude:** none outside this agent.

## Files

`X3/work/plant/`: `PROTOCOL.md`, `protocol_hash.txt`, `prep.py` (inputs and prompt check), `inputs.json`, `run_train.py`,
`train_judge.json`, `train_raw.json` (full training logs), `run_reads.py`, `reads/*.json` (margins, 7 models), `analyze_plant.py`,
`fake_test.json`, `results.json` (frozen analysis output), `r_later_doses.json`, `shift.json`, `base_vs_saved.json`, `billing_nov30.json`,
`common.py` (budget guard).

<!-- done -->
