# BRIEF43: per-question routing on fresh mixed benchmarks, and Jev in the Gut Check (two parallel tracks)

Nov 27, 2026. Root `overturn/freshroute/`. Isaac asked for both.

## Track R: per-question checkability routing on fresh mixed benchmarks

- **Data:** the saved reads from `overturn/gutpaper/promote/C1` (720 fresh items per judge, gpt-oss) and `C3` (330 fresh items from six
  benchmarks: VerifyBench, SummEdits, FELM, RM-Bench and others, with open judges and gpt-5.4-mini). Prefer benchmarks that mix item types
  (FELM, RM-Bench). Use only reads that exist: $0 on Modal.
- **Method:** the same as BRIEF33 (`overturn/checkroute/`: PROTOCOL.md, `analysis/frozen.py`).
  - **Blind Claude labels per question:** REASONING, HOLISTIC or MIXED, with the same rubric. No gold, verdicts or benchmark names.
  - Then route: the tuned gut on HOLISTIC, reasoning on the rest.
- **Compare against:**
  - always reasoning;
  - random routing at the same savings;
  - routing by the benchmarks' metadata classes, where they exist.

  Report pooled and per benchmark, accuracy with 95% intervals, and reasoning tokens saved.
- **Freezing:** write `R/PROTOCOL.md` before any label is joined to a verdict. Bars as in BRIEF33: within −1.0 points of always
  reasoning, and more saved than random at matched accuracy.

## Track J: Jev, Kensho's judge, in the Gut Check ($0, saved predictions)

- **Data:** `overturn/pivot/team/repo/experiments/jev_bff/jev_bff_results/items.csv`, the team's saved Jev (jev-1.13.0) predictions on
  BFF-Bench. 459 items with unanimous expert labels, each in two conditions: `noref` and `ref` (the expert answer shown). `p` is Jev's
  probability of correct. See that folder's README and summary.md. Also look for the clm, laya and jeff variants' results there.
- **Join** to our BFF reads (gut margin, reasoned verdict, with and without the reference: `overturn/gutaxes/B/code/frozen_b.py`
  `ox02_frame()`, `overturn/scale/OX02/pairs.csv`). BFF item types (conceptual, mixed, computational) come from the OX02 coder labels.
- **Questions:**
  - **J1:** per BFF type and condition, Jev's accuracy and κ (cut-off 0.5, and a cut-off tuned on 30 labels as for the gut) against our
    tuned gut and our reasoned read on the same items.
  - **J2:** does Jev behave like a gut or like reasoning? Is it strong on conceptual items and weak on computational ones, and does the
    reference help it the way it helps the gut?
  - **J3:** routing. Jev on conceptual items with a reasoning judge on the rest, and Jev with the reference everywhere, against always
    reasoning. Include cost and latency from the saved fields.
- **Status:** all of this is exploratory, because BFF is seen data. Say so on every number.
- **Fresh Jev reads:** these need a TypeSafe API key (none in `.env`). Write the exact command that would run Jev on the fresh Track R
  items once a key exists. Do not ask for the key.

## Rules

- **Lanes:** Jev cascades are in Keyu's lane, so credit "Keyu's Jev runs". Our angle is Jev as the fast read inside the Gut Check split.
- **Robustness:** BRIEF27's R1 to R12 where relevant, and 95% cluster intervals.
- **Folders:** do not touch `notebooks/`, `exports/` or `share/`.
- **Writing:** Isaac's style, plain words, no dashes as punctuation. Every deliverable ends with `<!-- done -->`.
