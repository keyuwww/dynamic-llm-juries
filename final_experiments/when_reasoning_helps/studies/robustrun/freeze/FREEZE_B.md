# FREEZE_B: X1 and X5 frozen, X3 stopped by its plant, fake-data check passed

Nov 30, 2026. Agent FRZB, team RB. **$0:** no model calls, no X1 or X5 judge read (`X1/` is empty, `X5/run/` does not exist).

**TLDR:** X1 and X5 are frozen, and X3 is not run. The protocol is `freeze/PROTOCOL_B.md`: PLAN §5's shared rules, X3 and X5 (with
X1) copied verbatim by script, list hashes, and 28 rules the plan leaves open. The analysis is `freeze/analyze_b.py`, and every input
it depends on is hashed in `freeze/FREEZE_B.json`.
- **X3:** the plant chose **no twin type**. Neither twin reaches upper 90% r ≤ 0.5, so PLAN's rule stops X3 and four primaries remain.
- **Fake data:** with planted effects, X5 recovers Δ with no detectable bias (mean error +0.18 ± 0.39 over 24 null replicates). Its 95%
  interval covers the conditional truth in 47 of 48 replicates, and every X5 and X1 verdict branch is reached.
- **Power flag:** in the fake data, problem clustering puts SE(Δ) at 1.5 to 1.9, not PLAN's 1.3 to 1.5. At a true Δ of 0, the bar
  passed 17 of 24 times (71%), against PLAN's 83 to 93%.

## Files and hashes

| file | sha256 |
|---|---|
| `freeze/analyze_b.py` | `12a7e615702ba825a2df697fedf52eaf1a70f8e4a49a3f23ac1cb3a1ed27c9ca` |
| `freeze/PROTOCOL_B.md` | `359aea07c2d8ce42f694ef5e250cc2c29d6158642f355fb08f06235333ee4935` |
| `freeze/items_b.json` (list hashes and counts) | `63584e00f28b3a00ca9d9229ca082aaae3a70518a65c7b53bb5f02be57ad532a` |
| `X5/x5_pairs.parquet` | `f6a2878e5441cd0fa3d8d9b37d1905bc5196f7e97fcf043280fb0688794c37bf` (X5G's) |
| `X5/x5_items.parquet` | `d6ef5dc43d7a6019b1eb31da9e481071f607ffa83c593bbe2c6d60d91e3faa24` |
| `X3/work/plant/results.json` | `f0ec81d3bdc1ce59a1b3161045c65898209dabbdb900b25881039ecf8c2eb923` |
| `X3/work/plant/PROTOCOL.md` | `4c802bdf523b252815d0046bd060dd4db92c3fbab02f2bf150d3da182e6227bb` (matches X3P's pre-training hash) |
| `overturn/sweep/kit/kit.py` | `e7876b71e7752ce9d73ebfe34eb5ff1a6e12850556c721e92399a671b27339fd` (same as FRZA) |

`FREEZE_B.json` also checks `X2/sm_items.parquet`, `overturn/checkroute/data/items_all.parquet` (the GSM8K questions), the plant's
`protocol_hash.txt` and `inputs.json`, `X3/plant_items.csv`, `v2/lib/sampling.py`, `v2/lib/metrics.py`, OV07 `run_new.py` and
`share/gut_check/lib/prompts.py`. `tools/tinker_llm.py`, PLAN.md, BRIEF46.md, the X3 and X5 reports, `fake_reps_b.py`, `hash_b.py`
and the protocol builder (`freeze/work/build_protocol_b.py`) are recorded but not checked. `analyze_b.py` checks every hash before
the real run and the pilot, and refuses a second real run. One real invocation was tried after hashing, as a check: it passed the
hash check and stopped at "no X1 reads: results not written", so nothing was used up.

## What is frozen

- **X3, stopped (rule B1):** at the gate dose (e1, judge format), the upper 90% r is unbounded for light twins (point 1.00) and 16.2 for
  full twins (point 1.11). At e3, full is 0.94 [0.70, 1.27]. The raw-row plant never passed gate 1. `analyze_b.x3_status()` rechecks
  this from the frozen plant output and confirms the plant protocol hash. **No stage 2 reads** (rule B2). The paper line is PLAN §9's:
  "Rewrites cannot erase label memory, so the reported holistic gain rests on fresh items."
- **X5 items:** 1,588 test pairs on 397 problems (2 per problem per arm), and 52 cal pairs on 13 problems. Pilot: 164 rows (cal plus
  28 test problems). Noise floor: 40 problems.
- **X5 estimand and bar (PLAN verbatim):** Δ_chk = gain(twin) − gain(original), with oss20, oss120 and q36 pooled.
  - **PASS** if the lower 90% bound > −4.0.
  - **PATH_B** if the upper bound is < 0, frozen at 95%.
  - **Both** can hold. Otherwise **UNRESOLVED**.
  - The one-sided p for H0: Δ ≤ −4 goes to ANA's four-way Holm.
- **X5 tuned gut:** FRTA's bagged 30-label gut, one cell per judge pooled over both arms, as X5G advised. A problem's own rows never
  set its cut-off. The bootstrap is paired by problem. The plan-literal fit on the 52 cal rows is printed beside it.
- **X1:** 1,044 texts. The primary probe is `rl_raw` (60% prefix, greedy 128 tokens, ROUGE-L).
  - **Gate (PLAN):** AUROC of GSM8K against SmallMath, lower 90% bound > 0.5.
  - **Pass:** on completed originals, r1 = (twin − SmallMath) / (original − SmallMath), with upper 90% bound ≤ 0.25. MOOT when no
    recall is found.
  - 99 twins share their original's 60% prefix and are left out of the completion-probe check.
  - X1 sets a per-judge qualifier on X5 and never changes X5's verdict.
- **Runner contracts (PROTOCOL_B §4):**
  - **RUNX5:** `K.run_reads(analyze_b.x5_k_items(), ...)`, seeds 441 and 442, team RBX5. Pilot first (RBPIL), then
    `analyze_b.py --pilot`.
  - **RUNX1:** prompts from `x1_items()` and `x1_prompt()`, `max_tokens` 128 at T 0, per-token prefill logprobs. Rows go to
    `X1/run/<judge>.jsonl`, team RBX1.
  - **Both:** run in the same Modal session as X2. Neither runner reads gold.

## Fake-data check

**How the fake data is made** (`analyze_b.py --fake <scenario>`, inputs in `freeze/fake_b/`, outputs in `freeze/out_fake_b/`):
- **X5 reads:** raw files in the exact `K.run_reads` format (gut in both orders, `rsn`, `forced`, `rsn2`), so the real `K.pairs`
  path runs.
  - **Gut:** a weak gut (67% at the true cut) with a position bias per judge. Path (a) is planted as a lower gut margin on twins.
  - **Reasoned:** accuracy is the gut's plus a planted gain per arm, plus a **problem effect shared by both arms and all judges** (SD
    0.12 in probability). That effect is the clustering PLAN's power estimate leaves out.
  - **Caps and parse failures:** 2% of reasoned reads hit the cap and 1% fail to parse, each resolved by a forced margin.
- **X1 rows** follow the runner contract. Recalled items get continuations that copy the reference with 10% noise and higher token
  logprobs. Other items get random words.
- **Truth:** the conditional truth is the planted reasoned accuracy minus the expected tuned-gut accuracy at the 200 fitted bag
  cut-offs, by arm.

**Single runs** (points, 95% [90%]):

| scenario | planted | X5 Δ | verdict | gut drop on twins (path a) | X1 per judge |
|---|---|---|---|---|---|
| null | gains +10 / +10, gut −2.9 on twins; X1 recall GSM8K 35%, originals 15%, twins 0 | +0.09 [−3.12, +3.27] (90% −2.60), truth −0.31 | **PASS**, p 0.004 | −2.44 [−4.35, −0.59] | gate passes (AUROC 0.67 to 0.69); r1 ≤ 0.002, **PASS** ×3 |
| pathb | gains +14 / +6; twins keep 90% of recall | −5.75 [−8.66, −2.83] (90% −8.22), truth −7.64 | **PATH_B**, p 0.87 | −0.80 (planted 0) | gate passes; r1 0.91 to 0.97, **FAIL** ×3 |
| small | gains +11 / +9, gut −1.5 on twins; no recall anywhere | −2.21 [−5.00, +0.54] (90% −4.55), truth −2.02 | **UNRESOLVED** | −0.01 (planted −1.5) | gate fails (AUROC 0.47 to 0.50), **MOOT** ×3, X5 qualifier "probe cannot show recall" |

**Replicates** (`freeze/fake_reps_b.py`, 12 per scenario plus 12 more null; `out_fake_b/reps_summary.json`, `reps.jsonl`):

| scenario | n | planted Δ | mean estimate | mean conditional truth | SD across replicates | mean bootstrap SE | 95% CI covers truth | verdicts |
|---|---:|---:|---:|---:|---:|---:|---:|---|
| null | 24 | 0 | −0.15 | −0.33 | 1.90 | 1.54 | 23/24 | PASS 17, UNRESOLVED 6, PATH_B 1 |
| pathb | 12 | −8 | −7.97 | −7.63 | 1.45 | 1.57 | 12/12 | PATH_B 12 |
| small | 12 | −2 | −1.72 | −2.07 | 1.58 | 1.53 | 12/12 | PASS 5, UNRESOLVED 5, PATH_B 2 |

- **Bias:** none detected. The mean error against the conditional truth is +0.18 ± 0.39 (null, 24), −0.35 (pathb) and +0.35 (small).
  The first 12 null replicates read +1.07. I traced that to the reasoned reads themselves: the reasoned twin drop was −2.09 against
  −2.93 planted, which is Bernoulli noise in the fake, not the estimator. It fell back to +0.18 once the 12 extra replicates ran.
- **Gut drop on twins** (path a) is recovered: −2.81 mean against −2.93 planted (null), −1.56 against −1.45 (small), +0.05 against 0
  (pathb).
- **Fixed 52-cal cut-offs:** SD 1.78 (null) and 2.03 (small) against 1.79 and 1.58 for the bagged gut. One cut-off serves both arms,
  so cut-off luck mostly cancels in Δ. X5 is less exposed to FRTA's problem than X2's S.
- **X1 states:** null 70 PASS and 2 MOOT out of 72 judge runs, pathb 36 FAIL of 36, small 36 gate failures (MOOT) of 36.
- **Pilot mode** on the null fake reads: the X1 pilot passes. The X5 parse gate fails because of the fake's planted 3% unparse rate:
  oss120 parsed 93.9% on 82 rows. So the branch where the main run waits is exercised.

## Flags

- **Power (main flag):** PLAN's SE of 1.3 to 1.5 treats the 1,600 pairs as independent (`power_p.txt` §2, 800 pairs per arm). Each
  problem gives 4 pairs, and 32% of problem arms reuse a response. With a moderate shared problem effect, the fake gives SE 1.5 to 1.9,
  and a true Δ of 0 passes about 71% of the time (17 of 24), not 83 to 93%. A true Δ of −2 passes about 40% (5 of 12). The real SE
  depends on the real within-problem correlation, which no saved read measures. I kept PLAN's bar. More problems cannot be had:
  X5G used every X5T problem, and only 410 yield.
- **X1 gate confound:** GSM8K word problems and SmallMath contest problems differ in style, so a probe can pass the gate on
  predictability alone (C1's warning about detectors). The matched comparison is the secondary AUROC of originals against twins.
- **Tier 1 is small:** the 74 saved PPE and ProcessBench problems, the ones our reported numbers use, give a row with SE about 3.2.
  It is a secondary, never a verdict.
- **Kit reads both gut orders:** the primary uses one order, as PLAN says. The swapped read adds prefill tokens only.

## Code checks

- **Prompts:** `x1_prompt` builds all 12,528 X1 prompts (1,044 texts × 3 judges × 4 probes). `K.prompt` renders all 1,640 X5 pairs,
  gut and reasoned, on oss20, oss120 and q36.
- **Labels:** X5's `gold` equals `gold_ab == "A"` on 1,640 of 1,640 rows (asserted).
- **Determinism:** fake runs are deterministic. A rerun of every scenario after the last code change gave the same numbers.
- **Isolation:** fake mode reads only `freeze/fake_b/`. Nothing was written to `X1/` or `X5/`.

## Handoffs

- **RUNX5 and RUNX1:** pilot first (`x5_pilot`, `x1_pilot`, team RBPIL), then `analyze_b.py --pilot`. The main run waits for any
  judge × arm under 95% parse. Same Modal session as RUNMA (PLAN: one session for X1, X2, X3 and X5; U4 drift).
- **ANA:**
  - Run the four-way Holm over X2 P1a, X2 P1b, X4 and X5.
  - If X5 reads PATH_B, shrink the old public math and reasoning gains by Δ_chk (PLAN X5 reading).
  - Report X3 as stopped, with PLAN §9's line.
- **Not needed:** X3 stage 2, the 200 fresh controls and nemol's HelpSteer3 reads, about $9.60 Modal real plus cold starts.

**FRTB (Nov 30, 10:35):** X1's primary manipulation check and four X5 secondaries plus one reading rule changed before any read. See `freeze/FRTB.md` and PROTOCOL_B §6. Hashes above for `analyze_b.py` and `PROTOCOL_B.md` are superseded by `FREEZE_B.json`.

<!-- done -->
