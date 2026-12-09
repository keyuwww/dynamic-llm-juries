# RUNP: X4 frontier reads on the proxy

Nov 30, 2026. Agent RUNP, team RB. **Done: every X4 read is in, 0 errors, 0 missing, no judge near its cap.** Proxy list spend
**$25.60**: pilot $1.58 (RBX4P, $1.62 with INF's $0.05), Terra $4.38 (RBX4T, cap $18), Sonnet $8.81 (RBX4S, cap $32), Opus $10.83
(RBX4O, cap $36). That is about half of PLAN's $52.38 list estimate. All calls finished by 10:10 EST, so the 18:00 key expiry never
mattered (no 401 or 403 seen). No accuracy was computed and no label was read.

**TLDR for ANA and AUD:** one gut gate problem. **Sonnet's no-thinking stated-probability read fails the gut gate on 100 of 100
SmallMath items and on 48 of 600 SE items.** It starts working the problem in visible text and hits the 40-token cap. On SE the
failures are 42 of 229 checkable-site items vs 6 of 371 holistic-site items. By the frozen rule these reads are excluded and counted,
so Sonnet's S has no SmallMath rows and loses its hardest checkable SE items. That exclusion depends on the class. Nothing was
changed: the prompt and settings are frozen in `freeze/analyze_a.py`.

## What ran

| step | items | reads | team | spend |
|---|---:|---|---|---:|
| Pilot, Terra | 30 `x4_pilot` | gut_lp, gut_lp_sw, gut_sp, rsn | RBX4P | $0.20 |
| Pilot, Sonnet | 30 | gut_sp, rsn | RBX4P | $0.38 |
| Pilot, Opus | 30 | low, high | RBX4P | $0.99 |
| Main, Terra | 700 `x4` + 2 noise draws on 20 | 4 reads | RBX4T | $4.38 |
| Main, Sonnet | 700 + 2 noise draws on 20 | 2 reads | RBX4S | $8.81 |
| Main, Opus | 300 `x4_opus` + 2 noise draws on 20 | 2 reads | RBX4O | $10.83 |

- **Rows:** `X4/reads/terra.jsonl` 3,080, `sonnet.jsonl` 1,540, `opus.jsonl` 740. Each is the `tools/frontier.py` return dict plus
  `judge`, `uid`, `read`, `sample`, and two extra fields, `phase` (pilot or main) and `cap`. Full sha256 values are under Files.
- **Items, prompts, settings** come only from `analyze_a.x4_item`, `x4_prompt`, `X4_READS` and `X4_TEAM`. Items run in `x4_order`.
  `analyze_a.py` still matches its `FREEZE_A.json` hash.
- **Noise floor** (rule 25): all 20 `x4_noise` items got `sample=1` and `sample=2` for every read, done with the item's sample 0
  reads. 40 of 40 draws per read came back.

## Pilot (rule 23): gate, parse, tokens, cost

30 items per judge (10 SmallMath cal, 20 SE cal). Reasoned reads ran at 32,000 tokens, the rule 22 ceiling, so the pilot saw natural
lengths. From `X4/pilot_check.json`:

| judge, read | SmallMath gate / parse | SE gate / parse | max output tokens (SM, SE) |
|---|---|---|---|
| Terra gut_lp, gut_lp_sw | 10 / 10 | 20 / 20 | 8, 8 |
| Terra gut_sp | 10 / 10 | 20 / 20 | 15, 15 |
| Terra rsn | parse 10 | parse 20 | 2,953, 463 |
| Sonnet gut_sp | **0 / 0** (all 10 hit the 40-token cap) | 20 / 20 | 40, 16 |
| Sonnet rsn | parse 10 | parse 20 | 1,623, 773 |
| Opus low | 7 pass, 3 thought; parse 10 | 20 / 20 | 520, 16 |
| Opus high | parse 10, thinking 10 | parse 20, thinking 20 | 2,386, 1,471 |

**Reasoned caps from rule 22** (`X4/caps.json`): Terra 6,000 SmallMath and 4,000 SE; Sonnet 4,000 and 4,000; Opus `high` 5,000 and
4,000. **Spend stop inputs:** dearest pilot item $0.023 Terra, $0.026 Sonnet, $0.062 Opus.

## Main run: counts (`X4/main_check.json`, sample 0)

| judge, read | SmallMath: gate pass, parse, capped | SE: gate pass, parse, capped | mean output tokens (SM, SE) |
|---|---|---|---|
| Terra gut_lp | 100, 100, 0 of 100 | 600, 600, 0 of 600 | 8, 8 |
| Terra gut_lp_sw | 100, 100, 0 | 600, 600, 0 | 8, 8 |
| Terra gut_sp | 100, 100, 0 | 600, 600, 0 | 15, 14 |
| Terra rsn | parse 99, capped 1 | parse 600, capped 0 | 630, 142 |
| Sonnet gut_sp | **0, 0, 100** | **552, 552, 48** | 40, 18 |
| Sonnet rsn | parse 99, capped 1 | parse 600, capped 0 | 1,005, 470 |
| Opus low | 32 no thinking (28 thought), parse 60 of 60 | 226 no thinking (14 thought), parse 240 of 240 | 233, 29 |
| Opus high | parse 60, thinking 60, capped 0 | parse 240, thinking 238, capped 0 | 1,645, 768 |

- **Errors and missing reads:** 0 for every judge × read. 21 transient connection errors were retried inside `tools/frontier.py`.
- **Returned model:** always the requested one (`gpt-6.1-terra`, `claude-sonnet-5-5`, `claude-opus-5-5`). Terra was served only by
  `openai_sandbox_2`. Claude moved between Vertex (about 58% Sonnet, 80% Opus), Bedrock in five regions and `anthropic-dev`, as INF
  saw. The analysis reports counts per judge × read.
- **Sonnet's gate failures, by site class** (label-free): SE checkable-site 42 of 229 fail, holistic-site 6 of 371. Typical text:
  "Let me verify the actual solution. Equation 2: z' + 2z = e^t…". Opus `low` thinks on 28 of 60 SmallMath and 14 of 240 SE items (8
  checkable-site, 6 holistic-site). Opus is not gated, so that only feeds the no-thinking share PLAN asks for.
- **Terra logprob saturation:** the verdict token's logprob is exactly 0.0 on 373 of 700 `gut_lp` reads and 372 of 700 swapped
  reads, so their margin is the ±27.6 floor value (rule 18). Only the sign enters the cut-0 gut, but the swapped-order average is a tie
  of floors on many items.
- **Thinking in Sonnet's reasoned read:** adaptive at `medium` wrote a thinking block on 9 of 100 SmallMath and 0 of 600 SE items. The
  rest reasoned in visible text. This is the "thinking skipped" share PLAN lists as a secondary.

## Flags for ANA and AUD

1. **Sonnet gut gate drops by class.** The frozen exclusion leaves Sonnet with 0 SmallMath rows and 187 of 229 checkable-site SE
   rows, against 365 of 371 holistic-site rows. PROTOCOL_A rule 20 expected the 20-token gate not to drop by verdict on pairwise items,
   which holds (16 tokens for a two-line reply), but it now drops by difficulty and class. The excluded items are the ones Sonnet
   would not answer without working. The per-vendor point for Sonnet and the pooled S should be read with that in mind. AUD may want
   a sensitivity row that scores the 148 failed reads anyway (verdict unparsed, so they count wrong as a gut), and one that drops the
   same items from Terra. Both are analysis choices, not runner choices, so I made neither.
2. **Terra's bridge** (rule 26) uses rows where both Terra guts pass the gate. All 700 pass both, so the bridge has its full n.
3. **Truncation is rare:** 1 Terra and 1 Sonnet reasoned SmallMath read hit the cap. Opus `high` never did (max 4,472 of 5,000).
4. **Pilot items are cal items only** (10 SmallMath cal, 20 SE cal, asserted in `analyze_a.py`), and no X4 or X2 test item was read
   in the pilot.

## Rules applied, and choices the protocol left open

- **Spend stop (rule 24)** ran before every item. It also reserved the dearest pilot item cost for every item still in flight (8
  workers per judge), since in-flight calls are not charged yet. That is stricter than the rule. It never fired: the closest judge
  ended at 34% of its cap.
- **Pilot reasoned cap:** 32,000 tokens, the rule 22 ceiling. The protocol gives no pilot cap.
- **401 handling:** the runner pauses all workers on HTTP 401 or 403 and polls the free `GET /v1/models` every 5 minutes. It never
  triggered.
- **Ledger race:** `tools/ledger.spent` reads `totals.json` without its lock, and the X2 Modal run writes the same file. One pilot
  process crashed at its last log line on a partial read (after all its reads were written). The runner now retries that read. No
  call was lost or double-charged (the ledger's writes are locked). `tools/ledger.py` is unchanged.

## Files

- `X4/run_x4.py`: the runner (pilot, caps, main; resumable, error rows retried on rerun). `X4/go.sh`: nohup wrapper with a lock.
- `X4/pilot_check.py`, `pilot_check.json`; `X4/main_check.py`, `main_check.json`: label-free counts.
- `X4/caps.json`, `X4/run.log`, `X4/reads/{terra,sonnet,opus}.jsonl`.
- Full sha256 of the read files: terra `fb0a0b37e95acb0689cb4442b3f9d99718651ee9ce6f5710f1c0d95b0e9ee52b`, sonnet
  `086d2bc3bd1046bb3142ada8ad4c015dcb3bee03c3ebd5bf8342995b72f01847`, opus
  `6ca6b143a2aca9ff939259f7a95e450f80f2d0c583c64e1a60444e77ea659091`.

<!-- done -->
