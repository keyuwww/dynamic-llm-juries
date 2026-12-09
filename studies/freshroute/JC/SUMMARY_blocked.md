# SUMMARY: Jev as the question classifier (BRIEF45)

Nov 30, 2026. Agent JSUM, $0.

**No result yet.** The run is blocked by the OpenRouter key's own $10.00 lifetime limit (rechecked today: $10.005 used, $0 left). We
used $0.116. Raise the limit to $11 and run `JC/run_work/resume.sh`. Finishing costs about $0.33.

**The idea:** Jev reads the question only and says whether an answer can be checked by working it out. Judgment calls go to the cheap
tuned gut, the rest to reasoning. A Claude-grade Jev makes routing label-free and the savings real.

**What works:**
- **Protocol:** frozen and red-teamed before any Jev call. Audit grade A.
- **Pilot:** 40 of 40 for both classifiers, valid probabilities, not one class everywhere.
- **Cost:** $0.042 per 1M input tokens, 0.14 s per call, about $0.03 per 1,000 calls.
- **Coverage:** Choice labels for 3,778 of 7,908 questions, Noul for 40.

**What to expect:** Claude's labels set the ceiling. On checkroute they beat random routing by only +0.29 [+0.09, +0.49] points at 13%
savings, and do not beat matched metadata or question length. Jev must keep about half of Claude's signal to pass. The red team bets
Jev routes like question length.

**Caveats:** Jev ran as the OpenRouter snapshot `typesafe/jev-1.13-20260917`, not `jev-1.13.0` direct. Whether Jev saw our 20 public
benchmarks is unknown, so any positive result is an upper bound.

Credit: Keyu's Jev client and runs. BRIEF43 Track J stays a side note: "Jev as a judge, not the design".

<!-- done -->
