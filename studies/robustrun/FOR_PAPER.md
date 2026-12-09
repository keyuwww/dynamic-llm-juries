# FOR_PAPER: what the contamination and frontier run lets the paper say

Nov 30, 2026. Agent SUM, $0. For the paper team. Nothing here edits `paper/`. Numbers come from `RESULTS.md` and reproduce in
`AUDIT.md` (grade B). Line numbers refer to `paper/v2/team_merged/main.tex` as of Nov 30.

**TLDR:** land X2 P1a as a scoped "holds", land X4 as "points the same way" (not the placeholder's "It holds for"), put X5, X3 and
the checkers in App B, and apply the "new to our judges" wording fix. The placeholders point to `overturn/robustrun/X2/RESULTS.md`
and `X4/RESULTS.md`, which do not exist: the sources are `overturn/robustrun/RESULTS.md` and `AUDIT.md`.

## 1. Wording fix (BRIEF46 item 7, plan item 9)

The "new" or "fresh" sets (C3's 330 items, C1's 720, the paper's six new benchmarks) are new **to our judges**, not newer than their
training data. All six benchmarks date from 2023 to 2025 (C2 §2).

- **Data paragraph (line 1108), after "The new benchmarks give 1,770 test calls ...":** add "New means not previously sent to our
  judges. All six were public before most judges' training cutoffs, so they test reuse of our method, not memory."
- **Section head (line 633), "The split holds on new benchmarks":** keep it; the data paragraph now defines "new".
- **Anywhere C3's "330 fresh items from six benchmarks no judge had read" or C1's "fresh" is quoted** (+14.3 vs 0.0, +18.1): use "not
  previously sent to our judges", never "unseen in training". The paper text today has no "no judge had read"; check figure captions
  and App B before submission.
- **Reserve "first public after every judge's training data"** for the X2 and X4 items below.

## 2. Main text, §think (line 633 paragraph)

Placeholder `robustrun X2 P1a`: the frozen verdict is **HOLDS**. Replace "memorization is tested only weakly" with:

> on 1,755 items whose answers first went public after every judge's training data, the split is 4.2 points [1.6, 6.7]
> (pre-registered), half the size on our benchmarks and carried by contest math (Appendix~\ref{app:gut})

Why the extra clause: SmallMath alone gives +13.2 [+8.8, +17.2] and Stack Exchange alone +1.2 [−1.4, +3.9]. Without the clause a
reader takes the +4.2 as uniform. X2's judges are oss20, oss120 and Qwen3.6, so this is also the first split on a non-OpenAI judge in
this paragraph; say so if space allows.

Placeholder `robustrun X4`: the frozen verdict is HOLDS, but do **not** use "It holds for GPT-6.1 Terra and Claude Sonnet 5.5".
AUDIT §4.1 explains why: the pooled checkable gain is only +1.4 [−1.2, +4.0], the split comes from reasoning hurting on holistic
items (−2.5), Terra's split sits in SmallMath (within SE +0.3), and Sonnet's gut gate dropped all 100 SmallMath items. Use the
one-line landing (same length, same payer as SR4FIX):

> Two frontier judges, GPT-6.1 Terra and Claude Sonnet 5.5, point the same way (3.9 [0.2, 7.4], pre-registered) but not on matched
> items (Appendix~\ref{app:gut})

The payer (cutting P4's "On new holistic items it fixes 44 and breaks 45") still needs Isaac's sign-off, as the placeholder says.

## 3. Appendix B, "Frontier judges"

> On 700 Stack Exchange and SmallMath items first public after every frontier cutoff, the split pooled over GPT-6.1 Terra (logprob
> gut, medium effort) and Claude Sonnet 5.5 (no-thinking stated probability, medium effort) is +3.9 [+0.2, +7.4], with a positive
> point for each (Terra +3.7 [−0.6, +7.9], Sonnet +3.7 [−1.4, +9.2]). Sonnet's no-thinking read worked the problem in visible text on
> 148 items (all 100 SmallMath, 47 checkable and 1 holistic SE item), so the frozen gut gate excluded them and the exclusion depends on
> class. On the 552 items both judges kept, the split is +1.9 [−1.8, +5.6] (post hoc). Item types for Sonnet come from Claude labels.
> On Claude Opus 5.5, high vs low effort helps checkable items by +4.4 [0.0, +9.4] and holistic ones by −4.2 [−9.2, +0.8], a
> difference of +8.6 [+2.2, +15.6]; low effort skipped thinking on 79% of checkable and 97% of holistic reads.

- **Name Sonnet's read a "no-thinking stated probability", not a gut.** The Terra bridge passed (+0.25, 90% [−1.9, +2.4]), but it tests
  Terra, and 373 of Terra's 700 logprobs are exactly 0, so the equivalence is partly mechanical (AUDIT §4.1).
- **Opus** is a ceiling test with no bar. It supports routing effort by checkability on a top model. It says nothing about the gut.

## 4. Appendix B, "References and memory"

> **Fresh items.** We pulled 330 SmallMath pairs (MathArena, answers first public Nov 24, 2026) and 2,763 Stack Exchange vote pairs
> on questions posted Jul 1 to Oct 31, 2026, labelled blind by Claude (QA κ 0.76). On 1,755 test items the split is +4.2 [+1.6, +6.7]
> over three open judges, +13.2 on SmallMath and +1.2 [−1.4, +3.9] within Stack Exchange. The within-source test is unresolved: votes
> reward reasoning on no Stack Exchange class (checkable +1.6 [−0.3, +3.3], holistic +0.4 [−1.5, +2.3]), so vote gold cannot show the
> split. The primary tuned gut averages 200 cross-fitted draws of 30 labelled rows, fixed before any read; one fixed 30-row fit, as
> first planned, gives +2.9 [−2.4, +8.4]. Label-free guts agree with the primary (+5.6 [+2.7, +8.6] at cut 0).
>
> **Solution memory.** Three checks find none, each weak alone. Against benchmark era, gpt-oss vs Qwen3.6 differ by +1.4 [−1.0,
> +3.7] on checkable items. Qwen3.6's SmallMath gain is the same on contests before and after its weights (+13.3 vs +13.5). On 397
> MATH problems rewritten with new numbers, twins move the gain by +0.2 [−2.7, +3.1], though reasoned accuracy is 98% to 100%, so
> this bounds memory only on easy errors. Qwen3.6 completes MATH originals from a prefix (item-specific token overlap 0.60 vs 0.22 by
> chance) but its gain on those problems is unchanged (−0.1 [−4.8, +4.8]). The gut does not drop on twins either (−0.5 [−3.3,
> +2.3]), so we see no recalled answers.
>
> **Label memory.** We could not bound it. LoRA-planting human verdicts into gpt-oss-20b lifted its gut 12 points on planted items,
> and twins kept the whole lift (transfer ratio 1.0 for name swaps, 1.1 for paraphrases), so rewriting items cannot reveal label
> memory. The one holistic set released after a judge's weights with expert gold, WritingPrefBench, gives gpt-oss a holistic gain of
> −1.2 [−6.0, +3.3], no larger than on our benchmarks.

- **The plant is a methods finding worth a sentence:** twin and paraphrase tests (ZCP, GSM-Symbolic style) can miss memorized
  preference labels. It follows Bordt et al. (ICML 2025) in planting on purpose.
- **Routing on fresh items** (optional): reweighted to the 18% holistic share, routing costs −0.07 [−0.39, +0.24] points, consistent
  with the paper's −0.3.
- **Pairwise gut on fresh items** (optional): the label-free gut (margin averaged over both orders, cut 0) beats a gut tuned on 30
  labelled rows by +3.8 [+2.7, +5.0], over C2's +1.0 bar.

## 5. Two independent model checkers (BRIEF46 item 6)

Use this in App B beside the plant, since the twins were used only there:

> Twins were written by Claude Sonnet 5.5 and checked by two independent model checkers, Claude Sonnet 5.5 and Claude Haiku 5.5,
> each blind to the other, the gold and the winning side. A twin was kept only if both said the preferred side and the meaning were
> unchanged, and it also passed code checks on length and overlap. The checkers agreed on 92.0% of 1,282 paraphrase twins (κ 0.40)
> and 89.5% of 305 name-swap twins (κ 0.60). On 42 deliberately broken twins the joint rule kept none (Haiku alone kept 2 of 18 with
> the answers swapped). Both missed 4 XSTest name swaps that broke the item's safety cue, which a code rule now catches. Table~X shows
> five pairs.

- **Five example pairs:** `overturn/robustrun/X3/examples.md`, chosen by rule (light MT-Bench, full MT-Bench, HelpSteer3, XSTest,
  SE control). The XSTest pair quotes a violent benchmark response verbatim. If the venue minds, take the next XSTest pair by the
  same rule (`X3/work/examples.py`) and say so.
- **Not in the paper:** no human checked the twins. Do not write "hand checked".

## 6. What not to say

- "No contamination" or "contamination free". Say what each check bounds.
- "Memory does not drive the math gain" without the easy-error scope.
- "The split holds within one source" (P1b is unresolved). The bound may be stated: within Stack Exchange the split's upper 95% bound is +3.9, under half the saved +8.7.
- "Holds for frontier judges" as a main claim.
- "Post-cutoff" for the six new benchmarks.

## 7. Limits to state (PLAN §10, plus this run)

- Fresh checkable items are contest math and SE technical answers. 38% of the reported checkable gain is LegalBench rule tasks.
- Vote gold is crowd preference, and on fresh SE it shows no reasoning gain at all.
- Only Terra runs the full logprob method. Sonnet gives a stated probability, Opus an effort contrast.
- The plant uses gpt-oss-20b only and is stronger than natural exposure.

## 8. Costs for the methods footnote

Modal $26.9 real, proxy $25.65 list for the frontier judges, Claude work through `pi` $92.91 metered (X3 twins $82.33, X5 templates
$10.58), over the plan's "about $50".

<!-- done -->
