#!/bin/bash
# BFF round 0 or grading for one model on one L4.
#   sbatch -J bff-r0-<model> sbatch_bff.sh round0 <model> <items: pilot|all> <out dir>
#   sbatch -J bff-gr-<model> sbatch_bff.sh grade  <model> -              <out dir>
# Caps as on JudgeBench: 4,096 (Qwen) / 2,048 (gpt-oss) for round 0; 1,024 for grading. Resumable.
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
STAGE=$1; M=$2; ITEMS=$3; OUT=$4
mkdir -p "$OUT"
nvidia-smi --query-gpu=name,memory.total --format=csv
declare -A CAP=( [qwen3.5-4b]=4096 [qwen3.5-9b]=4096 [gpt-oss-20b]=2048 )
declare -A CHUNK=( [qwen3.5-4b]=64 [qwen3.5-9b]=32 [gpt-oss-20b]=64 )
echo "=== $(date) $STAGE $M"
if [ "$STAGE" = round0 ]; then
  "$PY" "$D/run_round0.py" --model "$M" --items "$ITEMS" --out "$OUT" --chunk "${CHUNK[$M]:-32}" --max-new-tokens "${CAP[$M]:-2048}"
else
  "$PY" "$D/grade.py" --grader "$M" --out "$OUT" --chunk "${CHUNK[$M]}" --max-new-tokens 1024
fi
RC=$?
echo "=== done $(date) (exit $RC)"
exit $RC
