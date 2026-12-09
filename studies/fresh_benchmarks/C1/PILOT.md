# C1 pilot (120 cal items, both judges, all arms; dev only, never scored)

Nov 25, 2026, 01:31 to 01:35. Ledger `GPC1` $0.2055 for both judges. Meter `spend` 69.281 → 69.883 (shared with other teams).
Numbers: `out/results_pilot.json`.

- **Parse gate (≥ 95% per judge × benchmark × arm):** passes on 23 of 24 cells. The miss is oss20 medium on VerifyBench: 28 of 30
  parsed (2 length stops at 4,096). This is the known length-stop arm (oss20 medium), run as the saved protocol byte for byte, so it runs
  unchanged as EVAL §5 allows. Unparsed rows take the kit's forced margin. Also oss20 medium RM-Bench 29 of 30 (one stop without a
  verdict line), FELM 29 of 30. Every low cell, every oss120 cell and every gut cell parse 100%.
- **Tokens (mean output):** oss20 low 114.5, medium 565.1 (0.20); oss120 low 98.7, medium 322.1 (0.31).
- **Cost projection:** main = 6 × pilot ≈ $1.23 ledger, plus 72 duplicate reads and forced margins ≈ $1.25. Total ≈ $1.46 ledger,
  real ≈ $1.46 / 1.65 + 2 × $0.35 ≈ $1.58. Under the $4.00 ledger and $3.00 real caps. No cut needed.
- **Decision:** run the main burst unchanged, both judges.

<!-- done -->
