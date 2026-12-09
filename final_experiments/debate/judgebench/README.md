# JudgeBench debate: detailed layout and run notes

This folder implements `../debate_experiment_brief.md`. It tests whether evidence-based, competence-weighted debate among three
small judges beats majority vote on pairs where only a minority of the judges is right. Results, with the H1–H3 summary and caveats, are in
`judgebench/runs/debate/RESULTS.md` (full generated tables: `RESULTS_TABLES.md`). The step-by-step log is in `PROGRESS.md`.

Nothing outside this folder was modified. Shared data (`../data/`, `../results/`) is only read.

## Layout
| path | what |
|---|---|
| `step0/` | Step 0 headroom from saved verdicts (BBEH, JudgeBench, RB2 Safety): `SUMMARY.md`, `headroom.py`, `followup.py`, CSVs |
| `external/` | Downloads: `kensho_VERDICTS/` and `judgebench_sources/` (official answer keys: MMLU-Pro, LiveBench) |
| `judgebench/jb_common.py` | Items (547 pairs, 459 questions; LiveCodeBench excluded), prompts, answer extraction, verdict parsing, vLLM engine settings |
| `judgebench/verify_reference.py` | Matches every pair to its official key → `answer_key.jsonl`; 20-pair spot-check (`spotcheck_20.md`) |
| `judgebench/run_generate.py` | Round 0 (`--stage solvejudge`): one greedy call per (judge, pair). The judge writes a brief solution, `MY ANSWER:` and `VERDICT:`. The run also saves answer and verdict log-probabilities, forces a verdict when the output is cut off, and asks a follow-up question when the MY ANSWER line is missing. Resumable. |
| `judgebench/debate.py` | Debate rounds 1–2 on split pairs, conditions `evidence` (D1–D3), `plain` (B4) and `self` (S, self-revision). Resumable. |
| `judgebench/check_round.py` | Health check of a debate round (unparsed, cut off, forced, verdict changes, sample transcripts) |
| `judgebench/score.py` | `--gate`: round-0 headroom. `--debate`: all conditions, CIs, κ, McNemar, verdict-change table, round 1 vs 2, oracle gate, agreement → `RESULTS_TABLES.md` |
| `judgebench/sbatch_round0.sh`, `sbatch_debate_round.sh`, `sbatch_self.sh` | Batch scripts used for the full run (L4 GPUs, one model per job) |
| `judgebench/runs/full/` | Round-0 outputs (`<judge>__solvejudge.jsonl`) and `GATE.md` |
| `judgebench/runs/debate/` | Debate transcripts (`<cond>_r<round>__<judge>.jsonl`), `CHECK_r*.md`, `RESULTS.md`, `RESULTS_TABLES.md`; `aborted_*/` = partial outputs from the two round-1 restarts |
| `judgebench/runs/pilot*`, `runs/loadtest` | Pilot and re-test runs (prompt v1/v2), kept for reference |

## Setup
- Judges: Qwen/Qwen3.5-4B, Qwen/Qwen3.5-9B (thinking off), openai/gpt-oss-20b (reasoning effort low), each on one NVIDIA L4.
- vLLM 0.33 in the venv `~/envs/debate-vllm`. `HF_HOME=~/hf_home`. `VLLM_USE_FLASHINFER_SAMPLER=0` (set in `jb_common.py`).
- Greedy decoding (T=0) everywhere.
- Round-0 cap: 4,096 tokens for the Qwen models, 2,048 for gpt-oss.
- Debate cap: 1,536 tokens per message.
- **Certified (solved)** = the judge's own round-0 answer equals the official key. 31 questions have symbolic LaTeX keys and count as unknown.

## How to run (from `~/experiment`)
```bash
D=debate_experiment/judgebench
python3 $D/verify_reference.py                                    # answer keys (CPU)
for M in qwen3.5-4b qwen3.5-9b gpt-oss-20b; do sbatch -J r0-$M $D/sbatch_round0.sh $M; done   # round 0
python3 $D/score.py --r0 $D/runs/full --gate                       # headroom gate (stop if < 5%)
for R in 1 2; do                                                   # debate: wait for round 1 before round 2
  for M in qwen3.5-9b qwen3.5-4b; do for C in evidence plain; do sbatch -J d$R-$M-$C $D/sbatch_debate_round.sh $R $M $C; done; done
  sbatch -J d$R-gpt-oss-20b $D/sbatch_debate_round.sh $R gpt-oss-20b
  # after the round finishes: python3 $D/check_round.py --round $R --show 5
done
for M in qwen3.5-9b qwen3.5-4b gpt-oss-20b; do sbatch -J self-$M $D/sbatch_self.sh $M; done   # self-revision (both rounds)
python3 $D/score.py --r0 $D/runs/full --debate $D/runs/debate      # → runs/debate/RESULTS_TABLES.md
```

## Conditions (all from the same round-0 calls and the same debate transcripts)
| code | condition |
|---|---|
| B1 | Best single judge (chosen in-sample, so optimistic) |
| B2 | Majority vote of round 0 |
| B3 | Round-0 vote weighted by competence (w = P(own answer string)) |
| B3o | Round-0 vote weighted by oracle (w = 1 if solved, else 0.01), no debate |
| B4 | Plain debate, 2 rounds, equal vote |
| D1 | Evidence debate, 2 rounds, equal vote |
| D2 | D1 transcripts, competence-weighted vote |
| D3 | D1 transcripts, oracle-weighted vote |
| S | Self-revision, 2 rounds (each judge sees only its own answer, solution and verdict), equal vote |

Pairs that aren't split (all judges agree) keep their round-0 verdicts in every condition.
