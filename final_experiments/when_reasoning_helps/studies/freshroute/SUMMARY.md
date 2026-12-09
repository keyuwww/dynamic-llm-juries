# SUMMARY: BRIEF43, fresh routing and Jev in the Gut Check

Nov 29, 2026. Team FR, $0. Both audits: grade A.

**Answer:** routing each question by Claude's labels fails on fresh data, and Jev is a cheaper copy of our gut, not a better read.

## Track R: fresh mixed benchmarks (pre-registered)

- **Accuracy:** HOLISTIC to the tuned gut, the rest to reasoning: +0.06 [−1.07, +1.18] vs always reasoning (1,770 rows). Bar A needs a lower bound of at least −1.0, so it is unresolved under every seed.
- **Savings:** 27.9% of reasoning tokens, beating random at matched savings (+0.89 [+0.12, +1.67]). Under BRIEF33's 30% floor this fails.
- **Labels sort correctly:** reasoning adds −0.19 points on HOLISTIC items vs +12.69 on the rest. κ = 0.875.
- **Nothing over metadata:** benchmark classes save 31.1%, Claude beats them by +0.51 [−0.40, +1.47]. 82.5% of Claude's savings are SciArena, already routed by metadata.
- **Caveats:** judges split (oss20 +1.25, oss120 −1.25). All 10 labellers saw the protocol's metadata classes.

What it means: a per-question label adds nothing over metadata here. Bar A needs a larger fresh set, not a new rule.

## Track J: Jev on BFF (exploratory, seen data)

Keyu's Jev runs, 399 test answers.

- **Gut, not reasoning:** AUROC 0.844 vs our gut 0.841 without the reference, 0.984 vs 0.975 with it.
- **No reference:** 75.4% vs gut 80.2% and reasoning 82.8% (Jev − reasoning −7.3 [−12.3, −2.7]). The gut gap is mostly calibration: −2.1 [−4.8, +0.6] with matched cut-offs. Weak computational accuracy (68.9%) is over-acceptance.
- **Reference effect:** +19.6 points for Jev, +14.9 gut, +8.9 reasoning.
- **Routing:** Jev on conceptual items saves 18%, fails the bar. Jev with the reference everywhere: 95.0%, +3.3 [+1.4, +5.1] vs always reasoning, tied with our gut, at $0.027 vs $0.49 and p50 0.21 s.

What it means: with an expert reference any fast read suffices, and Jev is about 6 times cheaper than our gut. Without one, Jev does not earn a place. Next: `J/code/run_jev_fresh.py` on 1,380 Track R items once a TypeSafe key exists (under $0.10).

<!-- done -->
