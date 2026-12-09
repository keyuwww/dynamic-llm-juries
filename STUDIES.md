# Studies behind the paper and the site

The top level of this folder is the findings site package, in the same layout as my other branches. `studies/` holds the code, protocols,
results, audits, labels and parsed model reads for each study behind §7.1 of the team paper and the site. It is copied as it was run, not
reorganized.

| Folder | What it backs | Start with |
|---|---|---|
| `studies/checkroute/` | The checkability split on the 14 benchmarks, Claude labels and κ, per-question routing vs topic routing | `PROTOCOL.md`, `RESULTS.md`, `AUDIT.md`, `analysis/frozen.py` |
| `studies/gutaxes/` | Difficulty vs checkability (A), the expert answer (B) | `PROTOCOL.md`, `RESULTS.md`, `AUDIT.md`, `code/` |
| `studies/fresh_benchmarks/` | The six new benchmarks and the frontier gpt-5.4-mini check (C3), think-less (C1), pairwise gut (C2) | `C*/CONF.md`, `FINDINGS.md` |
| `studies/freshroute/` | Per-question routing on the new benchmarks (R), Jev as the question classifier (JC) | `R/RESULTS.md`, `JC/RESULTS.md`, `JC/AUDIT.md` |
| `studies/robustrun/` | Memorization and frontier checks: post-training items (X2), frontier judges (X4), math twins (X5), recall (X1), planted memory (X3, stopped by its rule), saved-read audit (X0) | `RESULTS.md`, `AUDIT.md`, `SUMMARY.md`, `freeze/PROTOCOL_A.md`, `PROTOCOL_B.md`, `analyze_a.py`, `analyze_b.py` |
| `studies/page_builders/` | The scripts that turn the study outputs into the site's `results/*.csv` | `build_stage4_gutcheck.py`, `build_stage4_robust.py` |
| `studies/SYNTHESIS.md` | What all of it shows, in one place | |
| `paper_figures/` | Figure 7 of the paper (`fig_gut.pdf`), its code and the recomputes | `figcode/`, `recompute/` |
| `tools/` | The shared model clients the studies import. They read keys from the environment, and no keys are included | |

**Not included:**
- the public SmallMath dataset (download it from Hugging Face);
- three reasoning-trace files over 9 MB;
- bootstrap caches;
- fake-data test runs;
- the raw Stack Exchange API pulls;
- agent logs.

The other raw reasoning traces are in the optional `raw` part. It unzips into the same `studies/` paths.

**Paths:** the study code still uses the paths of the original working folder (`interp_oct17/...`). Reading the code and results needs
nothing more. Rerunning a study means pointing its paths at `studies/<name>/`.
