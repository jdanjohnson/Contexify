"""Summarize matched expanded runs and resample whole fictional cases."""

import argparse
from collections import defaultdict
from pathlib import Path
from random import Random
from statistics import mean, median

from contexify.workspace import read_json


SYSTEMS = ("none", "keyword", "vector", "hybrid", "contexify", "graphiti", "mem0")


def paired_interval(first, second, *, draws=5000):
    if first.keys() != second.keys():
        raise ValueError("systems must be scored on the same tasks")
    clusters = defaultdict(list)
    for (seed, case, task), outcome in first.items():
        cluster = (None if case == "northside-suite" else seed, case)
        clusters[cluster].append(int(outcome) - int(second[seed, case, task]))
    blocks = [(sum(values), len(values)) for values in clusters.values()]
    if len(blocks) < 2:
        return None
    generator = Random(0)
    estimates = []
    for _ in range(draws):
        sample = generator.choices(blocks, k=len(blocks))
        estimates.append(sum(x for x, _ in sample) / sum(n for _, n in sample))
    estimates.sort()
    return estimates[int(draws * .025)], estimates[min(draws - 1, int(draws * .975))]


def load_runs(root, seeds):
    return {
        seed: {name: result for mode in ("local", "graphiti", "mem0")
               for name, result in read_json(root / str(seed) / f"{mode}-results.json").items()}
        for seed in seeds
    }


def ingest(result):
    if "extraction_seconds" in result:
        return result["extraction_seconds"] + result["ingest_seconds"], result["extraction_usage"]
    return result.get("ingest_seconds", result.get("shared_index_build_seconds", 0)), result.get("ingest_usage", {})


def report(runs):
    print("| System | Passes by seed | Grounded | Recall@8 | Median retrieval | Leaks |")
    print("|---|---|---:|---:|---:|---:|")
    totals = {}
    for name in SYSTEMS:
        rows = [(seed, row) for seed, run in runs.items() for row in run[name]["rows"]]
        totals[name] = {(seed, row["case"], row["task"]): row["pass"] for seed, row in rows}
        passes = " / ".join(f"{run[name]['metrics']['passed']}/{run[name]['metrics']['tasks']}"
                            for run in runs.values())
        recall = mean(row["recall"] for _, row in rows if "recall" in row)
        retrieval = median(row["retrieval_ms"] for _, row in rows)
        grounded = sum(row["grounded_pass"] for _, row in rows)
        leaks = sum(row["leak"] for _, row in rows)
        print(f"| {name} | {passes} | {grounded}/{len(rows)} | {recall:.3f} | {retrieval:.2f} ms | {leaks} |")

    categories = sorted({row["category"] for run in runs.values() for row in run["contexify"]["rows"]})
    print("\n| Category | " + " | ".join(SYSTEMS) + " |")
    print("|---|" + "---:|" * len(SYSTEMS))
    for category in categories:
        cells = []
        for name in SYSTEMS:
            values = [row["pass"] for run in runs.values() for row in run[name]["rows"]
                      if row["category"] == category]
            cells.append(f"{sum(values)}/{len(values)}")
        print(f"| {category} | " + " | ".join(cells) + " |")

    for name in SYSTEMS:
        if name != "contexify":
            score = mean(totals["contexify"].values()) - mean(totals[name].values())
            low, high = paired_interval(totals["contexify"], totals[name])
            print(f"Contexify − {name}: {100 * score:+.1f} pp [{100 * low:+.1f}, {100 * high:+.1f}]")

    print("\n| Seed | System | Ingest time | Ingest input / output tokens | Ingest cost | Answer cost |")
    print("|---|---|---:|---:|---:|---:|")
    for seed, run in runs.items():
        for name in SYSTEMS:
            seconds, usage = ingest(run[name])
            answering = run[name]["metrics"]["answer_usage"]
            print(f"| {seed} | {name} | {seconds:.2f} s | "
                  f"{usage.get('prompt_tokens', 0):,} / {usage.get('completion_tokens', 0):,} | "
                  f"${usage.get('cost', 0):.4f} | ${answering['cost']:.4f} |")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("root", type=Path)
    parser.add_argument("seeds", nargs="+", type=int)
    args = parser.parse_args()
    report(load_runs(args.root, args.seeds))


if __name__ == "__main__":
    main()
