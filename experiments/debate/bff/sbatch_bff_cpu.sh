#!/bin/bash
# CPU steps of the BFF chain: gate (stop rule), score, or finalize (writes the failure reason if the chain broke).
#   sbatch -J bff-gate  sbatch_bff_cpu.sh gate     <r0 dir> <results file>
#   sbatch -J bff-score sbatch_bff_cpu.sh score    <r0 dir> <results file> <debate dir>
#   sbatch -J bff-final sbatch_bff_cpu.sh finalize <r0 dir> <results file> <chain ids file>
#SBATCH -p general
#SBATCH -c 2
#SBATCH --mem=8G
#SBATCH -t 0-01:00
#SBATCH -o debate_experiment/bff/runs/slurm-%x-%j.out
set -uo pipefail
PY=$HOME/envs/debate-vllm/bin/python
D=$HOME/experiment/debate_experiment/bff
STEP=$1; R0=$2; RES=$3
echo "=== $(date) $STEP"
case "$STEP" in
  gate)     "$PY" "$D/gate.py" --r0 "$R0" --results "$RES" ;;
  score)    "$PY" "$D/score_bff.py" --r0 "$R0" --debate "$4" --out "$RES" ;;
  finalize) "$PY" "$D/finalize.py" --results "$RES" --ids "$4" ;;
esac
RC=$?
echo "=== done $(date) (exit $RC)"
exit $RC
