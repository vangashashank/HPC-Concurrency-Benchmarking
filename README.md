# Concurrent data structures benchmarking in C++23

Four concurrent ordered sets—binary search tree (BST), AVL tree, treap, and skip list—implemented in C++23 and compared across five operation mixes and nine thread counts. Each structure supports `contains`, `insert`, and `remove`. Readers hold a shared `std::shared_mutex` lock; updates hold an exclusive lock for the complete operation. The [implementation notes](docs/IMPLEMENTATION.md) explain invariants and ownership.

## Measured results

The included [Apple M5 MacBook Air report](docs/REPORT.md) analyzes **900 completed ten-second runs**: four structures × five workloads × nine thread counts × five repetitions. The run starts with 500,000 unique keys sampled from the domain 1–2,000,000. MOPS counts completed operation *attempts* divided by measured elapsed seconds and one million. Tables report the mean and sample standard deviation across five runs; speedup divides each group mean by that structure/workload's one-thread mean.

| Workload (contains–insert–remove %) | Highest mean at 1 thread (MOPS) | Highest mean at 16 threads (MOPS) |
| --- | ---: | ---: |
| 100-0-0 | AVL 10.454 | AVL 3.409 |
| 90-9-1 | AVL 6.202 | AVL 0.673 |
| 50-25-25 | AVL 5.254 | AVL 0.418 |
| 30-35-35 | BST 4.750 | AVL 0.371 |
| 0-50-50 | BST 4.328 | BST 0.479 |

These are measured mean rankings, without a significance test. Every structure/workload combination had its highest mean at one thread; 16-thread speedups ranged from **0.072× to 0.469×**. The coarse lock is a plausible contributor to poor scaling, while scheduling, allocation, and the M5's mixed performance/efficiency cores may also matter. See the report for the full nine-thread-count tables, variability, occupancy changes, and limits on causal interpretation.

![Throughput for the read-only workload](results/mac-m5-full/analysis/100-0-0_mops.svg)

**Cache misses are unavailable, not zero.** Linux `perf` was not run on macOS, so all 900 cache-counter fields are blank. The university DGX cluster's `perf_event_paranoid=4` setting has been reported, but this repository contains no DGX measurements. No hardware cache-miss result was fabricated.

## Repository contents

- `include/`, `src/`: C++23 interfaces, four implementations, and benchmark CLI.
- `tests/`: deterministic and concurrent correctness tests.
- `scripts/`: resumable experiment runner, CSV/SVG analysis, report generator, and Linux SLURM array/merger workflow.
- `results/mac-m5-full/`: official 900-run aggregate CSV, 900 individual raw CSVs, per-run perf-status logs, metadata, summaries, and 15 SVG plots.
- `results/macos-apple-m5/smoke/` and `validation/`: separately labeled short checks, not official ten-second results.
- `docs/`: [final report](docs/REPORT.md), [implementation notes](docs/IMPLEMENTATION.md), [validation record](docs/VALIDATION.md), and [submission audit](docs/SUBMISSION_AUDIT.md).

## Build and test

Requires CMake **3.20+**, a C++23-capable compiler (Apple Clang 21 was used for the Mac campaign), a C++ standard library and threads implementation, and Python 3 for experiment/analysis scripts. Python analysis uses only the standard library and writes SVG directly. On a Linux host, install your distribution's C++ toolchain, CMake, Python 3, and `perf` only if hardware counters are permitted.

```bash
cmake -S . -B build -DCMAKE_BUILD_TYPE=Release
cmake --build build -j
ctest --test-dir build --output-on-failure
```

CTest registers `correctness` and a short `benchmark_smoke` test. The correctness suite checks boundary and duplicate keys, a `std::set` oracle, concurrent insert/remove phases, mixed operations, and invariants. It does not constitute a general linearizability proof. Build products are ignored by Git.

## Benchmark CLI

Run one fresh-process configuration after building:

```bash
./build/benchmark --structure avl --threads 4 --workload 90-9-1 --duration 10 --prefill 500000 --seed 42 --run-id 1 --warmup 0 --output /tmp/hpc-a3-one-run.csv
```

Allowed workloads: `100-0-0`, `90-9-1`, `50-25-25`, `30-35-35`, `0-50-50`. Requested thread counts in the assignment are 1, 2, 4, 6, 8, 10, 12, 14, 16. The benchmark samples initial keys without replacement, uses per-worker random streams, starts workers together, times with `steady_clock`, and validates the resulting structure after timing. Warmup is read-only if requested. The Mac campaign used seed 42 and zero warmup. The original manifest labels the CPU generically as `arm`; the report documents the Apple M5 hardware identity from the same machine's inventory.

## Existing data and independent analysis

The measured data are already checked in. Read [runs.csv](results/mac-m5-full/runs.csv), [summary.csv](results/mac-m5-full/analysis/summary.csv), and [speedup.csv](results/mac-m5-full/analysis/speedup.csv). To regenerate summaries **without replacing the committed analysis**, choose a separate output directory:

```bash
python3 scripts/analyze_results.py --input results/mac-m5-full/runs.csv --output-dir /tmp/hpc-a3-analysis
```

The [report](docs/REPORT.md) includes comparisons for every workload and thread count, existing SVGs, and the complete measurement limitations. The `raw_file` and `perf_log` columns in `runs.csv` point to the corresponding run evidence.

## New experiments and Linux SLURM

The official Mac campaign need not be rerun. To start an independent local campaign, use a new output directory; `--resume` preserves valid completed runs after interruption. The defaults are the full 900-run matrix, ten seconds, 500,000 initial keys, and five repetitions:

```bash
python3 scripts/run_experiments.py --benchmark build/benchmark --output-dir results/new-campaign --resume
```

On Linux, hardware cache misses are attempted through per-worker `perf_event_open`; the runner may also use `perf stat` for a clearly labeled whole-process fallback. Permission denial leaves cache fields blank. Counter scope is never mixed silently in a group mean. New Linux results must stay separate from `results/mac-m5-full/`.

A SLURM array maps the 180 structure/workload/thread configurations to task IDs 0–179, with five repetitions per task. From a Linux checkout built with C++23, set the result root and submit according to your site's account and partition rules:

```bash
python3 scripts/slurm_task.py --count
export HPC_RESULT_ROOT=results/slurm-campaign
mkdir -p "$HPC_RESULT_ROOT/logs"
sbatch --job-name=hpc-a3 --array=0-179%1 --nodes=1 --ntasks=1 --cpus-per-task=16 --time=00:10:00 --output="$HPC_RESULT_ROOT/logs/%A_%a.out" scripts/slurm_array.sh
```

After the tasks finish, merge and analyze them in that separate result root:

```bash
python3 scripts/merge_slurm_results.py --input-root "$HPC_RESULT_ROOT"
python3 scripts/analyze_results.py --input "$HPC_RESULT_ROOT/runs.csv" --output-dir "$HPC_RESULT_ROOT/analysis"
```

The included throughput measurements were collected on a 10-core Apple M5 MacBook Air with 16 GB memory, macOS 26.5.1, and Apple Clang 21. They are **not** DGX/Linux performance data. The 12-, 14-, and 16-worker settings oversubscribe this Mac's CPU cores. The assignment's “one million nodes, 50% prefill” wording is interpreted as 500,000 initially present keys; the implementation does not impose a hard one-million-node cap. The [submission audit](docs/SUBMISSION_AUDIT.md) records this ambiguity and the missing mandatory cache-miss metric.
