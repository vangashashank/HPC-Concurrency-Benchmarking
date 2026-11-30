# HPC Assignment 3: Concurrent ordered sets on an Apple M5 MacBook Air

**Report prepared:** 17 November 2026  
**Measured dataset:** 900 completed runs; 180 configurations; five repetitions per configuration.  
**Measurement status:** throughput and speedup complete. Hardware cache misses unavailable on macOS (0/900 valid counts).

## Abstract

We compared a concurrent binary search tree (BST), AVL tree, treap, and skip list on an Apple M5 MacBook Air using five operation mixes and 1–16 worker threads. Every configuration was measured five times for ten seconds after preloading 500,000 distinct keys. The highest one-thread mean was 10.454 million operations per second (MOPS) for the AVL tree under the read-only workload. The AVL tree had the highest mean in three of five workloads at one thread and four of five at 16 threads. Every structure and workload attained its highest mean with one thread; 16-thread throughput was 0.072–0.469 times its one-thread baseline. These results are consistent with substantial costs from shared synchronization and scheduling, but the dataset has no direct lock-wait, CPU-frequency, or cache-counter measurements with which to assign causality. No cache-miss result is reported.

## 1. Implementations

Each structure implements a set of unique integer keys with `contains`, `insert`, and `remove`. `contains` acquires a shared `std::shared_mutex` lock. Insertion and removal acquire an exclusive lock that covers the whole operation. The benchmark validates the structure after the timed interval; validation is outside the measured time. The locking scheme gives simple whole-operation synchronization and permits simultaneous readers, while updates are serialized.

| Structure | Representation and update rule | Checked invariant |
| --- | --- | --- |
| BST | Ordinary node-linked binary search tree; deletion handles zero, one, or two children | Strict key ordering and node count |
| AVL | Height-balanced tree with single and double rotations | Ordering, recorded heights, balance factors, and count |
| Treap | BST with seeded priorities and rotations | BST ordering, min-heap priority order, and count |
| Skip list | Multiple ordered levels with geometric node heights | Order at every level, level membership, and count |

The BST, AVL tree, and treap use `std::unique_ptr` for tree nodes. The skip list owns nodes through its bottom level. The BST can degrade to linear-depth searches under adverse insertion order; AVL height is bounded, while treap and skip-list height are probabilistic. Those algorithmic differences are present alongside the same coarse lock policy, so throughput differences cannot be attributed to one mechanism alone. [Implementation details](IMPLEMENTATION.md) and [source code](../src/) document the structures.

## 2. Experimental environment

| Item | Recorded or inspected value |
| --- | --- |
| Computer | Apple M5 MacBook Air, model Mac17,3 |
| CPU | Apple M5; 10 cores: 4 performance and 6 efficiency; 10 logical CPUs |
| Memory | 16 GB |
| Operating system | macOS 26.5.1, arm64 |
| Compiler | Apple Clang 21.0.0 (`clang-2100.1.1.101`) via `/usr/bin/c++` |
| Build | C++23, CMake Release; benchmark compile flags `-O3 -DNDEBUG -std=c++23 -arch arm64` |
| GPU | Not used by this CPU benchmark |

The campaign [manifest](../results/mac-m5-full/manifest.json) records the platform, compiler, Release flags, and ten logical CPUs. Its `cpu_model` field says `arm`, because the original runner recorded a generic processor name. A hardware inventory query on the same Mac identifies the machine as an Apple M5 MacBook Air with 4 performance cores, 6 efficiency cores, and 16 GB of memory. The report uses that observed hardware identity without editing the manifest or any measurement. CPU affinity, clock state, and background load were not recorded.

## 3. Experimental method and data checks

The tested workload labels are percentages of attempted `contains`–`insert`–`remove` operations: `100-0-0`, `90-9-1`, `50-25-25`, `30-35-35`, and `0-50-50`. For each of four structures, these five workloads, nine thread counts (1, 2, 4, 6, 8, 10, 12, 14, 16), and five run IDs, the runner launched a fresh benchmark process sequentially. Every run requested ten seconds, seed 42, zero warmup, and 500,000 initial unique keys. The benchmark samples initial keys without replacement from the 1–2,000,000 key domain. This implements the assignment's “one million nodes, 50% prefill” as 500,000 initially present keys and a one-million-node target universe; the implemented key domain itself has two million possible values.

Each worker uses an independent seeded random-number stream and samples operation type and key. A start signal releases all workers against a `steady_clock` deadline. Prefill is excluded from timing. The reported elapsed interval includes worker completion and joining; post-run validation is excluded. `completed_operations` counts attempts, including unsuccessful insertions and removals. For run *i*, throughput is `completed_operations_i / elapsed_seconds_i / 1,000,000` MOPS. For each five-run group we report the arithmetic mean and **sample** standard deviation of run MOPS. Speedup at *t* threads is the group mean at *t* divided by the group mean at one thread for the same structure and workload. This is a ratio of means, not a mean of five paired ratios.

The [aggregate run CSV](../results/mac-m5-full/runs.csv) has 900 distinct configuration/run-ID keys, exactly five repetitions in each of 180 groups, no missing configuration, and no nonfinite or nonpositive throughput. No required run-level field is missing, and all 900 referenced raw CSVs and perf-status logs exist. All rows request 10 seconds and 500,000 prefilled keys; actual elapsed times range from 10.000022 to 10.003558 seconds. Completed-operation counts range from 1,964,817 to 106,373,405. For every run, the count equals the sum of attempted reads, insertions, and removals, and the stored MOPS agrees with completed operations divided by actual elapsed time and one million. All 900 aggregate rows agree with their raw CSVs on run identity, settings, completed operations, MOPS, and final size. All 180 means, sample standard deviations, and speedups in the [summary](../results/mac-m5-full/analysis/summary.csv) agree with independent calculations from the run CSV; the [speedup file](../results/mac-m5-full/analysis/speedup.csv) agrees with the summary. The median group coefficient of variation (sample SD / mean) is 1.65%; the maximum is 10.39% for the treap under `30-35-35` at six threads. The tables below round display values to three decimals; calculations use unrounded CSV values.

## 4. Comparative throughput results

The fastest measured mean within each workload at one and 16 threads is shown first. “Fastest” here means the largest sample mean, without a significance test.

| Workload | Highest mean at 1 thread (MOPS ± SD) | Highest mean at 16 threads (MOPS ± SD) | Winner's 16-thread speedup |
| --- | --- | --- | ---: |
| `100-0-0` | AVL: 10.454 ± 0.118 | AVL: 3.409 ± 0.050 | 0.326× |
| `90-9-1` | AVL: 6.202 ± 0.064 | AVL: 0.673 ± 0.005 | 0.109× |
| `50-25-25` | AVL: 5.254 ± 0.040 | AVL: 0.418 ± 0.003 | 0.080× |
| `30-35-35` | BST: 4.750 ± 0.115 | AVL: 0.371 ± 0.010 | 0.089× |
| `0-50-50` | BST: 4.328 ± 0.240 | BST: 0.479 ± 0.003 | 0.111× |

The highest measured mean for **every** workload and thread count appears below. Each cell gives the structure and its mean MOPS. These are numerical rankings of five-run means, not significance-tested differences. For example, BST and AVL are nearly tied at 14 threads under `30-35-35` (0.391905 versus 0.391377 MOPS before display rounding).

| Workload | 1 | 2 | 4 | 6 | 8 | 10 | 12 | 14 | 16 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `100-0-0` | AVL 10.454 | AVL 5.119 | AVL 4.252 | AVL 2.962 | AVL 2.925 | AVL 3.088 | AVL 3.435 | AVL 3.382 | AVL 3.409 |
| `90-9-1` | AVL 6.202 | AVL 2.634 | AVL 1.812 | AVL 0.893 | AVL 0.679 | AVL 0.641 | AVL 0.661 | AVL 0.676 | AVL 0.673 |
| `50-25-25` | AVL 5.254 | AVL 2.008 | AVL 1.188 | AVL 0.564 | AVL 0.414 | AVL 0.409 | AVL 0.414 | AVL 0.423 | AVL 0.418 |
| `30-35-35` | BST 4.750 | BST 1.816 | BST 1.002 | BST 0.513 | BST 0.389 | BST 0.384 | AVL 0.379 | BST 0.392 | AVL 0.371 |
| `0-50-50` | BST 4.328 | BST 1.921 | BST 0.991 | BST 0.556 | BST 0.459 | BST 0.460 | BST 0.451 | BST 0.491 | BST 0.479 |

Each cell in the following tables is mean ± sample SD MOPS across five fresh-process runs. All nine requested thread counts are included; the linked SVGs plot the same summary means.

### 4.1 Workload `100-0-0`

| Structure | 1 | 2 | 4 | 6 | 8 | 10 | 12 | 14 | 16 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| BST | 7.001 ± 0.129 | 3.399 ± 0.084 | 3.219 ± 0.063 | 2.269 ± 0.096 | 2.179 ± 0.087 | 2.257 ± 0.052 | 2.531 ± 0.168 | 2.737 ± 0.094 | 2.696 ± 0.015 |
| AVL | 10.454 ± 0.118 | 5.119 ± 0.128 | 4.252 ± 0.204 | 2.962 ± 0.114 | 2.925 ± 0.050 | 3.088 ± 0.022 | 3.435 ± 0.052 | 3.382 ± 0.079 | 3.409 ± 0.050 |
| TREAP | 5.968 ± 0.049 | 3.175 ± 0.055 | 2.660 ± 0.226 | 1.748 ± 0.111 | 1.896 ± 0.040 | 2.076 ± 0.027 | 2.287 ± 0.016 | 2.293 ± 0.066 | 2.408 ± 0.028 |
| SKIPLIST | 3.290 ± 0.021 | 2.319 ± 0.036 | 1.843 ± 0.049 | 1.221 ± 0.048 | 1.122 ± 0.024 | 1.197 ± 0.022 | 1.417 ± 0.035 | 1.525 ± 0.013 | 1.544 ± 0.030 |

Read-only searches favor AVL in mean throughput at every thread count. AVL falls from 10.454 MOPS at one thread to 3.409 at 16. Although reads can share the lock, all four structures lose throughput immediately at two threads. A modest recovery after eight threads for some structures does not restore one-thread performance.

![Throughput versus threads for workload 100-0-0](../results/mac-m5-full/analysis/100-0-0_mops.svg)

![Speedup versus threads for workload 100-0-0](../results/mac-m5-full/analysis/100-0-0_speedup.svg)

### 4.2 Workload `90-9-1`

| Structure | 1 | 2 | 4 | 6 | 8 | 10 | 12 | 14 | 16 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| BST | 4.494 ± 0.108 | 2.004 ± 0.016 | 1.441 ± 0.016 | 0.780 ± 0.006 | 0.608 ± 0.019 | 0.563 ± 0.004 | 0.570 ± 0.001 | 0.569 ± 0.009 | 0.555 ± 0.004 |
| AVL | 6.202 ± 0.064 | 2.634 ± 0.035 | 1.812 ± 0.027 | 0.893 ± 0.022 | 0.679 ± 0.005 | 0.641 ± 0.005 | 0.661 ± 0.006 | 0.676 ± 0.009 | 0.673 ± 0.005 |
| TREAP | 3.548 ± 0.024 | 1.734 ± 0.030 | 1.306 ± 0.035 | 0.659 ± 0.026 | 0.517 ± 0.008 | 0.497 ± 0.002 | 0.494 ± 0.002 | 0.491 ± 0.004 | 0.484 ± 0.004 |
| SKIPLIST | 1.967 ± 0.074 | 1.310 ± 0.029 | 0.935 ± 0.042 | 0.534 ± 0.008 | 0.426 ± 0.003 | 0.396 ± 0.002 | 0.382 ± 0.003 | 0.357 ± 0.010 | 0.327 ± 0.009 |

AVL has the largest mean at both one thread (6.202 MOPS) and 16 threads (0.673 MOPS). The nine-percent insertion and one-percent removal mix increases occupancy over the run, so comparisons with read-only results also reflect changing set size. All four 16-thread means are below 0.7 MOPS.

![Throughput versus threads for workload 90-9-1](../results/mac-m5-full/analysis/90-9-1_mops.svg)

![Speedup versus threads for workload 90-9-1](../results/mac-m5-full/analysis/90-9-1_speedup.svg)

### 4.3 Workload `50-25-25`

| Structure | 1 | 2 | 4 | 6 | 8 | 10 | 12 | 14 | 16 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| BST | 4.824 ± 0.054 | 1.811 ± 0.006 | 1.061 ± 0.008 | 0.521 ± 0.014 | 0.378 ± 0.005 | 0.381 ± 0.005 | 0.396 ± 0.005 | 0.412 ± 0.004 | 0.409 ± 0.002 |
| AVL | 5.254 ± 0.040 | 2.008 ± 0.021 | 1.188 ± 0.012 | 0.564 ± 0.019 | 0.414 ± 0.008 | 0.409 ± 0.001 | 0.414 ± 0.007 | 0.423 ± 0.003 | 0.418 ± 0.003 |
| TREAP | 3.724 ± 0.035 | 1.502 ± 0.015 | 0.805 ± 0.068 | 0.417 ± 0.013 | 0.329 ± 0.003 | 0.308 ± 0.023 | 0.326 ± 0.006 | 0.333 ± 0.008 | 0.323 ± 0.007 |
| SKIPLIST | 1.726 ± 0.073 | 0.868 ± 0.029 | 0.535 ± 0.013 | 0.291 ± 0.004 | 0.237 ± 0.002 | 0.230 ± 0.003 | 0.227 ± 0.004 | 0.215 ± 0.007 | 0.213 ± 0.002 |

AVL has the largest measured mean at one thread (5.254 MOPS) and 16 threads (0.418 MOPS). BST is close at 16 threads (0.409 MOPS). The 16-thread speedups of all four structures range from 0.080 to 0.123; the small gap between the AVL and BST means is descriptive, not a demonstrated statistical difference.

![Throughput versus threads for workload 50-25-25](../results/mac-m5-full/analysis/50-25-25_mops.svg)

![Speedup versus threads for workload 50-25-25](../results/mac-m5-full/analysis/50-25-25_speedup.svg)

### 4.4 Workload `30-35-35`

| Structure | 1 | 2 | 4 | 6 | 8 | 10 | 12 | 14 | 16 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| BST | 4.750 ± 0.115 | 1.816 ± 0.030 | 1.002 ± 0.015 | 0.513 ± 0.016 | 0.389 ± 0.005 | 0.384 ± 0.008 | 0.368 ± 0.010 | 0.392 ± 0.007 | 0.342 ± 0.020 |
| AVL | 4.167 ± 0.195 | 1.712 ± 0.012 | 0.970 ± 0.025 | 0.475 ± 0.012 | 0.379 ± 0.002 | 0.374 ± 0.002 | 0.379 ± 0.002 | 0.391 ± 0.002 | 0.371 ± 0.010 |
| TREAP | 3.437 ± 0.087 | 1.413 ± 0.025 | 0.798 ± 0.049 | 0.360 ± 0.037 | 0.309 ± 0.016 | 0.284 ± 0.027 | 0.311 ± 0.022 | 0.309 ± 0.007 | 0.305 ± 0.003 |
| SKIPLIST | 1.723 ± 0.047 | 0.814 ± 0.020 | 0.564 ± 0.016 | 0.288 ± 0.007 | 0.232 ± 0.003 | 0.219 ± 0.002 | 0.215 ± 0.001 | 0.217 ± 0.001 | 0.211 ± 0.004 |

BST leads at one thread (4.750 MOPS versus AVL’s 4.167), while AVL has the largest 16-thread mean (0.371 MOPS versus BST’s 0.342). All four 16-thread speedups are below 0.123. The ranking change is a measured mean comparison, with no significance claim.

![Throughput versus threads for workload 30-35-35](../results/mac-m5-full/analysis/30-35-35_mops.svg)

![Speedup versus threads for workload 30-35-35](../results/mac-m5-full/analysis/30-35-35_speedup.svg)

### 4.5 Workload `0-50-50`

| Structure | 1 | 2 | 4 | 6 | 8 | 10 | 12 | 14 | 16 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| BST | 4.328 ± 0.240 | 1.921 ± 0.036 | 0.991 ± 0.031 | 0.556 ± 0.019 | 0.459 ± 0.005 | 0.460 ± 0.008 | 0.451 ± 0.016 | 0.491 ± 0.003 | 0.479 ± 0.003 |
| AVL | 3.836 ± 0.031 | 1.631 ± 0.014 | 0.873 ± 0.029 | 0.490 ± 0.016 | 0.410 ± 0.003 | 0.393 ± 0.007 | 0.394 ± 0.002 | 0.402 ± 0.002 | 0.393 ± 0.008 |
| TREAP | 3.035 ± 0.242 | 1.560 ± 0.083 | 0.870 ± 0.008 | 0.534 ± 0.009 | 0.447 ± 0.003 | 0.410 ± 0.004 | 0.420 ± 0.002 | 0.424 ± 0.002 | 0.421 ± 0.003 |
| SKIPLIST | 1.584 ± 0.049 | 0.889 ± 0.005 | 0.517 ± 0.013 | 0.310 ± 0.002 | 0.264 ± 0.001 | 0.219 ± 0.015 | 0.234 ± 0.006 | 0.248 ± 0.007 | 0.249 ± 0.004 |

BST has the highest mean at both one thread (4.328 MOPS) and 16 threads (0.479 MOPS). Every timed operation attempts an update and therefore takes the exclusive lock. This workload retains 0.102–0.157 of one-thread throughput at 16 threads.

![Throughput versus threads for workload 0-50-50](../results/mac-m5-full/analysis/0-50-50_mops.svg)

![Speedup versus threads for workload 0-50-50](../results/mac-m5-full/analysis/0-50-50_speedup.svg)

## 5. Speedup and scaling

The table reports selected thread counts; the [speedup CSV](../results/mac-m5-full/analysis/speedup.csv) contains every group. A value below 1 means the multi-thread mean was lower than that structure's one-thread mean under the same workload.

| Workload | Structure | 2 threads | 4 threads | 8 threads | 16 threads |
| --- | --- | ---: | ---: | ---: | ---: |
| `100-0-0` | BST | 0.485× | 0.460× | 0.311× | 0.385× |
| `100-0-0` | AVL | 0.490× | 0.407× | 0.280× | 0.326× |
| `100-0-0` | TREAP | 0.532× | 0.446× | 0.318× | 0.403× |
| `100-0-0` | SKIPLIST | 0.705× | 0.560× | 0.341× | 0.469× |
| `90-9-1` | BST | 0.446× | 0.321× | 0.135× | 0.123× |
| `90-9-1` | AVL | 0.425× | 0.292× | 0.110× | 0.109× |
| `90-9-1` | TREAP | 0.489× | 0.368× | 0.146× | 0.136× |
| `90-9-1` | SKIPLIST | 0.666× | 0.475× | 0.216× | 0.166× |
| `50-25-25` | BST | 0.375× | 0.220× | 0.078× | 0.085× |
| `50-25-25` | AVL | 0.382× | 0.226× | 0.079× | 0.080× |
| `50-25-25` | TREAP | 0.403× | 0.216× | 0.088× | 0.087× |
| `50-25-25` | SKIPLIST | 0.503× | 0.310× | 0.138× | 0.123× |
| `30-35-35` | BST | 0.382× | 0.211× | 0.082× | 0.072× |
| `30-35-35` | AVL | 0.411× | 0.233× | 0.091× | 0.089× |
| `30-35-35` | TREAP | 0.411× | 0.232× | 0.090× | 0.089× |
| `30-35-35` | SKIPLIST | 0.472× | 0.327× | 0.135× | 0.122× |
| `0-50-50` | BST | 0.444× | 0.229× | 0.106× | 0.111× |
| `0-50-50` | AVL | 0.425× | 0.227× | 0.107× | 0.102× |
| `0-50-50` | TREAP | 0.514× | 0.287× | 0.147× | 0.139× |
| `0-50-50` | SKIPLIST | 0.561× | 0.326× | 0.167× | 0.157× |

All 20 structure–workload combinations peak at one thread. At two threads, speedups range from 0.375× to 0.705×; at 16 threads, they range from 0.072× to 0.469×. The median 16-thread speedup across the 20 combinations is 0.123×. The 12-, 14-, and 16-worker settings exceed the machine's ten CPU cores. Core oversubscription may contribute to those results, but declines are already present at two threads, so oversubscription alone does not explain the trend.

## 6. Occupancy and performance interpretation

Prefill is identical across runs, but updates change the set during timing. The following final-size summaries pool 180 runs per workload (four structures × nine thread counts × five repetitions). These are observed post-run sizes, not occupancy held constant during measurement.

| Workload | Final size: minimum | Median | Maximum |
| --- | ---: | ---: | ---: |
| `100-0-0` | 500,000 | 500,000 | 500,000 |
| `90-9-1` | 689,875 | 865,437 | 1,744,129 |
| `50-25-25` | 698,835 | 821,519 | 1,001,348 |
| `30-35-35` | 754,494 | 868,917 | 1,001,067 |
| `0-50-50` | 812,754 | 950,389 | 1,002,384 |

The `90-9-1` workload in particular ends between 689,875 and 1,744,129 keys. Its throughput therefore reflects both the operation mix and substantial set growth. The read-only workload remains at exactly 500,000 keys.

Read-only `100-0-0` is faster than update-only `0-50-50` for each structure at both one and 16 threads. The following ratios divide the read-only mean by the update-only mean for the **same** structure and thread count. They compare different operation mixes and changing occupancies, so they are descriptive rather than isolated read-versus-write costs.

| Structure | Read-only / update-only at 1 thread | Read-only / update-only at 16 threads |
| --- | ---: | ---: |
| BST | 1.62× | 5.63× |
| AVL | 2.73× | 8.67× |
| Treap | 1.97× | 5.72× |
| Skip list | 2.08× | 6.21× |

The read-heavy `90-9-1` mix also falls between the read-only and more update-heavy mixes for the AVL tree at one thread (6.202 MOPS versus 10.454 for `100-0-0` and 5.254 for `50-25-25`). At 16 threads, AVL reaches 0.673 MOPS under `90-9-1`, compared with 3.409 and 0.418 MOPS under those two mixes. The `90-9-1` set grows substantially, so the operation mix is not the only changing factor.

The common shared mutex is a plausible bottleneck: exclusive updates serialize the entire search and mutation, while even shared reads incur locking and shared-memory coordination. Update-only 16-thread speedups are just 0.102×–0.157×. Throughput also falls at two threads in the read-only workload, showing that update serialization cannot be the sole explanation. Worker RNG, repeated deadline checks, memory access, allocation for updates, operating-system scheduling, and the M5's mixed performance/efficiency cores may also matter. The experiment measured aggregate throughput, not per-operation latency, lock wait time, CPU utilization, memory bandwidth, or CPU frequency. These mechanisms are interpretations consistent with the observations, not measured causal attributions.

## 7. Hardware cache misses

**Unavailable, not zero.** All 900 run rows have blank worker-scoped and whole-process cache-miss fields. All 180 summary rows have `valid_cache_runs = 0` and `cache_scope = unavailable`. The macOS campaign did not execute Linux `perf`, and no hardware cache-miss rate, zero count, correlation, or comparison can be inferred. The existing cache SVGs are intentionally empty-data figures: [100-0-0](../results/mac-m5-full/analysis/100-0-0_cache.svg), [90-9-1](../results/mac-m5-full/analysis/90-9-1_cache.svg), [50-25-25](../results/mac-m5-full/analysis/50-25-25_cache.svg), [30-35-35](../results/mac-m5-full/analysis/30-35-35_cache.svg), and [0-50-50](../results/mac-m5-full/analysis/0-50-50_cache.svg). The university DGX Linux cluster has been reported to use `perf_event_paranoid=4`, restricting hardware-counter access there as well. That cluster setting was not measured by this macOS campaign, and no DGX counter or throughput result is included. The cache-miss portion of the assignment requires an environment with supported, permitted counters.

## 8. Limitations and reproducibility

This is one machine, one operating-system build, one compiler/build configuration, five repetitions per group, and ten-second timed intervals. The sampled standard deviation describes run-to-run spread in this dataset; no confidence intervals or hypothesis tests were calculated. Process placement, performance versus efficiency core assignment, frequency, thermal state, background work, and memory pressure were not controlled or recorded. The 16-thread setting oversubscribes the ten CPU cores. Workloads with updates change occupancy; differences across mixes cannot be interpreted as the isolated cost of reads versus writes. MOPS counts attempted operations, including unsuccessful updates; it is not a rate of successful modifications. A fresh process and seed improve reproducibility, but concurrent scheduling changes update order and structure shape. Post-run invariant checks and existing correctness tests do not constitute a general linearizability proof. Results from this Mac should not be treated as measurements of an NVIDIA DGX or any Linux host.

## 9. Conclusions

1. On this Apple M5 MacBook Air, the highest one-thread mean was the AVL tree's 10.454 MOPS under `100-0-0`; the highest 16-thread mean was also AVL under `100-0-0`, at 3.409 MOPS.
2. Mean throughput decreased when worker count rose from one to two in every structure and workload. Every one of the 20 combinations had its highest measured mean at one thread. The 16-thread speedup range was 0.072×–0.469×.
3. AVL had the largest measured mean under `100-0-0`, `90-9-1`, and `50-25-25` at one and 16 threads, and under `30-35-35` at 16 threads. BST led `30-35-35` at one thread and `0-50-50` at both endpoints. These are observed mean rankings, not universal or statistically tested claims.
4. The measurements support a throughput comparison and identify severe multi-thread scaling loss in this design. They do not identify a unique physical bottleneck or quantify cache misses.

## Evidence and files

- [Run-level results](../results/mac-m5-full/runs.csv), [campaign manifest](../results/mac-m5-full/manifest.json), and the run CSV's `raw_file` and `perf_log` columns preserve provenance for every repetition.
- [All 180 throughput groups](../results/mac-m5-full/analysis/summary.csv) and [all 180 speedups](../results/mac-m5-full/analysis/speedup.csv) contain the unrounded numerical results used here.
- The fifteen existing SVGs in [analysis](../results/mac-m5-full/analysis/) provide throughput, speedup, and unavailable-cache views for each workload.
- [Benchmark implementation](../src/Benchmark.cpp), [structure implementation notes](IMPLEMENTATION.md), and the [validation record](VALIDATION.md) describe the code and earlier correctness checks.
