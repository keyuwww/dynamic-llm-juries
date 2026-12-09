# DEVIATIONS: BRIEF45 Jev classifier run

Agent JRUN, Nov 30, 2026. Every departure from `JC/PROTOCOL.md` is listed here. All were decided before any real Jev output existed,
except where a row says otherwise.

## 1. Jev through OpenRouter (`jev-1.13`) instead of TypeSafe direct (`jev-1.13.0`)

**What:** there is no TypeSafe key (Isaac, Nov 30). Jev runs through OpenRouter, the route of Isaac's `jev_audit.py`:
`TypeSafeClient(api_key=<OPENROUTER_API_KEY read from .env at runtime>, base_url="https://openrouter.ai/api", model="jev-1.13")`.
Every response reported the served snapshot **`typesafe/jev-1.13-20260917`**. That string is the run's model pin: the client stops if
any response reports another, and `analyze.py` runs as `analyze.py --model typesafe/jev-1.13-20260917` (its pre-cleared pin switch).

**Why it matters:** we cannot confirm that `jev-1.13` on OpenRouter is the same weights as `jev-1.13.0` direct. Results are for the
served snapshot. The request body, state, instructions, criteria and parsing are unchanged.

**Client edit** (`JC/code/run_jev_classify.py`, the one file `freeze.py` lists as expected to change; diff in
`JC/run_work/client_openrouter.diff`, frozen copy in `JC/run_work/run_jev_classify.frozen.py`):
- `--via openrouter` builds the client above inside Keyu's `Backend` object, so `ask()`, `get_choice_probs` and `get_noul` are unchanged.
- Ledger: `ledger.check("openrouter", "JCRUN")` before each call and `ledger.charge("openrouter", "JCRUN", cost)` after it. The SDK's
  `Usage` has no cost field, so cost = input tokens × $0.05 per 1M. `BudgetExceeded` stops the run; the client's own cap is $2.
- `tools/ledger.py` reads `totals.json` without its lock, so a read can land mid-write. The first pilot attempt crashed on that
  (`JSONDecodeError`) after 39 charged calls, 23 of them cached. Fix: the client serializes its ledger calls and retries a torn read.
  The 16 charged but uncached answers were lost and rerun (about $0.0006). `tools/ledger.py` itself was not changed.
- Each answer also stores `usd`, `via` and `requested_model`. `jev_model` holds the served snapshot.
- A 403 "Key limit exceeded" now stops the run at once instead of retrying every question, and `scrub()` also masks the OpenRouter
  key id that appears in that error. Added after the stop in section 3; no request text or parsing changed.

## 2. Jev cost in the dollar tables

`analyze.py` prices Jev at the frozen $0.042 per 1M input tokens. It was not changed. The ledger charges $0.05 per 1M (the brief's
fallback rate), so the ledger runs about 19% above real spend. OpenRouter's own usage counter agrees with the frozen price: $0.1158
billed today for 2.745M input tokens, $0.042 per 1M.

## 3. Run stopped by the OpenRouter key's own limit (Nov 30, 06:27, after real output)

The key has a $10.00 lifetime limit and reached $10.005 (`run_work/key_status.py`, a free GET of `/api/v1/key`). Our share is $0.116
(today's usage); the other $9.89 was spent before this run. Every call since returns 403. Our ledger is far from its cap ($0.138 of $2).
Nothing was changed to get around it. Cached answers: Choice 3,778 of 7,908 questions, Noul 40 of 7,908. Resume with
`run_work/resume.sh` once the limit is raised. No protocol text, threshold, policy or bar changed.

## 4. Jev 1.14.0 through the Shopify gateway instead of jev-1.13.0 direct (agent JRUN3, Nov 30, 08:16, before any 1.14 output)

**What:** Isaac moved the run to the Shopify gateway (Nov 30). `--via shopify` builds
`TypeSafeClient(api_key=<OPENAI_API_KEY read from .env before every call, since it rotates>, base_url="https://proxy.shopify.ai/vendors/typesafe",
model="jev-latest")` inside Keyu's `Backend` object, so `ask()`, `get_choice_probs` and `get_noul` are unchanged. The pin is the
served snapshot **`jev-1.14.0`**, fixed before any call: any other served string stops the run, and `analyze.py` runs once as
`analyze.py --model jev-1.14.0`. This replaces the OpenRouter route of section 1 for every number in `RESULTS.md`.

**Why it matters:** jev-1.14.0 is a newer model than the pinned jev-1.13.0, not just another route. Results are for jev-1.14.0.
Request body, state, instructions, criteria, parsing, thresholds, policies and bars are unchanged.

**No mixing of snapshots:**
- `analyze.py` is frozen and reads only `JC/jev/`. The 1.13 partial caches (`choice.jsonl`, 3,778 lines; `noul.jsonl`, 40 lines)
  were moved unchanged to `JC/jev_v113/` before any 1.14 call (sha256 identical before and after, `run_work/v113_sha_{before,after}.txt`).
  `JC/jev/` therefore holds jev-1.14.0 answers only.
- The client refuses to start if any real line in `JC/jev/` comes from another route or snapshot, and `analyze.py --model jev-1.14.0`
  asserts every answer it reads reports jev-1.14.0.
- The pilot is rerun on 1.14 (the 1.13 pilot answers are not reused).
- The 1.13 answers are used only in a separate version check (`run_work/version_check.py`): Choice label agreement and κ on the
  overlapping questions, `p_check` correlation on the 40 Noul pilot questions. Exploratory, never a bar, never in a routing table.

**Ledger:** `ledger.check("proxy", "JCRUN")` before each call, `ledger.charge("proxy", "JCRUN", cost)` after it. The SDK's `Usage`
has no cost field, so cost = input tokens × $0.05 per 1M. Hard stop at $2 (`SPECIAL["proxy"]["JCRUN"]`, plus the client's own cap).
`analyze.py` still prices Jev at the frozen $0.042 per 1M (section 2). A key refused on every retry stops the run at once.

**Analysis run once:** the protocol plans a second unchanged `analyze.py` run to score the blind hand check. To run the frozen
analysis exactly once, as Isaac asked, the reader labels are scored by `run_work/score_handcheck.py`, which copies `analyze.py`'s
scoring lines (two-way fold, match against Jev and Claude) and reads only `out/handcheck_key.csv` and the reader file.

**Client edit:** `JC/code/run_jev_classify.py` (the one file `freeze.py` expects to change). The OpenRouter version is kept as
`run_work/run_jev_classify.openrouter.py`; diff in `run_work/client_shopify.diff`.

<!-- done -->
