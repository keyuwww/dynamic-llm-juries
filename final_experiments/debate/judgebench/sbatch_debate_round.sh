#!/bin/bash
# One debate round for one model (and optionally one condition). Resumable.
#   sbatch -J d<R>-<model>-<cond> sbatch_debate_round.sh <round> <model> [evidence|plain|evidence,plain]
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
R=$1; M=$2; CONDS=${3:-evidence,plain}
echo "=== $(date) round $R $M $CONDS on $(hostname) $(nvidia-smi --query-gpu=name --format=csv,noheader)"
"$PY" "$D/debate.py" --round "$R" --model "$M" --conds "$CONDS" --r0 "$D/runs/full" --out "$D/runs/debate"
echo "=== done $(date)"
