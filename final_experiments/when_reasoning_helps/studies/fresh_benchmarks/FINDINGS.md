# FINDINGS: BRIEF35, Gut Check to paper

Nov 25, 2026. Agent PAPER. About $12 real metered ($16 projected) of $60, plus about $28 of Claude coder time on G03.

TLDR: the best result is not routing. For gpt-oss, **thinking less beats thinking sometimes**. Three results are confirmed on fresh
benchmarks with audit grade A. The paper is an analysis paper with one practical rule.

## What we found

- **Think less (C1):** on 720 fresh items per judge, low effort keeps 85% of medium's gain on checkable items at 26% of its tokens
  (oss120 alone matches). At that budget, always-low beats the credited confidence gate by +7.2 [+4.6, +9.7] and saves 47% of judge
  dollars. It costs −2.7 on checkable items and nothing overall.
- **Gating saves tokens, not dollars (G04):** 31% of reasoning tokens but 8.2% of dollars, and it loses money on gpt-oss, because the
  gut read pays a full prefill on every item. Its price also grows off the calibration sets: −0.53 at 30% saved on the held-out half,
  −2.99 on C1's fresh sets.
- **Pairwise gut needs no labels (C2):** the order-averaged gut at cut 0 beats the 30-label cut by +3.7 [+2.1, +5.4] over 200 label
  draws (gpt-oss +6.0, Qwen +1.4 unresolved). The gain is the second read. Labels add nothing.
- **Frontier (C3):** open gut confidence ranks items like gpt-5.4-mini's gut (ρ 0.57). Its reasoning gain follows the split: +14.3 on
  checkable items, 0.0 on holistic ones.

## What is strong

- C1, C2 and C3: frozen before any read, unseen benchmarks, independent recompute matches.
- The split: saved +10.5 vs +1.8, fresh gpt-oss +18.1 vs +1.6, frontier +14.3 vs 0.0.
- G04's accounting is deterministic.

## What failed or did not resolve

- **Checkability as a router (G01):** adds +0.02 of saved share to confidence, sign flips in Qwen. Difficulty does worse (BRIEF34).
  Checkability explains where reasoning pays. Confidence does the routing.
- **Fresh within-benchmark split (G07):** not testable, since each fresh set was one task type. Code gains +15.9, summaries and medical
  checks about +2. "Checkable" is too coarse: derive or execute vs read the source.
- **Open labeller (G06):** q36 matches Claude at κ 0.75 but beats genre by only +0.085. Labels stay "Claude-rated".
- **Veto beyond BFF (G03):** fell to about 0.5 after recoding, partly the prompt telling the judge to reject on any error.
- **Attack on the gate (G10):** about +1 point over always reasoning, all LegalBench.
- **Qwen brevity prompt (G08):** cut tokens 9%. "Think less" is gpt-oss only so far.
- **BRIEF35 text:** the 31% zero-label option is −1.20, not −0.5.

## What to do next

1. **$0 now:** independent G04 skeptic, Holm table across the 16 primaries, audit wording fixes, figures, the BRIEF35 fix.
2. **Within-benchmark split on fresh mixed sets (N1):** blind Claude labels on the C1 and C3 items plus q36 labels. $0.5 real and
   about $15 of Claude time. FELM and RM-Bench mix genres.
3. **Second model for "think less" (N2, N4):** gpt-5.4-mini at low effort through the proxy (about $1.3) and Nemotron 3.5 Lightning
   if it has a reasoning budget (about $1.5).
4. **Qwen reasoned reads on C1 items (N3):** a second family for the policy table, about $1.9.
5. **Your 50-item hand check** of Claude labels, about an hour.

That is about $5.5 real in total, leaving about $38.

**Decisions for you:**
- **Credit (decision 2):** still open, but the paper no longer needs the gate as our method.
- **Venue:** with N1 and a second model, EMNLP or COLM. Without them, scope the title to gpt-oss.

<!-- done -->
