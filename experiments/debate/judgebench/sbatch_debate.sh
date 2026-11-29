#!/bin/bash
# Debate on split pairs, 2 rounds, evidence + plain conditions, model by model. Needs a finished round 0.
# Resumable. Submit ONLY after the round-0 gate passes (>= 5% competence-backed headroom).
#   cd ~/experiment && sbatch debate_experiment/judgebench/sbatch_debate.sh
#SBATCH -p gpu
#SBATCH --gres=gpu:1
#SBATCH -c 8
#SBATCH --mem=30G
#SBATCH -t 0-08:00
#SBATCH -J jb-debate
#SBATCH -o debate_experiment/judgebench/runs/debate/slurm-debate-%j.out
set -euo pipefail
export HF_HOME=$HOME/hf_home HF_HUB_OFFLINE=1 VLLM_USE_FLASHINFER_SAMPLER=0
export PATH=$HOME/envs/debate-vllm/bin:$PATH
PY=$HOME/envs/debate-vllm/bin/python
D=$HOME/experiment/debate_experiment/judgebench
R0=$D/runs/full; OUT=$D/runs/debate; mkdir -p "$OUT"
for R in 1 2; do
  for M in qwen3.5-4b qwen3.5-9b gpt-oss-20b; do
    echo "=== $(date) round $R $M"
    "$PY" "$D/debate.py" --round "$R" --model "$M" --r0 "$R0" --out "$OUT"
  done
done
"$PY" "$D/score.py" --r0 "$R0" --debate "$OUT"
echo "=== done $(date)"
