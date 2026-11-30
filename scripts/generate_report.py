#!/usr/bin/env python3
"""Build the final Markdown report only from a complete measured campaign."""
import argparse
import csv
import json
import os
from pathlib import Path

STRUCTURES = ("bst", "avl", "treap", "skiplist")
WORKLOADS = ("100-0-0", "90-9-1", "50-25-25", "30-35-35", "0-50-50")
THREADS = (1, 2, 4, 6, 8, 10, 12, 14, 16)


def read_csv(path):
    with path.open(newline="") as stream:
        return list(csv.DictReader(stream))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--results-dir", type=Path, default=Path("results"))
    parser.add_argument("--output", type=Path, default=Path("docs/REPORT.md"))
    parser.add_argument("--require-cache", action="store_true", help="refuse a report with any missing cache count")
    args = parser.parse_args()
    manifest = json.loads((args.results_dir / "manifest.json").read_text())
    runs = read_csv(args.results_dir / "runs.csv")
    summary = read_csv(args.results_dir / "analysis" / "summary.csv")
    expected_keys = {(s, w, t, r) for s in STRUCTURES for w in WORKLOADS for t in THREADS for r in range(1, 6)}
    actual_keys = {(r["structure"], r["workload"], int(r["threads"]), int(r["run_id"])) for r in runs}
    if manifest.get("planned_runs") != 900 or len(runs) != 900 or actual_keys != expected_keys:
        parser.error("final report requires all 900 distinct official runs")
    if any(float(r["duration_requested_s"]) != 10 or int(r["prefill"]) != 500000 or int(r["completed_operations"]) <= 0 for r in runs):
        parser.error("runs must use ten seconds, 500000 prefilled keys, and complete operations")
    cache_valid_runs = sum(bool(r["cache_misses_scoped_per_million"] or r["perf_stat_cache_misses_whole_process_per_million"]) for r in runs)
    on_macos = manifest.get("cache_miss_status") == "unavailable_on_macos"
    if args.require_cache and cache_valid_runs != 900:
        parser.error(f"cache-miss data available for only {cache_valid_runs}/900 runs")
    by_key = {(r["structure"],r["workload"],int(r["threads"])):r for r in summary}
    expected_groups = {(s,w,t) for s in STRUCTURES for w in WORKLOADS for t in THREADS}
    if set(by_key) != expected_groups or len(summary) != len(expected_groups) or any(int(r["repetitions"]) != 5 for r in summary):
        parser.error("analysis summary must contain 180 groups of five runs")
    result_link = Path(os.path.relpath(args.results_dir.resolve(), args.output.parent.resolve())).as_posix()
    chart_link = f"{result_link}/analysis"
    lines = [
        "# HPC Assignment 3 - Measured report", "",
        ("**Cache measurement status:** unavailable on macOS. Linux perf was not run; all cache-miss values are blank in the data and shown as N/A here."
         if on_macos else
         f"**Cache measurement status:** {cache_valid_runs}/900 runs have hardware cache counts. Missing values are shown as N/A; the cache-miss portion of the assignment remains pending until all counts are available."
         if cache_valid_runs < 900 else "**Cache measurement status:** all 900 runs have hardware cache counts."), "",
        "## Environment", "",
        f"- Platform: {manifest.get('platform', 'unavailable')}",
        *([f"- macOS version: {manifest.get('macos_version', 'unavailable')}"] if on_macos else []),
        f"- CPU model: {manifest.get('cpu_model', 'unavailable')}",
        *([f"- CPU cores: {manifest.get('cpu_cores_total', 'unavailable')} total ({manifest.get('performance_cores', 'unavailable')} performance, {manifest.get('efficiency_cores', 'unavailable')} efficiency)"] if on_macos else []),
        f"- Logical CPUs: {manifest.get('logical_cpus', 'unavailable')}",
        f"- Compiler: {manifest.get('compiler_version', 'unavailable')}",
        f"- Build type and benchmark compile flags: {manifest.get('build_type', 'unavailable')}; {manifest.get('benchmark_compile_flags', manifest.get('compiler_flags', 'unavailable'))}",
        f"- Benchmark SHA-256: {manifest.get('benchmark_sha256', 'unavailable')}",
        f"- perf version: {manifest.get('perf_version', 'unavailable')}", "",
        "## Interpretation and method", "",
        "The assignment's 'one million nodes, 50% prefill' is interpreted as a target universe of one million distinct keys and exactly 500,000 initially inserted keys. Initial keys are sampled without replacement, while timed operations draw uniformly from 1..2,000,000. This choice is necessary because the assignment does not specify an occupancy or key-distribution model.", "",
        "Each configuration used a fresh process, five ten-second repetitions, and the requested thread counts. Throughput is completed operations divided by actual elapsed seconds and one million. Tables report the mean and sample standard deviation of MOPS; speedup divides each mean by its one-thread mean. Cache misses are normalized for each run before averaging. Counter scope is shown with every cache value.", "",
        "## Results", "",
    ]
    for workload in WORKLOADS:
        lines.extend([f"### Workload {workload}", "",
                      f"![Throughput for {workload}]({chart_link}/{workload}_mops.svg)", "",
                      f"![Cache misses for {workload}]({chart_link}/{workload}_cache.svg)", "",
                      f"![Speedup for {workload}]({chart_link}/{workload}_speedup.svg)", "",
                      "| Structure | Threads | MOPS mean ± SD | Speedup | Cache misses / million | Counter scope |",
                      "| --- | ---: | ---: | ---: | ---: | --- |"])
        for structure in STRUCTURES:
            for thread_count in (1,16):
                row = by_key[(structure,workload,thread_count)]
                cache = row["mean_cache_misses_per_million"]
                cache_text = f"{float(cache):.1f}" if cache else "N/A"
                lines.append(f"| {structure} | {thread_count} | {float(row['mean_mops']):.3f} ± {float(row['sd_mops']):.3f} | {float(row['speedup_vs_one_thread']):.2f}x | {cache_text} | {row['cache_scope']} |")
        best_one = max(STRUCTURES, key=lambda s: float(by_key[(s,workload,1)]["mean_mops"]))
        best_sixteen = max(STRUCTURES, key=lambda s: float(by_key[(s,workload,16)]["mean_mops"]))
        lines.extend(["", f"Highest measured mean throughput: {best_one} at one thread; {best_sixteen} at 16 threads. Full nine-thread-count values are in `{result_link}/analysis/summary.csv`.", ""])
    lines.extend([
        "## Concurrency and limitations", "",
        (f"All four structures use a shared mutex: concurrent readers share the lock and modifications acquire it exclusively. This simplifies correctness but serializes updates and can limit scaling or starve writers. Benchmark occupancy changes during update-heavy runs. Background work, CPU frequency, allocation, and thread scheduling can alter results. This Mac has {manifest.get('cpu_cores_total', 'an unavailable number of')} CPU cores, so configurations above that count oversubscribe the CPU. No hardware cache counter data were collected on macOS."
         if on_macos else
         "All four structures use a shared mutex: concurrent readers share the lock and modifications acquire it exclusively. This simplifies correctness but serializes updates and can limit scaling or starve writers. Benchmark occupancy changes during update-heavy runs. Background work, CPU frequency, allocation, thread scheduling, and virtualization can alter the results. Timed-worker perf counters include worker-loop and synchronization costs; whole-process perf estimates also include prefill and validation. The plotted counter scope must be considered when comparing structures."), "",
        "The correctness suite checks invariants and phased concurrent outcomes. Post-run validation alone does not prove linearizability.", "",
        "## Evidence", "",
        f"Raw CSV and perf-log locations are listed in `{result_link}/runs.csv`. Aggregate data and machine metadata are in `{result_link}/runs.csv` and `{result_link}/manifest.json`. The full numeric summary and speedup data are in `{chart_link}/summary.csv` and `{chart_link}/speedup.csv`.", "",
    ])
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text("\n".join(lines))
    print(f"Wrote {args.output} from 900 measured runs; cache counts {cache_valid_runs}/900")


if __name__ == "__main__":
    main()
