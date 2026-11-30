# Validation record

Local development checks were run on macOS (Apple Clang 21, C++23, 15 November 2026) and in an Alpine Linux 3.21 container under Docker Desktop (GCC 14.2, 16 November 2026). The container runs Linux 7.0.12-linuxkit on a virtual ARM64 CPU. Docker's virtual CPU exposes no `cpu` hardware PMU device; an ordinary-container `perf stat -e cache-misses -- true` failed with `No permission to enable cache-misses event`. Hardware cache measurements remain unavailable here.

## Checks completed

1. Release-style Clang compilation of `correctness_tests` and `benchmark` with `-std=c++23 -O2 -Wall -Wextra -Wpedantic -pthread`: passed without warnings after the final edit.
2. Correctness tests for all four structures: passed. Includes deterministic `std::set` oracle, duplicate/missing/boundary keys, disjoint/overlapping/mixed concurrent histories, invariants, and ascending/descending BST chains.
3. AddressSanitizer and UndefinedBehaviorSanitizer build and correctness tests: passed for all four structures.
4. Two-second smoke pipeline: eight of eight runs passed (four structures, workload 50-25-25, one and two threads). Analysis wrote eight summary rows and three valid SVG charts for that workload.
5. Default prefill check: four of four runs passed with 500,000 prefilled keys and read-only workload; final size remained exactly 500,000 for each structure.
6. Five-repetition path: five of five short runs passed; analysis produced mean, sample standard deviation, and a one-thread speedup of 1.0.
7. Invalid structure input returned a nonzero exit code and a clear error. Read-only warmup preserved the initial size.
8. Python scripts passed syntax compilation with a cache path inside the workspace.
9. Linux CMake Release configuration and build: passed with GCC 14.2 after installing Alpine's `linux-headers` package for `linux/perf_event.h`.
10. Linux CTest: 2/2 tests passed (`correctness` and `benchmark_smoke`).
11. Linux two-second smoke pipeline: 8/8 runs passed across all four structures at one and two threads; analysis wrote CSV summaries and SVG plots.
12. Linux 500,000-key read-only checks: 4/4 passed, each with final size exactly 500,000.
13. Linux perf failure path: the runner recorded the permission error and left both cache-miss fields empty. No counter value was invented.
14. Linux GCC/Alpine sanitizer build configured but did not link: Alpine's GCC package lacks `libasan_preinit.o`, `libasan`, and `libubsan`. The macOS sanitizer suite above passed. Use a Linux toolchain with sanitizer runtimes if Linux sanitizer testing is required.
15. Report generator rejected the incomplete smoke dataset, as intended; it will write `docs/REPORT.md` only after a complete 900-run dataset exists. Missing cache counts will be labeled N/A unless `--require-cache` is specified.
16. Local SLURM array simulation: `slurm_task.py --count` returned 180; task IDs 0 and 1 each completed a short isolated run with simulated `SLURM_ARRAY_TASK_ID`, `SLURM_CPUS_PER_TASK`, and `SLURM_JOB_ID`. `merge_slurm_results.py --allow-partial` merged 2/2 runs; analysis wrote two summary rows and valid SVG plots with no fabricated cache values.
17. SLURM failure checks: a task requiring two threads rejected `SLURM_CPUS_PER_TASK=1`; the default merger rejected missing array tasks; the report generator rejected the two-run partial dataset. Python syntax and Bash syntax checks passed.
18. Cache-scope analysis check: a scratch CSV with one timed-worker count and one whole-process count in the same group produced `mixed_scopes_uncomparable` and no blended mean. This synthetic fixture was kept outside the deliverable.
19. Perf-wrapper failure check: a scratch perf shim ran a real short benchmark, wrote a fake counter to its log, then exited nonzero. The runner retained the benchmark's throughput and left the whole-process cache field empty. The shim and its output are outside the deliverable.

## Apple M5 workflow validation (16 November 2026)

1. The existing `build-mac/benchmark` completed 8/8 runs: four structures, workload `90-9-1`, one and four threads, one repetition, 0.5 seconds, and 10,000 prefilled keys. Raw data are under `results/macos-apple-m5/smoke/` and are **not** part of the official 900-run dataset.
2. The smoke manifest identifies Apple M5, macOS 26.5.1, ten cores (four performance, six efficiency), ten logical CPUs, Apple Clang 21, Release, and compile flags `-O3 -DNDEBUG -std=c++23 -arch arm64`. It also records the benchmark executable hash.
3. All eight scoped and whole-process cache-miss fields are blank. Aggregate rows and the manifest say `unavailable_on_macos`; per-run logs say Linux perf was not run.
4. Analysis produced eight summary rows, `summary.csv`, `speedup.csv`, and three parseable SVGs. The cache chart explicitly states that hardware cache misses are unavailable on macOS.
5. A scratch copy of the smoke data with `runs.csv` removed recovered all eight aggregate rows with `--resume`. Raw CSV hashes and modification times were unchanged. A second resume skipped all eight runs. Scratch files were removed afterward.
6. The existing `build-mac/correctness_tests` passed for BST, AVL, treap, and skip list. The report generator rejected the eight-run smoke dataset because it requires all 900 official runs.
7. A scratch copy of five runs from the pre-existing `results/mac-m5-full` directory passed the legacy-manifest migration path: all five runs were skipped, raw hashes remained unchanged, and aggregate metadata gained Apple M5 and `unavailable_on_macos`. The upgraded manifest records that the earlier manifest lacked an executable hash. The live directory was not modified by this check.

The measured Linux smoke CSVs, SVG plots, prefill checks, and perf-denial evidence remain under `validation/`. During the earlier workflow validation, the pre-existing `results/mac-m5-full` campaign had 40/900 completed rows and appeared active. That validation did not start or modify the campaign. It subsequently completed. Linux/DGX hardware perf measurements remain a separate future campaign.

## Full Apple M5 report validation (17 November 2026)

The completed `results/mac-m5-full/runs.csv` contains 900 unique runs in all 180 requested configurations, each with five repetitions, ten-second requested duration, 500,000 initial keys, seed 42, and zero warmup. Actual elapsed time ranges from 10.000022 to 10.003558 seconds. Every aggregate row matches its raw CSV on identity, settings, completed operations, MOPS, and final size. All 180 summary means, sample standard deviations, and speedups were recomputed from the 900 run-level MOPS values and match both analysis CSVs. All 15 SVG files parse as XML. Every hardware cache-miss field in the 900 runs is blank; all 180 summary groups report zero valid cache runs.

The final academic report is `docs/REPORT.md`. It identifies the machine as an Apple M5 MacBook Air using the same machine's hardware inventory, while explaining the older manifest's generic `arm` CPU label. The source code, aggregate and raw measurements, analysis CSVs, and SVGs were left unchanged during report preparation.
