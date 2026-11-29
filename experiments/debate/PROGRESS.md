# Debate experiment: progress log

Update this after every step. Newest at the top of each section.

## Environment
- **GPU:** this interactive session is SLURM job 11058 on partition `gpu`, an **NVIDIA L4 (23 GB)**, the same GPU type as `sbatch -p gpu`. No A10G seen so far.
- **vLLM:** in a venv at `~/envs/debate-vllm`, so the course env's torch 2.14/cu130 isn't shadowed. It's not `--user`. Run with `~/envs/debate-vllm/bin/python`.
- **Models:** `HF_HOME=~/hf_home` (persistent /shared). Qwen/Qwen3.5-4B, Qwen/Qwen3.5-9B, openai/gpt-oss-20b (`original/` and `metal/` excluded).
- **Team repo:** cloned read-only at `~/experiment/dynamic-llm-juries` (branch `role_conditioned_panel_benchmark`).
- **Packages:** `pip install --user pyarrow` (to read parquet).

## Done
- **Step 0 on BBEH, JudgeBench and RB2 Safety:** `debate_experiment/step0/` (`SUMMARY.md`, `headroom.py`, `followup.py`). Decision: **JudgeBench** is the debate benchmark (see SUMMARY.md).
- **kensho/VERDICTS:** downloaded to `debate_experiment/external/kensho_VERDICTS/`.

## In progress: JudgeBench pilot (`debate_experiment/judgebench/`)
User decisions:
- Exclude LiveCodeBench, leaving 547 pairs and 459 questions.
- One generation setting for solving and judging: Qwen thinking off, gpt-oss reasoning_effort=low, max 2,048 new tokens, a forced final line. Unfinished outputs count as abstentions.
- Solve labels: 4 samples at T=0.7 (vLLM). If vLLM fails, 1 greedy sample. Certified = at least 3 of 4 correct.
- Spot-check 20 pairs to confirm that the gold-preferred response's final answer is objectively correct.
- Rerun round-0 verdicts (greedy) in the same setting on the pilot questions, and compare headroom with the saved verdicts.
- 20-question pilot run interactively, with timing per judge.
- sbatch script for the full 459 questions: **write it, DO NOT submit until the user confirms.**

Steps:
- [ ] vLLM install (running in the venv)
- [x] model downloads: all 3 in `~/hf_home` (40 GB)
- [ ] gpt-oss-20b load test on the L4
- [x] runner `judgebench/run_generate.py`
  - Resumable: appends and fsyncs one line per question (solve) or pair (judge) after each chunk (default 4), and skips finished ones on restart.
  - Per-question seeds come from a stable hash.
- [x] reference check: `judgebench/verify_reference.py`
  - Official keys downloaded to `external/judgebench_sources/` (ScalerLab/JudgeBench, TIGER-Lab/MMLU-Pro, livebench/math and reasoning). All 547 pairs match a key.
  - Spot-check 20/20 OK (`spotcheck_20.md`). Our gold equals JudgeBench's label on 547/547.
  - **Solve labels are graded against the official key** (`answer_key.jsonl`).
  - 31 questions have symbolic LaTeX keys. String matching can't grade them, so they're excluded from certification for now (sympy equivalence is a possible fix).
- [x] pilot questions fixed: `judgebench/pilot_questions.json` (20 questions: 11 mmlu-pro, 5 reasoning, 4 math; 23 pairs; seed 0)
- [ ] pilot: solve and judge × 3 judges, with timings → `judgebench/runs/pilot/`
- [x] analysis script `judgebench/analyze_pilot.py` (writes `runs/<x>/PILOT_REPORT.md`)
- [x] `judgebench/sbatch_full.sh` written. **NOT submitted.**

Commands for the pilot (from ~/experiment, with `HF_HOME=~/hf_home`):
```
PY=~/envs/debate-vllm/bin/python; D=debate_experiment/judgebench
for M in qwen3.5-4b qwen3.5-9b gpt-oss-20b; do for S in solve judge; do
  $PY $D/run_generate.py --model $M --stage $S --questions pilot --out $D/runs/pilot; done; done
python3 $D/analyze_pilot.py --runs $D/runs/pilot
```

## REVISED PLAN (user, 2026-11-15; about 12 h total budget). This supersedes the separate solve and judge full run.
1. **Pilot:** let the current pilot finish (separate solve ×4 and judge stages, 20 questions, 23 pairs).
2. **Full round 0, merged:** one call per (judge, pair). The judge writes its own short solution, then its A/B verdict.
   - 1 greedy sample, T=0, max 2,048 tokens. Qwen thinking off, gpt-oss reasoning low. Unfinished output = abstention.
   - **Certified** = the judge's own answer equals the official key (`answer_key.jsonl`).
   - Save the probability of the judge's answer and of its verdict (token logprobs) for the competence weights.
   - All 547 pairs × 3 judges, checkpointed sbatch job. **The user authorised submitting this after the pilot.**
3. **Gate:** if competence-backed headroom (majority wrong and at least one right judge certified) is **under 5%** after round 0, **STOP and tell the user before any debate.**
4. **Debate:** split items only (judges disagree), 2 rounds, on the same split items for both:
   - evidence debate: the judges see each other's solutions and verdicts, plus the "change only if shown a concrete error" rule;
   - plain debate (B4): see verdicts and rationales, revise.
5. **Scoring from the same transcripts:**
   - D1 = equal-weight final vote.
   - D2 = weighted by logit competence.
   - D3 = weighted by the oracle (certified).
   - Baselines: B1 best single judge, B2 majority, B3 logit-weighted with no debate, B4 plain debate.
   - Report accuracy, κ, accuracy on minority-correct items, tokens, bootstrap CIs, and the flip matrix.
6. **Dropped for now:** H4 and probes, BFF, other benchmarks, the LaTeX math fix, B5.

Debate code is written while the round-0 job runs.

## Status log
- **03:56:** vLLM 0.33.0 installed in the venv (torch 2.14.0+cu130).
  - Required env: `VLLM_USE_FLASHINFER_SAMPLER=0`, and the venv `bin` on PATH. Otherwise the FlashInfer JIT fails with "no ninja". Both are now set in `jb_common.py` and the sbatch scripts.
- **03:56: gpt-oss-20b loads on the L4.** MXFP4 via Marlin, 14.7 GB, KV cache 87k tokens, load 107 s; reasoning=low confirmed. Log: `judgebench/runs/loadtest/gpt-oss-20b.log`.
- **03:57:** pilot started interactively. For each model: solve ×4, judge, solvejudge. Logs in `judgebench/runs/pilot/log_*.txt`.
- **New scripts:** `sbatch_round0.sh` (merged round 0 plus the gate), `debate.py`, `sbatch_debate.sh` (debate; submit only if the gate passes), `score.py` (gate and results; tested on synthetic data). `sbatch_full.sh` is **superseded, don't use it.**

- **04:15, pilot, qwen3.5-4b solve ×4 done:** load 590 s (from /shared NFS plus compile), 259 tok/s at chunk 4.
  - **45% of samples hit the 2,048 cap** (36/80): verbose re-checking, not loops. 50% are abstentions.
  - Per family: mmlu 16/44, reasoning 12/20, math 8/16 truncated.
- **04:29:** the interactive session was near its limit and each stage reloads its model (7–10 min), so the interactive loop was stopped.
  - `run_generate.py` now accepts `--stage solve,judge,solvejudge` (one load per model).
  - **Pilot remainder submitted as batch job 11067** (`sbatch_pilot.sh`, resumable; the 4B judge stage had 16/23 pairs saved).
- **Pending:** look at solvejudge truncation in the pilot. If it's high, raise the 2,048 cap vs time tradeoff with the user before submitting round 0.

- **Previous Claude session ended about 04:50.** Pilot job **11067 COMPLETED** 04:32–05:00 (exit 0), but **qwen3.5-9b failed: CUDA OOM at engine start** (bf16 weights about 18 GB, plus a 4.1 GiB profiling allocation on the 22 GB L4). `analyze_pilot.py` then crashed on the missing 9B data (ZeroDivisionError).

### Pilot summary (20 questions / 23 pairs, L4, cap 2,048)
| model | stage | cut off at 2,048 | no verdict / no answer | accuracy | median tokens | tok/s | load |
|---|---|---|---|---|---|---|---|
| qwen3.5-4b | solve ×4 (T=0.7) | 36/80 (45%) | 40/80 (50%) | 30/80 = 38% vs key | 1,633 | 259 (chunk 4) | 590 s (first, cold compile) |
| qwen3.5-4b | judge | 6/23 (26%) | 6/23 | 13/23 = 57% | 670 | 113 | 268 s |
| qwen3.5-4b | solvejudge v1 | **13/23 (57%)** | 13/23 | verdict 9/23 (9/10 of finished); own answer = key 8/23 | 2,048 | 332 | shared |
| qwen3.5-9b | all | — | — | **not run (OOM)** | — | — | — |
| gpt-oss-20b | solve ×4 | 11/80 (14%) | 12/80 | 33/80 = 41% vs key | 270 | 578 | 113 s |
| gpt-oss-20b | judge | 1/23 (4%) | 1/23 | 11/23 = 48% | 198 | 159 | shared |
| gpt-oss-20b | solvejudge v1 | 2/23 (9%) | 2/23 | verdict 10/23; own answer = key 8/23 | 221 | 168 | shared |

- **Context:** the team's saved verdicts (full reasoning) on these same 23 pairs score 4B 16/23, 9B 18/23, gpt-oss 13/23. The pilot pairs are hard, and n=23 means about ±20 points of noise.
- **gpt-oss near chance is not clearly caused by reasoning=low:** its saved verdict accuracy on these pairs is 57%.

### Changes after the pilot (user's choice, 15:00): written, NOT run
- **solvejudge prompt v2** (`jb_common.SOLVEJUDGE_HEAD_V2`):
  - brief working (about 200 words or less);
  - `MY ANSWER:` once, on its own line, with no re-checking;
  - at most 2 sentences of comparison;
  - a final `VERDICT: A|B` line.
  - v1 is kept. Rows carry `prompt_version`. The parser accepts `VERDICT: X` and `[[X]]`.
- **Forced verdict:** if the output hits the cap, append "Time's up. Give your final verdict now.\nVERDICT:" and read p(A)/p(B) from the next token. Rows get `forced=True`.
  - For gpt-oss cut off inside its analysis channel, the channel is closed first.
  - The own answer is still read from a cut-off output if the `MY ANSWER:` line was completed.
  - `score.py --gate` reports accuracy and the cut-off share separately for forced items.
- **Per-model cap:** `--max-new-tokens`. `sbatch_round0.sh` reads `CAP_4B` / `CAP_9B` / `CAP_OSS` (default 2048).
  - Rule: a model goes to 4,096 only if more than 20% of its items are still cut off.
- **9B OOM fix (untested):** `jb_common.LOW_MEM`: `max_num_batched_tokens=2048`, `max_num_seqs=32`, `gpu_memory_utilization=0.93`. All Qwen models also get `limit_mm_per_prompt` image/video = 0 (text only).
- **`sbatch_retest.sh <models>`:** v2 solvejudge on the 23 pilot pairs → `runs/pilot_v2/`. **Not submitted.**
- The old scratchpad (`/tmp`) is gone; it held synthetic test data only.

## User decisions (about 15:10; **remaining budget 6 h, i.e. until about 21:10 UTC**)
- **Re-test 4B and 9B: submitted as job 11110** (`runs/pilot_v2/`).
- **If the 9B still OOMs:** retry it with `EXTRA="--quantization fp8 --max-model-len 8192"` before going back to the user. `run_generate.py --quantization` was added.
- **If the re-test passes** (9B runs; every model at most 20% cut off, or that model's cap raised to 4,096): **submit round 0 without asking**, then run the gate.
  - **Gate under 5%:** stop and report.
  - **Otherwise:** report the numbers and **wait for the user before the debate.**

### Re-test job 11110 (prompt v2, 23 pilot pairs, cap 2048), 15:18–15:41
| model | cut off → forced | forced without verdict | no own answer | own answer = key | verdict acc (all / not forced) | median tok | tok/s | load |
|---|---|---|---|---|---|---|---|---|
| qwen3.5-4b | 5/23 (22%) | 0 | **12** (7 finished outputs skipped the MY ANSWER line) | 6/23 | 14/23 / 12/18 | 705 | 230 | 370 s |
| qwen3.5-9b | 5/23 (22%) | 0 | 5 (only the forced ones) | 14/23 | 19/23 / 15/18 | 685 | 104 | 334 s |
- **9B now fits in bf16** with `LOW_MEM` (KV cache 42.6k tokens, about 3 concurrent 12k-token requests). FP8 not needed.
- **Rule (>20% cut off → 4096):** both Qwen models get cap 4096. gpt-oss stays at 2048 (9% cut off in the v1 pilot).
- **Fix for the missing MY ANSWER lines:**
  - **Prompt v3** = v2 plus a format reminder at the end of the prompt.
  - **Own-answer follow-up:** if no line is found, a second turn asks "state the answer YOU computed… MY ANSWER:". Marked `own_answer_source=followup`.
  - `score.py --gate` reports certification with follow-up answers and line-only.
  - v3 was not separately re-tested (the follow-up guarantees coverage; the user authorised submitting once the re-test passed).

### Round 0 submitted 15:43 as 3 parallel jobs (one model per node): 11112 = 9B, 11113 = 4B, 11114 = gpt-oss
- Output: `runs/full/<model>__solvejudge.jsonl`; logs `runs/full/slurm-round0-r0-<model>-<jobid>.out`.
- The last job to finish runs the gate (`score.py --gate` → `runs/full/GATE.md`). Otherwise run: `python3 judgebench/score.py --r0 judgebench/runs/full --gate`
- Resubmit: `sbatch -J r0-<model> debate_experiment/judgebench/sbatch_round0.sh <model>` (resumes).

- **15:52, gpt-oss job 11114 crashed** in the own-answer follow-up: its chat template rejects raw `<|channel|>` markers in an assistant message (output cut off inside analysis). Nothing was written.
  - **Fix:** strip special markers before the follow-up turn. Both templates were render-tested on CPU.
  - **Resubmitted as job 11115.**
- **15:55, 9B (job 11112) first chunk:** 32 pairs in 286 s, 1 forced (3%), own answer from the line 30 and from the follow-up 2, verdict acc 22/32, median 266 tokens. **ETA about 80 min** (about 17:10).

### ROUND 0 DONE, 17:16 (all 547 pairs × 3 judges; `runs/full/GATE.md`)
- **Per job:**
  - gpt-oss: 11 min, 320 tok/s, 2.6% forced.
  - 4B: 34 min, 289 tok/s, 8.2% forced.
  - 9B: 90 min, 91 tok/s, 6.0% forced.
- **Accuracy:** 4B 78.1%, 9B 81.0%, gpt-oss 69.7%. B2 majority 80.6% [77.2, 84.1] (κ 0.608). B3 answer-prob weighted 80.4%.
- **Categories:** unanimous ✓ 55.6%, majority ✓ 25.0%, **minority ✓ 11.7% (64)**, tie 0.2%, all ✗ 7.5%.
- **GATE PASSED:** competence-backed headroom **9.9% [7.4, 12.5]** (54 pairs). Line-only certification: 9.5%.
  - Of the 64 minority-correct pairs, a right judge was certified in 54. A wrong judge was certified in 8.
- **Split pairs (to debate):** 202 (36.9%).
- **Certified:** 4B 70%, 9B 74%, gpt-oss 65%. Own answer via follow-up: 10.1%, 5.7%, 1.8%.
- **WAITING for the user's OK before the debate.**

## Next (plan restated by the user, about 17:30 UTC, after a context compaction). NOTHING SUBMITTED YET: wait for the user's go.
**Debate**
- **Items:** the 202 split pairs (judges disagree). Same 3 judges, same pairs for both conditions.
- **Conditions:** D1 evidence debate and B4 plain debate, 2 rounds each.
  - D2 (competence-weighted vote) and D3 (oracle-weighted vote) reuse D1's transcripts with a different final vote. No extra GPU.
- **Debate prompt (evidence):** each judge sees:
  - its own MY ANSWER;
  - the other judges' answers, verdicts and short reasons.
  - It compares its own answer with both responses.
  - It changes its verdict ONLY if shown a concrete error or a calculation it can check, never just because others disagree.
- **Launch:** round 1 as 3 parallel sbatch jobs (one model each: `debate.py --round 1 --model M --r0 runs/full --out runs/debate`), then round 2 the same way.

**Check after round 1, before submitting round 2**
- Share of verdicts that didn't parse.
- Share cut off.
- Number of verdict changes.
- Read 5 transcripts.
- If something looks broken, fix it and tell the user. Otherwise submit round 2 without waiting.

**CPU work in the meantime**
- Oracle-weighted vote with no debate (B3o): weights from whether each judge solved the question (certified).

**Final report**
- Accuracy on all 547 pairs and on the 64 minority-correct pairs. Non-split pairs keep their round-0 verdicts.
- Verdict changes, wrong→right and right→wrong, split by whether the judge that changed had solved the question (certified).
- Paired significance against majority vote (B2): McNemar's test or a paired bootstrap.
- Headroom both ways: 9.5% counting only MY ANSWER lines, 9.9% including answers from the follow-up.
- Then the deliverables: README, results table, flip matrix, half-page H1–H3 summary.

**Budget:** until about 21:10 UTC (6 h from 15:10). Debate is estimated at about 1 h of GPU (rounds as 3 parallel jobs) plus scoring.

## Status (new session, 2026-11-15 19:55 UTC onward). **Budget: until about 01:00 UTC** (user, 20:00: about 5 h; run the full plan, keep the leftover as a buffer for re-runs, no new experiments)
- 19:55 `squeue`: only the Jupyter session (11129). No experiment jobs.
- **Debate prompt fixed to match "Next"** (`judgebench/debate.py`; backup in the session scratchpad):
  - The evidence prompt now shows `[Your answer]` and each other judge's `[answer]`, solution, verdict and `[short reason]` (the text after MY ANSWER).
  - It also tells the judge to "First compare YOUR answer with the final answers of BOTH responses".
  - Follow-up answers are included through `own_answer`.
  - Rendered on CPU for one split pair. OK (about 6.7k chars). gpt-oss's "solution" is mostly just its MY ANSWER line, because its working is in the hidden analysis channel.
- **`score.py` additions:**
  - Exact McNemar test (every condition vs B2, plus the earlier pairs).
  - Verdict-change table per step (r0→r1, r1→r2, r0→final), with wrong→right and right→wrong each split by whether the changing judge solved the question.
- **B3o oracle-weighted vote, no debate (CPU, done):** 89.0% [86.2, 91.6] vs B2 80.6%. On the 64 minority-correct pairs: 71.9%. McNemar 46/0, p=3e-14.
- **Round 1 submitted at 19:57** with `judgebench/sbatch_debate_round.sh <round> <model> [cond]`:
  - 11133 = 9B evidence, 11134 = 9B plain, 11135 = 4B evidence, 11136 = 4B plain, 11137 = gpt-oss (both conditions).
  - Output: `runs/debate/<cond>_r1__<model>.jsonl`; logs `runs/debate/slurm-d1-*.out`.
- **Next:** round-1 check (unparsed %, cut-off %, verdict changes, read 5 transcripts), then round 2 with the same 5 jobs (`d2-...`), then `python3 judgebench/score.py --r0 judgebench/runs/full --debate judgebench/runs/debate`.
- **20:05: round-1 fix (prompt/settings, not the plan):**
  - First 16 rows of the 9B evidence job: **5/16 cut off at 768 tokens** (the 9B re-solves at length and ignores "150 words"). Cut-off messages kept their old verdict, so any change was lost.
  - gpt-oss: 8/16 changes, 7 of them wrong→right (looks healthy).
  - Fix, the same for all models and both conditions:
    - `MAX_DEBATE_TOKENS` 768 → 1536;
    - messages still cut off get a forced verdict, as in round 0 (`force_verdicts`, flagged `forced`).
  - Cancelled 11133–11137; partial outputs moved (not deleted) to `runs/debate/aborted_r1_cap768/`.
  - **Round 1 resubmitted at 20:07:** 11142 = 9B evidence, 11143 = 9B plain, 11144 = 4B evidence, 11145 = 4B plain, 11146 = gpt-oss.
- **20:14: second small fix.** In 4 of its first 80 evidence messages, gpt-oss finished but wrote the option letter (`[[H]]`, `CCCCC`) instead of A/B.
  - **Fix:** a finished message with no A/B verdict now also gets a forced verdict. The stop token is dropped first; the row is flagged `unparsed_finished`.
  - gpt-oss job 11146 cancelled; its rows moved to `runs/debate/aborted_r1_oss_noforce_unparsed/`.
  - **gpt-oss round 1 resubmitted as job 11149.**
  - The Qwen jobs (11142–11145) were started before this fix. Their unparsed-but-finished share will be checked at the end; it was 0 so far.
  - Round-1 check script: `judgebench/check_round.py --round 1 --show 5`.
- **20:30: round-1 check** (`check_round.py --round 1`; the 9B was still finishing):
  - Overall: unparsed 2.1%, cut off 6.1% (all forced), still no verdict 0.7%.
  - Verdict changes are frequent: gpt-oss 52% evidence / 70% plain; Qwen 23–30%.
  - 5 transcripts read: sensible, nothing broken.
  - Minor issues:
    - The 9B once treated "[Your earlier solution]" as the system's view rather than its own.
    - 5 finished-but-unparsed Qwen rows kept their old verdict (jobs started before the forcing fix).
  - **Round 2 auto-submits when all 6 round-1 files have 202 rows** (background waiter; same 5-job split, names `d2-*`).
- **20:40: round 1 complete** (6 × 202 rows; still no verdict 0.7%). **Round 2 submitted:** 11154 = 9B evidence, 11155 = 9B plain, 11156 = 4B evidence, 11157 = 4B plain, 11158 = gpt-oss.
- **Interim score after round 1** (scored from a copy of the r1 files; not final):
  - B2 80.6%.
  - B4 plain 82.6% (+2.0, McNemar p=0.10).
  - **D1 evidence 83.0% (+2.4 [+0.4, +4.4], p=0.03).**
  - D2 81.5%. D3 82.4%. B3o oracle, no debate: 89.0%.
  - Minority-correct pairs (64): D1 34.4%, B4 37.5%, B1 37.5%, B3o 71.9%.
  - Evidence round 1 changes: 134 wrong→right (18 by judges who solved the question, 116 by judges who didn't) and **70 right→wrong (61 by judges who solved it)**. The "change only on a concrete error" rule is not protecting solved judges.
- **User (about 20:50):** don't change round 2.
  - **Answer-locked variant** (CPU re-scoring, labelled as designed after seeing round-1 results; in `score.py`): reject a verdict change if the judge's round-0 MY ANSWER equals the answer of the response it originally picked. Report rounds 1 and 2, losses avoided and gains lost.
  - **Round 1 result:** locks 83% of split judge-pairs (their round-0 verdicts are right only 59% of the time).
    - D1: 83.0 → 82.1 (blocks 59 right→wrong, but also 102 wrong→right).
    - B4: 82.6 → 81.2 (blocks 80 vs 126).
    - Minority-correct: D1 34.4 → 15.6.
  - **It does not help**, so no real locked condition is proposed. (The user asked for a time estimate only if it clearly helps, and said not to submit without confirmation.)
- **User (about 20:55):** drop answer-locked (removed from `score.py`; round-1 numbers above). **No more post-hoc variants after this.** Final scoring adds:
  - **Paired tests:** D1 and B4 (unlocked) vs B2, B1 (= Qwen 9B alone) and B3; Δ, bootstrap CI and exact McNemar p.
    - Round 1: D1−B2 +2.4 (p=0.03), D1−B1 +2.0 (p=0.15), D1−B3 +2.6 (p=0.04); B4−B2 +2.0 (p=0.10), B4−B1 +1.6 (p=0.27), B4−B3 +2.2 (p=0.08).
  - **Oracle gate** (upper bound, uses the key): block right→wrong changes by solved judges.
    - Round 1: D1 83.0 → 86.5 (+5.9 vs B2, p=4e-9; minority-correct 34.4 → 51.6). B4 82.6 → 85.6.
  - **Round 1 vs round 2** table: accuracy, McNemar r2 vs r1, minority-correct, r1→r2 changes, agreement, mean judge accuracy.
- **21:14: round 2 done and scored → `judgebench/runs/debate/RESULTS.md`** (checks in `CHECK_r1.md` and `CHECK_r2.md`; round 2: still no verdict 0.0%, cut off 5.0% (all forced); 3 transcripts read, sensible).
  - **Final (after r2):** B2 80.6, B1 (9B) 81.0, B3 80.4, B4 82.1, **D1 81.9**, D2 81.4, D3 81.7, B3o 89.0.
  - **D1 vs B2: 23 pairs fixed, 16 broken, +1.3 [−0.9, +3.5], McNemar p=0.337.** D1 vs B1 p=0.56, D1 vs B3 p=0.29. B4 vs B2: 22/14, p=0.24.
  - **Round 2 slightly worse than round 1:** D1 83.0 → 81.9 (5 fixed / 11 broken, p=0.21); B4 82.6 → 82.1.
    - Judge agreement rises (evidence 0.70 → 0.79), but accuracy barely moves: more consensus, not more correctness.
  - **Oracle gate after r2:** D1 85.2 (+4.6 vs B2, p=2e-6); B4 85.2.
  - Minority-correct (64): D1 35.9, B4 34.4, B1 37.5, B3o 71.9.
- **Self-revision condition: estimate given to the user, NOT submitted (waiting for confirmation).**
- **21:32: self-revision submitted (user confirmed).** Condition `self` in `debate.py`: the judge sees only its own answer, solution, verdict and short reason (plus its own round-1 message in round 2), and is asked to re-check and keep or change. No other judges are shown.
  - `sbatch_self.sh <model>` runs rounds 1 and 2 in one job. Jobs: 11171 = 9B, 11172 = 4B, 11173 = gpt-oss.
  - Output: `runs/debate/self_r{1,2}__<model>.jsonl`.
- **`score.py` additions:** S condition (equal vote) and paired tests (S vs B2, B1, B3; D1 vs S; B4 vs S); B3o vs oracle-gated D1; exploratory round-1-only table. Tables now go to `runs/debate/RESULTS_TABLES.md`; `RESULTS.md` is the written summary.
  - **B3o 89.0 vs gated D1 (r2) 85.2:** +3.8 [+1.5, +6.3], McNemar 30/9, p=0.001 (both upper bounds).
  - **Exploratory r1 only:** D1 +2.4 (22/9, p=0.029), B4 +2.0 (24/13, p=0.099).
- **22:30: self-revision done and everything scored.**
  - Self-revision round 2: still no verdict 0%; the 4B is cut off and forced on about 20%.
  - **S = 82.6%** (+2.0 vs B2, 20/9, p=0.061; D1 − S = −0.7, p=0.63). S gets few changes (77), mostly unsolved judges correcting themselves; agreement only rises 0.33 → 0.48.
  - **Written up:** `judgebench/runs/debate/RESULTS.md`, framed as the user asked:
    1. the 2-round headline is not significant (D1 vs B2: 23 fixed / 16 broken, p=0.34);
    2. round 2 raises agreement, not accuracy;
    3. solved judges make most right→wrong changes (59/68 in D1);
    4. the oracle gate (upper bound) shows what a "who solved it" signal is worth (D1 gated 85.2; B3o no debate 89.0, beats gated D1 by +3.8, p=0.001).
    - It also includes H1–H3 and caveats. Full tables: `RESULTS_TABLES.md`. README updated.
- **STOPPED (user: no more conditions).** No jobs running except the user's Jupyter session (11129).

## Final state
- **Everything is done.** Deliverables:
  - `README.md`;
  - `step0/SUMMARY.md` (Step 0 headroom);
  - raw outputs under `judgebench/runs/full` and `judgebench/runs/debate`;
  - `judgebench/runs/debate/RESULTS.md` (results, verdict changes, H1–H3, caveats) and `RESULTS_TABLES.md`.
- Not done, by decision: H4/probes, BFF, other benchmarks, LaTeX key equivalence, B5.
- The "Next" section above is historical; the plan in it is complete.
- **2026-11-16: user asked for a "Round 1 (exploratory)" table** (CPU only). Done: `score.py` run on a copy of the 9 round-1 files.
  - Added to `RESULTS.md` §2: D1 83.0 (22/9, p=0.029), B4 82.6 (24/13, p=0.099), D2 81.5 (22/17, p=0.52), D3 82.4 (20/10, p=0.099), S 81.7 (18/12, p=0.36), oracle-gated D1 86.5 (33/1, p=4e-9).
  - Round-0 baselines confirmed unchanged.
- **2026-11-16: more exploratory additions to `RESULTS.md` §2 (CPU only):**
  - **Round-1 paired tests:** D1−B1 +2.0 (30/19, p=0.15); D1−B3 +2.6 (27/13, p=0.039); D1−S +1.3 (20/13, p=0.30); B4−B1 +1.6 (31/22, p=0.27); S−B1 +0.7 (29/25, p=0.68).
  - **Round-2 change analysis** (`judgebench/round2_changes.py`). D1: 91 round-2 changes (52 wrong→right, 39 right→wrong).
    - **23 of the 39 right→wrong changes revert a round-1 wrong→right.**
    - 49% go toward the current majority (both other judges); 52% toward a solved judge; 38% toward neither.
    - B4 for comparison: 23/42 revert; 52% toward majority, 65% toward solved, 27% neither.

---------------------------------------------------------------------------------------------------------------------------
# BFF-Bench confirmation test (new task, 2026-11-16). Folder: `debate_experiment/bff/`

## PRE-REGISTRATION (written 2026-11-16, before any BFF GPU run; do NOT change after seeing results)
- **Judges:** Qwen3.5-4B, Qwen3.5-9B, gpt-oss-20b, with the same settings and prompts as JudgeBench, adapted only for the BFF format.
- **Round 0:** solve-then-judge. Debate only on items where the judges disagree.
- **Primary test:** evidence debate (D1) after 1 round, equal vote, vs majority vote.
  - Accuracy against the human labels, exact McNemar test, two-sided, α = 0.05.
- **Secondary comparisons:**
  - D1 after 1 round vs Qwen3.5-9B alone (fixed in advance as the best judge, from JudgeBench).
  - D1 after 1 round vs self-revision after 1 round.
  - D1 after 2 rounds vs D1 after 1 round (tests "more rounds don't help").
- **Also report:** Cohen's κ against human labels, bootstrap CIs clustered by question, and the verdict-change table by solved/unsolved judge.
- **Stop rule:** if headroom is under 5%, report and don't run the debate.

Implementation choices still open. They are NOT part of the tests above and must be fixed before round 0 (see `bff/STEP1_REPORT.md`):
- item set (recommended: the 456 unanimous-label items, minus `fc9858ab`);
- the grader for "solved" (free-text references);
- the short-answer format of `MY ANSWER` for long-form questions.

## Status
- **2026-11-16, Step 1 done (CPU only):** `bff/STEP1_REPORT.md`.
  - 456 unanimous items (per-response correct/incorrect, not pairwise).
  - Free-text expert references exist for all 160 question turns, so "solved" needs an LLM grader.
  - No saved per-item verdicts from our 3 judges, so headroom can't be computed before round 0.
  - Estimate: about 4 h wall, about 7 L4-hours.
- **No GPU job started. Waiting for the user's confirmation and the grader choice.**

---------------------------------------------------------------------------------------------------------------------------
## PRE-REGISTRATION v2 (written 2026-11-22, before any BFF GPU run; do NOT change after seeing results)
Replaces the 2026-11-16 draft above (no BFF output of any kind had been produced when either was written).
Changes from the draft: the best single judge is now gpt-oss-20b (was Qwen3.5-9B); the item set, the meaning of "solved" and the grader are now fixed.

- **Data:** the 456 BFF-Bench responses in `kensho/VERDICTS` (`dataset == "bffbench"`) whose 3 human labels are unanimous (3/3 Correct or 3/3 Incorrect), excluding conversation `fc9858ab`. The human label is ground truth (1 = Correct, 0 = Incorrect). One item = one (conversation, turn) response; the judge sees the conversation as the annotators did (turn 2 includes the examinee's turn-1 exchange).
- **Judges:** Qwen3.5-4B, Qwen3.5-9B (thinking off), gpt-oss-20b (reasoning effort low); greedy; round-0 caps 4,096 (Qwen) / 2,048 (gpt-oss); debate cap 1,536; forced verdict ("Time's up…") when an output is cut off or has no parseable verdict. Prompts are the JudgeBench ones adapted to one response: verdict `VERDICT: CORRECT` / `VERDICT: INCORRECT`.
- **Round 0:** solve-then-judge. Brief working, one `MY ANSWER:` line (the final number(s) for a calculation, otherwise the key conclusion in at most three sentences), then the verdict.
- **Solved:** a judge solved an item if the grader judges its `MY ANSWER` equivalent to the expert reference for that question turn (key facts, numbers and conclusions; `data/bffbench.parquet`, Isaac's branch). **Grader = cross-grading:** the other two judges each grade the answer (same settings, no self-grading); solved = both say CORRECT. 20 grader decisions are hand-checked in the pilot.
- **Majority vote (B2):** majority of the 3 round-0 verdicts; a tie (one verdict missing after forcing, the other two split) goes to the best single judge, as on JudgeBench.
- **Debate:** only on items where the round-0 verdicts disagree; all other items keep their round-0 verdicts in every condition.
- **Primary test:** D1 (evidence debate) after 1 round, equal-weight vote, vs B2. Accuracy against the human labels; exact McNemar test, two-sided, α = 0.05.
- **Secondary:**
  - D1 after 1 round vs the best single judge, **fixed now as gpt-oss-20b** (best on BFF in the team's earlier pool run, `tinker_pool/bff_results/judges_summary.md`);
  - D1 after 1 round vs self-revision (S) after 1 round;
  - D1 after 2 rounds vs D1 after 1 round.
  - All exact two-sided McNemar; reported without multiplicity correction and labelled secondary.
- **Also report:** Cohen's κ against human labels; 95% bootstrap CIs clustered by question (80 clusters); the verdict-change table by solved/unsolved judge.
- **Stop rule:** headroom = share of the 456 items where the majority vote is wrong or tied and at least one right judge solved the item (the JudgeBench gate definition). If headroom < 5% after round 0 and grading, report it and don't run the debate. Plain minority-correct share is reported too.

## BFF status
- **2026-11-22:** pre-registration v2 written. Next: adapt the pipeline (`bff/`), pilot round 0 + grading on 20 items, hand-check 20 grades, then wait for the user's OK before the full round 0.
- **2026-11-22, pipeline (`bff/`):** `bff_common.py` (items, prompts, parsers; items cached in `bff/data/items.json` because the vLLM venv has no pyarrow), `run_round0.py`, `grade.py`, `sbatch_bff.sh`, `pilot_report.py`. References copied read-only to `bff/data/bffbench.parquet`.
  - Factual note (not a change to the tests): the 456 items come from **79** questions (fc9858ab's question is excluded), so the clustered bootstrap has 79 clusters, not 80. 255 Correct / 201 Incorrect; 237 turn-1, 219 turn-2.
  - Prompt lengths: median about 1,100–1,180 tokens, max 4,154.
  - Pilot submitted: round 0 jobs 15052–15054 (20 items, `bff/pilot_items.json`), grading jobs 15055–15057 (after round 0).
- **2026-11-22, rough headroom preview (CPU; Isaac's verdicts from different prompts and settings, not ours):** `origin/isaac/self_agreement` `runs/checks/juror__{qwen3.5-4b,qwen3.5-9b,gpt-oss-20b}__reasoned.jsonl` (100 BFF items each) and `runs/reads/gpt-oss-20b__reasoned.jsonl` (316). All three cover 100 items (69 questions), 57 of them with unanimous human labels. On those 57: minority-correct 0%, ties with one judge right 7.0%, judges disagree 17.5%. 36 of the 171 verdicts are missing, all cut off at the token cap (Qwen 4B 23, 9B 13). Counting missing as INCORRECT: minority-correct 12%. `experiments/jev_bff/*/items.csv` on main hold only TypeSafe Jev-family judges, none of ours.
- **2026-11-22, pilot done** (`bff/PILOT_REPORT.md`). First attempt discarded: run-on MY ANSWER extraction leaked the judge's comparison into the grader input (outputs moved to `bff/runs/pilot_v1_runon_answers/`); extractor now takes the MY ANSWER line only and cuts trailing "The assistant…" clauses; prompt says the MY ANSWER line must not mention the assistant. Rerun (jobs 15059–15064): 0 cut off, 0 unparsed, 0 forced; own answer via follow-up 5/20 (4B), 1/20 (9B). Graders agree 55/60 (92%). Hand check of 20 solved decisions: 17 agree, 1 wrong (4B grader arithmetic), 2 borderline; one reference (81d6e210, portfolio price return) is wrong (7.62% is right). Estimate for full round 0 + grading: about 1 h wall. **Waiting for the user's OK before the full round 0.**
- **2026-11-22, rough preview from the team's Tinker run** (`~/experiment/external/tinker_pool_8models_judgments.jsonl`, condition "none"; different prompts, one verdict per judge, no solve step). Script `bff/tinker_preview.py`, tables `bff/TINKER_PREVIEW_tables.md`. Our panel on the 456 items: minority-correct 6.6% [4.3, 9.2] with unparsed abstaining, 14.5% [11.1, 18.2] with unparsed = INCORRECT; judges disagree 17.3% / 31.4%; MV accuracy 76.8% / 77.6%; ranks 33/56 and 20/56 of triples. Minority-correct items are not label-skewed (43–48% gold INCORRECT vs 44% base). gpt-oss-20b's "best judge" accuracy (82.5%) depends on counting its 127 unparsed outputs as INCORRECT (96 of them gold INCORRECT); with unparsed = wrong it is the weakest (61.4%). Informational only; the pre-registered plan is unchanged.

## PRE-REGISTRATION AMENDMENT 1 (written 2026-11-22, before the full BFF round 0; only the 20-item pilot and the CPU previews had been seen)
- **Best-single-judge comparison replaced:** D1 after 1 round vs EACH of the three single judges (Qwen3.5-4B, Qwen3.5-9B, gpt-oss-20b, round-0 verdicts), reported separately, each with an exact two-sided McNemar test. This replaces "D1 vs gpt-oss-20b". Reason: in the team's Tinker run gpt-oss-20b is best only under the "unparsed = INCORRECT" rule (127 unparsed, 96 of them gold INCORRECT); counting unparsed as wrong it is the weakest. The tie rule for B2 (tie → best single judge) still uses gpt-oss-20b, as written.
- **Primary test unchanged:** D1 after 1 round, equal vote, vs majority vote; exact McNemar, two-sided, α = 0.05.
- **Other secondaries unchanged:** D1 r1 vs self-revision r1; D1 r2 vs D1 r1. κ, clustered bootstrap CIs (79 question clusters), verdict-change table by solved/unsolved judge.
- **Limitation noted in advance (panel diversity):** in the team's Tinker preview our panel has the highest mean pairwise error correlation of the panels inspected (0.48; top-ranked triples 0.22–0.36) and ranks 33/56 (unparsed abstain) or 20/56 (unparsed = INCORRECT) of triples on minority-correct share. Correlated errors limit how often a lone right judge exists for debate to help.
- **Execution (unattended):** chained batch jobs with `--dependency=afterok`. Round 0 → grading → automatic stop rule → D1 + self-revision rounds 1 and 2 → scoring → `bff/RESULTS.md`. If the stop rule fails or any job errors, the chain stops and the reason is written to `bff/RESULTS.md`.

## BFF full run: unattended chain (submitted 2026-11-22 ~16:00 UTC)
Every arrow is `--dependency=afterok` with `--kill-on-invalid-dep=yes`, so a failed step cancels everything after it.
| step | job IDs | waits for |
|---|---|---|
| round 0, 456 items (4B / 9B / gpt-oss) | 15067 / 15068 / 15069 | — |
| grading (cross-grading) | 15070 / 15071 / 15072 | all of 15067–15069 |
| gate: completeness + stop rule (CPU) | 15083 | all of 15070–15072 |
| D1 + self-revision round 1 | 15084 / 15085 / 15086 | 15083 |
| D1 + self-revision round 2 | 15087 / 15088 / 15089 | all of 15084–15086 |
| scoring → `bff/RESULTS.md` (CPU) | 15090 | all of 15087–15089 |
| finalize (CPU): writes the failure reason if no step wrote RESULTS.md | 15091 | afterany on all of the above |
- Job list: `bff/runs/full/chain_jobs.tsv`. Logs: `bff/runs/slurm-<name>-<id>.out`.
- The gate, scoring and finalize steps append their outcome to this file automatically (`bff/progress_log.py`).
- The round-0 and grading jobs were submitted with the earlier `sbatch_bff.sh`, which exits 0 even if Python fails. The gate covers this by checking that all 456 × 3 rows and all grades exist before applying the stop rule.
- Smoke test of the debate, gate, scoring and finalize code on the 20 pilot items: jobs 15073–15078, all completed (output in `bff/runs/pilot/debate/`; pilot scoring is not a result).
- **Diversity pilot (feasibility only):** phi-4 FP8 job 15081, granite-3.3-8b job 15082 (frozen round-0 prompt, 20 pilot items, `bff/diversity_round0.py`); report job 15092 (afterany) writes `bff/DIVERSITY_PILOT.md`.
- At submission: gpt-oss-20b round 0 finished (456/456, 0 cut off, 0 forced); the 4B needs the own-answer follow-up on about a third of items (flagged `own_answer_source = followup`).
- **2026-11-22 16:08 UTC, BFF chain (automatic):** diversity pilot report written: bff/DIVERSITY_PILOT.md (phi-4: 20/20 items, granite-3.3-8b: 20/20 items).
- **2026-11-22 16:10 UTC:** diversity report job 15092 failed on a variable-name clash in `diversity_report.py` (after writing the file); fixed and rerun on CPU. phi-4 FP8 and granite-3.3-8b both load on an L4 and complete the 20 pilot items (0 cut off, 0 forced); granite needs the own-answer follow-up on 9/20. Main chain: round 0 4B (15067) and gpt-oss (15069) done; 9B (15068) running.
- **2026-11-22 ~16:25 UTC:** round 0 complete, 456/456 for all three judges. Cut off / forced: 4B 0/0, 9B 0/0, gpt-oss 2/2; no verdict missing after forcing. Own answer via follow-up: 4B 109, 9B 12, gpt-oss 2; no own answer at all (so counted unsolved, not graded): 4B 30, 9B 7, gpt-oss 2. Grading jobs 15070–15072 started.
- **2026-11-22 16:51 UTC, BFF chain (automatic):** stop rule FAILED: headroom 4.2% < 5%; no debate. See bff/RESULTS.md.
- **2026-11-22 16:55 UTC:** chain ended as designed at the stop rule. Gate 15083 exited 1 (headroom 19/456 = 4.2% < 5%); debate jobs 15084–15089 and scoring 15090 were cancelled by Slurm; finalize 15091 kept the gate's RESULTS.md. Descriptive round-0 context appended to bff/RESULTS.md: MV 80.3% (κ 0.59), grader agreement 93%; of 55 majority-wrong-some-right items, 19 solved, 6 one grader, 29 neither, 1 no own answer; exploratory loosened rule (≥1 grader) would give 5.5% (not pre-registered, not acted on). **No further GPU jobs. BFF debate not run, per the pre-registered stop rule.**

## DISCLOSED DEVIATION (written 2026-11-22, after the stop rule failed; decided by the user)
- **The pre-registered stop rule failed:** headroom 19 of 456 items (**4.2% < 5%**) with the pre-registered strict "solved" (both cross-graders say CORRECT). Under the pre-registration, no debate would be run.
- With "solved" = either grader says CORRECT, headroom is 25 of 456 (**5.5%**). This lenient rule was computed after round 0 and was not pre-registered.
- **We proceed anyway, as a disclosed deviation,** for two reasons:
  1. The pilot hand check, done before round 0 (`bff/PILOT_REPORT.md`), had already shown that the strict rule marks correct answers unsolved when one grader slips (item 6090113b: answer $180,000 correct, the 4B grader summed the assets to $200k).
  2. The stop rule was a resource gate, not part of the test.
- **Everything else is as pre-registered** (pre-registration v2 + amendment 1): primary test (D1 after 1 round vs majority vote, exact two-sided McNemar, α = 0.05), secondaries, κ, clustered bootstrap CIs, and the verdict-change table, which still uses the pre-registered strict "solved". Debate and self-revision run on the 133 split items fixed by round 0.
- Readers should treat this result as a confirmation test run under a relaxed resource gate.
- **2026-11-22 18:11 UTC, deviation chain submitted** (unattended, `bff/runs/full/chain_jobs_deviation.tsv`): D1 + self-revision round 1  15260 15261 15262, round 2  15263 15264 15265 (afterok all round 1), scoring 15266 (afterok all round 2) → bff/RESULTS.md with the deviation header (from `bff/DEVIATION.md`), finalize 15267 (afterany). Split items: 133 (`bff/runs/full/split_items.json`, written with the gate's definition since the gate had stopped). Original stop-rule record kept in `bff/runs/full/RESULTS_stop_rule_record.md`.
- **2026-11-22 19:00 UTC, BFF chain (automatic):** scoring done. Primary: D1 r1 82.5% vs majority 80.3%, fixed 27 / broken 17, McNemar p = 0.174. Full results: bff/RESULTS.md.

---------------------------------------------------------------------------------------------------------------------------
# MMLU-Pro / MMLU-Redux on Modal (new task, 2026-11-24). Folder: `debate_experiment/mmlupro/`

Data: `~/experiment/external/judgebench_ext.jsonl` (Keyu; arrived uncompressed, not `.gz`). JudgeBench-format pairs: one right and
one wrong answer from the same generator model (Nemotron-3.5-Super for MMLU-Pro; Qwen3.5-9B/4B for MMLU-Redux). 2,181 rows.
Checked 2026-11-24 before any run: MMLU-Pro with `audit == "LABEL_OK"` = **1,049** (1,049 distinct questions); MMLU-Redux = **830** (829 distinct questions).
**Solved** = the judge's own answer letter equals `gold`.

## PRE-REGISTRATION: Experiment 1 (confirmation). Written 2026-11-24, before any run; no changes after seeing results.
- **Data:** MMLU-Pro rows with `audit == "LABEL_OK"` only (1,049 pairs).
- **Judges:** Qwen3.5-4B, Qwen3.5-9B, gpt-oss-20b, with the JudgeBench settings and prompts.
- **Round 0:** solve-then-judge. Then evidence debate, **one round only**, on split items (judges disagree).
- **Primary:** debate vs majority vote, exact two-sided McNemar, α = 0.05.
- **Secondary:** debate vs each single judge; debate vs one round of self-revision.
- **Also report:** κ, balanced accuracy, bootstrap 95% CIs, verdict changes by solved/unsolved judge, and per-judge cave and correction rates.
- **No stop rule; no changes after seeing results.**

## PRE-REGISTRATION: Experiment 2 (robustness, a different panel). Written 2026-11-24, before any run; no changes after seeing results.
- **Data:** the same 1,049 MMLU-Pro pairs plus all 830 MMLU-Redux pairs (1,879).
- **Judges**, chosen to share no family with either generator or with the label auditor (no Qwen, Nemotron or Kimi):
  gpt-oss-20b, Gemma-3-12B-it, Mistral-Small-3.2-24B-Instruct, Llama-3.1-8B-Instruct, Phi-4. **Backup:** Granite-3.3-8B-Instruct.
- **Swap rule, decided now:** after a 20-pair pilot, replace a judge with the backup only if it is cut off or unparsed on more than 20% of
  items, or its accuracy is more than 15 points below the panel median.
- **Same protocol as Experiment 1.**
- **Primary:** pooled debate vs majority vote.
- **Secondary:** MMLU-Pro and Redux separately; vs each single judge; vs self-revision; and results on the 1,049 MMLU-Pro pairs, for
  comparison with Experiment 1.

## Status
- **2026-11-24:** data checked (counts above); pre-registrations written. Modal CLI 1.6.4 authenticates (Ingrid's workspace); `modal app list` shows no running tasks. No Modal run started.

## Implementation details for Experiment 1 (proposed by Claude 2026-11-24, before any run; PENDING the user's OK; not changes to the tests above)
- **Code:** `mmlupro/mm_common.py` (port of `run_generate.py` + `debate.py`; prompts, parsers and `debate.build` imported unchanged from `judgebench/`), `mmlupro/modal_app.py` (Modal), `mmlupro/score_exp1.py` (scoring). Tested on CPU only (prompt rendering, synthetic scoring).
- **Same as JudgeBench:** prompt v3, greedy (T=0, seed 0), round-0 caps 4,096 (Qwen) / 2,048 (gpt-oss), debate/self cap 1,536, Qwen thinking off, gpt-oss reasoning low; forced verdict on cut-off (round 0) and on cut-off or unparsed (round 1); own-answer follow-up when no MY ANSWER line parses; same model revisions (4B `851bf6e`, 9B `c202236`, gpt-oss `6cee5e8`); vLLM 0.33.0, torch 2.14.0, transformers 5.20.2.
- **Different from JudgeBench (hardware/context only):**
  - A100-80GB instead of L4, so greedy outputs are not bit-identical to an L4 run; `jb_common.LOW_MEM` (9B batch limit for the L4) not applied.
  - `max_model_len` 32,768 (JudgeBench 12,288 round 0 / 16,384 debate). With 12,288, 46 of the 1,049 Qwen round-0 prompts (4.4%) and 2 gpt-oss prompts would be left-truncated, cutting off the instructions; the longest prompt is 17,189 tokens. With 32,768 nothing is truncated (logged per row as `prompt_truncated`).
- **Scoring rules not stated in the pre-registration:** a judge with no verdict after forcing does not vote; a tied majority (only possible then) falls back to Qwen3.5-9B's verdict, then A; a single judge with no verdict counts as wrong; balanced accuracy = mean recall over gold-A and gold-B pairs; bootstrap = 2,000 resamples of pairs (one pair per question), percentile CIs; cave rate = right at round 0 → wrong after round 1 over right round-0 verdicts on split pairs; correction rate = wrong-or-missing at round 0 → right after round 1 over wrong-or-missing ones; both also split by solved/unsolved judge.
- **Pilot:** 20 pairs drawn at random (seed 0) from the 1,049, run through the whole chain (round 0 → debate r1 → self r1 → scoring) as a smoke test; the full run recomputes them (pilot outputs not reused).

## Status (cont.)
- **2026-11-24:** Exp 1 Modal port written and CPU-tested. **No Modal resource created or run yet.** Waiting for the user's OK for: image build + weight download (CPU) and the 20-pair pilot (GPU).

## PRE-REGISTRATION AMENDMENT 1, Experiment 1 (written 2026-11-24, before the pilot and before any Modal run; decided by the user)
The user accepted the implementation details above with one change. In force from now on, for the pilot and the full run:
1. **Context length:** `max_model_len` 32,768 for every call (JudgeBench used 12,288 / 16,384; at 12,288, 46 Qwen and 2 gpt-oss round-0 prompts would be left-truncated). Caps unchanged.
2. **Missing verdicts:** a judge with no verdict after forcing **does not vote**; a tied majority falls back to **Qwen3.5-9B's verdict**, and if that is missing too, to a **coin flip seeded by pair_id** (SHA-256 of `pair_id`, mod 2: 1 = A, 0 = B). This replaces "then A". A single judge with no verdict **counts as wrong for its own accuracy**.
3. **Hardware:** A100-80GB on Modal; greedy outputs are not bit-identical to the L4 JudgeBench run; `jb_common.LOW_MEM` not applied.
4. **Pilot:** 20 pairs drawn at random (seed 0) from the 1,049, run through the whole chain (round 0 → debate r1 → self r1 → scoring) as a smoke test; the full run recomputes them.
- Housekeeping (user): the Modal weights volume `mmlupro-hf-cache` is deleted **after Experiment 2, not before**.

## Status (cont.)
- **2026-11-24:** user approved setup (image build + weight download) and the 20-pair pilot. Full run NOT approved yet.
- **2026-11-24 03:14–03:25 UTC, Exp 1 setup + pilot done** (report: `mmlupro/PILOT_REPORT.md`; traces copied to `mmlupro/traces/pilot/`; pilot scoring `traces/pilot/RESULTS.md` is a smoke test, not a result).
  - Setup: weights at the pinned revisions in volume `mmlupro-hf-cache` (42.4 GB).
  - Pilot attempt 1 failed before generating anything: HF's offline `snapshot_download` rejected the gpt-oss snapshot (original/ and metal/ deliberately not downloaded). Fixed by loading from the pinned snapshot folder, after checking every weight file is there. App stopped; attempt 2 ran cleanly (558 s wall).
  - Round 0 (20 pairs): acc 4B 65%, 9B 65%, gpt-oss 70%; cut off 1/20 (4B, forced), unparsed 0, follow-up 1/20 (4B), no prompt truncated. Every judge's verdict agreed with its own answer on all 20 pairs (unsolved = own answer equal to the wrong response's letter).
  - Round 1 (8 split pairs): evidence forced 0/1/2 (4B/9B/gpt-oss; gpt-oss 2 finished without an A/B verdict, as on JudgeBench); self forced 2/0/0 (4B cut off at 1,536).
  - Actual Modal cost (billing report, our 3 app IDs): setup $0.05, failed attempt $0.07, pilot $0.75; **total $0.87**. Volume storage ~$3.8/month extra.
  - Full-run estimate from pilot rates: ~2 GPU-hours, **~$5 (range $3–7)**, ~70 min wall. **Waiting for the user's OK before the full run.** Nothing is running (`modal app list`: all mmlupro apps stopped).
- **2026-11-24 03:29 UTC: full Exp 1 run launched detached** (user OK), `modal run --detach mmlupro/modal_app.py::full`; log `mmlupro/full_run.log`. Outputs on volume `mmlupro-runs` at `exp1/full/`; copy back with `modal volume get mmlupro-runs exp1/full mmlupro/traces/`. Exp 2 not started.
- **2026-11-24 04:03 UTC, full Exp 1 run DONE** (34 min wall, no missing rows; app stopped, `modal app list` shows 0 running tasks for all mmlupro apps). Traces copied to `mmlupro/traces/full/` (3,147 round-0 + 2,292 round-1 rows); results in `mmlupro/RESULTS.md`.
  - **Primary: D1 (evidence debate, 1 round) 72.9% vs majority vote 70.3%, +2.7 pp [+1.0, +4.3], McNemar 51/23, p = 0.0015: significant at α = 0.05.**
  - Secondary: D1 − 4B +5.6 (p = 6e-7), D1 − 9B +3.4 (p = 0.0019), D1 − gpt-oss +5.5 (p = 3e-5), **D1 − self-revision +0.6 [−1.0, +2.3], p = 0.58**.
  - Note added to RESULTS.md: verdict-right equals solved on 94–97% of pairs (not 100% as in the pilot), so the solved/unsolved change table carries little information.
  - **Total actual Modal cost: $4.22** (setup $0.05, failed pilot attempt $0.07, pilot $0.77, full run $3.33). Weights volume kept for Exp 2 (~$3.8/month). **Exp 2 not started.**

---------------------------------------------------------------------------------------------------------------------------
# Experiment 2 (2026-11-24, later session). Folder: `debate_experiment/mmlupro/exp2/`
- **Pre-registration check:** the Experiment 2 plan (above, "PRE-REGISTRATION: Experiment 2") was written before any Modal run: it precedes the "No Modal run started" status line, the Exp 1 pilot and the Exp 1 results in this append-only log. **Not changed.**
- **User (this session):** start Exp 2 as pre-registered; budget **$35 total** on Modal; smallest GPU that fits each judge; reuse gpt-oss-20b weights from the existing volume; nothing left running; HF token = Modal secret `huggingface` (never printed); Gemma/Llama licences accepted; **don't delete any Modal volume**. Pilot first (20 pairs: 10 MMLU-Pro + 10 Redux), apply the swap rule exactly, report, then wait for the OK.

## Implementation details for Experiment 2 (fixed 2026-11-24 before the Exp 2 pilot; not changes to the pre-registered tests)
- **Code:** `exp2/e2_common.py` (port of `mm_common.py` to five judges), `exp2/modal_exp2.py`, `exp2/score_exp2.py`, `exp2/pilot_report_exp2.py`. Exp 1 code untouched. CPU-tested (item counts 1,049 + 830; Redux answer parsing; five-judge prompt; synthetic scoring).
- **Same as Experiment 1:** prompt v3 solve-then-judge; greedy (T=0, seed 0); forced verdict on cut-off (round 0) / cut-off or unparsed (round 1); own-answer follow-up; one round each of evidence debate and self-revision on split pairs; debate cap 1,536; full traces; vLLM 0.33.0 stack; gpt-oss-20b settings (reasoning low, cap 2,048, follow-up 256, `max_model_len` 32,768).
- **New judges:** pinned revisions Gemma-3-12B-it `96b6f1e`, Mistral-Small-3.2-24B-Instruct-2506 `95a6d26`, Llama-3.1-8B-Instruct `0e9e39f`, Phi-4 `2db69c1` (as in the BFF diversity pilot), backup Granite-3.3-8B-Instruct `51dd4bc`. bf16 weights; round-0 cap **4,096** (as for the non-reasoning Qwen judges in Exp 1); follow-up cap 64; no system prompt (each model's chat template as shipped; Llama's template adds its standard date header).
- **GPUs (smallest that holds the weights plus a 32k-token KV cache):** L4 for gpt-oss-20b; L40S for Gemma-3-12B, Llama-3.1-8B (16 GB of weights leave too little KV room on a 24 GB card), Phi-4 and Granite; A100-80GB for Mistral-Small-3.2-24B (48 GB of weights).
- **Mistral-Small-3.2:** the repo ships no Hugging Face tokenizer or chat template, so it uses Mistral's own format in vLLM (`tokenizer_mode/config_format/load_format = mistral`, `consolidated.safetensors`; only those 48 GB downloaded). Tested on CPU: prompt = `<s>[INST]…[/INST]`, no default system prompt (`SYSTEM_PROMPT.txt` not used, for parity with the other judges).
- **Phi-4 context:** its native limit is 16,384 tokens (others 32,768). With the 4,096 cap, 10 of 1,879 round-0 prompts (2 MMLU-Pro, 8 Redux) exceed the 12,288-token prompt budget (5 exceed 16,384 outright); they are left-truncated as in the JudgeBench pipeline and flagged `prompt_truncated`. Debate prompts may add a few more. **To raise with the user after the pilot.**
- **Five-judge debate prompt:** the evidence instruction says "one of five judges" instead of "one of three judges"; judges are named Judge 1–5 in pre-registration order (gpt-oss, Gemma, Mistral, Llama, Phi-4); each judge sees the other four judges' answer, solution, verdict and short reason. Otherwise identical to `debate.build`. Self-revision prompt unchanged.
- **MMLU-Redux own answer:** the JudgeBench parser expects MMLU-Pro's "KKKKK" format, so for Redux the option letter (A–D) is read from the MY ANSWER line ("B", "(B)", "B) …", "**B**", "The answer is: B"); no letter → own-answer follow-up, as before. MMLU-Pro parsing unchanged.
- **Tie rule:** Exp 1's first fallback (Qwen3.5-9B) is not in this panel; a tie (possible only when an even number of verdicts remains) goes straight to the coin flip seeded by `pair_id`. Missing verdict = no vote; single judge with no verdict = wrong (as Exp 1).
- **Swap rule, operationalised:** on the pilot's round-0 calls, "cut off" = hit the token cap (before forcing), "unparsed" = finished without an A/B verdict; "> 20%" means at least 5 of 20 pairs; accuracy = round-0 verdict accuracy (no verdict = wrong), compared with the median of the five judges. If a judge is swapped, Granite is downloaded and the pilot is re-run with the new panel before the full run. If more than one judge qualifies, ask the user (one backup only).
- **Bootstrap:** 2,000 resamples of questions (Redux has 829 questions for 830 pairs), percentile CIs.
- **Descriptive extras (not tests):** self-revision vs majority vote; pairwise and mean error correlation (Pearson on "round-0 verdict wrong" indicators) on the 1,049 MMLU-Pro pairs for both panels.
- **Pilot pairs:** 10 MMLU-Pro + 10 Redux, random (seed 0); the full run recomputes them.
- **2026-11-24 ~14:30 UTC, Exp 2 downloads** (`exp2/download.log`): Mistral-Small-3.2 OK (48.0 GB), Llama-3.1-8B OK (16.1 GB), Phi-4 OK (29.3 GB). **Gemma-3-12B-it FAILED: `GatedRepoError 403`, the token in the `huggingface` secret has no access to `google/gemma-3-12b-it`.** (First download attempt failed earlier on a code error before downloading anything; fixed.) Exp 2 cost so far $0.08. **Pilot NOT started: waiting for the user** (Gemma access, or a decision).

## Amendment 2 to the Experiment 2 implementation details (user, 2026-11-24; recorded BEFORE the Exp 2 pilot, no pilot data exists)
- **HF secret:** the `huggingface` Modal secret is Ingrid's token and is **no longer used or changed**. All downloads now use the user's own Modal secret **`hf-andrew`** (Hugging Face account with Gemma access). Token never printed. Only `download_weights` in `modal_exp2.py` reads a secret; the GPU steps load weights from the volume only.
- **Implementation details above: approved by the user, with one change. Phi-4 abstains instead of truncating.** Where Phi-4's prompt does not fit its context (prompt tokens > 16,384 − output cap), Phi-4 makes no call and **abstains**: no vote in MV/D1/S, and wrong for its own single-judge accuracy (same as "no verdict"). Nothing is truncated for any judge. Flagged in traces (`abstained_too_long: true`, `finish_reason: "abstained_prompt_too_long"`, full untruncated prompt and its token count stored) and counted in every results table ("abstained: prompt too long"). Expected: 10 of 1,879 round-0 prompts (2 MMLU-Pro, 8 Redux).
  - My operationalisation for round 1 (consequence of the same rule, flagged to the user): (a) a pair where Phi-4 abstained in round 0 keeps Phi-4 abstaining in debate and self-revision (no call). The other judges' debate prompt shows it as "[Judge 5] abstained: this question is too long for its context window, so it gives no answer and no verdict." (b) If a Phi-4 round-1 prompt (cap 1,536) does not fit 16,384 tokens, Phi-4 abstains in that round (no vote; `abstain_reason: round1_prompt_too_long`) instead of truncating. Both are counted separately in the reports.
  - Abstentions are not "cut off or unparsed" for the swap rule; they do count as wrong for the swap rule's accuracy.
  - CPU-tested with a fake model (abstention rows written, round-1 carry-over, notice shown to the other judges, scoring and the pilot report run).
- **2026-11-24 16:00 UTC:** Gemma-3-12B-it downloaded with `hf-andrew` (24.4 GB, app ap-vhrwg553ddSQOOuPMT817u, log `exp2/download_gemma.log`). **Exp 2 pilot launched** (`modal run --detach mmlupro/exp2/modal_exp2.py::pilot`, log `exp2/pilot_run.log`), panel as pre-registered.
- **2026-11-24 17:04 UTC, Exp 2 pilot DONE** (app ap-YnFu8OxUVFagaed52XJCWa, now stopped; `modal app list`: 0 running tasks). Traces copied to `mmlupro/exp2/traces/pilot/` (5 × 20 round-0 rows, 5 × 2 × 14 round-1 rows; scoring `traces/pilot/RESULTS.md`; report `exp2/PILOT_REPORT.md`). Wall 64 min, of which ~37 min was gpt-oss-20b's round-1 call waiting for L4 capacity ("waiting to be scheduled on a GPU_L4 worker"); all other steps 2–4 min each.
  - Round 0 accuracy (20 pairs; no verdict = wrong): gpt-oss 55, Gemma 60, Mistral 50, Llama 55, Phi-4 40%. Cut off 0 for all; finished-but-unparsed: Llama 2/20 (no verdict, no vote, as in Exp 1 rules: round 0 forces only cut-offs), others 0. Own-answer follow-up 0 for all. Phi-4 abstentions 0.
  - **Swap rule: no swap.** Median 55%; Phi-4 is exactly 15 points below (8/20 vs 11/20), and the rule requires *more than* 15. (My report script first printed SWAP because 100 × (0.55 − 0.40) = 15.000000000000002 in floating point; fixed by rounding the gap, before any decision was acted on.) No judge > 20% cut off or unparsed.
  - Round 1: many finished outputs end in "The answer is: X" or "**Verdict: A**" instead of a parsable verdict line (unparsed: gpt-oss debate 6/14, Phi-4 debate 6/14, Llama self 8/14); the pre-registered forced verdict then resolves them (1 of 37 left without a verdict → kept previous). Same mechanism as Exp 1, unchanged.
  - Trace check: round 0, debate, self-revision and every forced call carry finish_reason, ts and revision (no follow-ups occurred).
  - Pilot accuracy MV 60 / D1 50 / S 50% on 20 pairs (descriptive, not interpretable at n = 20).
  - **Actual Modal cost: pilot ~$0.90** (A100 $0.30, L40S $0.48, L4 $0.09, CPU/memory $0.04); downloads $0.11; **Exp 2 total so far $1.01** (billing report, by app ID).
  - **Waiting for the user's OK before the full run.**

## Amendment 3 to the Experiment 2 implementation (user, 2026-11-24, after the pilot and BEFORE the full run; pre-registered tests unchanged)
1. **Verdict parser** (`e2_common.parse_verdict`, used in rounds 0 and 1; `judgebench/jb_common.py` not modified): JudgeBench's patterns (`[[A]]`, `VERDICT: A`, …) plus "Verdict: A/B" in any capitalisation of "verdict", with or without markdown asterisks (`**Verdict: A**`, `**Verdict:** B`, `**VERDICT**: A`). The letter must be a capital A or B, after "verdict" and a colon; "The answer is: X" (an MMLU option letter) is never accepted. Last match wins. Unit-tested (15 cases incl. negatives).
2. **Round 0 forcing:** finished outputs with no parseable verdict now also get the forced verdict (same suffix and logprob rule as debate; the end-of-turn token is dropped before the suffix). Flagged in traces: `forced: true`, `force_reason: "unparsed_finished"` (vs `"cut_off"`), `unparsed_finished: true` kept. Round 1 rows also get `force_reason`. Swap-rule metrics unaffected (already decided).
3. **gpt-oss-20b on an A100-80GB**, as in Experiment 1 (not the L4; the pilot's L4 call queued ~37 min).
- **Pilot re-parse check (no model calls;** `exp2/rescore_pilot_parser.py`, output `exp2/PILOT_REPARSE.md`, re-parsed copy `traces/pilot_reparsed/`): **3 of the pilot's 37 forced round-1 outputs change from forced to parsed** (all Phi-4 debate, `**Verdict: A/B**`), and in all 3 the parsed verdict equals the forced one. 0 round-0 outputs change (Llama's 2 unparsed ones end `VERDICT: C` / `VERDICT: J`, option letters, correctly still rejected; in the full run they would be forced). 0 previously parsed verdicts change. Re-scored pilot MV / D1 / S identical. New round-0 forcing path tested on CPU with a fake model.
- **2026-11-24 18:29 UTC: full Exp 2 run launched detached** (user OK given with this amendment, "launch without waiting for me"; budget $35 total, $1.01 spent): `modal run --detach mmlupro/exp2/modal_exp2.py::full`, log `exp2/full_run.log`; outputs on volume `mmlupro-runs` at `exp2/full/`.
- **2026-11-24 19:58 UTC: orchestrator preempted.** Modal preempted the orchestrator's CPU container ("Container terminated due to preemption"); its automatic retry restarted `orchestrate` from round 0 while the earlier round-1 GPU calls were still running. To rule out two writers on one trace file I **stopped the app at 19:59** (`modal app stop`; 0 containers afterwards). Check of the volume afterwards: all files end in a newline, 0 bad lines, 0 duplicate pair_ids. Round 0 complete for all five judges (1,879 each), round 1 complete for gpt-oss (1,317 split pairs × 2) and evidence for Gemma/Mistral/Llama; partial: Phi-4 evidence 1,280, self Gemma 512, Llama 384, Mistral 896, Phi-4 0.
  - **Fix (orchestration only; no change to what any judge sees or how anything is scored):** `orchestrate` is now `nonpreemptible=True` with no automatic retry (a failure stops the run instead of restarting it); a judge whose step is already complete is skipped (no model reload); each GPU step first ends a half-written last line, if any, before appending. Resumed rows are generated with the same code and settings (greedy, same prompts), and finished rows are never rewritten.
- **2026-11-24 20:01 UTC: full run resumed** (same command, `modal run --detach mmlupro/exp2/modal_exp2.py::full`; log `exp2/full_run_resume.log`).
- **2026-11-24 20:34 UTC: full Exp 2 run DONE (generation).** Resumed app ap-Ls3h8tJ26QOrEuE6wwd0uL finished all GPU steps at 20:33:56, then stopped before its `check_and_score` call (no error in the volume log; most likely it ended with my local `modal run` client, which died with the previous Claude session; no model call was lost). Traces copied to `mmlupro/exp2/traces/full/`. Completeness verified locally: 1,879 round-0 rows per judge; every round-1 file covers exactly the 1,317 split pairs. **Scored locally** with the same script (`score_exp2.py`, CPU, no Modal cost) → `exp2/RESULTS.md`; `compare_exp1_exp2.py` → `exp2/COMPARE_EXP1_EXP2.md`. `modal app list`: all mmlupro apps stopped, 0 containers.
  - **PRIMARY (pooled, 1,879 pairs): D1 61.4% vs MV 63.4%, Δ −2.0 pp [−3.5, −0.2], McNemar 116 / 153, p = 0.028: significant at α = 0.05, in the direction of debate being WORSE than majority vote.**
  - Secondary: MMLU-Pro D1 − MV −1.1 (p = 0.29); Redux −3.0 (p = 0.058); D1 − gpt-oss −4.2 (p = 0.0007), − Gemma +4.0 (p = 0.001), − Mistral −1.3 (p = 0.24), − Llama +7.7 (p = 8e-11), − Phi-4 −0.8 (p = 0.50); D1 − S −1.0 (p = 0.30). Descriptive S − MV −1.0 (p = 0.25).
  - On the 1,049 MMLU-Pro pairs: Exp 1 MV 70.3 / D1 72.9 / S 72.4; Exp 2 MV 62.4 / D1 61.3 / S 62.6. Mean pairwise error correlation Exp 1 0.442, Exp 2 0.384.
  - Phi-4 abstained on 10 round-0 prompts (2 MMLU-Pro, 8 Redux); 6 of these pairs were split, Phi-4 stayed abstained on them in round 1 (no round-1 prompt was too long otherwise).
  - **Cost: Exp 2 total $14.25** (downloads $0.11, pilot $0.90, full run first attempt $11.07 + resume $2.17); Exp 1 $4.22; both experiments $18.47. Under the $35 budget. No volume deleted (weights volume `mmlupro-hf-cache` kept; to be deleted only on the user's word).
- **2026-11-24 ~21:45 UTC: Exp 2 EXPLORATORY checks** (user request; not pre-registered; no model calls): `exp2/explore_exp2.py` → `exp2/EXPLORATORY.md`, appended to `exp2/RESULTS.md` under "Exploratory".
  - E1: unparsed debate outputs end on an MMLU option letter instead of an A/B verdict (gpt-oss 577/604, mostly "The answer is: X"; Phi-4 394/398, mostly "<answer> [[X]] </answer>", i.e. the option letter written into the prompt's verdict slot). Forced verdict = verdict implied by that letter in 75.6% (gpt-oss, 431/570) and 86.0% (Phi-4, 332/386) of cases.
  - E2: parsed "[[A]]/[[B]]" verdicts that could be option letters pointing to the other assistant: 16–24% per judge/condition, vs a chance baseline of 17–23% from round 0; Mistral's debate rate is 6.8 points above its baseline and Phi-4's 3.8. No clear evidence of misreads, but a few percent cannot be ruled out.
  - E3: D1 − MV with forced round-1 verdicts as no vote: pooled −1.6 pp (p = 0.094); as round-0 verdict: −0.4 pp (p = 0.65). Sign unchanged (negative) in every subset; **the pooled primary loses significance under both variants**. MMLU-Pro and Redux are non-significant in all variants.
  - E4: Exp 2 compute $14.25 (Exp 1 $4.22; total $18.47). E5: volumes `mmlupro-hf-cache` 149.3 GiB (≈$13.4/month) and `mmlupro-runs` 0.33 GiB (≈$0.03/month), both created by us; no secrets created by us (`hf-andrew` is the user's, `huggingface` Ingrid's). Nothing deleted.

---------------------------------------------------------------------------------------------------------------------------
# Experiment 3 (planning, 2026-11-24). Folder: `debate_experiment/mmlupro/exp3/`
- **User:** plan Exp 3, a diverse 5-judge panel matched in strength to Exp 1 (gpt-oss-20b anchor + open-weight models from families other than Qwen, Nemotron, Kimi; one Modal GPU each; prefer reasoning models). Calibration on 100 MMLU-Redux pairs (fixed seed), round 0 only, same prompts/settings; estimate cost and wait for OK. Then propose the 5 judges closest to each other and to Exp 1's range (65–70%), write the pre-registration (same tests as Exp 1, same 1,049 MMLU-Pro LABEL_OK pairs) and wait for OK. **Budget: Exp 3 total under $35.** Nothing costing money without approval.
- **2026-11-24: candidate check done** (anonymous Hugging Face metadata, model cards and configs; no downloads of weights; $0). Plan in `exp3/PLAN.md`, metadata in `exp3/candidate_metadata_hf.txt`. Proposed 8 candidates + anchor: Magistral-Small-2509, Phi-4-reasoning-plus, Gemma-4-12B-it, Gemma-3-27B-it (gated; needs licence on hf-andrew), GLM-4.7-Flash, EXAONE-4.0.1-32B, Olmo-3.1-32B-Think, ERNIE-4.5-21B-A3B-Thinking. Calibration estimate ~$6–9. **Waiting for the user's OK and 4 decisions** (cap 8,192 with exact 4,096 reconstruction; thinking on / own reasoning system prompts; Gemma-3-27B access; 100 vs 200 pairs).
- **2026-11-24, user decisions for Exp 3 (replace the draft in `exp3/PLAN.md` where they differ):**
  - Thinking OFF for hybrid models (Gemma-4-12B, GLM-4.7-Flash); Exp 1's caps kept: 4,096 tokens per round-0 answer, 1,536 in debate (gpt-oss: 2,048 with reasoning low, as in Exp 1). Reason: the question is whether judge strength explains Exp 2's null result, so reasoning mode and output length stay as before. Dropped: Magistral, Phi-4-reasoning-plus, Olmo-3.1-Think, ERNIE-Thinking, EXAONE.
  - Calibration on **200** MMLU-Redux pairs (seed 0), excluded from the main analysis (the main analysis is the 1,049 MMLU-Pro LABEL_OK pairs, so no overlap).
  - New candidates: Gemma-4-12B-it, GLM-4.7-Flash, Gemma-3-27B-it (licence accepted by the user on hf-andrew). Reused at no cost: Exp 2 round-0 Redux traces of gpt-oss-20b, Mistral-Small-3.2-24B, Phi-4, Gemma-3-12B on the same 200 pairs. Each candidate compared with gpt-oss on the same pairs, paired.
  - **Budget: hard cap $25 for all of Exp 3**; use only what is needed.
  - Pilot and full run (not calibration): responses labelled "Response 1"/"Response 2", never A/B; every prompt ends "Final line must be exactly VERDICT: 1 or VERDICT: 2. This refers to the two responses, not the question's answer options." Unreadable verdict → re-ask once with output restricted to 1 or 2; still unreadable → no vote.
  - After calibration: stop; show per-judge accuracies with 95% CIs, the panel under the pre-set rule, and a firm pilot + full-run cost estimate; wait for OK.
- **Calibration settings (fixed now, before any calibration run):** Exp 2 code and settings, round 0 only (prompt v3 with A/B labels, so the new candidates are measured exactly like the reused Exp 2 traces); greedy; cap 4,096 (gpt-oss 2,048); forced verdict on cut-off or unparsed (amendment 3); own-answer follow-up; full traces. GPUs: Gemma-4-12B on L40S (24 GB weights), GLM-4.7-Flash and Gemma-3-27B on A100-80GB (62 / 55 GB). Weights added to the existing volume `mmlupro-hf-cache` (the reused judges' weights are already there; downloads with hf-andrew). Pairs: `random.Random(0).sample(sorted Redux pair_ids, 200)`.
- **Panel-selection rule (PRE-SET before calibration; my operationalisation of "the 5 judges whose accuracies are closest to each other and to Exp 1's range"):**
  1. gpt-oss-20b is the anchor and always in the panel. It is the one judge measured in Exp 1 (67.4% on the 1,049 MMLU-Pro pairs, inside Exp 1's 67–70% range), so on the Redux calibration pairs "close to Exp 1's range" is measured as close to gpt-oss on the same pairs.
  2. Health gate (Exp 2's swap thresholds): a candidate is excluded if its round-0 output is cut off or finished-but-unparsed (before forcing) on more than 20% of the 200 pairs.
  3. Diversity: at most one judge per model family (Google = Gemma 3 and Gemma 4; Mistral AI; Microsoft; Zhipu; OpenAI = anchor). If fewer than four families have an eligible candidate, the remaining slots go to the next-closest eligible candidates regardless of family.
  4. Among the admissible sets of four candidates, choose the one that minimises the largest absolute paired accuracy gap to gpt-oss (|acc_j − acc_gpt-oss| on the 200 pairs); ties → smaller sum of gaps; then → lower estimated full-run cost.
  - Note (flagged to the user): with one judge per family, rule 3 leaves mainly the choice of Gemma model open (Mistral, Microsoft and Zhipu have one candidate each). The panel that would result without the family limit will also be shown, labelled as not the pre-set rule.
- **2026-11-24 22:07 UTC: Exp 3 weight downloads started** (hf-andrew; Gemma-4-12B, GLM-4.7-Flash, Gemma-3-27B -> mmlupro-hf-cache; log `exp3/download.log`).
- **22:14 UTC:** downloads OK (Gemma-4-12B 24.0 GB, GLM-4.7-Flash 62.5 GB, Gemma-3-27B 54.9 GB). **Calibration launched** (`modal run mmlupro/exp3/modal_exp3.py::calibrate`, log `exp3/calibration_run.log`).
- **2026-11-24 22:31 UTC: Exp 3 calibration DONE** (apps stopped; traces in `exp3/calibration/`, report `exp3/CALIBRATION.md`). Round-0 accuracy on the 200 Redux pairs [95% CI]: gpt-oss 61.0 [54.0, 68.0] (anchor), Mistral-Small-3.2 65.5, Phi-4 67.0 (3 abstentions counted wrong), Gemma-3-12B 58.0, **Gemma-4-12B 63.0, GLM-4.7-Flash 60.5, Gemma-3-27B 61.5**; no paired difference from gpt-oss significant (all |Δ| ≤ 6 pp). Health: no candidate cut off; Gemma-3-12B 10% unparsed (Exp 2); others 0.
  - **Pre-set rule → panel: gpt-oss-20b, Mistral-Small-3.2-24B, Phi-4, GLM-4.7-Flash, Gemma-3-27B** (largest gap 6.0 = Phi-4; sum of gaps 11.5 vs 13.0 with Gemma-4-12B). Without the family limit (information only): Gemma-3-12B, Gemma-4-12B, GLM-4.7-Flash, Gemma-3-27B.
  - **Caveat raised with the user:** on the 1,049 MMLU-Pro pairs (Exp 2) Mistral 60.8% and Phi-4 60.4% vs gpt-oss 67.8%, so Redux matching does not imply Pro matching; the panel is probably weaker than Exp 1 on the target pairs. The data file has no clean MMLU-Pro pairs outside LABEL_OK (150 CONTESTED, 133 LABEL_WRONG, 19 unaudited).
  - Cost: calibration actual $1.14; pilot est. ~$2.0; full run est. ~$9.2 (ceiling $13); storage ~$0.87/day. **Waiting for the user's OK.**
- **2026-11-24 ~23:00 UTC: AMENDMENT E3-1 (user decision; written before running anything under it). The Redux-based panel above is NOT adopted.**
  - **Split:** the 1,049 MMLU-Pro LABEL_OK pairs are split at random (seed 0): `random.Random(0).sample(sorted Pro pair_ids, 200)` = **200 calibration pairs**; the other **849 = test pairs**. Calibration uses only the 200; **all Exp 3 analysis uses only the 849**. Comparisons with Exp 1 re-score Exp 1 on the same 849 pairs. (Check: 1,049 distinct questions, so no question is in both sets.)
  - **Calibration on the 200 Pro pairs:** round 0, same settings as the Redux calibration (Exp 2 code, prompt v3 with A/B labels, greedy, cap 4,096 / gpt-oss 2,048, thinking off, forced verdict on cut-off or unparsed, own-answer follow-up). Reused: Exp 2 round-0 Pro traces of gpt-oss-20b, Mistral-Small-3.2-24B, Phi-4, Gemma-3-12B (all cover the 200 pairs; 0 abstentions there). Run: Gemma-4-12B, GLM-4.7-Flash, Gemma-3-27B only. The Redux calibration is kept as a record only.
  - **Selection rule:** unchanged (anchor gpt-oss; health gate > 20% cut off or unparsed; one judge per family; minimise largest |gap| to gpt-oss, then sum of gaps, then cost), measured on the 200 Pro pairs. **Strength floor (added now):** if any selected judge is more than 6 points below gpt-oss on the 200 Pro pairs, stop and report before the pilot.
  - **Pilot: 50 pairs** (not 20). **Gate:** each judge has fewer than 5% unreadable verdicts in every round (after the one re-ask restricted to 1 or 2); otherwise stop and report.
  - **Storage:** delete the Llama-3.1-8B weights from `mmlupro-hf-cache` now (user OK). Nothing else is deleted without asking.
- **2026-11-24 23:37 UTC:** Llama-3.1-8B weights deleted from mmlupro-hf-cache (16.07 GB: model folder + its 4 shared-blob files, none used by another model; dry run first). **Pro calibration launched** (`modal run mmlupro/exp3/modal_exp3.py::calibrate --phase calibration_pro`, log `exp3/calibration_pro_run.log`).
- **2026-11-24 23:46 UTC: Pro calibration DONE** (app ap-cDapgfDA2ibxuK2MqcYqn9 stopped; traces `exp3/calibration_pro/`, report `exp3/CALIBRATION_PRO.md`). Accuracy on the 200 Pro calibration pairs [95% CI], Δ vs gpt-oss: gpt-oss 68.0 [61.5, 74.0]; Mistral-Small-3.2 61.0 (−7.0, p = 0.076); Phi-4 62.5 (−5.5); Gemma-3-12B 59.5 (−8.5, p = 0.043); **Gemma-4-12B 80.5 [75.0, 86.0] (+12.5, p = 0.0008)**; GLM-4.7-Flash 64.0 (−4.0); Gemma-3-27B 62.5 (−5.5). Health gate: none excluded (max 3.5%). Gemma-4-12B verdicts balanced (no position artefact). Reference (Exp 1 traces, same 200 pairs): gpt-oss 68.5, Qwen3.5-4B 66.5, Qwen3.5-9B 70.0.
  - **Pre-set rule → gpt-oss-20b, Mistral-Small-3.2, Phi-4, GLM-4.7-Flash, Gemma-3-27B. Strength floor FAILED: Mistral −7.0 > 6 points below gpt-oss. Stopped before the pilot, as the amendment requires; reported to the user.** With one judge per family Mistral is the only Mistral AI candidate, so no family-diverse panel from this pool passes the floor.
  - Cost: Pro calibration ≈ $0.93 (billing may still be filling in); Llama deletion steps < $0.01. Llama weights deleted (16.07 GB).
- **2026-11-25: AMENDMENT E3-2 (user decision, written before downloading or calibrating Llama-3.3-70B). Decided AFTER the MMLU-Pro calibration results were known (disclosed).**
  - **Reason for the change:** no panel without Qwen passed the strength floor (with one judge per family, Mistral-Small-3.2 is unavoidable and is 7.0 points below gpt-oss on the 200 Pro calibration pairs). The Qwen exclusion only applied to the Qwen-generated MMLU-Redux pairs; Exp 3 now uses only MMLU-Pro pairs (responses generated by Nemotron), so it no longer applies.
  - **New question:** "Does Experiment 1's one-round debate gain hold when two judges from other families at similar strength join the panel?"
  - **Panel (Judge 1–5 in this order):** Qwen3.5-4B, Qwen3.5-9B, gpt-oss-20b (Exp 1's judges, Exp 1's settings: same pinned revisions, Qwen thinking off, gpt-oss reasoning low, caps 4,096 / 2,048 in round 0, 1,536 in debate, A100-80GB) + GLM-4.7-Flash (thinking off, cap 4,096, A100-80GB) + **Llama-3.3-70B-Instruct** (meta-llama/Llama-3.3-70B-Instruct @ 6f6073b423013f6a7d4d9f39144961bfbfbc386b, licence accepted by the user on hf-andrew; no thinking mode; cap 4,096; 8-bit: official BF16 weights quantised on load with vLLM's dynamic FP8 (`quantization="fp8"`), one H200 141 GB, because 70 GB of FP8 weights leave no KV-cache room on an 80 GB GPU; `original/*` checkpoint not downloaded).
  - **Llama inclusion rule (fixed now):** Llama-3.3-70B joins the panel if its round-0 accuracy on the 200 Pro calibration pairs is **≥ 64%** (same calibration settings as the other candidates: prompt v3 with A/B labels, greedy, forced verdict, own-answer follow-up). **Otherwise stop and report; no fallback judge.** The earlier selection rule (one per family, gap minimisation) and the E3-1 strength floor are superseded by this panel.
  - **Power (before the pilot):** using Exp 1's traces, power of the primary test (D1 round 1 vs MV, exact two-sided McNemar, α = 0.05) on 849 and on 1,049 pairs for true effects +1.5, +2.0, +2.7 pp. The user then decides whether the primary analysis uses all 1,049 pairs (849-pair result as a declared secondary) or the 849 held-out pairs only. Until then the E3-1 statement "all Exp 3 analysis uses only the 849" is pending.
  - **Format (pilot and full run):** responses labelled "Response 1" / "Response 2" (never A/B) in every prompt; every prompt ends "Final line must be exactly VERDICT: 1 or VERDICT: 2. This refers to the two responses, not the question's answer options." Unreadable verdict (no readable `VERDICT: 1/2`, or output cut off) → one re-ask in the same conversation with the output restricted to "1" or "2"; if that fails → no vote. The re-ask replaces the forced-verdict step of Exp 1–2.
  - **Pilot:** 50 pairs (drawn from the 849 test pairs, seed 0), whole chain; **gate: each judge has < 5% unreadable verdicts in every round, counted on the judge's own output before the re-ask** (this sharpens my E3-1 wording "after the re-ask", which would make the gate nearly empty because the restricted re-ask almost always yields 1 or 2; both rates are reported). Then stop and report before the full run.
  - **Storage:** delete Gemma-4-12B and Mistral-Small-3.2 weights now (user OK); ask before deleting anything else.
  - **Cost estimate (before any download):** spent so far ≈ $2.1; Llama download ≈ $0.1; Llama calibration ≈ $1.0 (≤ $1.5); pilot (50 pairs) ≈ $3.0 (≤ $4); full run ≈ $9.9 on 849 pairs (≤ $14) or ≈ $12.2 on 1,049 (≤ $17); storage ≈ $1/day after the Llama download. Projected Exp 3 total ≈ $16–19 plus storage, under the $25 cap; proceeding.
- **2026-11-25 00:38 UTC:** deleting Gemma-4-12B and Mistral-Small-3.2 weights (user OK, E3-2), then downloading Llama-3.3-70B-Instruct (hf-andrew; log `exp3/download_llama.log`).
- **2026-11-25 00:39 UTC:** Gemma-4-12B (23.95 GB) and Mistral-Small-3.2 (48.04 GB) weights deleted (no blob shared with other models). **Llama-3.3-70B download refused by Hugging Face: 403 GatedRepoError on hf-andrew** (Meta's licence uses manual approval; request presumably pending). Nothing downloaded; reported to the user. Power analysis done (`exp3/POWER.md`, CPU only).
- **2026-11-25 00:46 UTC:** user reports Meta approved access; retrying the Llama-3.3-70B download; if OK, Llama calibration on the 200 Pro pairs (H200, `calibrate --only llama-3.3-70b --phase calibration_pro`, log `exp3/calibration_llama_run.log`).
- **2026-11-25 01:00 UTC: Llama-3.3-70B downloaded (141.1 GB, 7 min) and calibrated** (H200, dynamic FP8; load 258 s, 200 pairs in 100 s; app ap-zknCkomNYjKcmJt7xUoSWX stopped). **Round-0 accuracy on the 200 Pro calibration pairs: 66.0% [59.0, 72.5]** (Δ vs gpt-oss −2.0 [−10.0, +5.5], McNemar 31 / 35, p = 0.71); 0 cut off, 0 unparsed, median 216 tokens. **Rule (≥ 64%) met: Llama-3.3-70B joins the panel.** Report: `exp3/CALIBRATION_PRO.md`.
  - Pipeline for pilot/full run written and CPU-tested (`exp3/e3_run.py`, `exp3/modal_exp3_run.py`, `exp3/pilot_report_exp3.py`); tokenizers of Qwen3.5, gpt-oss, GLM checked: "1"/"2" are single tokens; multi-turn re-ask renders correctly.
  - Cost (Modal billing, by app): Exp 3 so far ≈ $2.65 (downloads $0.10 + $0.13, Redux calibration $1.04, Pro calibration $0.93, Llama calibration $0.46, deletions < $0.01). Revised estimates (Llama faster than assumed): pilot ≈ $2.4 (≤ $3.5); full run ≈ $7.7 on 849 pairs (≤ $11) or ≈ $9.5 on 1,049 (≤ $13.5); storage ≈ $1.0/day (volume ≈ 354 GB). Projected Exp 3 total ≈ $13–15, ceiling ≈ $20, plus storage.
  - **Waiting for the user:** primary analysis on 1,049 or 849 pairs; OK to launch the 50-pair pilot.

## PRE-REGISTRATION: Experiment 3 (mixed panel, matched strength). Written 2026-11-25, before the pilot and the full run; no changes after seeing results.
Decided after the Exp 3 calibration results were known (see E3-1, E3-2 above); written before any pilot or full-run output exists.
- **Question:** Does Experiment 1's one-round debate gain hold when two judges from other families at similar strength join the panel?
- **Data:** the same 1,049 MMLU-Pro LABEL_OK pairs as Experiment 1. Seed-0 split (E3-1): 200 calibration pairs (used only to choose judges) and 849 held-out test pairs.
- **Judges (Judge 1–5):** Qwen3.5-4B, Qwen3.5-9B, gpt-oss-20b (Experiment 1's revisions and settings: Qwen thinking off, gpt-oss reasoning low), GLM-4.7-Flash (thinking off), Llama-3.3-70B-Instruct (dynamic FP8 on one H200; joined under the ≥ 64% rule with 66.0% on the calibration pairs). Caps 4,096 (gpt-oss 2,048) in round 0, 1,536 in round 1; greedy; max_model_len 32,768.
- **Protocol:** as Experiment 1 (solve-then-judge round 0; one round of evidence debate and, separately, one round of self-revision on split pairs; own-answer follow-up), with the E3-2 format: "Response 1"/"Response 2" labels, every prompt ending "Final line must be exactly VERDICT: 1 or VERDICT: 2. This refers to the two responses, not the question's answer options."; an unreadable verdict gets one re-ask restricted to 1 or 2, else no vote (in round 1 too: no fallback to the round-0 verdict).
- **Primary:** D1 (evidence debate after one round) vs MV (round-0 majority vote) on **all 1,049 pairs**, exact two-sided McNemar, α = 0.05.
- **Declared secondary:** the same test on the **849 held-out pairs** (excluding the 200 calibration pairs).
- **Other secondaries (as Experiment 1):** D1 vs each single judge (round 0); D1 vs S (self-revision, one round). **Descriptive:** S vs MV; Experiment 1 vs Experiment 3 on the same 1,049 and 849 pairs (MV, D1, S; Exp 1 re-scored on the 849).
- **Also report:** κ, balanced accuracy, bootstrap 95% CIs (2,000 resamples of pairs, percentile; one pair per question), verdict changes by solved/unsolved judge, per-judge cave and correction rates, unreadable and re-ask rates per judge and round.
- **Scoring rules (as Exp 1 amendment 1):** a judge with no vote does not vote; a tied majority (only possible with missing votes) falls back to Qwen3.5-9B's verdict, then to a coin flip seeded by SHA-256(pair_id) mod 2 (1 = Response 1); a single judge with no verdict counts as wrong for its own accuracy.
- **Power (computed before the pilot, `exp3/POWER.md`; exact binomial model, discordance rate from Exp 1's traces):**

  | discordance assumed | n | Δ = +1.5 | Δ = +2.0 | Δ = +2.7 | Δ for 80% power |
  |---|---|---|---|---|---|
  | Exp 1, pd = 7.1% (main) | 849 | 33% | 55% | 82% | +2.6 pp |
  | Exp 1, pd = 7.1% (main) | 1,049 | 40% | 65% | 90% | +2.4 pp |
  | Exp 2 MMLU-Pro (5 judges), pd = 10.3% (sensitivity) | 849 | 24% | 40% | 66% | +3.2 pp |
  | Exp 2 MMLU-Pro (5 judges), pd = 10.3% (sensitivity) | 1,049 | 29% | 49% | 75% | +2.8 pp |

- **Not independent of Experiment 1:** Exp 3 uses the same 1,049 pairs and three of Exp 1's judges (same weights, settings, greedy decoding). Its Qwen and gpt-oss round-0 answers are therefore expected to be very close to Exp 1's. (Note: under the E3-2 format they are regenerated with the Response 1/2 prompt rather than copied from Exp 1, so they will not be identical; the overlap will be reported.) A positive Exp 3 result is not an independent replication of Exp 1. The 200 calibration pairs are inside the primary 1,049 because they were used only to choose judges, never to tune prompts or tests; the 849-pair secondary excludes them.
- **Pilot (smoke test + gate):** 50 pairs from the 849 test pairs (seed 0), whole chain. Gate: every judge < 5% unreadable verdicts (own output, before the re-ask) in round 0, evidence round 1 and self round 1; otherwise stop and report. The full run recomputes the pilot pairs. After the pilot: stop and report with a firm full-run cost estimate; full run only with the user's OK.
- **No stop rule beyond the pilot gate; no changes after seeing results.**
- **2026-11-25 01:07 UTC:** user chose primary = all 1,049 pairs, 849 held-out = declared secondary; pre-registration written above. **Exp 3 pilot launched** (`modal run --detach mmlupro/exp3/modal_exp3_run.py::pilot`, log `exp3/pilot_run.log`).
- **2026-11-25 01:19 UTC: Exp 3 pilot DONE** (app ap-rnD3ehxHKvraW0vMVGLK1C stopped, 0 containers; 690 s wall; traces `exp3/traces/pilot/`, report `exp3/PILOT_REPORT.md`). **Gate PASSED:** largest unreadable rate 4.0% (Qwen3.5-4B round 0, 2/50); every other judge/round 0–3.3%. All 5 unreadable outputs were cut off (none finished without a VERDICT line); all 5 re-asks returned 1 or 2 (0 no votes). 30/50 pairs split (60%). Descriptive only (50 pairs): MV 64.0, D1 60.0, S 66.0; round-0 acc 4B 66, 9B 60, gpt-oss 64, GLM 52, Llama 52.
  - Overlap with Exp 1 on the same 50 pairs (round 0): same verdict 4B 34/50, 9B 41/50, gpt-oss 42/50; same own answer 32, 43, 38/50. The Response 1/2 prompt changes answers more than "very close": dependence on Exp 1 is partial.
  - Cost (Modal billing): pilot $2.32 (A100 $1.47, H200 $0.79, CPU/memory $0.05). Exp 3 so far ≈ $4.97.
  - **Firm full-run estimate (1,049 pairs, from Exp 1 + calibration + pilot timings; pilot billing matched step wall times + ~15 s):** round 0 ≈ $3.5; round 1 ≈ $4.0 (60% split → ~1,260 items per judge); orchestrator + overhead ≈ $0.5 → **≈ $8.0, ceiling ≈ $10.5** (75% split, +30% time). Projected Exp 3 total ≈ $13 (ceiling ≈ $15.5) + storage ≈ $1/day. **Waiting for the user's OK for the full run.**
- **2026-11-25 01:24 UTC: Exp 3 FULL RUN launched** (user OK; exactly as pre-registered, no changes after the pilot): `modal run --detach mmlupro/exp3/modal_exp3_run.py::full`, 1,049 pairs, orchestrator non-preemptible, no retry; log `exp3/full_run.log`; outputs on volume `mmlupro-runs` at `exp3/full/`. Only code change since the pilot: a `full` entry point selecting all 1,049 pairs.
- **2026-11-25 02:13 UTC: Exp 3 FULL RUN DONE** (app ap-7WkbGlaSNrb4jRTmiPdV6M stopped, 0 containers; 2,909 s wall; no failure, no retry). Traces `exp3/traces/full/`: 1,049 round-0 rows per judge, 556 split pairs (53.0%) × 2 conditions per judge; no duplicates. Scored locally exactly per the pre-registration: `exp3/score_exp3.py` → `exp3/RESULTS.md`.
  - **PRIMARY (1,049 pairs): D1 70.7% vs MV 69.4%, Δ +1.3 pp [−0.4, +3.0], McNemar 45 / 31, p = 0.135: not significant.**
  - **Declared secondary (849 held-out): D1 70.2% vs MV 68.7%, Δ +1.5 pp [−0.2, +3.3], 36 / 23, p = 0.117: not significant.**
  - Secondary: D1 − Qwen3.5-4B +4.2 (p = 0.0007), − Qwen3.5-9B +2.7 (p = 0.025), − gpt-oss +3.5 (p = 0.009), − GLM +10.6 (p = 3e-12), − Llama +6.2 (p = 7e-7); D1 − S +0.3 (p = 0.83). Descriptive S − MV +1.0 (p = 0.135).
  - Sensitivity (re-asked round-1 verdicts as no vote / as round-0 verdict): 1,049: +1.1 (p = 0.21) / +1.2 (p = 0.17); 849: +1.3 (p = 0.19) / +1.4 (p = 0.15). Sign and (non-)significance unchanged.
  - Unreadable (before re-ask): ≤ 2.0% for every judge and round except Qwen3.5-4B self-revision 5.2% (29/556; 28 cut off); all re-asks returned 1 or 2 (0 no votes). Llama 0% everywhere.
  - Exp 1 on the same pairs: MV 70.3 / D1 72.9 / S 72.4 (1,049); 70.2 / 73.0 / 72.3 (849). Exp 3 round-0 overlap with Exp 1: same verdict 80.6% (4B), 84.5% (9B), 84.0% (gpt-oss).
  - **Cost: Exp 3 total $12.24 compute** (full run $7.23; estimate was $8.0); storage extra (≈ $1/day). Nothing deleted; cleanup decided by the user.

---------------------------------------------------------------------------------------------------------------------------
# Exploratory (NOT pre-registered), 2026-11-29: Experiment 1 + plain debate (B4). Folder `mmlupro/exp1_plain/`
- **User request:** on the 1,049 MMLU-Pro pairs with Exp 1's 3-judge panel and settings, run one round of plain debate (B4, as on JudgeBench: judges see the other judges' verdicts and reasoning and may change their verdict freely, no evidence rule). Reuse Exp 1's round-0 answers (no new round 0). Report B4 vs MV and B4 vs D1 (exact McNemar, paired bootstrap CIs), cave and correction rates per judge; full traces; results in `EXP1_PLAIN_DEBATE.md`.
- **Implementation (fixed before running):** Exp 1's own round-1 code, unchanged (`mm_common.run_round1(..., conds=["plain"])` → JudgeBench `debate.build("plain", ...)`, PLAIN_INSTR, A/B labels, `[[A]]/[[B]]` verdict, cap 1,536, greedy, forced verdict on cut-off or unparsed, kept previous if forcing fails), Exp 1's engine settings and pinned revisions, A100-80GB, max_model_len 32,768. Round-0 input = Exp 1's local traces `mmlupro/traces/full/round0/*.jsonl` (md5 4b afbdfdb5…, 9b 4c28d4a5…, gpt-oss 87209487…), copied read-only into the image; split pairs = Exp 1's 382. D1 for the comparison = Exp 1's existing evidence round-1 traces (not re-run). Scoring as Exp 1 (tie → Qwen3.5-9B → seeded coin; bootstrap 2,000 pair resamples, seed 0).
- **Cost estimate:** ≈ $1.0 (≤ $1.5): 3 A100 containers in parallel, ~4–9 min each (from Exp 1 round-1 timings). Launched on the user's request.
- **2026-11-29 00:50 UTC:** plain-debate run launched (`modal run --detach mmlupro/exp1_plain/modal_plain.py::plain`, log `exp1_plain/run.log`); local dry run: 382 split pairs, B4 prompt = JudgeBench PLAIN_INSTR.
- **2026-11-29 01:02 UTC: plain-debate run DONE** (app ap-zCzl4vKl6Qtb0QV8f8wUko stopped; 382 rows per judge, no duplicates; traces `exp1_plain/traces/`). Scored: `exp1_plain/score_plain.py` → `exp1_plain/EXP1_PLAIN_DEBATE.md` (script checked first: with D1 traces in place of B4 it reproduces Exp 1 exactly). **Exploratory:** B4 72.7% vs MV 70.3%: +2.5 pp [+1.0, +4.0], McNemar 48 / 22, p = 0.0026; B4 vs D1 (72.9%): −0.2 pp [−1.6, +1.4], 31 / 33, p = 0.90. B4 changes more verdicts than D1 (512 vs 441 of 1,146) and caves more for every judge (4B 25.3 vs 19.1%, 9B 27.2 vs 20.7%, gpt-oss 43.6 vs 39.0%) but also corrects more (52.1 / 58.8 / 65.8% vs 45.7 / 54.5 / 56.7%). Health: 4B cut off 7.1% (forced 9.4%), 0 kept previous. Cost $0.84. Nothing deleted.
