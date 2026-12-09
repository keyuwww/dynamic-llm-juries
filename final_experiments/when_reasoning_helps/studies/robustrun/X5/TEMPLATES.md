# X5 templates: 400 MATH test problems with code-verified twins

Nov 30, 2026. Agent X5T, team RB. $10.58 of Claude work at catalog list (Sonnet 5.5 through `pi -p`), $0 Modal, no judge reads.

**TLDR:** 1,103 MATH test problems (L3 to L5, numeric answers) have a parametrized template and one twin whose answer code computed and
a fresh blind Claude solve matched. By the frozen rank rule the first 400 are `test`, the next 30 `cal`, and 673 are `reserve`. Every
kept template reproduces its original text and answer and its stored twin in a fresh process (1,103 of 1,103). The 400 test problems
are 99 L3, 100 L4 and 201 L5. 174 are in our saved PPE or ProcessBench math items and 222 are in MATH-500.

## Files

- **`X5/x5_items.jsonl`** and **`x5_items.parquet`:** one row per kept problem. Key columns: `x5_id`, `rank`, `role` (test, cal,
  reserve), `math_id`, `subject`, `level`, `tier`, `in_saved`, `in_m500`, `problem`, `answer`, `value` (exact), `twin`, `twin_value`
  (exact, from code), `template`, `orig_params`, `twin_params`, `code` (the self-contained template block), `solver_raw`,
  `first_diff_frac`, `diff_in_prefix60`, `changed_slots`, `n_slots`, `answer_digit_delta`.
- **`X5/templates_kept.py`:** all kept blocks in rank order. `load()` runs each in its own namespace and returns `template`, `orig`,
  `sample`, `solve` per problem (blocks reuse helper names across batches, so do not exec them into one namespace).
- **`X5/work/`:** `pool.py` (candidate pool), `prompt_write.md` and `write.py` (templates), `check.py` (code checks), `structgate.py`,
  `solve.py` (blind solve), `finalize.py` (gates, ranking, files), `verify_kept.py` (fresh-process recheck). Every model output is in
  `work/cache/`, token use in `work/usage.jsonl`, per-candidate fates in `work/all_candidates.jsonl`, counts in `final_stats.json`.

## How the items were built

1. **Pool:** MATH test (EleutherAI `hendrycks_math`, 5,000), Level 3 to 5, last `\boxed{}` parses to a rational number, no `[asy]`
   figure, deduplicated: 2,682 eligible. Candidates are every tier 1 problem (in our saved PPE or ProcessBench math items, 206), every
   tier 2 problem (MATH-500, 247), then tier 3 in hash order, to 1,300 (`pool_stats.txt`).
2. **Templates:** Sonnet 5.5 (thinking medium, no tools) wrote a GSM-Symbolic style template, a sampler and an exact `solve` for 25
   problems per call (`prompt_write.md`), with one repair round for blocks that failed the code checks. 52 batches.
3. **Code checks** (`check.py`, run in a sandboxed subprocess): `render(ORIG)` equals the original text; `solve(ORIG)` equals the
   MATH answer exactly; a twin drawn from a per-problem seed renders differently, keeps the answer kind (integer or not, and sign),
   changes the answer, has no awkward rendering (`1x`, `+ -`, `x^1`, `+ 0`), and solves deterministically.
4. **Structural gate** (`structgate.py`): same word and LaTeX skeleton length, at most 6 word tokens changed. Catches rewritten
   conditions.
5. **Not verbatim in MATH:** the twin text is not a MATH train or test problem.
6. **Blind solve:** a fresh Sonnet 5.5 call (thinking high, no tools, no code, no answers), 10 problems per call, twins shuffled with
   100 originals under neutral ids. A twin is kept only if the solver's answer equals the code answer.
7. **Answer size gate** (added this session, before any read): a twin is dropped if its answer's digit count moves by 3 or more
   (integers) or by 4 or more in numerator plus denominator (fractions). Twins such as "least multiple of 43 written with digits 0
   and 2" (2,202,202, against 2,220) passed every other check but change the arithmetic.
8. **Rank:** tier, then hash. First 400 `test`, next 30 `cal`, rest `reserve`.

## Flow

| stage | in | out | dropped |
|---|---:|---:|---|
| written | 1,300 | 1,180 code ok | 93 skipped by the writer (no free quantity, for example "answer is always 0"), 27 failed after repair |
| structural gate | 1,180 | 1,140 | 40 |
| not in MATH | 1,140 | 1,137 | 3 twins equal another MATH problem |
| blind solve agrees | 1,137 | 1,120 | 17 disagree (3 of them a missing or unparsed answer) |
| answer size | 1,120 | 1,103 | 17 |

- **Solver control:** on 100 originals the blind solver matched the MATH answer 97 times. So most of the 17 solve drops are likely
  solver errors (algebra/572 was missed on both the original and the twin), and the gate drops either way.
- **Writer repair:** 62 of the 400 test templates passed on the repair round.
- **By level,** kept share of candidates: L3 339 of 387, L4 353 of 412, L5 411 of 501.

## The 400 test problems

| subject | L3 | L4 | L5 | all |
|---|---:|---:|---:|---:|
| algebra | 29 | 31 | 64 | 124 |
| counting and probability | 6 | 12 | 19 | 37 |
| geometry | 5 | 5 | 10 | 20 |
| intermediate algebra | 18 | 15 | 31 | 64 |
| number theory | 14 | 20 | 33 | 67 |
| prealgebra | 22 | 12 | 37 | 71 |
| precalculus | 5 | 5 | 7 | 17 |
| **all** | **99** | **100** | **201** | **400** |

- **Tiers:** 174 saved items, 206 more in MATH-500, 20 from the rest. The L5 tilt comes from ranking saved and MATH-500 problems first.
  The plan fixes no level shares.
- **Answers:** 81% integers. Answer kind and sign are kept on every twin. Digit count unchanged on 250, within one digit on 378.
- **Changed quantities:** 82 problems have one parameter; of the 318 with two or more, 33 changed only one.
- **Prefix:** 306 of 400 twins (76.5%) differ from the original within the first 60% of the text (median first difference at 36%).

## Examples (test)

| x5_id | original | answer | twin | twin answer |
|---|---|---|---|---|
| `x5_80ccaf6b9d` (algebra, L3) | $\lceil(7/4)^2\rceil^2$ | 16 | $\lceil(14/5)^2\rceil^2$ | 64 |
| `x5_8e1cd89e7b` (int. algebra, L4) | quadratic $p$ with $p(1)=1, p(2)=3, p(3)=2$; the non-integer solution of $p(p(x))=x$ | 8/3 | same with $p(5)=5, p(1)=3, p(3)=1$ | 5/3 |
| `x5_d04b801305` (counting, L3) | two different numbers from $\{1,2,3,4\}$, probability the product is even | 5/6 | same from $\{1,\dots,5\}$ | 7/10 |
| `x5_b634e375ec` (number theory, L3) | two integers under 100 with remainders 3, 1, 1 mod 4, 3, 5; their sum | 122 | remainders 2, 1, 2 mod 5, 4, 3 | 94 |
| `x5_6e08c9e397` (prealgebra, L5) | isosceles right triangle, altitude to the hypotenuse, $DC = 5$; area | 25 | $DC = 13$ | 169 |

I checked these five twin answers by hand.

## For the next stages

- **X5G pair yield:** each problem needs at least 2 correct and 2 wrong Nemotron samples of 8 in **both** arms. On MATH L3 to L5 a
  30B reasoning model will often get all 8 right, so far fewer than 400 problems may yield pairs. The 673 reserve problems are ranked
  for that case. Whether to walk down the ranks until 400 problems yield pairs in both arms (this selects on difficulty in both arms
  together) is a rule FRZ should freeze before the generator runs.
- **X1 prefix probe:** 94 test twins match their original over the whole 60% prefix, so a prefix completion cannot tell them apart.
  Use `diff_in_prefix60` to restrict or stratify the twin side of X1.
- **Twin difficulty:** twins keep the method and answer form, not the exact difficulty. Report gut and reasoned accuracy by arm, as
  PLAN §10 says.
- **Answer convention:** `value` and `twin_value` are exact rationals as strings (`"-92/25"`). Problems that ask for a decimal or
  dollars keep that instruction, so parse responses to a rational before comparing.

## Deviations

- **Answer size gate** added (step 7). 17 twins dropped. Logged in `DEVIATIONS.md`.
- **Gate order:** the structural and not-in-MATH gates now run before the blind solve, so no solve was paid for a twin that was
  already dropped. The kept set is the same either way.
- **Writer and solver** are both Sonnet 5.5, in separate calls. The solver never sees code, answers or the writer's
  output, and the code answer is computed independently of both.

<!-- done -->
