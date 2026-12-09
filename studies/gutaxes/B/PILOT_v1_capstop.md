# PILOT: Stage B reference ablation (BRIEF34)

Nov 24, 2026. Agent BPIL, team GXB. **Spent $0.000** (GXB ledger $0.000, no paid call).

**The pilot did not run.** The harness is built, tested and frozen, but three things block a paid read, and each needs Isaac or the PI, not an agent:
1. **G0 cap not met.** `tools/ledger.py` still has `GXB` at $14. PROTOCOL 3.7 says the pilot does not start until it is $26, or Isaac approves B-lite. Agents do not edit the ledger.
2. **The pilot costs more than its $4 cap.** The dry run gives **$4.02 central, $4.98 high** in real dollars (ledger $3.16). Three cold starts are $2.10 of that.
3. **The frozen parse gate would likely fail.** On the exact 150 pilot items, the saved no-reference reads of oss20 and q36 parse at **95.3%** (7 of 150 unparsed, all length stops). The bar is 97% per juror × cell. At that rate each of those cells has about an 83% chance to fail (Poisson, 4 or fewer unparsed out of an expected 7).

TLDR: running now would break a frozen gate (G0) and the $4 cap, and would most likely fail on parsing, which we can already predict for free. Fix the three points, then run one command.

## What exists now (all $0, `overturn/gutaxes/B/`)

| file | what it does |
|---|---|
| `code/build_items.py` → `data/items.jsonl`, `data/build_log.json` | 1,450 items: FinanceBench `fb_closed` + `fb_evidence` (1,000, prose `answer` from the cached HF `PatronusAI/financebench`, 100% join) and PPE `math`, `gpqa`, `mmlupro` (450, `gold_answer`). Split, duplicate, placebo and third flags per PROTOCOL 3.2 and 3.5 |
| `code/common.py` | prompts, cells, spend reads. `REF_BLOCK` read from `../share/gut_check/lib/prompts.py` line 61 (asserted) |
| `code/run.py` | `plan`, `launch`, `juror <j>` with `--stage pilot, dev, conf, lite`. Checks FREEZE, G0, spend (program + high ≤ $38, GXB ledger + 1.25 × estimate ≤ cap), and foreign cache hits before each cell. One nohup process per juror, `run.<juror>.lock` |
| `code/pairs.py`, `code/frozen_b.py` | juror × item × arm rows; B1, B2, floors, placebo, bits, error ratio, logit A, tokens, bridge, OX02 discovery, pilot gate |
| `code/test_runner.py` | end to end test of the runner with a mocked backend (no network, no ledger) |
| `FREEZE.json` | sha256 of `PROTOCOL.md`, all of `B/code/*.py`, the item table, the kit, `prompts.py`, `run_new.py` and `reads_all.parquet`, written with `B/raw/` empty |

**Item counts match the protocol exactly:** 150 cal / 426 dev / 874 confirmation; FinanceBench 60 / 310 / 630, PPE 90 / 116 / 244; 157 and 338 clusters; 0 cluster overlap between cal, dev and confirmation; 96 duplicate items in 76 clusters; 288 items in the placebo third; 0 unlabelled (FinanceBench 38 MIXED in confirmation, the rest REASONING; 0 HOLISTIC, so HB3 stays untested).

## Tests

- **`out/selftest.txt`: 20 of 20 pass.** Highlights:
  - the no-reference prompt equals `K.prompt` byte for byte (223 items × 3 jurors × 2 reads), and the reference prompt is that prompt plus exactly one block;
  - the no-reference prompts reproduce the cache keys of the saved SW2 and B2 reads (**480 of 480**), so they are the prompts those reads used;
  - the tuned gut on saved rows equals `checkroute` `frame()` on all 3,899 test rows;
  - copied arms give A = 0, G1 := R1 gives B2 = 0, f_c = 0 gives F = 0, synthetic reads run every table;
  - the prompt does not change when the gold label is flipped.
- **`out/test_runner.txt`: pass.** With a mocked backend, `run.py juror` writes every pilot cell with the right row count (G cells include the swapped copy of each PPE pair), sends seed 341 and T 0 to every call, puts forced margins on every unparsed trace, and the pilot gate runs on the output.
- **Launch gate:** `run.py launch --stage pilot` stops with "G0 not met: GXB ledger cap is $14.00".

## Checks the task asked for

**Reference shown as specified** (`out/prompt_examples.txt`): the block sits once, right before "Grade the FINAL assistant response..." or "Decide which response is better...". The instruction is unchanged. Asserted for every job at build time. Placebo strings that equal the true reference are dropped: 12 of 150 pilot items, 63 of 1,450 overall (`gpqa` 38, `mmlupro` 16, `math` 3, FinanceBench 6), because GPQA and MMLU-Pro keys are single letters.

**Gold leakage:** no gold, item id or benchmark name enters a prompt. What the reference itself carries, by design:
- **PPE:** the key equals the better response's final answer on 100% of `gpqa` and `mmlupro` items and 88% of `math` (string normalisation misses the rest), and the worse one's on 0%. The key reveals the label, so PPE is the positive control the protocol says it is.
- **FinanceBench:** the reference appears verbatim in 19.2% of correct answers and 0.4% of wrong ones. Most matches need judgement, which is why it is the informative leg.

**Cache:** 0 of 3,402 pilot jobs hit the shared cache (seed 341), so no saved Tinker read would leak in.

**Parse prior** (saved no-reference reads, seed 201, same items; `out/dryrun_checks.json`):

| juror | parsed, pilot 150 | parsed, dev | parsed, conf | length stops, pilot 150 |
|---|---:|---:|---:|---:|
| oss20 | 95.3% | 96.2% | 96.8% | 4.7% |
| oss120 | 99.3% | 100% | 99.8% | 0.7% |
| q36 | 95.3% | 99.5% | 98.7% | 4.7% |

Pooled length stops are about 3.4%, under the 5% bar. The parse bar is the one at risk, and it would fail again in dev and confirmation for oss20.

**Real dollars:** GXB ledger $0.000. The shared meter moved from $56.071 to $56.857 during this session. That $0.79 is other teams' Nemotron containers (`DRT6C`, `DRT6S`, `DRT6P`, `DRT6D` in `ledger/log.jsonl`), not GXB. It still counts against BRIEF34's $40 in `driver.py`'s guard.

## Dry-run price (`out/plan_pilot.json`, `out/dryrun_checks.json`)

Saved token counts per juror × item, plus the reference's tokens. Real = ledger / 1.65 (the meter's own ratio, 1.64 today) + 3 cold starts at $0.70; high = 1.5 × compute + cold starts.

| stage | ledger | real central | real high | protocol (ledger / central / high) |
|---|---:|---:|---:|---|
| pilot | $3.16 | $4.02 | $4.98 | $2.7 / $3.6 / $4.4 |
| dev | $6.90 | $6.28 | $8.37 | $6.4 / $5.7 / $7.5 |
| confirmation | $13.15 | $10.07 | $14.06 | $11.6 / $8.6 / $11.8 |
| B-lite confirmation | $11.49 | $9.06 | $12.54 | about $12.5 total with pilot |

- **Full design:** ledger $23.2, × 1.25 = **$29.0**, above the $26 the protocol asks for. Real about $21 central, $29 high with the q36 tail, inside the $38 stop.
- **B-lite:** pilot + lite is $14.65 on the ledger, **above the $14 cap even before the 1.25 margin** ($18.3 with it). B-lite does not fit at $14 either.

q36 is 65% of the ledger in every stage. The estimate assumes reference reads are as long as no-reference reads, so it is conservative if the reference shortens reasoning.

## What Isaac or the PI needs to decide

1. **Ledger cap:** raise `GXB` in `tools/ledger.py` to **$30** for the full design, or to **$19** for B-lite.
2. **Pilot cap:** allow **$5** real for the pilot, or accept that cold starts make $4 unreachable for 3 jurors.
3. **Parse bar (PI amendment, before any read):** either count a verdict as parsed after the forced margin (the kit's scoring rule, $0 extra) and report raw parse beside it, or rerun length-stopped traces at 8,192 tokens as B2 did (M1 rule, a little more q36 spend). I suggest the first. Either change needs a new `FREEZE.json` (`code/freeze.py`).

**To resume** once those are settled: `../.venv/bin/python -W ignore overturn/gutaxes/B/code/freeze.py`, then `run.py launch --stage pilot`, then `frozen_b.py --gate`. No code, item, split or bar changed from PROTOCOL.md, and nothing ran.

KILL here means stop the automatic chain at the pilot, so dev does not start on a $14 cap without a pilot. It is not a negative result. Stage B is ready to run.

DECISION: KILL

<!-- done -->
