#include "ConcurrentAVL.hpp"
#include "ConcurrentBST.hpp"
#include "ConcurrentSkipList.hpp"
#include "ConcurrentTreap.hpp"
#include <atomic>
#include <charconv>
#include <chrono>
#include <cmath>
#include <cstdint>
#include <filesystem>
#include <fstream>
#include <iostream>
#include <memory>
#include <numeric>
#include <random>
#include <stdexcept>
#include <string>
#include <thread>
#include <vector>
#ifdef __linux__
#include <linux/perf_event.h>
#include <sys/ioctl.h>
#include <sys/syscall.h>
#include <unistd.h>
#endif

namespace {
using Clock = std::chrono::steady_clock;
constexpr int max_key = 2'000'000;
struct Options {
    std::string structure, workload, output;
    int threads = 0, prefill = 500'000, run_id = 0;
    double duration = 10.0, warmup = 0.0;
    std::uint64_t seed = 1;
    int contains_pct = 0, insert_pct = 0;
};
template <typename T> T parse_int(const std::string& s) {
    T value{};
    auto [end, error] = std::from_chars(s.data(), s.data()+s.size(), value);
    if (error != std::errc{} || end != s.data()+s.size()) throw std::invalid_argument("invalid integer: " + s);
    return value;
}
double parse_float(const std::string& s) {
    std::size_t end = 0;
    double value = std::stod(s, &end);
    if (end != s.size() || !std::isfinite(value)) throw std::invalid_argument("invalid duration: " + s);
    return value;
}
Options parse(int argc, char** argv) {
    Options o;
    for (int i=1; i<argc; i+=2) {
        if (i+1 >= argc) throw std::invalid_argument(std::string("missing value for ")+argv[i]);
        std::string key=argv[i], value=argv[i+1];
        if (key=="--structure") o.structure=value;
        else if (key=="--threads") o.threads=parse_int<int>(value);
        else if (key=="--workload") o.workload=value;
        else if (key=="--duration") o.duration=parse_float(value);
        else if (key=="--prefill") o.prefill=parse_int<int>(value);
        else if (key=="--seed") o.seed=parse_int<std::uint64_t>(value);
        else if (key=="--run-id") o.run_id=parse_int<int>(value);
        else if (key=="--output") o.output=value;
        else if (key=="--warmup") o.warmup=parse_float(value);
        else throw std::invalid_argument("unknown option: "+key);
    }
    if (o.structure!="bst" && o.structure!="avl" && o.structure!="treap" && o.structure!="skiplist") throw std::invalid_argument("structure must be bst|avl|treap|skiplist");
    if (o.workload=="100-0-0") { o.contains_pct=100; o.insert_pct=0; }
    else if (o.workload=="90-9-1") { o.contains_pct=90; o.insert_pct=9; }
    else if (o.workload=="50-25-25") { o.contains_pct=50; o.insert_pct=25; }
    else if (o.workload=="30-35-35") { o.contains_pct=30; o.insert_pct=35; }
    else if (o.workload=="0-50-50") { o.contains_pct=0; o.insert_pct=50; }
    else throw std::invalid_argument("invalid workload");
    if (o.threads<1 || o.threads>1024 || o.prefill<0 || o.prefill>max_key || o.run_id<0 || o.duration<=0 || o.warmup<0 || o.output.empty())
        throw std::invalid_argument("threads must be 1..1024; prefill 0..2000000; run-id >=0; duration >0; warmup >=0; output required");
    return o;
}
std::unique_ptr<IConcurrentSet> make_set(const Options& o) {
    if (o.structure=="bst") return std::make_unique<ConcurrentBST>();
    if (o.structure=="avl") return std::make_unique<ConcurrentAVL>();
    if (o.structure=="treap") return std::make_unique<ConcurrentTreap>(o.seed);
    return std::make_unique<ConcurrentSkipList>(o.seed);
}
struct alignas(64) Counts {
    std::uint64_t contains_attempts=0, contains_successes=0;
    std::uint64_t insert_attempts=0, insert_successes=0;
    std::uint64_t remove_attempts=0, remove_successes=0;
    std::uint64_t cache_misses=0;
    bool perf_valid=false;
};
#ifdef __linux__
int open_worker_counter() {
    perf_event_attr attr{};
    attr.type = PERF_TYPE_HARDWARE;
    attr.size = sizeof(attr);
    attr.config = PERF_COUNT_HW_CACHE_MISSES;
    attr.disabled = 1;
    attr.exclude_kernel = 1;
    attr.exclude_hv = 1;
    return static_cast<int>(syscall(__NR_perf_event_open, &attr, 0, -1, -1, 0));
}
#endif
void prefill(IConcurrentSet& set, int count, std::uint64_t seed) {
    std::vector<int> keys(max_key);
    std::iota(keys.begin(), keys.end(), 1);
    std::mt19937_64 rng(seed);
    for (int i=0; i<count; ++i) {
        std::uniform_int_distribution<int> select(i, max_key-1);
        std::swap(keys[i], keys[select(rng)]);
        if (!set.insert(keys[i])) throw std::runtime_error("prefill duplicate");
    }
    if (set.size()!=static_cast<std::size_t>(count)) throw std::runtime_error("prefill size mismatch");
}
void write_result(const Options& o, const Counts& sum, double elapsed, std::size_t final_size, bool valid_perf) {
    auto path=std::filesystem::path(o.output);
    if (!path.parent_path().empty()) std::filesystem::create_directories(path.parent_path());
    std::ofstream out(path);
    if (!out) throw std::runtime_error("cannot open output: "+o.output);
    const auto ops=sum.contains_attempts+sum.insert_attempts+sum.remove_attempts;
    out << "structure,threads,workload,duration_requested_s,warmup_s,elapsed_s,prefill,seed,run_id,contains_attempts,contains_successes,insert_attempts,insert_successes,remove_attempts,remove_successes,completed_operations,mops,final_size,cache_misses_scoped,cache_misses_scoped_per_million\n";
    out.precision(12);
    out << o.structure << ',' << o.threads << ',' << o.workload << ',' << o.duration << ',' << o.warmup << ',' << elapsed << ',' << o.prefill << ',' << o.seed << ',' << o.run_id << ','
        << sum.contains_attempts << ',' << sum.contains_successes << ',' << sum.insert_attempts << ',' << sum.insert_successes << ',' << sum.remove_attempts << ',' << sum.remove_successes << ','
        << ops << ',' << (ops/elapsed/1e6) << ',' << final_size << ',';
    if (valid_perf) out << sum.cache_misses << ',' << (ops ? sum.cache_misses*1e6/static_cast<double>(ops) : 0.0);
    else out << ',';
    out << '\n';
    if (!out) throw std::runtime_error("cannot write output: "+o.output);
    std::cout << "completed_operations=" << ops << " elapsed_s=" << elapsed << " mops=" << ops/elapsed/1e6
              << " final_size=" << final_size << " scoped_perf=" << (valid_perf?"available":"unavailable") << '\n';
}
}

int main(int argc, char** argv) {
    try {
        const auto o=parse(argc, argv);
        auto set=make_set(o);
        prefill(*set, o.prefill, o.seed);
        if (o.warmup>0) {
            // Read-only warmup preserves the exact prefill at the measured start.
            std::mt19937_64 rng(o.seed ^ 0xd1b54a32d192ed03ULL);
            std::uniform_int_distribution<int> key(1,max_key);
            const auto end=Clock::now()+std::chrono::duration_cast<Clock::duration>(std::chrono::duration<double>(o.warmup));
            while (Clock::now()<end) set->contains(key(rng));
        }
        std::vector<Counts> counts(static_cast<std::size_t>(o.threads));
        std::vector<std::thread> workers;
        workers.reserve(static_cast<std::size_t>(o.threads));
        std::atomic<int> ready{0};
        std::atomic<bool> go{false};
        Clock::time_point deadline;
        for (int t=0; t<o.threads; ++t) {
            workers.emplace_back([&,t] {
                auto& c=counts[static_cast<std::size_t>(t)];
                std::mt19937_64 rng(o.seed ^ (0x9e3779b97f4a7c15ULL * static_cast<std::uint64_t>(t+1)) ^ (static_cast<std::uint64_t>(o.run_id)<<32));
                std::uniform_int_distribution<int> key(1,max_key), op(0,99);
#ifdef __linux__
                const int fd=open_worker_counter();
#endif
                ready.fetch_add(1, std::memory_order_release);
                while (!go.load(std::memory_order_acquire)) std::this_thread::yield();
#ifdef __linux__
                bool measuring = fd>=0 && ioctl(fd, PERF_EVENT_IOC_RESET, 0)==0 && ioctl(fd, PERF_EVENT_IOC_ENABLE, 0)==0;
#endif
                while (Clock::now()<deadline) {
                    int k=key(rng), choice=op(rng);
                    if (choice<o.contains_pct) { ++c.contains_attempts; c.contains_successes+=set->contains(k); }
                    else if (choice<o.contains_pct+o.insert_pct) { ++c.insert_attempts; c.insert_successes+=set->insert(k); }
                    else { ++c.remove_attempts; c.remove_successes+=set->remove(k); }
                }
#ifdef __linux__
                if (measuring && ioctl(fd, PERF_EVENT_IOC_DISABLE, 0)==0 && read(fd, &c.cache_misses, sizeof(c.cache_misses))==sizeof(c.cache_misses)) c.perf_valid=true;
                if (fd>=0) close(fd);
#endif
            });
        }
        while (ready.load(std::memory_order_acquire)<o.threads) std::this_thread::yield();
        const auto start=Clock::now();
        deadline=start+std::chrono::duration_cast<Clock::duration>(std::chrono::duration<double>(o.duration));
        go.store(true, std::memory_order_release);
        for (auto& worker:workers) worker.join();
        const auto end=Clock::now();
        const double elapsed=std::chrono::duration<double>(end-start).count();
        Counts sum;
        bool valid_perf=true;
        for (const auto& c:counts) {
            sum.contains_attempts+=c.contains_attempts; sum.contains_successes+=c.contains_successes;
            sum.insert_attempts+=c.insert_attempts; sum.insert_successes+=c.insert_successes;
            sum.remove_attempts+=c.remove_attempts; sum.remove_successes+=c.remove_successes;
            sum.cache_misses+=c.cache_misses; valid_perf &= c.perf_valid;
        }
        if (!set->validate()) throw std::runtime_error("post-run invariant check failed");
        write_result(o,sum,elapsed,set->size(),valid_perf);
    } catch (const std::exception& e) {
        std::cerr << "benchmark: " << e.what() << '\n';
        return 1;
    }
}
