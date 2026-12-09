#!/bin/bash
# Full JudgeBench run: solve labels (4 samples, T=0.7) + round-0 verdicts (greedy) for the 3 GPU judges
# on all 459 non-coding questions / 547 pairs. DO NOT SUBMIT until the user confirms.
#
#   sbatch debate_experiment/judgebench/sbatch_full.sh      (from ~/experiment)
#
# Resumable: run_generate.py appends one JSONL line per finished question/pair and skips finished ones
# on restart, so resubmitting the same script continues where the last job stopped.
#SBATCH -p gpu
#SBATCH --gres=gpu:1
#SBATCH -c 8
#SBATCH --mem=30G
#SBATCH -t 0-12:00
#SBATCH -J jb-solve-judge
#SBATCH -o debate_experiment/judgebench/runs/full/slurm-%j.out

set -euo pipefail
export HF_HOME=$HOME/hf_home
export HF_HUB_OFFLINE=1            # models are already downloaded; never fetch during the job
PY=$HOME/envs/debate-vllm/bin/python
D=$HOME/experiment/debate_experiment/judgebench
OUT=$D/runs/full
mkdir -p "$OUT"
nvidia-smi --query-gpu=name,memory.total --format=csv

for M in qwen3.5-4b qwen3.5-9b gpt-oss-20b; do
  for S in solve judge; do
    echo "=== $(date) $M $S"
    "$PY" "$D/run_generate.py" --model "$M" --stage "$S" --questions all --out "$OUT" --chunk 16 \
      || echo "!!! $M $S failed (exit $?); continuing with the next one"
  done
done
"$PY" "$D/analyze_pilot.py" --runs "$OUT" || true
echo "=== done $(date)"
