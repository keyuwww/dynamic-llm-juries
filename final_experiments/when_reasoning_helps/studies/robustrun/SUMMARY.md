# SUMMARY: contamination and frontier judges

Nov 30, 2026. Agent SUM, $0. From `RESULTS.md` and `AUDIT.md`.

**Answer:** no check finds memory behind the checkable gain, and the split survives on math no judge could have seen. It is not shown on fresh Stack Exchange (SE), label memory is untested, and frontier support is thin.

## Memorization
- **Solution memory (checkable side):** three weak nulls. Judge × era difference +1.4 [−1.0, +3.7]. Qwen's SmallMath gain is the same before and after its weights (+13.3 vs +13.5). Math twins move the gain +0.20 [−2.70, +3.06], a weak pass at a 98% reasoned ceiling. Qwen recalls MATH text, with no change in gain.
- **Label memory (holistic side):** untested. A planted label memory survived both twin types (transfer ratio about 1.0), so twins cannot test it. The one clean holistic number: gpt-oss on WritingPrefBench, −1.2 [−6.0, +3.3].

## Fresh items (1,755, first public after every judge's training data)
- **Pooled split holds:** +4.22 [+1.56, +6.66], half the saved +8.7. SmallMath carries it (+13.2). The plan's literal 30-row gut reads FAILS (+2.91 [−2.44, +8.44]).
- **Within SE, unresolved:** votes barely reward reasoning on any SE item (checkable gain +1.57 [−0.27, +3.29]), so the test cannot run.

## Frontier judges
- **Terra and Sonnet hold by the frozen rule,** +3.88 [+0.18, +7.42], but Sonnet's gut gate dropped all 100 SmallMath items. On items both kept, +1.92 [−1.76, +5.55], not shown.
- **Opus, low vs high effort:** +8.61 [+2.22, +15.56]. Effort helps checkable items only.

## What the paper can say
"The split holds on 1,755 items first public after every judge's training data, carried by contest math. No check finds memory behind the checkable gain. Label memory could not be bounded. Frontier judges point the same way, but not clearly."

<!-- done -->
