#!/usr/bin/env python3
"""Sequential, reproducible benchmark matrix; perf stat is a whole-process fallback."""
import argparse
import csv
import hashlib
import itertools
import json
import math
import os
from pathlib import Path
import platform
import re
import shlex
import shutil
import subprocess
import sys
import tempfile

STRUCTURES = ["bst", "avl", "treap", "skiplist"]
WORKLOADS = ["100-0-0", "90-9-1", "50-25-25", "30-35-35", "0-50-50"]
THREADS = [1, 2, 4, 6, 8, 10, 12, 14, 16]


def command_output(command):
    try:
        result = subprocess.run(command, text=True, capture_output=True, timeout=10, check=False)
        return (result.stdout or result.stderr).strip().splitlines()[0]
    except (OSError, subprocess.TimeoutExpired, IndexError):
        return "unavailable"


def cpu_model():
    if sys.platform == "linux":
        try:
            fields = {}
            for line in Path("/proc/cpuinfo").read_text().splitlines():
                if not line.strip():
                    break
                if ":" in line:
                    key, value = line.split(":", 1)
                    fields[key.strip()] = value.strip()
            for key in ("model name", "Hardware", "Processor"):
                if fields.get(key):
                    return fields[key]
            if fields.get("CPU implementer") and fields.get("CPU part"):
                return f"{platform.machine()} (implementer {fields['CPU implementer']}, part {fields['CPU part']})"
        except OSError:
            pass
    return platform.processor() or platform.machine() or "unavailable"


def mac_hardware():
    """Read only the chip and core layout; system_profiler also exposes private IDs."""
    if sys.platform != "darwin":
        return {}
    info = {"macos_version": platform.mac_ver()[0] or "unavailable"}
    try:
        result = subprocess.run(["system_profiler", "SPHardwareDataType", "-json"],
                                text=True, capture_output=True, timeout=20, check=True)
        hardware = json.loads(result.stdout)["SPHardwareDataType"][0]
        info["cpu_model"] = hardware.get("chip_type") or cpu_model()
        match = re.fullmatch(r"proc (\d+):(\d+):(\d+):(\d+)", hardware.get("number_processors", ""))
        if match:
            info["cpu_cores_total"] = int(match.group(1))
            info["performance_cores"] = int(match.group(2))
            info["efficiency_cores"] = int(match.group(3))
    except (OSError, subprocess.SubprocessError, ValueError, KeyError, IndexError):
        info["cpu_model"] = cpu_model()
    return info


def compiler_build_info(benchmark):
    cache = benchmark.parent / "CMakeCache.txt"
    if not cache.exists():
        return {"build_type": "unavailable", "compiler": "unavailable", "compiler_flags": "unavailable (no CMakeCache.txt beside executable)"}
    values = {}
    for line in cache.read_text(errors="replace").splitlines():
        if ":" in line and "=" in line:
            name = line.split(":", 1)[0]
            if name.startswith("CMAKE_CXX_FLAGS") or name in ("CMAKE_BUILD_TYPE", "CMAKE_CXX_COMPILER"):
                values[name] = line.split("=", 1)[1]
    build_type = values.get("CMAKE_BUILD_TYPE", "unavailable")
    compiler = values.get("CMAKE_CXX_COMPILER", "c++")
    compile_commands = benchmark.parent / "compile_commands.json"
    exact_command = "unavailable"
    if compile_commands.exists():
        commands = json.loads(compile_commands.read_text())
        for entry in commands:
            if entry.get("file", "").endswith("/Benchmark.cpp"):
                exact_command = entry.get("command", entry.get("arguments", []))
                break
    tokens = shlex.split(exact_command) if isinstance(exact_command, str) and exact_command != "unavailable" else exact_command
    explicit_flags = []
    if isinstance(tokens, list):
        for index, token in enumerate(tokens):
            if token.startswith(("-O", "-D", "-std=", "-march=", "-mcpu=", "-mtune=")):
                explicit_flags.append(token)
            elif token == "-arch" and index + 1 < len(tokens):
                explicit_flags.extend((token, tokens[index + 1]))
    return {"build_type": build_type,
            "compiler": compiler,
            "compiler_flags": " ".join(x for x in [values.get("CMAKE_CXX_FLAGS", ""), values.get(f"CMAKE_CXX_FLAGS_{build_type.upper()}", "")] if x).strip() or "unavailable",
            "benchmark_compile_command": exact_command,
            "benchmark_compile_flags": " ".join(explicit_flags) or "unavailable"}


def atomic_text(path, content):
    with tempfile.NamedTemporaryFile(mode="w", dir=path.parent, prefix=f".{path.name}.",
                                     delete=False) as stream:
        temporary = Path(stream.name)
        stream.write(content)
    os.replace(temporary, path)


def write_rows(path, rows):
    if not rows:
        return
    with tempfile.NamedTemporaryFile(mode="w", newline="", dir=path.parent,
                                     prefix=f".{path.name}.", delete=False) as stream:
        temporary = Path(stream.name)
        fields = list(dict.fromkeys(key for item in rows for key in item))
        writer = csv.DictWriter(stream, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)
    os.replace(temporary, path)


def read_valid_raw(path, structure, workload, thread_count, run_id, prefill, seed, duration):
    try:
        with path.open(newline="") as stream:
            reader = csv.DictReader(stream)
            rows = list(reader)
        if len(rows) != 1:
            return None
        row = rows[0]
        if not (row["structure"] == structure and row["workload"] == workload
                and int(row["threads"]) == thread_count and int(row["run_id"]) == run_id
                and int(row["prefill"]) == prefill and int(row["seed"]) == seed
                and float(row["duration_requested_s"]) == duration
                and int(row["completed_operations"]) > 0
                and math.isfinite(float(row["mops"])) and float(row["mops"]) > 0
                and math.isfinite(float(row["elapsed_s"])) and float(row["elapsed_s"]) > 0):
            return None
        return row
    except (OSError, ValueError, KeyError, TypeError):
        return None


def annotate_row(row, raw_path, perf_path, output_dir, manifest, perf_count=None):
    operations = int(row["completed_operations"])
    row["perf_stat_cache_misses_whole_process"] = "" if perf_count is None else str(perf_count)
    row["perf_stat_cache_misses_whole_process_per_million"] = (
        "" if perf_count is None else str(perf_count * 1_000_000 / operations))
    row["cache_miss_status"] = ("available" if row.get("cache_misses_scoped_per_million")
                                or perf_count is not None else manifest["cache_miss_status"])
    row["raw_file"] = str(raw_path.relative_to(output_dir))
    row["perf_log"] = str(perf_path.relative_to(output_dir))
    row["hostname"] = manifest["hostname"]
    row["cpu_model"] = manifest["cpu_model"]
    row["slurm_job_id"] = manifest["slurm_job_id"]
    row["slurm_array_task_id"] = manifest["slurm_array_task_id"]
    return row


def parse_perf(path):
    """Parse perf stat -x, output; preserve missing/unsupported as None."""
    try:
        lines = path.read_text().splitlines()
    except OSError:
        return None
    for line in lines:
        if "cache-misses" not in line:
            continue
        fields = line.split(",")
        if len(fields) < 3 or "cache-misses" not in fields[2]:
            continue
        value = fields[0].strip()
        if re.fullmatch(r"\d+", value):
            return int(value)
    return None


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--benchmark", type=Path, default=Path("build/benchmark"))
    p.add_argument("--output-dir", type=Path, default=Path("results"))
    p.add_argument("--structures", nargs="+", choices=STRUCTURES)
    p.add_argument("--workloads", nargs="+", choices=WORKLOADS)
    p.add_argument("--threads", nargs="+", type=int)
    p.add_argument("--repetitions", type=int)
    p.add_argument("--duration", type=float)
    p.add_argument("--prefill", type=int)
    p.add_argument("--warmup", type=float, default=0)
    p.add_argument("--seed", type=int, default=42)
    p.add_argument("--smoke", action="store_true", help="2-second, two-thread-count local check")
    p.add_argument("--no-perf", action="store_true")
    p.add_argument("--resume", action="store_true", help="recover valid raw CSVs and continue a matching interrupted campaign")
    args = p.parse_args()
    structures = args.structures or (["bst"] if args.smoke else STRUCTURES)
    workloads = args.workloads or (["50-25-25"] if args.smoke else WORKLOADS)
    threads = args.threads or ([1, 2] if args.smoke else THREADS)
    repetitions = args.repetitions if args.repetitions is not None else (1 if args.smoke else 5)
    duration = args.duration if args.duration is not None else (2.0 if args.smoke else 10.0)
    prefill = args.prefill if args.prefill is not None else (1000 if args.smoke else 500000)
    if repetitions < 1 or duration <= 0 or prefill < 0 or prefill > 2_000_000 or args.warmup < 0 or args.seed < 0 or any(t < 1 for t in threads):
        p.error("invalid repetitions, duration, prefill, warmup, seed, or thread count")
    benchmark = args.benchmark.resolve()
    if not benchmark.is_file():
        p.error(f"benchmark executable missing: {benchmark}")
    output_dir = args.output_dir.resolve()
    had_contents = output_dir.exists() and any(output_dir.iterdir())
    if had_contents and not args.resume:
        p.error(f"output directory is not empty; choose a new directory or use --resume: {output_dir}")
    raw_dir = output_dir / "raw"
    perf_dir = output_dir / "perf"
    raw_dir.mkdir(parents=True, exist_ok=True)
    perf_dir.mkdir(parents=True, exist_ok=True)
    perf_present = sys.platform == "linux" and shutil.which("perf") is not None
    perf_probe = None
    if perf_present and not args.no_perf:
        perf_probe = subprocess.run(["perf", "stat", "-e", "cache-misses", "--", "true"], text=True, capture_output=True, check=False)
    use_perf = perf_probe is not None and perf_probe.returncode == 0
    hardware = mac_hardware()
    manifest = {
        "structures": structures, "workloads": workloads, "threads": threads,
        "repetitions": repetitions, "duration_s": duration, "prefill": prefill,
        "warmup_s": args.warmup, "seed": args.seed,
        "planned_runs": len(structures)*len(workloads)*len(threads)*repetitions,
        "platform": platform.platform(), "cpu_model": hardware.get("cpu_model", cpu_model()),
        "logical_cpus": os.cpu_count(), **{k: v for k, v in hardware.items() if k != "cpu_model"},
        "hostname": platform.node(), "slurm_job_id": os.environ.get("SLURM_JOB_ID", ""),
        "slurm_array_task_id": os.environ.get("SLURM_ARRAY_TASK_ID", ""),
        "benchmark_sha256": hashlib.sha256(benchmark.read_bytes()).hexdigest(),
        **compiler_build_info(benchmark),
        "perf_stat_present": perf_present, "perf_available": use_perf,
        "perf_probe_error": perf_probe.stderr.strip() if perf_probe is not None and perf_probe.returncode != 0 else "",
        "perf_version": command_output(["perf", "--version"]) if perf_present else "unavailable",
        "perf_stat_scope": "whole process, including prefill and validation",
        "scoped_counter": "Linux perf_event_open per worker; excludes kernel and hypervisor; empty if unavailable",
        "cache_miss_status": "unavailable_on_macos" if sys.platform == "darwin" else "unavailable_or_unverified_linux_perf",
    }
    manifest["compiler_version"] = command_output([manifest["compiler"] if manifest["compiler"] != "unavailable" else "c++", "--version"])
    manifest_path = output_dir / "manifest.json"
    runs_path = output_dir / "runs.csv"
    rows = []
    completed = set()
    if args.resume and manifest_path.exists():
        previous = json.loads(manifest_path.read_text())
        keys = ("structures", "workloads", "threads", "repetitions", "duration_s", "prefill", "warmup_s", "seed")
        if any(previous.get(key) != manifest[key] for key in keys):
            p.error("--resume requires the same matrix, duration, prefill, warmup, and seed")
        legacy_macos = (sys.platform == "darwin" and "benchmark_sha256" not in previous
                        and "macos_version" not in previous
                        and previous.get("cpu_model") in (platform.processor(), platform.machine())
                        and previous.get("platform") == manifest["platform"]
                        and previous.get("compiler_version") == manifest["compiler_version"]
                        and previous.get("compiler_flags") == manifest["compiler_flags"]
                        and previous.get("benchmark_compile_command") == manifest["benchmark_compile_command"])
        identity = ("platform", "cpu_model", "macos_version", "cpu_cores_total", "compiler_version",
                    "compiler_flags", "benchmark_compile_flags", "benchmark_sha256")
        if not legacy_macos and any(previous.get(key) != manifest.get(key) for key in identity):
            p.error("--resume requires the same platform, CPU, compiler, build flags, and benchmark executable")
        if legacy_macos:
            manifest["legacy_manifest_cpu_model"] = previous["cpu_model"]
            manifest["legacy_executable_hash_unverified"] = True
            print("Upgrading legacy macOS metadata; prior manifest did not record executable hash", flush=True)
        elif previous.get("legacy_executable_hash_unverified"):
            manifest["legacy_manifest_cpu_model"] = previous.get("legacy_manifest_cpu_model", "unavailable")
            manifest["legacy_executable_hash_unverified"] = True
        if runs_path.exists():
            with runs_path.open(newline="") as stream:
                previous_rows = list(csv.DictReader(stream))
            for row in previous_rows:
                try:
                    key = (row["structure"], row["workload"], int(row["threads"]), int(row["run_id"]))
                except (KeyError, ValueError):
                    p.error("runs.csv contains an invalid key")
                if key in completed:
                    p.error(f"runs.csv contains a duplicate key: {key}")
                raw_path = raw_dir / f"{key[0]}_{key[1]}_t{key[2]}_r{key[3]}.csv"
                if raw_path.exists():
                    valid = read_valid_raw(raw_path, *key, prefill, args.seed, duration)
                    if valid is None:
                        p.error(f"runs.csv refers to invalid raw CSV: {raw_path}")
                    if legacy_macos:
                        perf_path = perf_dir / f"{key[0]}_{key[1]}_t{key[2]}_r{key[3]}.log"
                        row = annotate_row(valid, raw_path, perf_path, output_dir, manifest)
                    rows.append(row)
                    completed.add(key)
    elif args.resume and had_contents and not manifest_path.exists():
        p.error("--resume requires manifest.json for existing output; cannot verify provenance")
    atomic_text(manifest_path, json.dumps(manifest, indent=2) + "\n")
    if rows and manifest.get("legacy_executable_hash_unverified"):
        write_rows(runs_path, rows)
    total = manifest["planned_runs"]
    for index, (structure, workload, thread_count, run_id) in enumerate(
        itertools.product(structures, workloads, threads, range(1, repetitions+1)), 1
    ):
        stem = f"{structure}_{workload}_t{thread_count}_r{run_id}"
        raw_path, perf_path = raw_dir / f"{stem}.csv", perf_dir / f"{stem}.log"
        if (structure, workload, thread_count, run_id) in completed and raw_path.exists():
            print(f"[{index}/{total}] SKIP completed {stem}", flush=True)
            continue
        if raw_path.exists():
            recovered = read_valid_raw(raw_path, structure, workload, thread_count, run_id,
                                       prefill, args.seed, duration)
            if recovered is not None:
                if not perf_path.exists():
                    perf_path.write_text("Recovered completed benchmark CSV; perf count unavailable\n")
                rows.append(annotate_row(recovered, raw_path, perf_path, output_dir, manifest))
                write_rows(runs_path, rows)
                print(f"[{index}/{total}] RECOVER completed {stem}", flush=True)
                continue
            if not args.resume:
                p.error(f"raw CSV already exists: {raw_path}")
            quarantine = raw_path.with_name(f"{raw_path.name}.invalid.{os.getpid()}")
            if quarantine.exists():
                p.error(f"cannot quarantine invalid raw CSV; destination exists: {quarantine}")
            raw_path.rename(quarantine)
            print(f"[{index}/{total}] quarantined invalid raw CSV as {quarantine.name}", file=sys.stderr)
        if perf_path.exists():
            if not args.resume:
                p.error(f"perf log already exists: {perf_path}")
            perf_path.rename(perf_path.with_name(f"{perf_path.name}.interrupted.{os.getpid()}"))
        command = [str(benchmark), "--structure", structure, "--threads", str(thread_count),
                   "--workload", workload, "--duration", str(duration), "--prefill", str(prefill),
                   "--seed", str(args.seed), "--run-id", str(run_id), "--warmup", str(args.warmup),
                   "--output", str(raw_path)]
        print(f"[{index}/{total}] {stem}", flush=True)
        perf_wrapper_ok = False
        if use_perf:
            wrapped = ["perf", "stat", "--no-big-num", "-x,", "-e", "cache-misses", "-o", str(perf_path), "--"] + command
            result = subprocess.run(wrapped, text=True, capture_output=True, check=False)
            perf_wrapper_ok = result.returncode == 0
            if result.returncode != 0:
                with perf_path.open("a") as log:
                    log.write(f"\nperf exit {result.returncode}\n{result.stderr}\n")
                if not raw_path.exists():
                    result = subprocess.run(command, text=True, capture_output=True, check=False)
                else:
                    # The benchmark wrote a complete result; keep throughput but discard perf.
                    result = subprocess.CompletedProcess(command, 0, result.stdout, result.stderr)
        else:
            reason = ("Hardware cache misses unavailable on macOS; Linux perf not run" if sys.platform == "darwin"
                      else manifest["perf_probe_error"] or "perf stat unavailable or disabled")
            perf_path.write_text(reason + "; no whole-process count\n")
            result = subprocess.run(command, text=True, capture_output=True, check=False)
        if result.returncode != 0 or not raw_path.exists():
            print(f"FAILED {stem}: exit={result.returncode} {result.stderr.strip()}", file=sys.stderr)
            continue
        row = read_valid_raw(raw_path, structure, workload, thread_count, run_id,
                             prefill, args.seed, duration)
        if row is None:
            print(f"FAILED {stem}: invalid benchmark CSV", file=sys.stderr)
            continue
        perf_count = parse_perf(perf_path) if perf_wrapper_ok else None
        rows.append(annotate_row(row, raw_path, perf_path, output_dir, manifest, perf_count))
        write_rows(runs_path, rows)
    print(f"Completed {len(rows)}/{total} runs. Data: {runs_path}")
    if len(rows) != total:
        sys.exit(1)


if __name__ == "__main__":
    main()
