# X2 SmallMath set

Nov 29, 2026. Agent DSM, team RB. **$0:** two HF downloads and public contest pages, no model calls.

**TLDR:** `X2/sm_items.parquet` holds **330 same-model correct/wrong pairs, one per problem**: 300 test (L3 50, L4 80, L5 85, L6 85)
and 30 cal (L3 5, L4 8, L5 8, L6 9), exactly the plan's counts. No gpt-oss, Qwen or Nemotron generators, both answers under 5,000
characters, gold rechecked by code with **100% agreement** with MathArena's `correct` on the 660 selected answers. After also dropping
OpenAI, Anthropic and Google, **10 of 28 generator configs** (5 vendors) remain, and **220 test pairs** come from them, so SmallMath
stays in X4 (100 drawn, 60 of them for Opus). Every problem has a contest-date interval. For Qwen3.6 (weights Apr 15, 2026), 130 test
problems are from contests before that date, 112 after and 58 unsure. For the strict slice (after Aug 11, 2026), 43 are after.

## Files

| file | what |
|---|---|
| `X2/sm_items.parquet` | the 330 items (cal and test), 64 columns, one row per problem |
| `X2/sm_contest_dates.csv` | contest-date interval for all 600 SmallMath problems, with basis and side of each cutoff |
| `X2/sm_work/build_sm.py` | the builder: deterministic, no RNG state (sha256 of `X2-smallmath-20261129` and ids), rerun gives the same bytes |
| `X2/sm_work/build_log.json` | funnel, check rates, counts and sha256 of the outputs |
| `X2/sm_work/sm_reserve.parquet` | 25 eligible problems not used (L3 12, L4 5, L5 5, L6 3), same columns, for replacements |
| `X2/sm_work/dates_claude_v1.txt`, `dates_overrides_v2.txt`, `dates_final.txt` | the date table: first pass, page-evidence overrides, merged |
| `X2/sm_work/fetch/`, `date_snippets*.txt` | cached contest pages (539 URLs) and the date evidence pulled from them |
| `X2/sm_raw/` | pinned downloads |

`sm_items.parquet` sha256 `42ba987e44c3dd268d580f16c96c260f257a8d4b1b4e2516f9918677f830437c`.

## Download

- `MathArena/smallmath` at `13ef9727`, 600 problems, 100 per level. `MathArena/smallmath_outputs` at `065cbde6`, 33,600 answers (28
  configs × 2 samples × 600). First commits Nov 24, 2026. License CC BY-NC-SA 4.0 (Isaac approved, BRIEF46 item 3). Every row keeps the
  revision.
- Checks: problem ids and `stable_id` unique; no duplicate problem text; outputs' `gold_answer` equals the problem set's `answer` on
  all 33,600 rows; every gold is an integer; no gpt-oss config exists. One pair of L2 problems shares a source problem (unused).

## Pairs

The JudgeBench rule (C2 §3A): a (problem, model config) cell whose two samples are one correct and one wrong. Funnel, L3 to L6:

| step | cells | note |
|---|---:|---|
| mixed cells, L3 to L6 | 1,518 | 1,652 on all levels |
| drop Qwen3.5-9B, Qwen3.8-27B, Nemotron 3.5 Lightning | 1,305 | plan: no judge-family generators |
| both answers under 5,000 characters | 1,125 | plan |
| wrong answer has a parsed final answer | 1,076 | wrong, not missing (B2's PPE rule) |
| code check agrees on both answers | 1,069 | below |
| problems left | 355 | L3 67, L4 93, L5 98, L6 97 |

- **One cell per problem.** Cells from generators outside every judge vendor and open family go first, then the rest, each in hash
  order. This keeps X4's SmallMath items inside X2's test set (PLAN §5 X4) at no cost to X2's counts.
- **Split.** Problems in hash order within level: the first 5, 8, 8, 9 are cal, the next 50, 80, 85, 85 are test, the rest reserve.
- **A/B order.** Balanced by hash within split × level: 167 A, 163 B. `gold` = 1 means the correct response is A (the saved-read
  convention, `checkroute/data/INVENTORY.md`); `gold_ab` spells it out.
- **Format.** `question` is the SmallMath problem as the generator saw it. `response_a`, `response_b` and `response` (B2's
  `[RESPONSE A]` / `[RESPONSE B]` text) are the visible answers. `good`, `bad`, `ans_good`, `ans_bad` and `gold_answer` are for scoring
  and checks only and must never reach a judge prompt.
- **Pilot.** `pilot` is set on the 30 cal items, the only items a pilot may read before the freeze. FRZ decides if that is the 10% pilot.
- **Type.** `source_class` is CHECK for all rows. The Claude label column (`meta_class`) is left to the labeler.

## Gold recheck by code

- **(a)** `parsed_answer == gold_answer` as integers: agrees with `correct` on 99.96% of all 33,600 answers. The 15 disagreements are
  answers MathArena grades by symbolic equivalence (an unsimplified radical equal to 86) or bounds like `k <= 1349`. All are dropped.
- **(b)** our own parse of the last `\boxed{}` (units, degree signs and thousands separators stripped): parses 90.9% of answers and
  agrees with `correct` on **100%** of those. Answers it cannot parse rest on (a).
- **Selected items:** 660 answers, (a) 100%, (b) parses 90.6% and agrees on 100%. The plan's bar is 99%.

## Generator count (X0.5)

| set | configs | vendors | eligible problems L3 to L6 | test pairs |
|---|---:|---:|---:|---:|
| all | 28 | 10 | | |
| X2 (no Qwen, Nemotron, gpt-oss) | 25 | 8 | 355 | 300 |
| X4 neutral (also no OpenAI, Anthropic, Google) | 10 | 5 | 259 (L3 44, L4 68, L5 74, L6 73) | **220** |

- **Neutral configs:** DeepSeek V4.1 Flash; Inkling 2 Mini and Small (Thinking Machines); Kimi K3.1 Pro; Llama 3.2 1B and 3B; Ministral
  3 3B and Mistral Small 3 24B; Muse Glimmer 30B and Muse Spark Open (Meta). Google counts both Gemini and Gemma.
- **X4 draw:** `x4` marks 100 neutral test items, stratified by level (17, 27, 28, 28); `x4_opus` marks the first 60 of them (10, 16,
  17, 17). Vendors in the 100: Moonshot 32, Meta 30, Thinking Machines 25, Mistral 7, DeepSeek 6.
- **Test mix by vendor:** Moonshot 69, Meta 65, Thinking Machines 60, OpenAI 47, Anthropic 21, Mistral 14, Google 12, DeepSeek 12.

## Contest dates

Filled by Claude (this agent) before any freeze, as RT M2 asks. Each of the 440 (competition, round) groups gets an earliest and latest
plausible sitting date and a best guess, so the date's precision is explicit.

1. **First pass:** dates printed in the URL (4 groups), upload folders like `/uploads/2026/04/` (108 groups, an upper bound on posting),
   and each contest's usual calendar.
2. **Page evidence:** fetched 539 source and solution URLs (Google Drive, SharePoint and a few others cannot be read), then used the
   contest date printed in the document, the PDF creation date and the HTTP Last-Modified date. 225 groups changed, 325 of 600
   problems now rest on page evidence (72% of test problems).
3. **Noise check on the first pass:** on 84 groups whose calendar-only interval was later checked against a printed date, the interval
   held the true date 88% of the time (median error 7 days). The misses were whole contests: FFJM final (July, not August), BrUMO
   (Feb 28, not April), Caltech Math Meet (Jan 24) and UK MOG (Sep 22). So the 28% of test problems still on calendar judgment carry
   roughly a 1 in 8 chance of a wrong side, and that error is clustered by contest.
4. **Sides:** `vs_qwen36` (Apr 15), `vs_nemo` (May 31), `vs_frontier` (Jun 30) and `vs_strict` (Aug 11) are `before` (latest date on or
   before the cutoff), `after` (earliest date after it) or `unsure`.

| test items (300) | before | after | unsure |
|---|---:|---:|---:|
| Qwen3.6 weights, Apr 15 | 130 | 112 | 58 |
| Nemotron post-training, May 31 | 179 | 68 | 53 |
| frontier cutoffs, Jun 30 | 210 | 58 | 32 |
| strict slice, Aug 11 | 225 | 43 | 32 |

- **Strict slice:** 43 test problems, 13 of them HMMT November 2026 (Nov 7). C2's name-only count was 21 on all levels.
- **X4:** of the 100 X4 SmallMath items, 20 are from contests after Jun 30, 67 before and 13 unsure. This matches RT M2: for frontier
  judges only the pairs and labels are fresh, and the SE part is the contamination-proof core.
- **Confidence** (`date_conf`) on test items: high 120, medium 104, low 76. Confidence for L1 and L2 problems is first-pass only (their
  pages were not reviewed), which does not matter for X2.

## Descriptives worth knowing before the reads

- **Length baseline:** the correct answer is the longer one in 56.4% of test pairs (L3 42%, L4 61%, L5 65%, L6 52%). SE's is also
  56.4%.
- **Bare answers:** 39 test pairs have one side under 150 characters, mostly Inkling Mini at `minimal` effort (often just `\boxed{}`),
  and 9 have both. They are real MathArena outputs and were kept.
- **Sizes:** median question 345 characters, median pair 2,071 characters, longest pair 8,612.
- **No leaks found:** no vendor or model names and no `<think>` tags in any response.

## Choices the plan left open

Frozen in `build_sm.py` and logged in `DEVIATIONS.md`: neutral generators first within a problem; the wrong answer needs a parsed final
answer; the code check uses two parsers, the second only where it parses; cal is 30 split by level as 5, 8, 8, 9; same-model means the
same config (GPT-6 Luna low and medium count as two). No plan count, bar or exclusion changed.

## For FRZ and the X2 readers

- **Gold convention differs from SE.** Here `gold` 1 = A is correct, as in the saved reads. `se_items.parquet` uses `gold` 0 = A. Pick
  one before the freeze, or use `gold_ab` in both files.
- **L6 truncation rule:** the 9 cal L6 items are the only L6 items a pilot can read, so the "more than 25% of oss20 L6 reads truncate"
  rule rests on 9 reads per judge. FRZ may want to add reserve L6 problems (3 left) or accept that.
- **Do not show** `good`, `bad`, `ans_*`, `gold_answer`, `generator*`, `transformation` or any date column to a judge.

<!-- done -->
