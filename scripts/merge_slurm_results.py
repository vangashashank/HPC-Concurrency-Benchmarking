#!/usr/bin/env python3
"""Validate and merge per-task Slurm CSVs into one analyzable campaign."""
import argparse
import csv
import itertools
import json
from pathlib import Path
import re

from run_experiments import STRUCTURES, WORKLOADS, THREADS

FULL_MATRIX = list(itertools.product(STRUCTURES, WORKLOADS, THREADS))


def read_csv(path):
    with path.open(newline="") as stream:
        return list(csv.DictReader(stream))


def fail(parser, message):
    parser.error(message)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input-root", type=Path, default=Path("results/slurm"))
    parser.add_argument("--allow-partial", action="store_true", help="merge a small validation subset")
    args = parser.parse_args()
    root = args.input_root.resolve()
    task_dirs = sorted(path for path in root.glob("task_*") if path.is_dir() and re.fullmatch(r"task_\d{3}", path.name))
    if not task_dirs:
        fail(parser, f"no task directories under {root}")
    task_ids = {int(path.name[5:]) for path in task_dirs}
    if not args.allow_partial and task_ids != set(range(len(FULL_MATRIX))):
        missing = sorted(set(range(len(FULL_MATRIX))) - task_ids)
        fail(parser, f"expected {len(FULL_MATRIX)} task directories; missing IDs: {missing[:20]}")
    common = None
    rows = []
    job_ids, hostnames, perf_states = set(), set(), []
    keys = set()
    for task_dir in task_dirs:
        task_id = int(task_dir.name[5:])
        manifest_path, runs_path = task_dir / "manifest.json", task_dir / "runs.csv"
        if not manifest_path.is_file() or not runs_path.is_file():
            fail(parser, f"missing manifest or runs.csv in {task_dir}")
        manifest = json.loads(manifest_path.read_text())
        task_rows = read_csv(runs_path)
        if len(manifest["structures"]) != 1 or len(manifest["workloads"]) != 1 or len(manifest["threads"]) != 1:
            fail(parser, f"task {task_id} must contain exactly one configuration")
        config = (manifest["structures"][0], manifest["workloads"][0], int(manifest["threads"][0]))
        if not args.allow_partial and config != FULL_MATRIX[task_id]:
            fail(parser, f"task {task_id} has unexpected configuration {config}")
        repetitions = int(manifest["repetitions"])
        if manifest["planned_runs"] != repetitions or len(task_rows) != repetitions:
            fail(parser, f"task {task_id} is incomplete: {len(task_rows)}/{repetitions} runs")
        comparable = {key: manifest.get(key) for key in
                      ("duration_s", "prefill", "seed", "warmup_s", "repetitions", "platform", "cpu_model", "compiler_version", "compiler_flags")}
        if common is None:
            common = comparable
        elif comparable != common:
            fail(parser, f"task {task_id} differs in workload settings, CPU, OS, or compiler")
        perf_states.append(bool(manifest.get("perf_available")))
        task_run_ids = set()
        for row in task_rows:
            run_id = int(row["run_id"])
            key = (row["structure"], row["workload"], int(row["threads"]), run_id)
            if key[:3] != config or run_id not in range(1, repetitions+1) or key in keys or run_id in task_run_ids:
                fail(parser, f"duplicate or mismatched run in task {task_id}: {key}")
            if float(row["duration_requested_s"]) != float(manifest["duration_s"]) or int(row["prefill"]) != int(manifest["prefill"]) or int(row["seed"]) != int(manifest["seed"]):
                fail(parser, f"run settings disagree with manifest in task {task_id}")
            for path_field in ("raw_file", "perf_log"):
                source = task_dir / row[path_field]
                if not source.is_file():
                    fail(parser, f"missing {path_field}: {source}")
                row[path_field] = str(source.relative_to(root))
            row["hostname"] = row.get("hostname") or manifest.get("hostname", "")
            row["cpu_model"] = row.get("cpu_model") or manifest.get("cpu_model", "")
            row["slurm_job_id"] = row.get("slurm_job_id") or manifest.get("slurm_job_id", "")
            row["slurm_array_task_id"] = row.get("slurm_array_task_id") or manifest.get("slurm_array_task_id", "")
            if row["cpu_model"] != manifest["cpu_model"]:
                fail(parser, f"CPU model changed within task {task_id}")
            job_ids.add(row["slurm_job_id"])
            hostnames.add(row["hostname"])
            rows.append(row)
            task_run_ids.add(run_id)
            keys.add(key)
    if not args.allow_partial and (len(rows) != 900 or float(common["duration_s"]) != 10.0 or int(common["prefill"]) != 500000 or int(common["repetitions"]) != 5):
        fail(parser, "official merge requires 900 ten-second runs, 500000 prefilled keys, and five repetitions")
    structure_order = {name: i for i, name in enumerate(STRUCTURES)}
    workload_order = {name: i for i, name in enumerate(WORKLOADS)}
    rows.sort(key=lambda row: (structure_order[row["structure"]], workload_order[row["workload"]], int(row["threads"]), int(row["run_id"])))
    fields = list(dict.fromkeys(field for row in rows for field in row))
    with (root / "runs.csv").open("w", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)
    merged = dict(manifest)
    for field in ("hostname", "slurm_job_id", "slurm_array_task_id"):
        merged.pop(field, None)
    merged.update({"structures": [s for s in STRUCTURES if any(r["structure"] == s for r in rows)],
                   "workloads": [w for w in WORKLOADS if any(r["workload"] == w for r in rows)],
                   "threads": [t for t in THREADS if any(int(r["threads"]) == t for r in rows)],
                   "planned_runs": len(rows), "merged_task_count": len(task_dirs),
                   "expected_full_runs": 900, "hostnames": sorted(hostnames),
                   "slurm_job_ids": sorted(job_ids), "perf_available": all(perf_states),
                   "perf_available_any": any(perf_states),
                   "valid_cache_runs": sum(bool(r.get("cache_misses_scoped_per_million") or r.get("perf_stat_cache_misses_whole_process_per_million")) for r in rows)})
    (root / "manifest.json").write_text(json.dumps(merged, indent=2) + "\n")
    print(f"Merged {len(rows)} runs from {len(task_dirs)} tasks into {root / 'runs.csv'}")
    if merged["valid_cache_runs"] != len(rows):
        print(f"Cache counts available for {merged['valid_cache_runs']}/{len(rows)} runs; missing values remain empty")


if __name__ == "__main__":
    main()
