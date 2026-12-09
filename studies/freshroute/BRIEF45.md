# BRIEF45: Jev as the question classifier for Gut Check routing

Nov 29, 2026. Root `overturn/freshroute/JC/`. This redoes Track J of BRIEF43 as Isaac intended.

**The idea.** Jev does not grade answers. It reads the question only and classifies it: can an answer be checked by working it out
(REASONING), is it a judgment call (HOLISTIC), or is it MIXED. The router then sends HOLISTIC questions to the tuned gut and everything
else to reasoning.

**Why it matters:**
- **It answers the cost objection.** Our routing used Claude labels whose cost was never counted. Jev costs about $0.07 per 1,000 calls
  at 0.2 s, so the labeller becomes nearly free and the savings become real.
- **It answers "label-free".** Nothing at use time comes from experts or from Claude.

## Phase 1, now, $0 (no key needed)

- **JPLAN:** write the frozen `JC/PROTOCOL.md`.
  - **Primary classifier:** one Jev `Choice` call per question (`overturn/pivot/team/repo/experiments/common/backends.py`; see how
    `jev_router/run_jev_router.py` builds Choice and Noul). Classes REASONING, HOLISTIC and MIXED, with the instructions and criteria taken
    verbatim from the BRIEF33 rubric (`overturn/checkroute/PROTOCOL.md`). Question text only, no answers, no benchmark names.
  - **Secondary classifier:** one `Noul`: "Could a careful grader verify an answer to this question by working it out?" Its probability
    gives a savings curve.
  - **Items:**
    - the 10,510 checkroute questions over 14 benchmarks. Use the existing dev/test split. A threshold may be tuned on dev only.
    - the 1,380 fresh questions in `overturn/freshroute/R/items.parquet`. Test only, never tuned.
  - **Routing** uses the saved reads only (`overturn/checkroute/data/reads_all.parquet`, `overturn/freshroute/R/reads.parquet`), so it
    costs $0 on Modal.
  - **Compare against**, pooled and per benchmark, with 95% cluster intervals:
    - always reasoning;
    - Claude-label routing (the existing labels);
    - benchmark-metadata routing;
    - random routing at matched savings;
    - question-length routing, as a trivial baseline.
  - **Report:** accuracy, reasoning tokens saved, dollars saved net of Jev's cost, and Jev vs Claude label agreement (κ).
  - **Bars:**
    - the BRIEF33 bars: within −1.0 points of always reasoning, and beating random at matched savings;
    - a new bar: beat metadata routing on the fresh mixed sets. This is the question Track R left open.
- **JCRIT:** a red team edits the protocol. Check leakage, the tuning rules, whether Jev may have been trained on our benchmarks, and
  what a null would mean.
- **JBUILD:** implement it.
  - `JC/code/run_jev_classify.py`: cached, resumable, `--mock`, `--limit`, `--workers 8`, `--model jev-1.13.0`. Key from `.env`
    `TYPESAFE_API_KEY`, never printed.
  - `JC/code/analyze.py`: runs end to end on mock output.
  - A cost estimate from a token count of the real questions.
  - Write `JC/READY.md`.

## Phase 2, automatic once `TYPESAFE_API_KEY` appears in `.env` (cap $5)

**JRUN:** a pilot of 40 questions, which is checked, then the full run, then the frozen analysis in `JC/RESULTS.md`. After that comes
the audit in `JC/AUDIT.md`, then `JC/SUMMARY.md`.

## Rules

- **Status:** the BRIEF43 Track J judge results stay as a side note: "Jev as a judge, not the design". Do not delete them.
- **Credit:** "Keyu's Jev client and runs".
- **Folders:** do not touch `notebooks/`, `exports/` or `share/`.
- **Writing:** Isaac's style, no dashes as punctuation. Every deliverable ends with `<!-- done -->`.
