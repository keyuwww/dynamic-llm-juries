#!/bin/bash
# Full round 0 (merged solve-then-judge, prompt v2 + forced verdict on cut-off), 1 greedy call per (judge, pair): 547 pairs x 3 judges.
# DO NOT SUBMIT until the user OKs it. Caps: CAP_4B / CAP_9B / CAP_OSS env vars, e.g.  CAP_4B=4096 sbatch ...
# Resumable: resubmit to continue (finished pairs are skipped). Then runs the 5% gate (score.py --gate).
#   cd ~/experiment && sbatch debate_experiment/judgebench/sbatch_round0.sh
#SBATCH -p gpu
#SBATCH --gres=gpu:1
#SBATCH -c 8
#SBATCH --mem=30G
#SBATCH -t 0-04:00
#SBATCH -J jb-round0
#SBATCH -o debate_experiment/judgebench/runs/full/slurm-round0-%x-%j.out
set -uo pipefail
export HF_HOME=$HOME/hf_home HF_HUB_OFFLINE=1 VLLM_USE_FLASHINFER_SAMPLER=0
export PATH=$HOME/envs/debate-vllm/bin:$PATH
PY=$HOME/envs/debate-vllm/bin/python
D=$HOME/experiment/debate_experiment/judgebench
OUT=$D/runs/full; mkdir -p "$OUT"
nvidia-smi --query-gpu=name,memory.total --format=csv
# Per-model token cap and batch size. Caps after re-test job 11110: both Qwen >20% cut off at 2048 -> 4096.
declare -A CAP=( [qwen3.5-4b]=${CAP_4B:-4096} [qwen3.5-9b]=${CAP_9B:-4096} [gpt-oss-20b]=${CAP_OSS:-2048} )
declare -A CHUNK=( [qwen3.5-4b]=64 [qwen3.5-9b]=32 [gpt-oss-20b]=64 )
# Usage: sbatch sbatch_round0.sh <model> [<model> ...]   (one job per model runs them in parallel on separate nodes)
for M in "${@:-qwen3.5-4b qwen3.5-9b gpt-oss-20b}"; do
  echo "=== $(date) $M solvejudge (prompt v3, cap ${CAP[$M]})"
  "$PY" "$D/run_generate.py" --model "$M" --stage solvejudge --questions all --out "$OUT" \
    --chunk "${CHUNK[$M]}" --max-new-tokens "${CAP[$M]}" || echo "!!! $M failed (exit $?)"
done
# gate only once all three judges have finished every pair
if [ "$(cat "$OUT"/*__solvejudge.jsonl 2>/dev/null | wc -l)" -ge $((547*3)) ]; then
  "$PY" "$D/score.py" --r0 "$OUT" --gate
fi
echo "=== done $(date)"
