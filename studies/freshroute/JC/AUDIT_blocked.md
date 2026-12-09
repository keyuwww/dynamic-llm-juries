# AUDIT: BRIEF45 Jev question classifier, blocked run

Nov 30, 2026. Agent JAUD, team FR, $0. One free `GET /api/v1/key` (usage numbers only), no model calls. Code and outputs in
`JC/audit_work/` (`a01` to `a06`).

**Grade: A, for a status report.** Every number in `JC/RESULTS.md` reproduces from the raw caches, the question tables, the ledger log
and the live key status with my own code. The freeze is intact and came before the first paid call. Nothing was tuned, the frozen
analysis has not run (`JC/out/` does not exist) and no Jev label has been joined to reads, gold or Claude labels. There is no routing
result to grade yet; this audit must be redone on the rewritten RESULTS.md after the full run.

TLDR: the blocked report is accurate and honest. Four wording points below; none changes a number or the plan to finish.

## Freeze (`a01_freeze.out`, `a05_timeline.out`, `a06_texts.out`)

- **Hashes:** my own sha256 of all 122 files in `FREEZE.json` (frozen 06:19:35). One differs, `code/run_jev_classify.py`, the
  pre-cleared OpenRouter edit. `freeze.py --check` agrees: `mismatched: []`.
- **Order:** freeze 06:19:35, freeze check 06:24:02, first `JCRUN` ledger charge 06:25:17, last 06:27:07. No real output before the
  freeze (`jev_dir_at_freeze` lists mock files only).
- **Client edit:** `run_work/run_jev_classify.frozen.py` hashes to the frozen value. The diff touches transport, ledger, model pin,
  error scrubbing and the key-limit stop only. `CHOICE_INSTR`, `CHOICE_CRIT`, `NOUL_INSTR` and `NOUL_CRIT` are identical in the live
  and frozen client and match PROTOCOL section 1 word for word. `--wiretest` still PASSES (it covers the TypeSafe path; the OpenRouter
  path is shown working by 3,818 valid cached answers).
- **Self-tests rerun after real output:** `selftest.txt` was rewritten at 06:34 with identical content (hash still matches). The
  self-tests inject Claude, metadata, constant and random labels and read mock files only, so they never touched the real caches.
- **Blinding:** the client source opens only `questions.parquet` (or `paraphrase.parquet`); its mentions of `qmap` and "reads" are in
  the docstring. `qkey` = `q` + 12 hex of sha256 of the text, checked on all 7,908.

## Tuning rules

- **Nothing tuned yet.** Only 40 Noul answers exist, so no threshold has been set. `threshold()` in `analyze.py` matches section 2:
  checkroute `cal` rows, `p_check` and `rsn_tokens` only, ties by `qkey`, unscored rows kept in the denominator.
- **Dev and test counts** match the protocol: dev 4,979 rows, 1,615 items, 1,077 questions; test 26,197 rows, 8,435 items, 5,571
  questions; 43 shared texts.
- **Selections rebuilt from the protocol text** (`a03_selection.out`): pilot (40 dev questions, 14 benchmarks, 3 or 2 each), retest
  (200 smallest hashes, 168 checkroute and 32 fresh) and paraphrase (100 of the 143 checkroute test questions in the retest sample)
  all equal the flags in `questions.parquet`.

## Numbers in RESULTS.md (`a02_mechanics.out`, `a04_key_status.out`)

| claim | RESULTS | mine |
|---|---|---|
| Choice cached, Noul cached | 3,778 and 40 of 7,908 | 3,778 and 40, 0 duplicates |
| by set | 3,206 of 6,684 checkroute, 572 of 1,224 fresh | same |
| served snapshot | `typesafe/jev-1.13-20260917` only | same, all answers |
| labels | REASONING 75.3%, HOLISTIC 17.0%, MIXED 7.7% | 2,846, 642, 290: 75.3%, 17.0%, 7.7%; label = argmax on every row |
| latency p50, p95 | 0.14 s, 0.18 s | 0.137, 0.175 |
| input tokens per Choice call | 721 | 720.5 |
| pilot | 40 of 40 both; sums ok; `p_check` in range; 29, 7, 4 | same; sums 1.000; `p_check` 0.06 to 0.99 |
| pilot latency | Choice 0.16 / 0.25, Noul 0.14 / 0.23 | same with the client's lower-rank p95 (see below) |
| pilot tokens | 733 and 582 | 732.8 and 581.8 |
| projected full cost | $0.52 at $0.05 per 1M | $0.5198 |
| lost pilot calls | 16, about $0.0006 | ledger has 3,794 Choice charges vs 3,778 cached: 16; $0.00059 |
| ledger | $0.138 of $2, 3,834 calls | 3,834 entries, $0.1378 |
| key | $10.005 of $10, $0.116 today, $9.89 earlier | live: usage $10.0052, limit $10, remaining 0, daily $0.1158 |
| real price | $0.1158 for 2.745M tokens, $0.042 per 1M | $0.0425 over cached tokens, $0.0420 over all 2.755M charged |
| ledger overstates | 19% | 0.05 / 0.042 = 1.19 |
| to finish | 4,130 Choice, 7,868 Noul, 400 retest, 200 para; about 7.9M tokens, $0.33 ($0.40 at ledger rate) | same calls; 7.82M tokens from a per-character fit (r² 0.87), $0.329 and $0.391 |

## Wording points (no number changes)

- **Pilot p95:** the client takes the lower-rank percentile. Noul's pilot p95 is 0.23 s that way and 0.25 s with linear
  interpolation, because two of 40 calls took 0.68 s and 0.99 s. Say which.
- **Price denominator:** 2.745M is the Choice plus Noul cache (`partial_status.txt` mislabels it as the Choice total; Choice alone is
  2.722M). The billed tokens also include the 16 lost calls (9,847 tokens) and one `JEVTEST` call at 01:47. Rate is $0.042 either way.
- **"Spread across the whole file":** precisely, the first 3,754 positions in `qkey` order plus 24 scattered up to position 7,524.
  Because the file is sorted by hash this is a hash-random half: coverage per benchmark runs from 36.5% (`summedits`) to 51.2%
  (`financebench`). "Not one benchmark block" holds.
- **"$0.116 used today (this run)":** supported. `usage_monthly` equals `usage_daily`, so nothing else used the key in November apart
  from the 01:47 `JEVTEST` call ($0.00007).

## For the resumed run

- **One-run rule depends on discipline.** `analyze.py` sets `rerun_needed` above 1% unclassified but still writes `JC/out/`. Run it
  only after `full.json` shows 7,908 of 7,908 for both classifiers, as `resume.sh` says. Running it on the half cache would spend the
  frozen run on a partial result.
- **Pin on resume** is read from the real caches, so a new served snapshot stops the run. Good.
- **Budget:** finishing brings the `JCRUN` ledger to about $0.53 of its $2 cap; the key needs about $0.33 of headroom, so $11 is enough.
- **Training data:** still unknown, correctly stated. Every later claim needs "on public benchmarks Jev may have seen".

<!-- done -->
