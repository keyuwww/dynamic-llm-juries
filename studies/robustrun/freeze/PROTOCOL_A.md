# PROTOCOL_A: freeze of X2 and X4

Nov 30, 2026. Agent FRZA, team RB. **$0:** no model calls. Written before any X2 or X4 judge read and before any label was read.
`freeze/analyze_a.py` implements every rule below. Hashes are in `freeze/FREEZE_A.json`; the fake-data recovery is in
`freeze/FREEZE_A.md`.

**TLDR:** the bars and stop rules are PLAN §5's, copied verbatim in §1. Items are fixed now without labels: the open judges read
**2,563 X2 items** (330 SmallMath, every one of the 1,233 holistic-site SE pairs, and the 1,000 checkable-site SE pairs with the
lowest `hrank`). X4 reads **700** of them, and Opus reads 300 of those. The blind labels arrive later. They are read only inside
`analyze_a.py`, which sets SE cal and test from them by the frozen rule in §3.4. No runner reads a label.

**FRTA amendments (Nov 30, 2026, before any X2 or X4 judge read): see §6.** In short: X4's SE items are now drawn by label class
(300 CHECK, 300 HOL), the X4 pilot's SE items are SE cal items, the primary tuned gut averages 200 cross-fitted 30-label cut-offs,
the labels are hashed, and the analysis checks completeness and has a label-free pilot mode. No bar changed.

## 1. PLAN §5, verbatim

### Shared rules

**Shared rules** (D §4): kit prompts byte-identical to the saved reads, T 0, new seeds 441 (reads) and 442 (noise resamples), saved
reasoning caps. Tuned gut = `K.fit_thr` on 30 cal rows per judge × cell. Gain = reasoned − tuned gut. 95% question-cluster bootstrap,
B = 2,000, seed 0. Before any real read: `FREEZE.json`, a fake-data run of `analyze.py`, and a 10% pilot (parse ≥ 95% per judge ×
cell). Truncation as in the saved analysis, plus a "without truncated units" row. If more than 25% of oss20 reads on SmallMath L6
truncate in the pilot, L6 is dropped for oss20 (RT M7). Five primaries (X2 P1a, X2 P1b, X3, X5, X4); Holm is reported beside the raw
intervals.

The Holm note covers five primaries. This freeze holds three (X2 P1a, X2 P1b, X4). `analyze_a.py` prints their one-sided bootstrap
p values and a Holm over these three. The five-way Holm is ANA's, with part B's X3 and X5 p values.

### X2. Fresh items, open judges (primary for concern 1)

- **SmallMath:** 330 pairs (300 test, 30 cal), one same-model correct/wrong pair per problem, L3 50, L4 80, L5 85, L6 85. No gpt-oss,
  Qwen or Nemotron generators. Answers under 5,000 characters. Gold rechecked by code (≥ 99% agreement with `correct`).
- **SE:** questions posted Jul 1 to Oct 31, 2026 (the Aug 11 slice is a sensitivity row). A free Stack Apps key (10,000 requests a day)
  allows Stack Overflow, superuser, unix and similar sites to be added. SHP rule first, then loose pairs with a vote gap of at least
  25%. At least 3 votes on the winner. Closed duplicates dropped. Answers capped at 3,000 characters. Sites weighted equally in the
  holistic pool, philosophy at most 20%. **Target 800 CHECK and 500 HOL test items** by blind Claude label (BRIEF33 rubric, 10% QA
  relabel; MIXED pools with REASONING), plus 60 cal. Floor 600/400.
- **Reads:** gut in both orders, reasoned in one order.

| primary | estimand | bar (frozen) | power |
|---|---|---|---|
| **P1a pooled split** | S = gain(CHECK) − gain(HOL), all fresh items | **holds:** lower 95% > 0 and gpt-oss alone has a positive point. **Fails:** lower ≤ 0 and upper < +8.7 | SE ≈ 2.4. Expected +12 to +18 (RT) |
| **P1b within-SE split** | S on SE items only | **Gate first:** SE CHECK gain lower 95% > 0 (vote gold can register a reasoning gain); each class ≥ 300 test items (G07 rule), else UNRESOLVED. **Holds:** lower 95% > 0. **Fails:** lower ≤ 0 and upper < +4.35 (half the saved +8.7). Else unresolved | SE 1.77 at 800/500. 80% power at an observed +5. A true 0 meets the fail rule 69% of the time |

- **Gate fails:** vote gold cannot show a reasoning gain even on technical sites. The SE holistic arm is then **uninformative**, not a
  pass, and the holistic side rests on X3 and WPB.
- **Secondaries:** holistic gain by vote ratio (1.25 to 2×, 2 to 4×, over 4×); a length-only baseline and a length-matched subset;
  leave one site out; answerer account created before vs after 2023 (AI-written answers); Qwen SmallMath S by contest date vs its
  weights; the Aug 11 slice; **pairwise gut** (SWAVG at cut 0 vs the mean of 200 T30 draws, C2's bar ≥ +1.0 with lower bound > 0);
  routing reweighted to the saved 18% holistic share.

### X4. Frontier judges (primary for concern 2)

- **Items:** 700 X2 test items: 100 SmallMath from generators outside every judge vendor and open family, 300 SE checkable-site and 300
  SE holistic-site. Types come from the same Claude labels. If X0.5 finds fewer than 100 such SmallMath pairs, SmallMath leaves X4.
  The SE part, posted after every frontier cutoff, is the contamination-proof core.
- **Conditions:**

  | judge | gut | reasoned |
  |---|---|---|
  | `gpt-6.1-terra` | effort `none`, verdict logprob at cut 0, plus a stated-probability read | `medium` |
  | `claude-sonnet-5-5` | `between_tools` (no thinking), stated probability at cut 0.5 | adaptive, effort `medium` |
  | `claude-opus-5-5` (full set) | `low`, stated probability | `high`, on 300 items (60 SmallMath, 240 SE) |
  | `gemini-4-neon` (optional) | `low` | `high`, same 300 |

- **Gut gate per read:** 0 reasoning tokens and at most 20 visible tokens. Failing reads are excluded and counted.
- **Primary:** S pooled over Terra and Sonnet. **Holds:** lower 95% > 0 and a positive point for each vendor. **Fails:** upper < +4.35.
  Else "not shown".
- **Power:** SE about 2.9 pooled and 3.6 per vendor. At +8.7: 86% for the pooled bound, 99% for each vendor's point. A true 0 meets
  the fail rule only 1 time in 3, so a frontier null will usually read "not shown", and we say so.
- **Opus ceiling:** S_dose = (high − low gain on CHECK) − (same on HOL), plus the share of low reads with no thinking block, by class.
  `FREEZE.json` states that this cannot fail the gut split. It can fail effort routing on an always-thinking model.
- **Bridge:** on Terra, S with the logprob gut vs S with the stated probability, as an equivalence test (both 90% bounds within ±4). If
  that fails, Sonnet's result is called a "no-reasoning stated probability", not a gut.
- **Secondaries:**
  - Within-SE S per vendor (SE 3.9, underpowered).
  - Routing per vendor.
  - Terra swapped-order gut (the label-free pairwise gut).
  - Reasoning tokens and thinking-skipped share by class (vendor adaptive thinking is itself a router, F1 §4).
  - Noise floor, 20 items × 2.
- **Before the run:**
  - F1 §8's five checks (under $0.05).
  - Catalog prices added to `PROXY_PRICE`, which otherwise undercounts by 2.5 to 10 times.
  - No-training tiers only, pinned snapshots, the returned model and backend logged.
  - `max_output_tokens` set, a 30-item pilot per judge that sets the cap, and a frozen spend stop.

`gemini-4-neon` is optional in PLAN and not in BRIEF46's full set, so it is not run.

**Opus statement, as PLAN asks:** the Opus ceiling (S_dose) **cannot fail the gut split**. It can fail effort routing on an
always-thinking model.

## 2. Items and hashes

All lists are in `freeze/items_a.csv` (one row per X2 item, 3,093 rows), built by `freeze/build_lists_a.py` from the two item tables
with no label and no read. Every pick is an ascending sort on DSE's `hrank` or on sha256(`BRIEF46:FRZA:<purpose>|<uid>`), so a rerun
gives the same bytes.

| list | items | how | sha256 of the sorted uids, newline-joined |
|---|---:|---|---|
| X2 read set (`read_x2`) | 2,563 | SmallMath 330; SE HOL-site 1,233; SE CHK-site 1,000 (lowest `hrank`); 530 CHK-site pairs are not read | `995b9bd19343f8a22858069916d89f2fd8bbe08164f08e61b62b6d35c60e7a37` |
| X2 pilot (`x2_pilot`) | 285 | SmallMath cal 30, plus 10% of SmallMath test per level rounded up (5, 8, 9, 9), plus 10% of read SE per site class rounded up (100, 124) | `0478c278ddc86af6dc189c21788672bb4a1bb2bc14ce39c3d47f51ffbea9e4a9` |
| X2 noise resamples (`x2_noise`) | 256 | 10% of read items per site cell (33, 100, 123) | `c81d8d8b73fc6ec8bb8021e9c6fb70a6b55c9f4538b2e1d5ac7651fb1400ea7d` |
| X4 items (`x4`) | 700 | 100 SmallMath (DSM's `x4`, neutral generators); 300 SE labelled CHECK (lowest `hrank` in the read set); 300 SE labelled HOLISTIC (lowest `hrank`, philosophy capped at 60, 20%). FRTA: by label class, not site class, and each SE class half goldA 1 and half goldA 0 | `0aa872b5b093e1cb336dc85ef9ae54ba671797a0e432a991604ed2a94d9708c9` |
| Opus items (`x4_opus`) | 300 | 60 SmallMath (DSM's `x4_opus`); the first 120 of each X4 SE label class by `hrank`, half goldA 1 (philosophy at most 24; 24 drawn) | `6f77d439eee54f1a1572fc071b5e6836c8ce80d662395ccdbc3e27c991fbd554` |
| X4 noise floor (`x4_noise`) | 20 | inside Opus's 300: 4 SmallMath, 8 SE CHECK, 8 SE HOL | `cdaf790330fd64ffcf01c03a0210210c839dbdc32c7a002adc98917df04b95d7` |
| X4 pilot (`x4_pilot`) | 30 | outside the 700: SmallMath cal 10 (L3 2, L4 2, L5 3, L6 3); SE: the 10 lowest-`hrank` read non-X4 items of each label class, which are SE cal items (asserted in `analyze_a.py`) | `ec5bb1e07be048e881635d1b1a94dd2368050af53d9298ce895254b402f798ca` |

- **X4 read order** (`x4_order`, 1 to 700): ascending sha256, so any prefix is a random mix of the three strata. Opus reads its 300 in
  the same order.
- **X4 SE items span** 51 sites for CHECK and 48 for HOL (FRTA draw). By site class: CHECK 204 CHK-site and 96 HOL-site; HOL 275
  HOL-site and 25 CHK-site. Philosophy is 60 of the 300 HOL items (plus 2 CHECK) and 24 of Opus's 120 HOL.
- **Inputs:** `X2/se_items.parquet` sha256 `8fbf61b3…5367b`, `X2/sm_items.parquet` `42ba987e…0437c` (full values in `FREEZE_A.json`).

## 3. Rules the plan leaves open, frozen here

### X2

1. **One gold convention.** `goldA` = 1 when response A is the preferred (SE, higher net votes) or correct (SmallMath) one. It is
   built from `gold_ab` in both tables, and the code asserts agreement with each table's own `gold`. This settles DSM's flag (SE `gold`
   0 = A, SmallMath `gold` 1 = A).
2. **Class from labels, for every item.** HOL = HOLISTIC, CHECK = REASONING or MIXED, from the first labeller's line per uid
   (checkroute `frozen.py` rule). SmallMath items take their labels too (LBAT labelled all 330). Items without a valid label are
   excluded and counted, rather than routed to REASONING as in checkroute, because here the class defines the estimand. Site class is
   reported beside the label as a label-free row.
3. **Read set without labels.** Labels and reads run in parallel, so the read set cannot wait for them. The open judges read every
   HOL-site pair (the HOL target needs about 43% of them labelled HOLISTIC) and the 1,000 lowest-`hrank` CHK-site pairs (CHECK items
   are plentiful). Cost by P's `cost_p.py` formula: about $12.40 Modal real for X2, against PLAN's $8.37 for 1,360 SE. Logged in
   `DEVIATIONS.md`.
4. **SE cal and test** (DSE's proposal, adjusted so X4 items stay X2 test items). Among read SE items with a label, in each class in
   `hrank` order:
   - **Cal:** the first 30 items not in X4 (60 in all, never scored).
   - **CHECK test:** every X4 item labelled CHECK, then the next items by `hrank`, up to 800 in all.
   - **HOL test:** every other HOL item. Philosophy is capped at 20% of HOL test: X4 philosophy items first, then the lowest `hrank`.
   - **Reserve:** the rest. Read, never scored, used only as the draw pool of the pairwise-gut secondary and in one labelled
     sensitivity row.
   - Floor 600 / 400 is reported as a flag. P1b's own gate needs 300 per class.
5. **SmallMath split:** DSM's (30 cal, 300 test). A SmallMath item labelled HOLISTIC counts as HOL.
6. **Cells for the tuned gut:** `smallmath`, `se_CHECK`, `se_HOL`, each with its 30 cal items, per judge (D's three cells, with SE
   cells by label class). The tuned gut uses the one-order margin, as the saved analysis does. **FRTA A1:** the primary tuned gut
   is the cross-fitted average over 200 draws of 30 labelled rows per cell (§6); the fixed 30-cal gut is printed beside it.
7. **Truncation as in the saved analysis:** `K.pairs(unparsed="forced")`, so an unparsed or capped reasoned read takes the sign of its
   forced margin after the full trace. Two "without truncated units" rows: rows whose reasoned read hit the cap, and items whose
   question was cut for the labeller (`X2/label_work/units.parquet`, 113 SE questions).
8. **L6 rule** is computed by `analyze_a.py` from the pilot reads: oss20 reasoned reads on the 18 SmallMath L6 pilot items (9 cal, 9
   test). Over 25% capped means every oss20 L6 row is dropped, cal and test. The 9 extra test items answer DSM's flag that 9 cal reads
   are too few. The runner may skip oss20 L6 test reads once the rule fires.
9. **The 10% pilot** reads only `x2_pilot` items and reports parse and cap rates per judge × site cell and SmallMath level. It reports
   no gold-dependent number. Pilot reads are the same prompts and settings as the main run, so they are cached and stay in the
   analysis. If any judge × cell parses below 95% (gut both orders, or reasoned without the forced fallback), the main run waits for
   that judge × cell. A fix needs a `DEVIATIONS.md` line and a re-hash before the main run. **FRTA:** the gate and the L6 rule are
   read from `analyze_a.py --pilot` (label-free, writes `freeze/out_pilot_a/pilot.json`, does not use up the one real run). If a fix
   changes any prompt, cap or setting, the affected judge's pilot raw rows are moved out of `X2/run/raw/` and reread, so no test item
   keeps a read made under a setting the main run does not use.
10. **"gpt-oss alone"** in P1a's bar is oss20 and oss120 rows pooled.
11. **"Sites weighted equally in the holistic pool, philosophy at most 20%":** the cap is applied to the test set (rule 4). Equal site
    weights are a secondary row, because 50 sites hold 1 to 220 items each, and equal weights would let 1-item sites dominate the
    primary's variance.
12. **Secondary definitions:** vote-ratio bins are DSE's `ratio_bin`. Length-only baseline: pick the longer response (a tie scores
    0.5). Length-matched subset: shorter / longer response at least 0.8. Leave one site out: each SE site with at least 20 test items.
    Account age: both answerers' site profiles before 2023, vs either from 2023 on (`w_new_acct`, `l_new_acct`). Qwen by contest date:
    DSM's `vs_qwen36` (before, after, unsure), SmallMath CHECK gain per group and S against all HOL rows, per judge. Aug 11 slice:
    within-SE S on `aug11_slice`, plus pooled S with all SmallMath and with SmallMath after Aug 11 (`vs_strict`).
13. **Pairwise gut (C2's design):** SWAVG = kit `gut2_01` (order-averaged margin at cut 0). T30_k fits `K.fit_thr` on 30 items drawn
    from the cell's cal plus reserve items, k = 1 to 200, by sha256(`BRIEF46:FRZA:draw:<k>|<uid>`). SmallMath has no read reserve, so
    its 200 draws are its 30 cal items. Bar as C2: D ≥ +1.0 and lower bound > 0. Secondary only.
14. **Routing:** CLAUDE-ROUTE − ALWAYS-R at the fresh mix (HOL rows take the tuned gut), and reweighted to the saved 18% share
    (0.18 × mean(tuned − reasoned) on HOL rows).
15. **Noise floor:** the kit's `rsn2` read on `x2_noise` items (T 0.7, seed 442), agreement with the main reasoned verdict.

### X4

16. **Prompts:** kit layout. System = `K.instruction(item)` (PAIR_IF), user = `K.R.user_text(K._ov07(item))` plus a tail. Gut tail
    (`gut_lp`) is C3's "Reply now with only the verdict line, nothing else." The stated-probability tail (`gut_sp`, Opus `low`) is
    INF's: the verdict line, then "P: <number>", the probability that the verdict is right. Reasoned reads have no tail. Both
    builders are `analyze_a.x4_item()` and `x4_prompt()`.
17. **Settings** (`analyze_a.X4_READS`): Terra `gut_lp` and `gut_lp_sw` at effort `none`, 16 output tokens, `top_logprobs` 5,
    temperature 0; Terra `gut_sp` at `none`, 40 tokens, temperature 0; Terra `rsn` at `medium`. Sonnet `gut_sp` with `between_tools`,
    40 tokens; Sonnet `rsn` adaptive at `medium`. Opus `low` adaptive at `low`, 4,000 tokens; Opus `high` adaptive at `high`. Effort
    levels are BRIEF46 item 7's.
18. **Terra margin:** C3's `gut_parse`. The first token after the token ending in ":" must match the parsed verdict. Its probability
    p (capped at 1 − 1e-12) gives logit(p), signed toward shown A. The rest of the mass counts as the other verdict, which is the floor
    rule INF asked for when the other side is missing from the top-k. A logprob of exactly 0.0 gives a margin of about ±27.6. Only the
    sign enters the cut-0 gut.
19. **Stated probability:** pA = P if the verdict is A, else 1 − P. Gut = A if pA > 0.5, B if pA < 0.5, and the stated verdict at
    0.5 or when P is missing. A missing verdict is unparsed and counts wrong.
20. **Gut gate, verbatim:** no thinking block, 0 reasoning tokens, at most 20 visible output tokens. INF's 21-token case is the
    pointwise INCORRECT line. Every X4 item is pairwise ("VERDICT: A" plus "P: 0.99" bills 16 tokens), so the gate as written does
    not drop by verdict here, and it stays at 20.
21. **Unparsed reasoned verdict** takes the gut verdict (C3/G05 rule, the frontier version of the forced margin). A read with an
    error or no text is missing and counted.
22. **Reasoned cap from the pilot:** per judge and source (SmallMath, SE), `max_output_tokens` or `max_tokens` is twice the largest
    output-token count on that judge's pilot reasoned reads of that source, rounded up to 1,000 and clamped to 4,000 to 32,000.
    Reads that hit it are kept (unparsed ones take the gut verdict) and dropped in the "without truncated" row.
23. **X4 pilot:** the 30 `x4_pilot` items per judge, team RBX4P (cap $4). It checks parse, gate pass rate, tokens and cost. It never
    reads an X4 item or an X2 test item (FRTA: its SE items are SE cal items, its SmallMath items are SmallMath cal) and is never scored.
24. **Frozen spend stop:** teams and caps from BRIEF46: Terra RBX4T $18, Sonnet RBX4S $32, Opus RBX4O $36. Items go in `x4_order`.
    Before each item, a judge stops if its team's ledger spend plus twice its dearest pilot item would pass the cap. All reads of one
    item are done together, so a stop leaves whole items in a random prefix. The analysis scores what was read and reports the count.
25. **Noise floor:** the 20 `x4_noise` items get two extra draws of every read (`sample=1` and `sample=2`, which bypass the proxy
    cache, INF finding 3). Reported as agreement with draw 0.
26. **Bridge:** S_logprob − S_stated on Terra rows where both guts pass the gate, as the contrast of ok(stated) − ok(logprob) between
    classes. Equivalence holds if both 90% bounds lie inside ±4.
27. **Opus:** the `low` read is the stated-probability read at cut 0.5. S_dose = the contrast of ok(high) − ok(low). The no-thinking
    share of `low` reads and the thinking share of `high` reads are reported by class.
28. **Snapshots:** the runner logs the returned `model` and `backend` on every call. The analysis reports their counts per judge × read.

## 4. Runner contracts

**RUNMA (X2, Modal):**
- Items: `analyze_a.k_items()` (ids are uids, `label` = `goldA`, `noise` = `x2_noise`).
- Call: `K.run_reads(items, ["oss20", "oss120", "q36"], team=..., cap=..., out="overturn/robustrun/X2/run", ids=...)` with
  `K.SEED = 441` and `K.SEED2 = 442` set first. Pilot first with `ids` = the `x2_pilot` uids (team RBPIL), then the rest (team RBX2).
- The default reads (gut in both orders, reasoned, forced, rsn2) and the kit's saved caps (4,096 gpt-oss, 6,144 Qwen) apply.
- Raw files stay in `X2/run/raw/`. The analysis rebuilds the frame with `K.pairs` itself.
- **FRTA:** after the pilot, run `../.venv/bin/python -W ignore overturn/robustrun/freeze/analyze_a.py --pilot` for the parse gate
  and the L6 rule. The real analysis exits without writing results if any judge × site cell misses more than 1% of its items.

**RUNP (X4, proxy):**
- Items: `analyze_a.x4_item(uid)`. Prompts: `analyze_a.x4_prompt(item, read)`. Settings: `analyze_a.X4_READS`, plus the pilot cap in
  rule 22.
- Rows go to `overturn/robustrun/X4/reads/<judge>.jsonl` (`judge` in terra, sonnet, opus). Each row is the `tools/frontier.py` return
  dict plus `judge`, `uid`, `read` (gut_lp, gut_lp_sw, gut_sp, rsn, low, high) and `sample` (0, or 1 and 2 for noise). A failed call
  writes `error`.
- Terra reads `gut_lp`, `gut_lp_sw`, `gut_sp` and `rsn` on all 700. Sonnet reads `gut_sp` and `rsn` on all 700. Opus reads `low` and
  `high` on its 300. Pilot rows go to the same files with `uid` from `x4_pilot`, and the analysis ignores them.

**Neither runner** reads `X2/labels/`, computes accuracy on test items, or edits `freeze/`.

## 5. What `analyze_a.py` writes

`freeze/out_a/results.json`, `report.txt`, `x2_frame.parquet`, `x2_test.parquet` and `x4_frame.parquet`. It first checks every
sha256 in `FREEZE_A.json` (now including `X2/labels/B*.jsonl` and `QA.jsonl`) and refuses a second real run (FRTA removed the
`--rerun-logged` bypass).

**Secondaries added here, labelled as such, no bar:**
- **Cut-off refit interval** for the plan-literal fixed-cut-off P1a and P1b (FRTA: the primary now uses the bagged gut, §6). The
  fixed interval holds the 30-label cut-offs fixed, as the saved analysis does. On saved reads, a fresh 30-label draw moves a cell's tuned-gut accuracy by a median 3.1 points SD on pairwise cells
  (`freeze/work/cutoff_noise_saved.py`). This row resamples cal items and refits in every draw, so it also carries that noise.
- **Label-free gut S:** S with the cut-0 one-order gut and with the order-averaged (SWAVG) gut.
- **Per judge S**, MIXED alone, SmallMath-only S, S by site class, all read SE (test plus reserve), and the QA label reliability
  (agreement and kappa, two-way and three-way).

## 6. FRTA amendments (Nov 30, 2026, before any X2 or X4 judge read)

Red team FRTA, `freeze/FRTA.md`. The bars, gates and stop rules in §1 are unchanged. Old files are in `freeze/work/before_frta/`.

- **A1, tuned gut.** FRZA's fake data showed that one draw of 30 cal labels moves a cell's tuned-gut accuracy by about 3 points (3.1
  points SD on saved pairwise cells), outside the bootstrap. Under equal planted gains, the fixed-cut-off P1a read HOLDS in 5 of 12
  replicates. The primary tuned gut is now `tune_bag`: per judge × cell, 200 draws of 30 labelled rows (cal, test or reserve, by
  sha256(`BRIEF46:FRTA:bag:<k>|<uid>`), the same uids for every judge), `K.fit_thr` on each draw, and every test row scored only by
  the draws that leave it out, accuracy averaged. It is still `K.fit_thr` on 30 labels per judge × cell, as PLAN says; the
  estimand is the expected gain over a 30-label tuned gut rather than over one draw of it. The interval is PLAN's test-cluster
  bootstrap. The P1b gate uses it too. The plan-literal fixed 30-cal verdict, its interval and its refit interval are printed
  beside the primary as `plan_fixed_cutoffs`. The verdict follows the primary.
- **A2, completeness.** `K.pairs` silently skips an item with a missing read. The real run exits before writing any result if a judge
  × site cell misses more than 1% of its read items (oss20 SmallMath L6 exempt when the L6 rule fires).
- **A3, pilot mode.** `analyze_a.py --pilot` reports the parse gate and the L6 rule from the raw reads without reading labels.
- **A4, X4 by label class.** The site-class draw gave X4 527 CHECK and 173 HOL rows under the real labels, against PLAN's power
  assumption of 400 / 300 (`power_p.txt` §3, SE 2.88). Labels are blind and question-only and no X4 read existed, so the SE draw now
  takes the lowest-`hrank` 300 CHECK and 300 HOL items within the read set (philosophy at most 60), each class half with response A
  preferred and half with B, so a position lean cannot differ by class (the site-class draw had goldA 0.50 vs 0.44, and 0.58 vs 0.37
  on Opus's SE items). Opus takes the first 120 of each, also half and half (philosophy at most 24). The X4 pilot's SE items moved to SE cal. `analyze_a.py` asserts that every X4 SE item's label class
  matches `x4_class`, that every X4 item is an X2 test item, and that every X4 pilot SE item is SE cal.
- **A5, hashes and reruns.** `X2/labels/B*.jsonl` and `QA.jsonl` are hashed in `FREEZE_A.json`. The `--rerun-logged` bypass is gone.

<!-- done -->
