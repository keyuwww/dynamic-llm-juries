#!/bin/bash
# Feasibility pilot for an extra judge (phi-4 FP8 or granite-3.3-8b): frozen round-0 prompt on the 20 pilot items.
#   sbatch -J bff-div-<model> sbatch_diversity.sh <model>
#SBATCH -p gpu
#SBATCH --gres=gpu:1
#SBATCH -c 8
#SBATCH --mem=30G
#SBATCH -t 0-01:30
#SBATCH -o debate_experiment/bff/runs/slurm-%x-%j.out
set -uo pipefail
export HF_HOME=$HOME/hf_home HF_HUB_OFFLINE=1 VLLM_USE_FLASHINFER_SAMPLER=0
export PATH=$HOME/envs/debate-vllm/bin:$PATH
PY=$HOME/envs/debate-vllm/bin/python
D=$HOME/experiment/debate_experiment/bff
M=$1
nvidia-smi --query-gpu=name,memory.total --format=csv
echo "=== $(date) diversity pilot $M"
"$PY" "$D/diversity_round0.py" --model "$M" --out "$D/runs/diversity_pilot" --chunk 32 --max-new-tokens 4096 --max-model-len 12288
RC=$?
if [ $RC -ne 0 ]; then
  echo "=== retry $M with max-model-len 8192, gpu-mem 0.92"
  "$PY" "$D/diversity_round0.py" --model "$M" --out "$D/runs/diversity_pilot" --chunk 16 --max-new-tokens 4096 --max-model-len 8192 --gpu-mem 0.92
  RC=$?
fi
nvidia-smi --query-gpu=memory.used --format=csv
echo "=== done $(date) (exit $RC)"
exit $RC
