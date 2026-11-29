#!/bin/bash
# Rest of the 20-question pilot (resumable): one model load per judge, stages solve(x4, T=0.7), judge, solvejudge.
#SBATCH -p gpu
#SBATCH --gres=gpu:1
#SBATCH -c 8
#SBATCH --mem=30G
#SBATCH -t 0-03:00
#SBATCH -J jb-pilot
#SBATCH -o debate_experiment/judgebench/runs/pilot/slurm-pilot-%j.out
set -uo pipefail
export HF_HOME=$HOME/hf_home HF_HUB_OFFLINE=1 VLLM_USE_FLASHINFER_SAMPLER=0
export PATH=$HOME/envs/debate-vllm/bin:$PATH
PY=$HOME/envs/debate-vllm/bin/python
D=$HOME/experiment/debate_experiment/judgebench
nvidia-smi --query-gpu=name,memory.total --format=csv
for M in qwen3.5-4b qwen3.5-9b gpt-oss-20b; do
  echo "=== $(date) $M"
  "$PY" "$D/run_generate.py" --model "$M" --stage solve,judge,solvejudge --questions pilot --out "$D/runs/pilot" --chunk 32 \
    || echo "!!! $M failed (exit $?)"
done
"$PY" "$D/analyze_pilot.py" --runs "$D/runs/pilot" || true
echo "=== done $(date)"
