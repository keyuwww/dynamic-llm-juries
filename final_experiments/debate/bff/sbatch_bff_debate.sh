#!/bin/bash
# BFF debate round for one model (D1 evidence + self-revision in one model load), on split items.
#   sbatch -J bff-d<round>-<model> sbatch_bff_debate.sh <round> <model> <r0 dir> <debate out dir>
#SBATCH -p gpu
#SBATCH --gres=gpu:1
#SBATCH -c 8
#SBATCH --mem=30G
#SBATCH -t 0-04:00
#SBATCH -o debate_experiment/bff/runs/slurm-%x-%j.out
set -uo pipefail
export HF_HOME=$HOME/hf_home HF_HUB_OFFLINE=1 VLLM_USE_FLASHINFER_SAMPLER=0
export PATH=$HOME/envs/debate-vllm/bin:$PATH
PY=$HOME/envs/debate-vllm/bin/python
D=$HOME/experiment/debate_experiment/bff
R=$1; M=$2; R0=$3; OUT=$4
declare -A CHUNK=( [qwen3.5-4b]=64 [qwen3.5-9b]=32 [gpt-oss-20b]=64 )
echo "=== $(date) debate round $R $M"
"$PY" "$D/bff_debate.py" --round "$R" --model "$M" --r0 "$R0" --out "$OUT" --conds evidence,self --chunk "${CHUNK[$M]}"
RC=$?
echo "=== done $(date) (exit $RC)"
exit $RC
