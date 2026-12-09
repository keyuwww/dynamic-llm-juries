VERDICT: REVISE

# AUDIT: BRIEF34 PROTOCOL.md (agent PAUD, team GX, $0)

Nov 24, 2026. Read BRIEF34, `PROTOCOL.md`, `checkroute/RESULTS.md`, `checkroute/PROTOCOL.md`, PRED and PINV, then checked the claims on disk. Scripts and outputs: `plan/paud_work/power_a2.py` (`power_a2.txt`) and `plan/paud_work/checks.py` (`checks.txt`). Meter `spend` 56.071 = baseline, so program spend is $0. `labels/`, `A/` and `B/` are empty, and no FREEZE.json exists yet, so every fix below lands before any label or paid read.

TLDR: the design is sound and mostly well grounded. The splits reproduce, power holds up for A2, lanes are respected and the real dollar estimate is plausible. Four things must change before FREEZE: a gold leak in the FinanceBench difficulty measure, a B2 noise rule that contradicts its own bar, a noise floor that can veto a real effect by chance, and a ledger cap that will stop Stage B partway through confirmation. All fixes cost $0 and none changes a hypothesis.

## Must fix before FREEZE

1. **FinanceBench solve difficulty leaks the item's own gold (circular).** Section 2.2 defines it as the leave-one-out share of correct answers among "the other answers to the same `qid`", over all splits. In `items_all.parquet` every FinanceBench completion appears 2 or 3 times under the same `qid` (`fb_closed`, `fb_evidence`, and 200 of them again in `fb_placebo`; `checks.txt` 1). So "other answers" includes copies of the item's own answer with its own gold. The mechanism check (A1 on objective terciles) then partly sorts by the item's own label, which is the base rate artefact PRED 8 warned about. **Fix:** compute the leave-one-out over distinct answers (dedupe on completion id or answer text) and exclude every copy of the item. State the same rule for BFF and CMT, even though their answers look unique.

2. **The B2 noise floor rule contradicts the B2 bar.** Section 3.4 says a "holds" needs G1 − R1 "to exceed twice the noise floor", and 3.5 repeats "B1 and B2 must exceed 2F". B2 is an equivalence bar (lower bound ≥ −1.0), so it holds when G1 − R1 is near 0. Requiring |G1 − R1| > 2F lets B2 hold only when the gut clearly beats reasoning. **Fix:** for B2, widen the interval by the floor (lower bound − F_B2 ≥ −1.0). Keep "exceeds 2F" for B1 only.

3. **F_A from one 96-item draw can veto a real B1 effect by chance.** Duplicates cover 96 confirmation items in 76 clusters (288 reads; I reproduced the hash). On SW2's saved noise rows, the reasoned verdict flips 11.7% between `rsn` and `rsn2`. That puts the SD of F_A near 2.9 points before cluster inflation (`checks.txt` 2). For a true A of +6 (half absorbed), P(2F > A) is about 0.29. At +10 it is about 0.08. **Fix:** set the floor from the duplicate flip rate. Either use the 97.5th percentile of A's difference under a cluster bootstrap of the duplicate rows, or require A's lower bound to clear F rather than the point to clear 2F. Freeze the choice now.

4. **The ledger cap will stop Stage B. Section 3.7 does not mention it.** `tools/ledger.py` gives team `GXB` a $14.0 cap, metered by token estimate at Tinker prices, and `sample_raw` checks it before every burst. Scaling the saved per-read ledger costs (SW2 `gut_cost` and `rsn_cost`, B2 `cost`) to section 3.7's cell plan gives about $12.0 on FinanceBench plus $8.3 on PPE, so **about $20 of ledger charge against $14** (`checks.txt` 3). Ledger estimates since the meter started total $92.4 against $56.1 real, so the ledger runs high. The real dollar plan ($18.9 central, $25.7 high) is fine. The ledger is the binding limit, and it would raise `BudgetExceeded` during confirmation. **Fix:** before the pilot, ask Isaac to raise `GXB` to about $26 (ledger dollars, high case), or add a ledger line to the cut order. Project both meters at the gate.

## Should fix (text or spec only)

5. **Length baseline path and content.** `q_chars` and `a_chars` live in `items_all.parquet`, not `units.parquet` (section 2.5). For pairwise items `a_chars` is 0, so the L and CL baselines (R7) measure question length only and ignore both responses. Fix the path. Either add the response lengths from the source items or say that L is question length for pairwise items.

6. **LegalBench has no solve measure.** `meta.n_pd_pairs` exists only on `lb_diversity` (270 of 944 test items) and takes two values, 2 or 4 (`checks.txt` 5). Terciles are impossible, and it is a structural count, not a solve rate. The held-out half therefore has 2 solve measures (PPE, FinanceBench), not "3 or more" as section 2.4 claims. Fix: call LegalBench a binary 2 vs 4 contrast within `lb_diversity`, descriptive only, and correct the claim.

7. **State the A2a hurdle up front.** With checkability alone, C@30 − ALWAYS-R on the held-out half is **−1.48 [−2.03, −0.97]** (`power_a2.txt`, label-free, computable now). For A2a's lower bound to reach −1.0, CD has to recover about +1.0 over C, while PRED's bet puts A2b under 1 point. Also note that held-out gain is 11.6 points against 6.0 on dev. Neither is a flaw, but PLAIN.md and section 5 should say that A2a is unlikely on this half.

8. **PPE is a positive control, not an independent replication.** PPE labels are, by construction, a match between the final answer and `gold_answer`. That is the same reason ProcessBench was dropped (reference equals label). On PPE, B1 is close to mechanical once the gut reads the key. 2611.00505 already reports that reference-guided non-reasoning judges match reasoning judges on PPE best-of-16 as well as JudgeBench (`plit_work/jev2.txt`). Section 7 cites only JudgeBench. Fix: label PPE "key set, positive control", and add the PPE overlap to the novelty note. FinanceBench prose is the informative leg, and it is good that its sign is already required.

9. **Small spec gaps.**
   - No default difficulty for a missing label. Freeze one, for example MEDIUM, and keep the count.
   - `REF_BLOCK` lives at `../share/gut_check/lib/prompts.py` from `interp_oct17/`. The text matches OX02.
   - Use the meter's `spend` field (max of billing and live), not `live`. Billing can catch up and pass live.
   - `features.parquet` (steps, equations, constraints) is computed, but no frozen analysis uses it. BRIEF34 lists these as label-free routers. Either freeze one row (for example a steps tercile router at 30%) or mark the file descriptive, so it cannot become a post hoc router.
   - A1's power uses equal placebo thirds. Real EASY and HARD cells will be uneven, so its half-width of 3.3 is a floor.

## Checked and fine

10. **Falsifiable hypotheses.** HA1 to HA3 and HB1 each have frozen holds, fails and unresolved bars on held-out data. HB2 can only fail or stay unresolved unless the gut beats reasoning by about 0.7. Section 3.6 says so in advance, and that is honest. HB3 is declared untestable, with no holistic expert-reference set on disk, and is not inferred.

11. **Splits fixed before reads.** I recomputed the Stage A hash rule from `ana_by_bench.csv`. It gives the same halves, and `judgebench` correctly joins the smaller half (11,537 dev reads without it, against 13,967). Stage B reproduces exactly: dev 426 items (FinanceBench 310 in 41 q, PPE 116), confirmation 874 (630 in 94 q, 244). `cal` and test clusters do not overlap. The Stage A held-out reads are already seen (BRIEF33), but the difficulty variable is new, so this is acceptable.

12. **Power checked numerically.** I reproduced `power_split.txt` and `power_b.txt` from code. I also ran the A2 check the protocol borrowed from BRIEF33, on this split with hash placebo difficulty over 5 draws: D@30 − C@30 half-width 0.67 to 0.69, CD@30 − C@30 0.21 to 0.26. Every router lands on 30.0% saved. The claimed MDE of about 1 point for A2b and A2c holds. B1's +10.1 [7.1, 13.3] saved gain0 makes it powered if most of the gain is absorbed.

13. **Non-circular difficulty (apart from point 1).** The Claude rating is blind, and the rubric separates effort from checkability. The validity gate, Cramér's V and the permutation floor (shuffled within benchmark × C, so D must beat its own link to C and benchmark) are well chosen. I checked the examinees: BBEH uses the 5 non-juror models; BFF (phi-4, gpt-4o, qwen2.5-7b, yi, gemma, llama), FinanceBench (gpt-4, llama2, claude-2) and PPE (gpt-4o-mini, llama-3-8b, claude-3-haiku, gemma-2-9b) contain no juror, so no measure is the judge's own solve rate.

14. **Lanes respected.** The gut margin (Ingrid, Janys) and the juror solve strata (Keyu) appear only as credited exploratory controls. No router uses either. Held-out `rsn_tokens` set the fill stop but never choose items (the fill order is by hash).

15. **Cache and seeds.** `tools/tinker_llm.py::_key` hashes `params`, which include `seed`, so seed 341 forces fresh compute as claimed. At T 0, Qwen ignores the seed, so fresh G0 and R0 differ from the saved reads only through the backend. That is what the bridge measures.

16. **Real dollars realistic.** From saved token counts (q36 FinanceBench 1,176 to 1,669 reasoned tokens, PPE 2,246 to 3,201) and PINV's throughput, compute comes to about $9 to $10 plus $8.4 in cold starts, which matches $18.9 central. A dev rerun at the high case still fits under the $38 stop. The shared meter rule is right, with point 9's field fix.

## Scores (axis: soundness and worth running, 1 to 5)

| direction | score | one line |
|---|---:|---|
| HA1 gain grows with difficulty | 3 | Real mechanism question. MDE about 5.5 against a likely smaller effect, so it is probably unresolved. Needs point 1 for its objective check. |
| HA2 CD router at 30% | 4 | Decisive and label-free at matched savings. A2b is well powered, but A2a starts 1.5 points down (point 7). |
| HA3 D replaces C | 3 | Clean test that will likely fail. Worth running because it costs $0 and closes the lane. |
| HB1 reference absorbs the gain | 4 | Best new piece: FinanceBench prose with a placebo reference and a same-session 2 × 2. PPE is a control (point 8). Needs points 2 to 4. |
| HB2 gut within 1 point | 2 | Can only fail or stay unresolved at n = 874, as declared. Cheap because it reuses B1's reads. |
| HB3 holistic flip | 1 | Untestable on disk. Correctly reported as untested, and no money goes to it. |

Approve once points 1 to 4 are written into PROTOCOL.md (with 5, 6 and 9 as text edits) and FREEZE.json is taken after the edit. No new audit run is needed if the diff touches only these points.

<!-- done -->
