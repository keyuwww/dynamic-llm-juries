#!/bin/bash
# Re-test the tightened solvejudge prompt (v2) + forced-verdict follow-up on the 20 pilot questions (23 pairs).
# Usage (from ~/experiment):  sbatch debate_experiment/judgebench/sbatch_retest.sh qwen3.5-4b [qwen3.5-9b ...]
# Output: runs/pilot_v2/<model>__solvejudge.jsonl (resumable), timings.jsonl, slurm log.
#SBATCH -p gpu
#SBATCH --gres=gpu:1
#SBATCH -c 8
#SBATCH --mem=30G
#SBATCH -t 0-01:30
#SBATCH -J jb-retest
#SBATCH -o debate_experiment/judgebench/runs/pilot_v2/slurm-retest-%j.out
set -uo pipefail
export HF_HOME=$HOME/hf_home HF_HUB_OFFLINE=1 VLLM_USE_FLASHINFER_SAMPLER=0
export PATH=$HOME/envs/debate-vllm/bin:$PATH
PY=$HOME/envs/debate-vllm/bin/python
D=$HOME/experiment/debate_experiment/judgebench
nvidia-smi --query-gpu=name,memory.total --format=csv
EXTRA=${EXTRA:-}   # e.g. EXTRA="--quantization fp8 --max-model-len 8192"
for M in "${@:-qwen3.5-4b}"; do
  echo "=== $(date) $M"
  "$PY" "$D/run_generate.py" --model "$M" --stage solvejudge --questions pilot --out "$D/runs/pilot_v2" --chunk 32 $EXTRA \
    || echo "!!! $M failed (exit $?)"
done
echo "=== done $(date)"
