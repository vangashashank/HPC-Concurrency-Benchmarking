# HPC Assignment 3 — Submission readiness audit

**Student:** V. Shashank  
**Roll number:** SE23UCSE205  
**Course:** High-Performance Computing  
**Audit date:** 19 November 2026  
**Verdict:** **READY WITH LIMITATIONS**. The implementation, measured throughput, report, and clean packaging are complete. The original assignment also requires cache misses per million operations using `perf`; all 900 Mac runs lack that mandatory metric.

## Scope and original requirement

I inspected the two-page original assignment PDF, rather than relying only on the request summary. It specifies C++23 or Java, four concurrent structures, five workloads, the nine thread counts 1–16, 10 seconds, five-run average MOPS, keys 1–2,000,000, 50% prefill, and cache misses per million operations using `perf`. It does **not** require a PDF report or prescribe an archive name. The project's 500,000-key prefill interprets “one million nodes, 50% prefill” as 500,000 initially present unique keys. The benchmark does not enforce a one-million-node cap: observed final sizes reach 1,744,129. Because the assignment wording does not clarify whether one million is a capacity cap, this is a **review warning**, not a proven implementation failure.

## Required-file and evidence checklist

The **Included in ZIP** column refers to the new `SE23UCSE205_HPC_Assignment_3.zip`, after final verification. `PASS` means the named file or file group exists, was checked, and is included. The raw and perf file groups contain 900 distinct files each.

| Component | Expected File | Exists | Valid | Included in ZIP | Action Needed |
| --- | --- | --- | --- | --- | --- |
| Build | `CMakeLists.txt` | Yes | **PASS** | Yes | None |
| C++ interface | `include/IConcurrentSet.hpp` | Yes | **PASS** | Yes | None |
| C++ interface | `include/ConcurrentBST.hpp` | Yes | **PASS** | Yes | None |
| C++ interface | `include/ConcurrentAVL.hpp` | Yes | **PASS** | Yes | None |
| C++ interface | `include/ConcurrentTreap.hpp` | Yes | **PASS** | Yes | None |
| C++ interface | `include/ConcurrentSkipList.hpp` | Yes | **PASS** | Yes | None |
| C++ implementation | `src/ConcurrentBST.cpp` | Yes | **PASS** | Yes | None |
| C++ implementation | `src/ConcurrentAVL.cpp` | Yes | **PASS** | Yes | None |
| C++ implementation | `src/ConcurrentTreap.cpp` | Yes | **PASS** | Yes | None |
| C++ implementation | `src/ConcurrentSkipList.cpp` | Yes | **PASS** | Yes | None |
| C++ implementation | `src/Benchmark.cpp` | Yes | **PASS** | Yes | None |
| Correctness tests | `tests/CorrectnessTests.cpp` | Yes | **PASS** | Yes | None |
| Automation | `scripts/run_experiments.py` | Yes | **PASS** | Yes | None |
| Automation | `scripts/analyze_results.py` | Yes | **PASS** | Yes | None |
| Automation | `scripts/generate_report.py` | Yes | **PASS** | Yes | None |
| Automation | `scripts/slurm_task.py` | Yes | **PASS** | Yes | None |
| Automation | `scripts/slurm_array.sh` | Yes | **PASS** | Yes | None |
| Automation | `scripts/merge_slurm_results.py` | Yes | **PASS** | Yes | None |
| Documentation | `README.md` | Yes | **PASS** | Yes | None |
| Documentation | `docs/IMPLEMENTATION.md` | Yes | **PASS** | Yes | None |
| Documentation | `docs/REPORT.md` | Yes | **PASS** | Yes | None |
| Documentation | `docs/VALIDATION.md` | Yes | **PASS** | Yes | None |
| Documentation | `docs/SUBMISSION_AUDIT.md` | Yes | **PASS** | Yes | None |
| Official campaign | `results/mac-m5-full/manifest.json` | Yes | **PASS** | Yes | None |
| Official campaign | `results/mac-m5-full/runs.csv` | Yes | **PASS** | Yes | None |
| Official campaign | `results/mac-m5-full/analysis/summary.csv` | Yes | **PASS** | Yes | None |
| Official campaign | `results/mac-m5-full/analysis/speedup.csv` | Yes | **PASS** | Yes | None |
| Run evidence | `results/mac-m5-full/raw/*.csv (900 files)` | Yes | **PASS** | Yes | None |
| Counter-status evidence | `results/mac-m5-full/perf/*.log (900 files)` | Yes | **PASS** | Yes | None |
| Analysis figure | `results/mac-m5-full/analysis/100-0-0_mops.svg` | Yes | **PASS** | Yes | None |
| Analysis figure | `results/mac-m5-full/analysis/100-0-0_speedup.svg` | Yes | **PASS** | Yes | None |
| Analysis figure | `results/mac-m5-full/analysis/100-0-0_cache.svg` | Yes | **PASS** | Yes | None |
| Analysis figure | `results/mac-m5-full/analysis/90-9-1_mops.svg` | Yes | **PASS** | Yes | None |
| Analysis figure | `results/mac-m5-full/analysis/90-9-1_speedup.svg` | Yes | **PASS** | Yes | None |
| Analysis figure | `results/mac-m5-full/analysis/90-9-1_cache.svg` | Yes | **PASS** | Yes | None |
| Analysis figure | `results/mac-m5-full/analysis/50-25-25_mops.svg` | Yes | **PASS** | Yes | None |
| Analysis figure | `results/mac-m5-full/analysis/50-25-25_speedup.svg` | Yes | **PASS** | Yes | None |
| Analysis figure | `results/mac-m5-full/analysis/50-25-25_cache.svg` | Yes | **PASS** | Yes | None |
| Analysis figure | `results/mac-m5-full/analysis/30-35-35_mops.svg` | Yes | **PASS** | Yes | None |
| Analysis figure | `results/mac-m5-full/analysis/30-35-35_speedup.svg` | Yes | **PASS** | Yes | None |
| Analysis figure | `results/mac-m5-full/analysis/30-35-35_cache.svg` | Yes | **PASS** | Yes | None |
| Analysis figure | `results/mac-m5-full/analysis/0-50-50_mops.svg` | Yes | **PASS** | Yes | None |
| Analysis figure | `results/mac-m5-full/analysis/0-50-50_speedup.svg` | Yes | **PASS** | Yes | None |
| Analysis figure | `results/mac-m5-full/analysis/0-50-50_cache.svg` | Yes | **PASS** | Yes | None |
| Optional PDF | `docs/REPORT.pdf` | No | **WARNING** | No | Recommended only; original assignment does not require PDF. |
| Required cache metric | `900 perf cache-miss values per million operations` | No measured values | **FAIL** | No; blank fields retained | Obtain permitted hardware counters or submit with this limitation clearly disclosed. |
| DGX access check | `Cluster /proc/sys/kernel/perf_event_paranoid` | Not inspected | **NOT VERIFIED** | N/A | User reports value 4; independently verify on DGX if access is granted. |

## Independent validation results

- **File inventory:** 1,994 original project files were inventoried and SHA-256 baselined before adding this audit. The checklist has 47 rows: 44 PASS, one WARNING, one FAIL, and one NOT VERIFIED. It covers 42 named required files and 1,800 individual per-run evidence files. Missing mandatory files: **0**. Missing optional files: **1** (`docs/REPORT.pdf`). Invalid files: **0**.
- **Source and tests:** All 11 mandatory CMake/header/source files and six automation scripts are nonempty. CMake registers `correctness` and `benchmark_smoke`. `ctest --test-dir build-mac --output-on-failure` passed **2/2**; a fresh macOS Release configure/build in `/private/tmp/hpc-assignment3-audit-build` also compiled and passed **2/2**. This was a short smoke test, not a rerun of the 900-run campaign. Python scripts parsed successfully; `bash -n` passed for the SLURM script; the SLURM task mapper returned **180** configurations. The DGX SLURM deployment was not executed in this audit.
- **Run matrix:** `runs.csv` has **900** unique run identities covering exactly **180** structure/workload/thread configurations with five distinct run IDs each. All four structures, five workloads, and nine requested thread counts occur. There are **0** duplicates, **0** absent required run fields, **0** missing raw CSVs, and **0** missing perf-status logs.
- **Run validity:** Every run requests **10 seconds**, prefill **500,000**, seed 42, and zero warmup. Actual elapsed times range from **10.000021541** to **10.003557584** seconds. Completed-operation counts range from **1,964,817** to **106,373,405**, all positive and equal to the sum of attempted operations. All 900 MOPS values are finite, positive, and agree with `completed_operations / elapsed_s / 1,000,000`. Each aggregate row matches its single raw CSV record on identity, settings, counts, MOPS, and final size.
- **Analysis:** The **180** summary means, sample standard deviations, and speedups were independently recomputed from the run CSV and match. All **180** rows in `speedup.csv` match the summary. All **15** SVGs parse as XML. The ten throughput/speedup figures exist. Each of the five cache figures says **“No valid measurements”** and **“Scope: unavailable”**; the empty axes are not plotted measurements. All 900 cache-count fields are blank and all 180 summary groups have zero valid cache runs.
- **Report:** `docs/REPORT.md` contains methodology, Apple M5 MacBook Air hardware (10 CPU cores, 16 GB, macOS 26.5.1, Apple Clang 21), implementation details, measured mean ± SD tables for all 180 groups, 45 workload/thread winners, speedup analysis, figures, limitations, and conclusions. I checked **180** throughput cells, **45** winner cells, **80** displayed speedup cells, and **8** read/write ratio cells against the CSVs. Its **30** local links resolve. The older campaign manifest records CPU model `arm`; the report transparently identifies the Apple M5 using this Mac's hardware inventory. No report PDF is present, and the original assignment does not require one.
- **README and reproducibility:** `README.md` has build dependencies, CMake/CTest commands, benchmark CLI, automated runs, analysis, SLURM, and the unavailable-cache explanation. Its six local links resolve. The documented CLI flags and SLURM script paths match the scripts inspected. The present Mac dataset is separate from Linux/SLURM results.

## Archive findings

The existing `hpc-assignment-3.zip` was inspected **without modification**: **1,906** entries, valid CRC/readability, no duplicate or unsafe paths, no missing local counterparts, and no byte mismatches with the corresponding project files. It contains the latest pre-audit report, all 900 official raw CSVs, and all 15 SVGs. Its two packaging issues are: **(1)** four generated `build-mac/` files, including executable binaries, are unnecessary for a source-and-data submission; **(2)** it predates this new audit and therefore lacks `docs/SUBMISSION_AUDIT.md`. No `.DS_Store`, Python cache, duplicate ZIP, key-file names, or obvious private-key/API-token patterns were found in its paths or inspected text. This is a targeted scan, not a proof that arbitrary text cannot contain sensitive information.

The clean submission copy excludes generated `build/` and `build-mac/` trees, unrelated partial local result directories, `.DS_Store`, Python caches, and temporary files. It retains source, tests, scripts, report, this audit, the complete official campaign including raw CSVs and perf-status logs, analysis SVGs, and the separately labeled smoke/validation evidence. The original project and original ZIP are preserved.

**Final ZIP verification:** **PASS** — the new `../SE23UCSE205_HPC_Assignment_3.zip` has 1,902 files under one meaningful root directory. It passed CRC/readability, safe-path, required-file, and extraction checks. The extracted files matched the staging files and their source counterparts by SHA-256. It contains exactly 900 official raw CSVs, 900 corresponding perf-status logs, and 15 analysis SVGs, including this audit. It has no `build/`, `build-mac/`, `.DS_Store`, Python cache, duplicate archive, or obvious secret-key pattern. Final ZIP packaging issues: **0**. The original `hpc-assignment-3.zip` remains unchanged.

## Remaining assignment limitations and recommendations

1. **Mandatory cache metric unavailable (FAIL):** The original PDF asks for cache misses per million operations using `perf`. The 900 Apple M5 throughput runs have **no** hardware counter values. Blank is **unavailable**, never zero. The user reports the university DGX cluster uses `perf_event_paranoid=4`, but this audit did not connect to the cluster or independently confirm that setting. Submission should disclose the missing metric exactly as the report does; completing it would require permitted hardware-counter access and separate Linux measurements.
2. **One-million-node wording (WARNING):** Prefill is 500,000, while some update-heavy runs grow past one million nodes. The README and report document this interpretation. Confirm with the instructor if a hard maximum of one million nodes was intended.
3. **Optional PDF (WARNING):** `docs/REPORT.pdf` is absent. The assignment PDF does not require a PDF report. Add one only if the submission portal or instructor asks for it.
4. **Cluster execution (NOT VERIFIED):** SLURM scripts were inspected and syntax-checked, but DGX execution and perf permissions were not tested here. Do not label the Mac throughput as DGX performance.

The verdict remains **READY WITH LIMITATIONS** because the required hardware cache-miss metric is absent. No benchmark results were invented or rerun, and no implementation or existing report file was changed.
