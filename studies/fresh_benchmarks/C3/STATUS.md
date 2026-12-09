# C3 status: data and disjointness (written before any paid call)

Nov 25, 2026. Agent C3C, team GPC3. Spec: `EVAL.md` C3 and §5, `PORTFOLIO.md` §2. No judge read had been made when this section was
written. `FREEZE.json` holds the sha256 of the item table, `build.py`, `run_open.py`, `run_frontier.py`, `analyze.py` and `kit.py`.
`analyze.py --fake` computes a verdict on synthetic reads (UNRESOLVED on the fake data, ρ 0.31 [0.19, 0.42]).

## Items (`build.py`, `data/items.jsonl`)

540 items: 6 benchmarks × (30 cal + 5 pilot + 55 scored). 330 scored. Order within benchmark by
`sha256("BRIEF35:C3:<bench>|<id>")`, round-robin over subsets. Pair order by `sha256("BRIEF35:C3:order:<bench>|<id>") % 2`.
Prompts: `kit.prompt` POINT (absolute) and PAIR_IF (pairwise, the kit default that G07 and G09 used), no rubric, no reference.

| benchmark | candidates | > 1,800 q36 tokens | seen text | in G05 / G07 | seen cache key | RM-Bench saved prompt | kept | gold = 1 (540) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| VerifyBench | 1,902 | 422 | 11 | 0 | 0 | 0 | 1,469 | 34.4% |
| FELM | 847 | 0 | 35 | 0 | 0 | 0 | 812 | 71.1% |
| RM-Bench | 1,327 | 14 | 275 | 0 | 0 | 1 | 1,037 | 48.9% |
| SciArena-Eval | 2,000 | 0 | 0 | 0 | 0 | 0 | 2,000 | 51.1% |
| MM-Eval (no `lang_res`) | 4,981 | 217 | 17 | 0 | 0 | 0 | 4,747 | 58.9% |
| SummEdits held-out | 485 | 0 | 0 | 225 | 0 | 0 | 260 | 34.4% |

Counts are sequential (each step counts only items that survived the earlier ones).

- **VerifyBench:** 2,000 rows, 98 of which share a `completion_id` (3 pairs with different gold, 4 with different questions). All 98
  are dropped before the table, leaving 1,902.
- **SummEdits held-out:** G07's labelled 600-item pool minus the 115 items G07 sent to a judge = 485. The G05 / G07 step then drops 225
  whose document text equals a document G07 sent, so no held-out SummEdits document was ever shown to a judge.
- **Seen cache key:** seed 201 and seed 351 gut and reasoned keys of oss20, oss120 and q36, counting only keys written before Phase 4
  started (Nov 25 01:22:47). Zero hits, and zero later seed-351 keys existed at build time either.
- **Seen text:** exact question or response text in `checkroute/data/items_all.parquet`. RM-Bench loses 275 (it reuses
  saved sources), FELM 35, MM-Eval 17, VerifyBench 11.
- **Metadata classes (scored items):** CHECK 154 (VerifyBench 55, SummEdits 55, FELM math + reasoning 22, RM-Bench math + code 22),
  HOL 77 (SciArena 55, FELM writing_rec 11, RM-Bench chat 11), other 99 (MM-Eval 55, FELM wk + science 22, RM-Bench safety 22).
  These are metadata classes, not Claude-rated checkability.
- **Prompt length:** q36 reasoned prompt mean 671 tokens, max 1,783. Frontier (o200k) mean 633, max 1,724.

## Reads planned

- **Open:** oss20, oss120, q36, 1-token gut, original order, T 0, seed 351, all 540 items (`run_open.py`). Pilot first on the 30
  pilot items: parse ≥ 95% per judge × benchmark.
- **Frontier:** gpt-5.4-mini via the proxy (`run_frontier.py` = `tests/G05/run.py` with the items, team, STOP and modes changed, plus
  an HTTP body log for temperature). Gut (effort `none`) and reasoned (effort `medium`) on the 360 test items, pilot first. Noise
  floor: 20 scored items × 2 extra gut samples (`sample` 1 and 2, new cache keys).

## Cost plan

| part | ledger est | real, projected |
|---|---:|---:|
| open guts (1,620 reads, about 690 tokens each) | $0.39 modalj | $0.39 / 1.65 + 3 × $0.35 = $1.29 |
| frontier (360 gut + reasoned, 40 noise) | $0.93 proxy (list) | $0.93 |
| **total** | **$1.32** | **$2.22** |

Caps: projected real ≤ $3.00, ledger ≤ $4.00. `run_frontier.py` stops at $1.40 proxy (team cap $1.50); `run_open.py` stops at $1.50
modalj. Cut order if over: test to 45 per benchmark, then drop the noise samples.

## Log

- Nov 25 01:23: started. Build, freeze, fake run done before any read.
- Nov 25 01:41: pilot (30 items). Open guts parse 30 of 30 for each judge (5 of 5 in every benchmark). Frontier gut 30 of 30 with a
  usable g, reasoned 30 of 30 parsed, all `finish = stop`. Proxy $0.0955 for 30 items, so 360 items project to about $1.15 plus $0.03
  of noise samples. Open $0.018 ledger for 90 reads, so about $0.33 for all. Projected real total about $2.4. Gate passes.
- **Temperature (skeptic must-fix 4):** every frontier call first sends `max_tokens` and `temperature 0`, gets HTTP 400 ("max_tokens is
  not supported"), and `tools/llm.py` retries with `max_completion_tokens` and no temperature. So the model runs at its API default
  temperature, not 0. This was true in G05 as well (same code path). It is logged per call in `raw/http_log.jsonl`.
- Nov 25 01:42: main burst launched (open full, frontier scored then noise).
- Nov 25 01:42 to 01:45: open guts 540 of 540 parsed for each judge (GPC3 modalj ledger $0.319). Frontier gut 330 of 330 and reasoned
  330 of 330 on scored items; noise 20 × 2. Three proxy calls failed with a transient JSON decode error (one reasoned, one per noise
  sample); rerunning the same scripts retried only those three, all other calls were cache hits. No code changed after data.
- Proxy ledger $0.9555 (list dollars, real). Meter 70.641 before, 70.943 after the open burst, shared with GPC1 in the same window.
- Nov 25 01:50: `analyze.py` run once on the real reads. Verdict CONFIRMED. See `CONF.md`.

<!-- done -->
