# SUMMARY: Jev as the question classifier (BRIEF45)

Nov 30, 2026. Agent JSUM3. From `RESULTS.md` with `AUDIT.md` fixes.

**Answer: do not put Jev's label in front of the router.** On checkroute (26,197 test rows) it stays within a point of always reasoning (−0.31 [−0.55, −0.09]), but routes only 9.2% of reasoning tokens, and its edge over random is unresolved (+0.13 [−0.08, +0.32]). Claude's labels clear random (+0.29 [+0.09, +0.49] at 13.2%). Where metadata exists, Jev adds nothing over it at equal savings (−0.08 [−0.28, +0.14]).

**Why:** Jev is cautious. It agrees with Claude on 92% of items (κ 0.67; two Claude labellers reach 0.83). When they differ, Jev mostly withholds HOLISTIC, so fewer questions skip reasoning.

**Lead:** Jev's yes/no score (Noul) ranks questions nearly as Claude labels them (AUROC 0.97). At the dev threshold it saves 33.4% and beats random (+0.86 [+0.51, +1.23]) and question length. It costs −0.96 [−1.49, −0.44], so the 1-point bar is unresolved, and it does not beat matched metadata.

**Fresh (1,770 rows):** routing works (+1.30 [+0.47, +2.13] over random at 19% saved), but the set is small and Jev versus metadata is unresolved.

**Next:** route by metadata where it exists, and test Noul at a lower threshold on new questions.

**Caveats:** results are for jev-1.14.0, not the pinned 1.13.0 (κ 0.91 between them). Jev may have seen these public benchmarks. The full run cost $0.44.

Credit: Keyu's Jev client and runs. BRIEF43 Track J stays a side note: "Jev as a judge, not the design".

<!-- done -->
