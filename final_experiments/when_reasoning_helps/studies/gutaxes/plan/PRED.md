# PRED: red team on the BRIEF34 plans

Nov 24, 2026. $0. Meter `live` 56.071 = baseline (spend $0). No PROTOCOL.md yet. Facts checked on disk.

**TLDR:** Q1 is sound with PSTA's matched-savings test, not PDIF's raw contrast comparison. Q2 as PSTA drafts it passes by leakage and ceiling. Use PREF's sets, a threshold-free primary and 3 bursts.

## Must fix

1. **ProcessBench reference leaks the label (PSTA B).** In `bench/B3/data/items.jsonl`, gold equals `final_answer_correct` on 600 of 666 items, so B1 passes by string match. **Fix:** drop it (as PREF does). The 66 `P` items (right answer, wrong step) can be descriptive.
2. **PSTA's other B sets lack references.** PINV and PREF find none for JudgeBench or RewardBench 2. **Fix:** confirm on FinanceBench `fb_closed` and PPE math, MMLU-Pro, GPQA. Drop MT-Bench B1 math from confirmation: same 20 questions and references as CMT (discovery). Never use FastChat GPT-4 references.
3. **Ceiling makes B1 and B2 automatic.** OX02 arm B already puts CMT gut at 94.7 to 96.9 and `fin_comp` at 96.6 to 97.8. Near 97, gain1 cannot be large, so `I` ≥ +3 holds whatever the mechanism. **Fix:** primary is threshold-free: OX02's `logL` (bits reasoning adds beyond the gut) or within-arm gut AUC, plus the error ratio (1 − G1) / (1 − R1). Accuracy `I` is secondary. It matters: on BFF with the reference, oss120 `logL` *rises* (1.48 to 2.31) and its accuracy gain stays +4.1, while oss20 and q36 fall to −4.1. PREF's pooled "flip" (+3.9 to −1.4) hides a juror split.
4. **Prose references are the real test.** OX02 `fin_conc` stays off ceiling: oss120 gut 71.4, reasoned 79.8, both with the reference. **Fix:** freeze key vs prose reference as a secondary split (PLIT 4).
5. **Sign and bar conflicts.** PREF has `I = gain_ref − gain_none`, PSTA the reverse. PSTA relaxes B2 to −2.0 assuming 15% discordance; OX02 arm B flips are 3 to 13%. **Fix:** one sign. Keep −1.0 primary, set n from pilot discordance, report −2.0 only as a labelled secondary.
6. **BBEH difficulty includes our judges.** In `next/XB/items.jsonl`, 82 of 207 answers are from gpt-oss-120b, qwen3.6-35b-a3b and gpt-oss-20b. PDIF's task accuracy is then partly own solve rate (Keyu's lane). **Fix:** use the 5 other examinees.
7. **PDIF's C_diff − C_check is not comparable.** HARD − EASY drops MEDIUM and depends on Claude's cut points. **Fix:** decide with PSTA A2b and A2c at fixed 30% tokens saved, cell order from dev. C_diff stays descriptive. State that the fill uses held-out token counts (no gold).
8. **Base rate and ceiling in Q1.** Easy items have mostly correct answers (OX02 `fin_conc` raw gut 82 vs base rate 86), so gains are capped. **Fix:** primaries hold within gold = 1 and gold = 0 (PSTA has this); also report gain as a share of gut errors per stratum, and the shape.
9. **LegalBench can decide held-out A2 alone** (944 reads per judge, +30 gain). If Claude rates it EASY, DIFF-ROUTE loses about 30 points there. **Fix:** verdicts must hold without LegalBench and with benchmarks weighted equally; report how many of 7 held-out benchmarks agree in sign.

## Should fix

- **Lanes:** PDIF and PSTA give different Stage A splits; PREF, PSTA and PINV give three Stage B lists. Freeze one each. PSTA's Stage A split already meets PDIF's strata.
- **Holistic with a reference is untestable.** About 200 items, MDE near 8. PINV's model-reference arm uses gpt-oss-120b, also a juror (self-reference), and on taste items rewards similarity. **Cut it** ($3.7 to $5.6). HealthBench only if 150+ HOLISTIC items join (53 do).
- **"Hard holistic":** MDE about 7 against a +1.8 total holistic gain. Call it unresolvable in advance.
- **Validity gate:** published LLM difficulty ρ is about 0.45; ρ ≥ 0.2 is fine. If it fails, say "Claude-rated difficulty".

## Budget

PINV core: $23.7 central, $31.9 with margin. PSTA's duplicates, drift and full placebo add about $5, leaving no rerun room; cold starts are $8.4. **Fix:** 3 bursts per model (pilot+gate, dev+placebo+noise, confirmation), placebo on dev only, no model-reference arm or optional sets. About $20 central, $15 kept for a rerun. Log the shared meter around each burst.

## Cheaper Q2

The BFF and CMT 2 × 2 exists (OX02, 3 jurors, 2 families). Only off-finance confirmation is missing: FinanceBench closed plus PPE key sets (about 950 items) with oss120 and q36. Add oss20 only if the pilot shows a juror split.

## Bets

- **Q1:** rating validity weak (ρ 0.25 to 0.35). A2c fails. A2b unresolved, under 1 point. A1 positive but halves within gold class and without LegalBench.
- **Q2:** accuracy B1 and B2 pass on key sets, at ceiling. The threshold-free measure shows reasoning still adds information on prose references for oss120. Holistic stays unresolved.

<!-- done -->
