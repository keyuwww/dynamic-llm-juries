# JCRIT: red team of the BRIEF45 protocol

Nov 29, 2026. Agent JCRIT, team FR, $0. No Jev output existed. `JC/PROTOCOL.md` was edited in place. Every new number below comes from
Claude's existing labels and the saved reads, with the same kit (B = 2,000, seed 0). Scripts and outputs: `JC/jcrit_work/pc_*.py`,
`pc_*.out`.

**Answer:** the design is sound on leakage and blinding, but three bars could not mean what the protocol said. D's bounded null was
unreachable, E would have passed a router with no signal, and "fails LENGTH" would have convicted Claude too. All three are fixed, and
the metadata question now has a powered secondary test on checkroute.

## Positive control (new, in PROTOCOL section 3)

Claude's labels run through the protocol's own comparators show what each bar can detect:

| contrast, Claude as X | checkroute test | fresh FELM + RM-Bench (830) |
|---|---|---|
| X − ALWAYS-R | −0.32 [−0.58, −0.09] at 13.2% | +0.00 [−1.30, +1.21] at 12.0% |
| X − RANDOM@X | +0.29 [+0.09, +0.49] | +1.23 [+0.08, +2.34] |
| X − META-MATCHED@X | +0.11 [−0.07, +0.29] | +0.56 [−0.86, +1.91] |
| X − LENGTH@X | +0.23 [−0.06, +0.52] | not computed |
| LENGTH@X − ALWAYS-R | −0.55 [−0.86, −0.27] | not computed |

## Must fix (done)

- **D bounded null was out of reach.** Breaks: Claude's D interval has a half-width of about 1.4, so it can never fit inside [−1, +1] at
  n = 830. The protocol said a bounded null was "possible if Jev roughly ties". Fix: removed the category from D, and added **D-cr**:
  the same matched contrast on the 20,775 checkroute rows of the 9 benchmarks whose TOPIC metadata splits them, with a bounded null
  window of [−0.5, +0.5]. Claude gives +0.09 [−0.10, +0.27] there, so the window is reachable.
- **E's margin was wider than the signal.** Breaks: E allowed JEV − CLAUDE down to −0.5, but Claude only beats random by +0.29. A router
  with no signal at Claude's savings would pass that margin and "replace Claude". Fix: E now needs B to beat, and JEV − CLAUDE lower
  bound ≥ −0.15 (keeps about half of Claude's gain). The −0.5 reading stays as descriptive.
- **LENGTH is not trivial, and its outcome reading was wrong.** Breaks: shorter questions are Claude-HOLISTIC with AUROC 0.77 on test,
  and Claude does not beat LENGTH (+0.23 [−0.06, +0.52]). "If Jev cannot beat question length, it is not reading checkability" would
  have been true of Claude too. Fix: LENGTH is a "surface baseline". Only worse (upper bound < 0) supports "Jev does less than length".
  Added the length AUROC of Jev-HOLISTIC beside Claude's (0.77) as the direct test of whether Jev leans on length.
- **"B unresolved" was read as "no signal".** Breaks: Claude clears B with a lower bound of +0.09. A Jev with half of Claude's signal
  lands unresolved. Fix: split the outcome row. Worse means no signal. Unresolved means absent or under about half of Claude's, and the
  label-free fallback is metadata (META-MATCHED beats random by +0.18 [+0.07, +0.30] at Claude's savings).
- **`t30` will not save 30% on test.** Breaks: dev is the gut's calibration rows, balanced by subset (JudgeBench 14.1% of dev tokens vs
  5.9% of test, FinanceBench 2.5% vs 9.3%). With gold-free stand-in scores, a dev `t30` saved 35.8% (length) and 30.9% (Claude label
  plus noise) on test. Fix: NOUL-30 is judged at its realized savings, the curve's x-axis is realized savings, and the "clears the 30%
  floor" reading needs realized savings ≥ 30%. A test-matched 30% threshold (gold-free, but on test rows) is exploratory only. The
  dev-only rule from the brief is unchanged.
- **Exposure was not addressed.** Breaks: all 20 benchmarks are public, so "fresh" is fresh to us, not to Jev, and the fresh set is not
  a contamination control. BFF-Bench is Kensho's own and Jev is Kensho's judge. Fix: new section 4.7. Headlines also given without
  BFF. A 100-question paraphrase check (agent-written before the freeze, under $0.02) compares paraphrase agreement with retest
  agreement. The run records whether Keyu or TypeSafe can say what jev-1.13.0 was trained on. Label-free claims carry "on public
  benchmarks Jev may have seen". Key point now in the protocol: exposure can only make Jev look better here, so a null is robust to it
  and a positive is an upper bound.
- **The hand check was unblinded.** Breaks: a Claude reader shown both labels with their sources will favour Claude's. Fix: the reader
  sees the question and rubric only and writes its own label; scoring happens in `analyze.py`. The Claude-family tilt is stated.

## Smaller changes

- **Instruction:** marked as adapted, not verbatim, with the two edits to the `CLSB001.md` sentence listed. "Do not guess the benchmark"
  was considered and left out (a labeller instruction, not rubric).
- **Matching:** RANDOM and META-MATCHED probabilities and LENGTH's row choice are fixed on the full test set in every bootstrap draw, as
  in Track R. Expected-value baselines have narrow intervals, and RESULTS.md says so.
- **Format:** routing and E split by pairwise vs pointwise. On pointwise units (6,372 of 10,510 checkroute items) Claude saw the answer
  and Jev did not.
- **Power section:** rewritten from the control table. A and D on fresh will almost surely be unresolved.
- **Self-tests 9 and 10:** Claude's labels must reproduce the control table, and paraphrase answers never enter a routing table.
- **Freeze:** hashes `paraphrase.parquet` and `jcrit_work/pc_*.out`.

## Checked and fine

- **Leakage:** the state is the question only. One uid maps to one shown text in both sets (checked). Checkroute and fresh share no text.
  The 43 dev and test overlaps touch only the gold-free threshold.
- **Tuning:** the one tuned quantity uses dev `p_check` and tokens only. Comparator matching uses no gold.
- **Counts:** dev 4,979 rows and 1,615 items, test 26,197 and 8,435, fresh 1,770 scored rows, FELM + RM-Bench 830. All match.
- **Cost:** about $0.25 total including retest and paraphrase, well under the $5 cap.

Not changed: the primary classifier texts, the classes, MIXED to reasoning, the dev-only threshold rule, bars A and B, prices, and the
run plan except the paraphrase step.

## Cheaper design that answers most of it

The control table already answers part of the brief for $0. On checkroute, matched metadata routing beats random and Claude does not
beat matched metadata. So the open question is narrower than it looked: can Jev reach Claude's B margin without labellers? Everything
else here (fresh D, fresh A) is unpowered at these sizes.

## My bet

- **κ vs Claude (two-way):** Jev lands at about 0.4 to 0.55, well under Claude vs Claude at 0.83.
- **Checkroute bars:** A holds at under 15% savings, B is unresolved, E fails, LENGTH is unresolved, D-cr is unresolved or a bounded
  null.
- **NOUL-30:** fails or is unresolved on A at realized savings near 30%. Length at 30% gives −1.63 [−2.18, −1.12], and Claude's
  HOLISTIC plus MIXED at 31% gives −0.63 [−1.10, −0.17].
- **Fresh D:** unresolved.
- **Headline:** Jev is a near-free labeller that routes about as well as question length, not as well as Claude.

<!-- done -->
