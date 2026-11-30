#!/usr/bin/env python3
"""Run one structure/workload/thread configuration from a Slurm job array."""
import argparse
import itertools
import os
from pathlib import Path
import subprocess
import sys

from run_experiments import STRUCTURES, WORKLOADS, THREADS


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--task-id", type=int, help="defaults to SLURM_ARRAY_TASK_ID")
    parser.add_argument("--count", action="store_true", help="print number of array tasks")
    parser.add_argument("--list", action="store_true", help="print array task mapping")
    parser.add_argument("--benchmark", type=Path, default=Path("build/benchmark"))
    parser.add_argument("--output-root", type=Path, default=Path("results/slurm"))
    parser.add_argument("--structures", nargs="+", choices=STRUCTURES, default=STRUCTURES)
    parser.add_argument("--workloads", nargs="+", choices=WORKLOADS, default=WORKLOADS)
    parser.add_argument("--threads", nargs="+", type=int, default=THREADS)
    parser.add_argument("--repetitions", type=int, default=5)
    parser.add_argument("--duration", type=float, default=10.0)
    parser.add_argument("--prefill", type=int, default=500000)
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--warmup", type=float, default=0.0)
    parser.add_argument("--no-perf", action="store_true")
    args = parser.parse_args()
    matrix = list(itertools.product(args.structures, args.workloads, args.threads))
    if not matrix or any(t < 1 for t in args.threads) or args.repetitions < 1 or args.duration <= 0 or not 0 <= args.prefill <= 2_000_000 or args.seed < 0 or args.warmup < 0:
        parser.error("invalid matrix, repetitions, duration, prefill, seed, or warmup")
    if args.count:
        print(len(matrix))
        return
    if args.list:
        for index, (structure, workload, threads) in enumerate(matrix):
            print(f"{index},{structure},{workload},{threads}")
        return
    task_id = args.task_id
    if task_id is None:
        try:
            task_id = int(os.environ["SLURM_ARRAY_TASK_ID"])
        except (KeyError, ValueError):
            parser.error("set SLURM_ARRAY_TASK_ID or pass --task-id")
    if not 0 <= task_id < len(matrix):
        parser.error(f"task ID must be 0..{len(matrix)-1}")
    structure, workload, threads = matrix[task_id]
    if "SLURM_CPUS_PER_TASK" in os.environ:
        try:
            allocated = int(os.environ["SLURM_CPUS_PER_TASK"])
        except ValueError:
            parser.error("invalid SLURM_CPUS_PER_TASK")
        if allocated < threads:
            parser.error(f"task needs {threads} threads, but SLURM_CPUS_PER_TASK={allocated}")
    runner = Path(__file__).with_name("run_experiments.py")
    output_dir = args.output_root / f"task_{task_id:03d}"
    command = [sys.executable, str(runner), "--benchmark", str(args.benchmark),
               "--output-dir", str(output_dir), "--structures", structure,
               "--workloads", workload, "--threads", str(threads),
               "--repetitions", str(args.repetitions), "--duration", str(args.duration),
               "--prefill", str(args.prefill), "--seed", str(args.seed),
               "--warmup", str(args.warmup), "--resume"]
    if args.no_perf:
        command.append("--no-perf")
    print(f"Slurm task {task_id}/{len(matrix)-1}: {structure} {workload} {threads} threads", flush=True)
    raise SystemExit(subprocess.call(command))


if __name__ == "__main__":
    main()
