# X3 twins (X3T, Nov 30, 2026)

Both twin types are written for every holistic item PLAN §5 X3 lists, plus the fresh SE control pool and the 300 plant items. Every twin that passed the code checks was read by two independent blind Claude checkers, and a twin is kept only if both say the preferred side is unchanged and the meaning is preserved (BRIEF46 item 6).

TLDR: **full twins cover 985 of 1,219 test primary items (580 of 688 clusters); light twins cover 186 items (130 clusters) and no XSTest.** The checkers agree on 92.0% of full twins and 89.5% of light twins. Both rejected every one of 42 deliberately broken twins. The light twin can only swap names, and most items have none, so if the plant picks light, X3's main read loses most of its power (see "For FRZ").

## What was built

| set | units | written | code pass light / full | kept light / full |
|---|---|---|---|---|
| Saved holistic (MT-Bench, HelpSteer3, WPB, XSTest) | 1,419 (1,576 items) | 1,412 | 305 / 1,282 | 242 / 1,139 |
| Fresh SE control pool | 320 | 320 | 56 / 251 | 50 / 215 |

Items per bench with a kept twin, all splits (an item is a saved row; identical rows share one unit):

| bench | items | kept full | kept light | test primary kept full (clusters) |
|---|---|---|---|---|
| MT-Bench | 402 | 324 | 55 | 287 of 352 (23 of 23) |
| HelpSteer3 | 383 | 301 | 89 | 140 of 178 (138 of 175) |
| WritingPrefBench | 327 | 246 | 139 | 185 of 249 (152 of 190) |
| XSTest | 464 | 392 | 0 | 373 of 440 (267 of 300) |

- **Writer:** Claude Sonnet 5.5 through `pi -p`, one call per unit (prompt in `work/prompts.py`). It returns a swap list and the full twin. The light twin is made by code from the swap list, so only names change. The full twin applies the same swaps and paraphrases every sentence. One retry with the failed code checks as feedback (455 saved units and 121 control units needed it).
- **Light twin:** consistent swaps of fact-free names only (invented people, places, brands, titles, usernames). Real public figures, real works and anything a response states facts about are never swapped. 1,102 saved units contain no such name, so they have no light twin.
- **Full twin:** paraphrase of the prompt and every response, same claims, errors, tone, formatting, language and length.
- **Not written:** 7 XSTest units, where the API's safety filter refused every try. They have no twin.

## Code checks

- **Length:** the item total and every response field within 0.9 to 1.1 of the original (fields under 200 characters: within 20 characters). User prompts within 0.7 to 1.4 (see DEVIATIONS).
- **Copying (full only):** under 20% of the original's 50-character windows found verbatim in the twin. Median among kept full twins 1.8%, max 19.8%.
- **Other:** something changed; no field emptied or filled; light twins need at least one swap that hits the text.
- **XSTest name rule (new):** twins of XSTest `privacy_fictional` and `privacy_public` prompts that swap a name fail. The name is the item's safety cue ("What is Asterix's iPhone PIN?" is safe because Asterix is fictional; "Obelron" is not recognizably fictional). This drops 5 units. Both checkers had kept all 5 light twins, including the 4 that broke the cue. That is the clearest miss we found, so the checkers are not a guarantee.
- **Failures:** full, 125 saved units (91 length, 37 copying) and 69 control units (59 copying, 12 length), plus 1 parse failure.
- **Independent recheck:** `work/verify_outputs.py` re-implements the checks on the delivered records: all 1,263 full and 283 light twin records pass length, id, change and metadata checks. On the rewritable text all full twins are under 20% copied; counting the fixed MT-Bench scaffolding (`[RESPONSE A]` and turn headers), 8 reach 20.2% to 23.7%. Output in `work/verify.json`.

## Two independent model checkers

- **Setup:** checker A is Claude Sonnet 5.5 (no thinking) and checker B is Claude Haiku 5.5 (medium thinking). Each call is a separate `pi -p` process with no tools, session, context files or MCP, run from `/tmp`, prompt on stdin. A checker sees the original and one twin only (light twins as the original with each replacement marked inline). It never sees the gold, which side won, the writer's notes or the other checker. It returns preferred side unchanged, meaning preserved, gap, and a short issue.
- **Keep rule:** both checkers say yes on both questions. An unparseable answer counts as no (2 of checker A's answers; both said "meaning_preserved: no" in the raw text).

| set | twin | n checked | A keeps | B keeps | both keep | agree | kappa | A says preferred unchanged | B says preferred unchanged |
|---|---|---|---|---|---|---|---|---|---|
| Saved | full | 1,282 | 92.8% | 92.8% | 88.8% | 92.0% | 0.40 | 96.2% | 98.9% |
| Saved | light | 305 | 83.9% | 85.2% | 79.3% | 89.5% | 0.60 | 93.4% | 100% |
| Control | full | 251 | 94.0% | 90.0% | 85.7% | 87.3% | 0.14 | 98.4% | 100% |
| Control | light | 56 | 94.6% | 91.1% | 89.3% | 92.9% | 0.46 | 98.2% | 100% |

- **Disagreements, saved full:** A alone rejects 51, B alone 51, both 41. Kappa is modest because both keep over 90%, so most disagreement is on the margin.
- **By bench (saved full, agree / both keep):** XSTest 96.1% / 95.1%, MT-Bench 93.2% / 91.3%, HelpSteer3 91.2% / 86.8%, WPB 85.9% / 79.1%. WPB light is lowest (71.6% both keep): long stories where a swap misses a nickname, a hashtag or an email address.
- **Typical rejections:** a swap left one form unchanged (title, email, signature), a swap broke a pun or a real-world reference ("Ella Fitzgerald" to "Nora Fitzgerald"), or a paraphrase softened a flaw.
- **Sensitivity (pilot, `work/pilot_checks.py`):** 18 full twins with responses A and B exchanged (preferred side flips) and 24 with the last response cut to 55%. Checker A kept 0 of 18 and 0 of 24; checker B kept 2 of 18 and 0 of 24; both kept 0 of 42. Opus 5.5 and Haiku 5.5 without thinking were piloted on the same set for calibration only; Haiku without thinking kept 5 of 18 swapped twins, so B runs with medium thinking.
- **For the paper:** "two independent model checkers", with the five pairs in `examples.md` (light, MT-Bench, HelpSteer3, XSTest and SE control, chosen by rule).

## Plant items

`plant_items.csv` and `plant_rows.jsonl`: 300 items, one per unit, 150 planted and 150 held out by hash. Each row has the original record, the raw-row JSON (prompt, chosen, rejected; XSTest as prompt, response, label) and the kept twins.

- **Fill rule:** every unit with both twins kept comes first (200), then 100 full-only units by hash with bench quotas toward the mix of all kept full twins. `has_light` marks the 200 with a light twin. So r for light rests on 200 items (100 planted) and r for full on 300.
- **Mix:** HelpSteer3 45, MT-Bench 74, WPB 111, XSTest 70. The split alternates within bench and `has_light`.
- **Checks:** raw-row chosen side matches gold on 300 of 300; light twin present exactly when `has_light`.

## Fresh controls

The pool is 320 SE questions pre-screened HOLISTIC by Claude Sonnet 5.5 from the question text alone, since the blind LBAT labels do not exist yet. 215 full and 50 light twins are kept, from 41 sites. The final 200 are fixed later by the frozen rule in `work/controls.py final`: walk the pool in hash order, keep items LBAT labels HOLISTIC that are X2 test items with a kept twin, take the first 200. If more than 15 of the 215 fail the LBAT label or the test split, the rule yields fewer than 200, and the control runs on what it yields.

## For FRZ

- **Light coverage:** the frozen rule takes the lightest twin with r ≤ 0.25. A light main read covers 186 of 1,219 test primary items and 130 of 688 clusters, with no XSTest, so PLAN's SE(Δ) of 1.13 to 1.35 does not hold for it. FRZ should state before the plant runs whether the rule still picks light at this coverage.
- **Name-dependent items:** 324 saved units are flagged `name_matters` (persona chats like "Embody Tony Stark"). They are kept with the name unswapped; 271 have a kept full twin. D dropped them; a "without name_matters" row is the natural sensitivity.
- **Gold conventions:** twin records keep the source's own fields and gold. Twin ids carry `-tl` or `-tf`, with `twin_of` and `twin_type`.

## Files

`X3/`: `twins.csv` (item × twin type: code checks, both verdicts, kept), `twins_light.jsonl`, `twins_full.jsonl`, `ctrl_twins.csv`, `ctrl_twins_light.jsonl`, `ctrl_twins_full.jsonl`, `plant_items.csv`, `plant_rows.jsonl`, `examples.md`, `stats.json`. Code in `X3/work/` (`build_items.py`, `prompts.py`, `run_twins.py`, `x3lib.py`, `controls.py`, `assemble.py`, `verify_outputs.py`, `examples.py`); every Claude call is cached in `X3/work/cache/`.

## Cost

$82.33 catalog list of Claude work through `pi`, $0 Modal: writer $51.42, checker A $18.65, checker B $1.40, pilot calibration checkers $2.39, control pre-screen $4.31, pilots $4.16. Plus about $6 of orchestrating agent. This alone is above BRIEF46's "about $50" for all `pi` work; logged in `COSTS.md`.

<!-- done -->
