#!/bin/bash
# Self-revision condition (judge sees only its own answer/solution/verdict), rounds 1 and 2 for one model. Resumable.
#   sbatch -J self-<model> sbatch_self.sh <model>
#SBATCH -p gpu
#SBATCH --gres=gpu:1
#SBATCH -c 8
#SBATCH --mem=30G
#SBATCH -t 0-03:00
#SBATCH -o debate_experiment/judgebench/runs/debate/slurm-%x-%j.out
set -euo pipefail
export HF_HOME=$HOME/hf_home HF_HUB_OFFLINE=1 VLLM_USE_FLASHINFER_SAMPLER=0
export PATH=$HOME/envs/debate-vllm/bin:$PATH
PY=$HOME/envs/debate-vllm/bin/python
D=$HOME/experiment/debate_experiment/judgebench
M=$1
for R in 1 2; do
  echo "=== $(date) self round $R $M on $(hostname) $(nvidia-smi --query-gpu=name --format=csv,noheader)"
  "$PY" "$D/debate.py" --round "$R" --model "$M" --conds self --r0 "$D/runs/full" --out "$D/runs/debate"
done
echo "=== done $(date)"
