#!/usr/bin/env python3
"""Summarize MOPS, scaling, cache misses, and create per-workload figures."""
import argparse
import csv
from collections import defaultdict
from pathlib import Path
import statistics
import sys
from html import escape
import math

STRUCTURES = ["bst", "avl", "treap", "skiplist"]
WORKLOADS = ["100-0-0", "90-9-1", "50-25-25", "30-35-35", "0-50-50"]


def number(value):
    try:
        parsed = float(value) if value else None
        return parsed if parsed is None or math.isfinite(parsed) else None
    except (ValueError, TypeError):
        return None


def write_csv(path, rows, fields):
    with path.open("w", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=fields, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(rows)


def draw_svg(path, selected, metric, ylabel, workload):
    width, height = 900, 560
    left, right, top, bottom = 90, 230, 60, 90
    plot_width, plot_height = width-left-right, height-top-bottom
    values = [float(r[metric]) for r in selected if r[metric] != ""]
    ymax = max(values, default=1.0)
    ymax = max(ymax*1.1, 0.01)
    xmax = max((int(r["threads"]) for r in selected), default=16)
    xmax = max(xmax, 2)
    x = lambda t: left + (t-1)/(xmax-1)*plot_width
    y = lambda v: top + plot_height - v/ymax*plot_height
    parts = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}">',
             '<rect width="100%" height="100%" fill="white"/>',
             f'<text x="{left}" y="30" font-family="sans-serif" font-size="22" font-weight="bold">Workload {escape(workload)}</text>']
    for i in range(6):
        value = ymax*i/5
        yy = y(value)
        parts.append(f'<line x1="{left}" y1="{yy:.2f}" x2="{left+plot_width}" y2="{yy:.2f}" stroke="#ddd"/>')
        parts.append(f'<text x="{left-10}" y="{yy+5:.2f}" text-anchor="end" font-family="sans-serif" font-size="12">{value:.3g}</text>')
    for t in sorted({int(r["threads"]) for r in selected}):
        xx = x(t)
        parts.append(f'<line x1="{xx:.2f}" y1="{top}" x2="{xx:.2f}" y2="{top+plot_height}" stroke="#eee"/>')
        parts.append(f'<text x="{xx:.2f}" y="{top+plot_height+22}" text-anchor="middle" font-family="sans-serif" font-size="12">{t}</text>')
    parts.append(f'<line x1="{left}" y1="{top+plot_height}" x2="{left+plot_width}" y2="{top+plot_height}" stroke="#222"/>')
    parts.append(f'<line x1="{left}" y1="{top}" x2="{left}" y2="{top+plot_height}" stroke="#222"/>')
    parts.append(f'<text x="{left+plot_width/2}" y="{height-35}" text-anchor="middle" font-family="sans-serif" font-size="15">Threads</text>')
    parts.append(f'<text x="24" y="{top+plot_height/2}" transform="rotate(-90 24 {top+plot_height/2})" text-anchor="middle" font-family="sans-serif" font-size="15">{escape(ylabel)}</text>')
    colors = {"bst":"#2563eb", "avl":"#dc2626", "treap":"#16a34a", "skiplist":"#9333ea"}
    drawn = False
    for index, structure in enumerate(STRUCTURES):
        series = sorted((r for r in selected if r["structure"]==structure and r[metric]!=""), key=lambda r:r["threads"])
        if not series:
            continue
        drawn = True
        points = " ".join(f'{x(int(r["threads"])):.2f},{y(float(r[metric])):.2f}' for r in series)
        color = colors[structure]
        parts.append(f'<polyline points="{points}" fill="none" stroke="{color}" stroke-width="3"/>')
        for row in series:
            parts.append(f'<circle cx="{x(int(row["threads"])):.2f}" cy="{y(float(row[metric])):.2f}" r="4" fill="{color}"/>')
        legend_y = top+25+index*28
        parts.append(f'<line x1="{left+plot_width+30}" y1="{legend_y}" x2="{left+plot_width+55}" y2="{legend_y}" stroke="{color}" stroke-width="3"/>')
        parts.append(f'<text x="{left+plot_width+65}" y="{legend_y+5}" font-family="sans-serif" font-size="14">{structure}</text>')
    if not drawn:
        no_data = ("Hardware cache misses unavailable on macOS" if metric == "mean_cache_misses_per_million"
                   and any(r["cache_scope"] == "unavailable_on_macos" for r in selected)
                   else "No valid measurements")
        parts.append(f'<text x="{left+plot_width/2}" y="{top+plot_height/2}" text-anchor="middle" font-family="sans-serif" font-size="18">{escape(no_data)}</text>')
    if metric=="mean_cache_misses_per_million":
        scopes = {r["cache_scope"] for r in selected if r[metric]!=""}
        macos_unavailable = not scopes and any(r["cache_scope"] == "unavailable_on_macos" for r in selected)
        label = ("Hardware cache misses unavailable on macOS (Linux perf not run)" if macos_unavailable
                 else "Scope: " + (", ".join(sorted(scopes)) if scopes else "unavailable"))
        parts.append(f'<text x="{left}" y="{height-8}" font-family="sans-serif" font-size="12">{escape(label)}</text>')
    parts.append("</svg>")
    path.write_text("\n".join(parts)+"\n")


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--input", type=Path, default=Path("results/runs.csv"))
    p.add_argument("--output-dir", type=Path, default=Path("results/analysis"))
    args = p.parse_args()
    if not args.input.exists():
        p.error(f"missing input: {args.input}")
    with args.input.open(newline="") as stream:
        runs = list(csv.DictReader(stream))
    if not runs:
        p.error("no completed runs")
    grouped = defaultdict(list)
    for run in runs:
        grouped[(run["structure"], run["workload"], int(run["threads"]))].append(run)
    summaries = []
    for (structure, workload, threads), group in sorted(grouped.items()):
        mops = [float(r["mops"]) for r in group]
        cache = []
        scopes = set()
        for run in group:
            scoped = number(run.get("cache_misses_scoped_per_million"))
            whole = number(run.get("perf_stat_cache_misses_whole_process_per_million"))
            if scoped is not None:
                cache.append(scoped)
                scopes.add("timed_workers")
            elif whole is not None:
                cache.append(whole)
                scopes.add("whole_process_estimate")
        scope = next(iter(scopes)) if len(scopes)==1 else ("mixed_scopes_uncomparable" if scopes else
                "unavailable_on_macos" if all(r.get("cache_miss_status") == "unavailable_on_macos" for r in group)
                else "unavailable")
        summaries.append({
            "structure": structure, "workload": workload, "threads": threads,
            "repetitions": len(group), "mean_mops": statistics.mean(mops),
            "sd_mops": statistics.stdev(mops) if len(mops)>1 else 0.0,
            "mean_cache_misses_per_million": statistics.mean(cache) if cache and len(scopes)==1 else "",
            "valid_cache_runs": len(cache), "cache_scope": scope,
        })
    baseline = {(r["structure"],r["workload"]):r["mean_mops"] for r in summaries if r["threads"]==1}
    for row in summaries:
        one = baseline.get((row["structure"],row["workload"]))
        row["speedup_vs_one_thread"] = row["mean_mops"]/one if one else ""
    args.output_dir.mkdir(parents=True, exist_ok=True)
    fields = list(summaries[0])
    write_csv(args.output_dir / "summary.csv", summaries, fields)
    write_csv(args.output_dir / "speedup.csv", summaries, ["structure","workload","threads","repetitions","speedup_vs_one_thread"])
    for workload in WORKLOADS:
        selected = [r for r in summaries if r["workload"]==workload]
        if not selected:
            continue
        for metric, ylabel, suffix in [
            ("mean_mops", "Throughput (MOPS)", "mops"),
            ("mean_cache_misses_per_million", "Cache misses / million operations", "cache"),
            ("speedup_vs_one_thread", "Speedup vs one thread", "speedup"),
        ]:
            draw_svg(args.output_dir / f"{workload}_{suffix}.svg", selected, metric, ylabel, workload)
    print(f"Wrote summaries and plots to {args.output_dir}")


if __name__ == "__main__":
    main()
