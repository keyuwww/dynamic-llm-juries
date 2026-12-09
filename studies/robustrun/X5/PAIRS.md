# X5 pairs: Nemotron 3 Nano responses and correct/wrong pairs

Nov 30, 2026. Agent X5G, team RB. **Spent:** Modal about $4.4 real (H200, `juries-serve::nemo3`), ledger RBX5G $5.66 of $6. No judge
reads, no Claude calls.

**TLDR:** `X5/x5_pairs.parquet` holds **1,588 test pairs on 397 MATH problems** (2 same-model correct/wrong pairs per problem per arm,
794 original and 794 twin) plus **52 cal pairs on 13 problems**. That is 3 problems (12 pairs) short of the plan's 400 (1,600): every one
of the 1,103 X5T problems was sampled, and only 410 gave pairs in both arms. The generator ran with thinking **off**. With thinking on
it got 95% of pilot samples right and produced no wrong answers, so no pairs. Gold is the code answer, read by two independent parsers
that agree on all 3,005 selected answers where both parse. The X5T test list did not survive intact: 152 of its 400 problems yield, and
the other 245 come from the reserve by the rank walk X5T set up. So the test set has 74 saved PPE/ProcessBench problems and 78 MATH-500
problems, not 174 and 222.

## Files

| file | what |
|---|---|
| `X5/x5_pairs.parquet` | 1,640 rows (1,588 test, 52 cal), kit-ready (`format`, `question`, `response_a`, `response_b`, `gold`), sha256 `f6a2878e5441cd0fa3d8d9b37d1905bc5196f7e97fcf043280fb0688794c37bf` |
| `X5/work/gen/gen.py` | generator client: 8 samples per problem per arm, team RBX5G, detached with a lock |
| `X5/work/gen/grade.py` | visible text, answer parsers A and B, grading |
| `X5/work/gen/build_pairs.py` | eligibility, yield, pair choice, A/B, rank walk, cal. Deterministic (sha256 orders only); two reruns give the same bytes |
| `X5/work/gen/samples_nothink.parquet` | all 17,648 graded samples (label, both parses, eligibility) |
| `X5/work/gen/yield_nothink.parquet` | per problem: counts by arm, yield, rank, role |
| `X5/work/gen/stats.py`, `stats.json`, `pilot_summary.json`, `build_log_nothink.json` | every number below |
| `X5/work/gen/*.index.json`, `*.jsonl`, `*.log` | prompt to cache key maps, per-chunk tokens, run logs |

Every raw output is in `cache/tinker/<key>.json`, keyed by model, rendered prompt and sampling params, so a rerun costs $0.

**Columns:** the SmallMath layout (`X2/sm_items.parquet`) plus X5 fields. `gold` = 1 means the correct response is A (`gold_ab` spells
it out). `qcluster` is `X5:<x5_id>`, shared by both arms and all 4 pairs of a problem, so the bootstrap resamples problems. `arm` is
`orig` or `twin`, `pair_k` 1 or 2. `good`, `bad`, `gold_answer`, `ans_good` and `ans_bad` are for scoring only and must never reach a judge
prompt. `shared` says whether the two pairs of a problem arm reuse a response (below). `pilot` is set on the 52 cal rows.

## Generator

- **Model:** `nvidia/NVIDIA-Nemotron-3-Nano-30B-A3B-BF16` on `juries-serve::nemo3` (BF16, H200). It is not a judge in X5 (oss20,
  oss120, q36) and is from a different family than all three.
- **Prompt:** the model's chat template, user turn `Solve the following math problem. Put your final answer in \boxed{}.` plus the
  problem (the INF smoke's ask), `enable_thinking=False`.
- **Sampling:** T 1.0, top_p 1.0 (model card defaults), n 8, seed 46, max 6,144 tokens. Both arms use the same settings and fresh
  samples.
- **What the judge sees:** `question` is the problem or twin text alone, without the ask. Responses are the visible text with the
  end token removed.

### Pilot: thinking on or off

60 problems (the 30 cal and the 30 last-ranked reserve), both arms, 8 samples each, before any choice:

| mode | samples | correct | wrong | unparsed or hedged | truncated | mean output tokens | problems with pairs in both arms |
|---|---:|---:|---:|---:|---:|---:|---:|
| thinking off | 960 | 658 | 244 | 58 | 0 | 466 | 26 |
| thinking on | 960 | 915 | **0** | 45 | 61 | 3,753 | **0** |

Thinking on never produced a parsed wrong answer, so it cannot make a pair, and it costs 8 times the tokens. Thinking off was used for
everything.

## Rules (frozen in `build_pairs.py` before any judge read)

1. **Eligible response:** finished normally; visible text over 100 and under 5,000 characters; no think tags or special tokens; a last
   `\boxed{}` that parser A reads as an exact number, with parser B agreeing wherever it parses; no second box with a different number.
   **Correct** = equals the code answer exactly. **Wrong** = any other number, except 100 times or one hundredth of the answer (percent
   ambiguity, 1 case, dropped).
2. **Problem arm yields** when its 8 samples give two distinct correct/wrong pairs: at least 1 eligible correct, 1 eligible wrong and 3
   eligible in all. **A problem yields** only if both arms do, so the two arms always cover the same problems.
3. **Pairs:** correct and wrong samples each in sha256 order. With 2 or more of each, the pairs are disjoint. With only one correct (or
   one wrong), both pairs reuse it.
4. **A/B:** in each problem arm, pair 1 puts the correct side at A by a hash bit and pair 2 the opposite. Every arm is exactly 50% A.
5. **Test:** the first 400 yielding problems in X5T rank order over roles `test` and `reserve` (the walk TEMPLATES.md proposed). The
   walk ran out at rank 1,103 with 397.
6. **Cal:** the yielding X5T cal problems, topped up to 30 from yielding reserve problems the walk did not reach. None were left, so cal
   is 13 problems.

**Two filters were added after reading graded samples, before any judge read** (both in DEVIATIONS.md):

- **Bare answers out (under 100 characters):** in the first 680 problems, responses of 50 characters or fewer (just `\boxed{}`) were
  73% wrong (85 of 116) against 28% overall. Kept, they gave 85 pairs whose wrong side alone showed no work, a cue unrelated to memory.
- **Hedges out:** a response that boxes two different numbers ("$-0.50$ ... or the magnitude $0.50$"; "32, or $-32$ if no positivity
  is assumed") was graded by its last box, which is not its answer. 144 samples dropped.

**One problem excluded by hand:** `x5_ffdbd6ba4e` asks by how much an area "changes". MATH's gold is the magnitude (3600), and the
responses graded wrong box $-3600$ while saying "the area decreases by 3,600". Found by reading all 15 problems whose wrong answers were
the negated gold. The other 14 were real errors.

## Flow

| step | count |
|---|---:|
| problems sampled (all X5T problems, both arms, 8 each) | 1,103 (17,648 samples) |
| eligible samples | 16,180 (11,905 correct and 4,566 wrong of all graded; dropped: 1,031 unparsed, 291 by length or truncation, 144 hedged, 2 other) |
| problem arms that yield | orig 556, twin 571 |
| problems that yield in both arms | 410 (1 more excluded by hand) |
| test / cal | 397 / 13 |

- **Unparsed** answers are mostly not numbers: radicals, "no solution", "infinitely many", expressions with factorials. A wrong answer
  must carry a parsed final answer (B2's rule), so these never enter a pair.
- **Yield by level:** L3 87 of 339 (26%), L4 134 of 353 (38%), L5 189 of 411 (46%). The easy problems are the ones Nemotron gets 8 of 8
  right.

## The set

| | L3 | L4 | L5 | all |
|---|---:|---:|---:|---:|
| test problems | 85 | 128 | 184 | **397** |
| from the X5T test list | | | | 152 |
| saved PPE or ProcessBench (tier 1) | 8 | 6 | 60 | 74 |
| MATH-500, not saved (tier 2) | 15 | 29 | 28 | 72 |
| other MATH test (tier 3) | 62 | 93 | 96 | 251 |

- **Subjects (test):** number theory 93, algebra 88, intermediate algebra 76, counting and probability 51, prealgebra 48, precalculus
  22, geometry 19.
- **Pairs:** 794 per arm in test, 26 per arm in cal, 2 per problem arm throughout.
- **Shared responses:** 257 of 794 test problem arms (32%) reuse one response across their two pairs: 190 reuse the single wrong
  sample and 67 the single correct one. By arm, orig 121 and twin 136.
- **Sizes:** median question 161 characters, median pair 2,434, longest response 4,888.
- **Length baseline:** the correct side is the longer one in 43.8% of orig and 48.6% of twin test pairs.

## Checks

| check | result |
|---|---|
| gold: correct side equals the code answer, wrong side does not | 1,640 of 1,640 |
| parser B agrees with parser A on selected answers | 3,005 of 3,005 where B parses (B parses 3,005 of 3,012) |
| parser agreement on all samples where both parse | 16,591 of 16,592 |
| question text equals the arm's problem or twin | 1,640 of 1,640 |
| `response_a` is the correct side iff `gold` = 1 | 1,640 of 1,640 |
| leaks in responses: special tokens, think tags, vendor or model names | 0, 0, 0 |
| identical correct and wrong text | 0 |
| kit renders the items (`K.prompt`, gut and reasoned) | all 1,640 on oss20 and q36 (oss120 shares oss20's template), no error |
| rerun of `build_pairs.py` | same sha256 |

## Descriptives (generator, not judges)

- **Twins are a little harder for Nemotron.** Accuracy, twin minus original, per problem: −2.4 points [−3.7, −1.2] over all 1,103
  problems and −2.9 [−5.1, −0.7] on the 397 test problems (95% problem bootstrap). By tier: saved −2.6 [−5.7, +0.5], MATH-500 −0.8
  [−3.8, +1.9], other −2.9 [−4.5, −1.4]. The drop is no larger on the problems we report, so it reads as difficulty, not recall. This is
  the PLAN §10 point that twins change difficulty, and it is why gut and reasoned accuracy must be reported by arm.
- **No echo of the original answer.** Wrong twin answers equal the original's answer in 71 of 2,383 (3.0%). The control, wrong original
  answers equal to the twin's answer, is 80 of 2,183 (3.7%).

## For FRZB

- **Cal:** 13 problems, 26 rows per arm, 52 pooled. Fit one tuned-gut threshold per judge on both arms pooled. A threshold per arm would
  absorb a gut drop on twins, which is part of what X5 measures, and 26 rows is under the 30-row rule.
- **Clusters:** resample `qcluster` (problem), which carries both arms and the shared responses.
- **Sensitivity rows worth freezing:** tiers 1 and 2 only (146 problems); problem arms without a shared response; L5 only.
- **X1:** PLAN says 400 originals and 400 twins. The 397 test problems here are the natural set. `diff_in_prefix60` is in
  `x5_items.parquet`.
- **Power:** PLAN's SE of 1.3 to 1.5 assumed 400 problems. At 397 it rises by under 0.5%.

## Costs

| item | amount | how |
|---|---:|---|
| Modal, `juries-serve` H200 | about $4.4 real | `modal billing report`: $2.92 for the 08:00 hour (pilot and most of main1); about $1.5 for 09:00 from 18 minutes of container time at that hour's rate (the hour was not closed when this was written) |
| of which the thinking-on pilot | about $1.2 | 15 of about 54 container minutes |
| modalj ledger RBX5G | $5.66 of $6 | pilot off $0.22, pilot on $1.79, main1 $2.17, main2 $1.49 |
| output tokens | 11.4M | 0.45M + 3.6M pilot, 4.3M + 3.0M main |

PLAN had $4.21 for the generator on Tinker.

## Deviations

- **Thinking off** (the plan does not say). Chosen on the pilot above.
- **Shared responses** when a problem arm has a single correct or single wrong sample. The plan's 8 samples and 2 pairs per problem
  arm hold. Disjoint pairs need 2 of each, which gave pairs in both arms for only 25% of pilot problems.
- **Rank walk** over the whole reserve. The test set is 61% reserve problems, and only 152 of X5T's 400 test problems remain.
- **397 problems, not 400,** and 13 cal problems, not 30. More samples per problem would have reached 400. That changes the plan's 8
  samples, and the RBX5G ledger has $0.34 left, so I stopped.
- **Bare-answer and hedge filters, and one gold-convention exclusion,** as above.

<!-- done -->
