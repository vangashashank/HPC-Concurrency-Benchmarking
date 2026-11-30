#!/usr/bin/env bash
set -euo pipefail
project_dir="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$project_dir"
: "${SLURM_ARRAY_TASK_ID:?submit with sbatch --array}"
python3 scripts/slurm_task.py --benchmark build/benchmark --output-root "${HPC_RESULT_ROOT:-results/slurm}"
