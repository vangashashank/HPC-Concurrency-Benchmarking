# Implementation notes

## Set semantics and synchronization

All sets contain unique integer keys. `insert` returns true only when a new key was added; `remove` returns true only when a key existed; `contains` reports membership. The benchmark uses the assignment domain 1..2,000,000. Each operation obtains a single shared or exclusive lock covering its entire traversal and mutation. This gives a clear linearization point inside the critical section and prevents concurrent access to freed nodes. `size` and `validate` also take shared locks. Destructors require that all client threads have joined. The implementation is coarse-grained locking; it is neither lock-free nor fine-grained.

## Structures

| Structure | Insertion/deletion | Invariant checked by `validate` |
| --- | --- | --- |
| BST | Node links; deletion handles leaf, one child, and in-order successor for two children | Strict key order, unique nodes, count |
| AVL | Height updates, single/double rotations on insertion and deletion | BST order, stored heights, balance factor in [-1,1], count |
| Treap | Deterministic SplitMix64 priority stream and rotations; deletion rotates target downward | BST order, min-heap priority order, count |
| Skip list | Top-down predecessor search, geometric levels, splice/unsplice and delete | Strict order at every level, higher-level node membership in level 0, count |

The BST, AVL, and treap own nodes with `std::unique_ptr`. The skip list deletes each node once along level 0. Priorities and skip-list levels are generated under the exclusive lock. Since concurrent insert order depends on scheduling, shape is deterministic for a given serialized operation order and seed, but may differ between concurrent runs.

The ordinary BST can become very deep under sorted input. Its worst-case operation cost is O(n), an inherent tradeoff of an unbalanced BST. Its traversal, deletion, validation, and destruction are iterative so a long chain does not exhaust the call stack. The other structures provide logarithmic expected or bounded height behavior under their respective assumptions.

## Benchmark timing

Prefill uses a partial Fisher-Yates shuffle of all 2,000,000 candidate keys and inserts the first `--prefill` choices. This gives exactly distinct initial keys. Workers instantiate independent `std::mt19937_64` generators and counters, announce readiness, and wait for a release/acquire start signal. The main thread publishes a `steady_clock` deadline, releases all workers, then joins them. Each worker checks the deadline before every operation. Elapsed time runs from the start publication through joining, so scheduler delays and lock wait are included. Operation counts include attempts, whether or not insertion/deletion succeeds. MOPS is completed attempts divided by actual elapsed seconds and 1e6.

Warmup, if requested, performs only `contains` calls before worker setup. It preserves the exact prefill size. There is no per-operation logging or shared RNG/counter. Final validation occurs after timing. The benchmark checks invariants, but that check alone does not establish linearizability; the phased concurrent histories in tests check known outcomes for overlapping inserts and deletes.

## Counter scope

On Linux, a thread opens a `PERF_COUNT_HW_CACHE_MISSES` event for itself before start, then resets/enables it just before the loop and disables/reads it immediately after. We accept a sum only when all worker counters succeed. This counter omits kernel/hypervisor events. It can still include per-worker RNG, clock checks, lock handling, and allocation inside the timed loop, which are real benchmark costs. The external `perf stat` wrapper measures the entire process and is explicitly a fallback estimate. If the two measures disagree, their scopes differ; do not compare them as identical quantities.

The SLURM array runs one configuration per task, with five repetitions in that task. A concurrency limit of one array task prevents this campaign from scheduling its own benchmarks simultaneously. Each task has a separate output directory. The merge step verifies shared CPU model, operating system, compiler, seed, timing, and prefill settings. It preserves each run's hostname, SLURM job ID, raw CSV, and perf log. A missing cache count stays missing; groups with both timed-worker and whole-process cache scopes do not receive a blended mean.

## Tests and limitations

The tests cover duplicates, missing keys, boundaries, all deletion forms, a 50,000-operation `std::set` oracle per structure, disjoint and overlapping concurrent phases, and mixed concurrent stress with post-run invariant and membership checks. The phased tests establish exact successful update counts under known outcomes; they are not a general linearizability checker. AddressSanitizer/UBSan can check memory safety where supported. All reported throughput is contingent on target hardware, OS, compiler flags, and workload occupancy; the repository ships no fabricated full-run measurements.
