"""Summarize matched expanded runs and resample whole fictional cases."""

import argparse
from collections import defaultdict
from pathlib import Path
from random import Random
from statistics import mean, median

from contexify.workspace import read_json

from .trace import attached_ids


SYSTEMS = ("none", "keyword", "vector", "hybrid", "contexify", "graphiti", "mem0")


def paired_interval(first, second, *, draws=5000):
    if first.keys() != second.keys():
        raise ValueError("systems must be scored on the same tasks")
    clusters = defaultdict(list)
    for (seed, case, task), outcome in first.items():
        cluster = (None if case == "northside-suite" or case.startswith("timeline-") else seed, case)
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


def load_runs(root, seeds, *, local_only=False):
    modes = ("local",) if local_only else ("local", "graphiti", "mem0")
    return {
        seed: {name: result for mode in modes
               for name, result in read_json(root / str(seed) / f"{mode}-results.json").items()}
        for seed in seeds
    }


def ingest(result):
    if "extraction_seconds" in result:
        return result["extraction_seconds"] + result["ingest_seconds"], result["extraction_usage"]
    return result.get("ingest_seconds", result.get("shared_index_build_seconds", 0)), result.get("ingest_usage", {})


def fact_metrics(rows):
    def total(key):
        return sum(row[key] for row in rows)

    eligible = [r for r in rows if "recall" in r]
    claims = total("claims")
    links = sum(
        len(set(claim["cited"]) & attached_ids(row["answer"]))
        for row in rows for claim in row["judge"]["value"]["claims"]
    ) if all("judge" in row for row in rows) else total("citation_links")
    return {
        "tasks": len(rows),
        "rule_passes": total("pass"),
        "semantic_passes": total("semantic_pass"),
        "rule_judge_agree": sum(r["pass"] == r["semantic_pass"] for r in rows),
        "hit": mean(r["hit"] for r in eligible) if eligible else None,
        "recall": mean(r["recall"] for r in eligible) if eligible else None,
        "mrr": mean(r["rr"] for r in eligible) if eligible else None,
        "required": (total("required_matches"), total("required_count")),
        "accuracy": (total("correct_claims"), claims),
        "wrong": (total("wrong_claims"), claims),
        "unverified": (total("unverified_claims"), claims),
        "precision": (total("supported_links"), links),
        "support": (total("traced_claims"), claims),
        "unsupported": (claims - total("traced_claims"), claims),
        "gold_coverage": (total("cited_gold_ids"), total("gold_ids")),
        "leaks": total("leak"),
    }


def percentage(ratio):
    n, d = ratio
    return f"{n}/{d} ({n / d:.1%})" if d else "—"


def print_fact_table(rows_by_system):
    print("| System | Hit/Recall/MRR@8 | Rule pass | Semantic pass | Required matched | Correct claims | Wrong | Unverified | Citation precision | Support recall | Unsupported facts | Gold coverage | Rule/judge agreement | Leaks |")
    print("|---|" + "---:|" * 13)
    for name, rows in rows_by_system.items():
        m = fact_metrics(rows)
        retrieval = "/".join(f"{m[k]:.3f}" if m[k] is not None else "—" for k in ("hit", "recall", "mrr"))
        fields = [percentage((m[k], m["tasks"])) for k in ("rule_passes", "semantic_passes")]
        fields += [percentage(m[k]) for k in ("required", "accuracy", "wrong", "unverified", "precision",
                                              "support", "unsupported", "gold_coverage")]
        print(f"| {name} | {retrieval} | " + " | ".join(fields) +
              f" | {percentage((m['rule_judge_agree'], m['tasks']))} | {m['leaks']} |")


def report_timeline(runs):
    systems = tuple(name for name in SYSTEMS if name in next(iter(runs.values())))
    for suite in ("existing", "loop", "combined"):
        print(f"\n## {suite.title()}\n")
        matches = {name: [(seed, r) for seed, run in runs.items() for r in run[name]["rows"]
                          if suite == "combined" or r["suite"] == suite] for name in systems}
        rows = {name: [r for _, r in matched] for name, matched in matches.items()}
        print_fact_table(rows)
        print("\nRule / semantic passes by seed:\n")
        print("| Seed | " + " | ".join(systems) + " |")
        print("|---|" + "---:|" * len(systems))
        for seed in runs:
            cells = []
            for name in systems:
                subset_rows = [r for row_seed, r in matches[name] if row_seed == seed]
                m = fact_metrics(subset_rows)
                cells.append(f"{m['rule_passes']} / {m['semantic_passes']} of {m['tasks']}")
            print(f"| {seed} | " + " | ".join(cells) + " |")
        for subset in ("category", "checkpoint"):
            print(f"\n{subset.title()} breakdown (rule / semantic passes):\n")
            print("| " + subset.title() + " | " + " | ".join(systems) + " |")
            print("|---|" + "---:|" * len(systems))
            for key in sorted({r[subset] for r in rows["contexify"]}):
                parts = [[r for r in rows[name] if r[subset] == key] for name in systems]
                cells = [f"{sum(r['pass'] for r in batch)} / {sum(r['semantic_pass'] for r in batch)} of {len(batch)}"
                         for batch in parts]
                print(f"| {key} | " + " | ".join(cells) + " |")
        for measure in ("pass", "semantic_pass"):
            print(f"\nPaired 95% intervals ({measure}):\n")
            outcomes = {name: {(seed, r["case"], r["task"]): r[measure] for seed, r in matched}
                        for name, matched in matches.items()}
            for name in systems:
                if name == "contexify":
                    continue
                a, b = outcomes["contexify"], outcomes[name]
                diff = mean(a.values()) - mean(b.values())
                low, high = paired_interval(a, b)
                print(f"- Contexify − {name}: {100 * diff:+.1f} pp [{100 * low:+.1f}, {100 * high:+.1f}]")
    print("\n## Deadline spot-check\n")
    print("| System | Date + attached gold | Agree with semantic pass + all claims traced |")
    print("|---|---:|---:|")
    for name in systems:
        sample = [r for run in runs.values() for r in run[name]["rows"] if r["deadline_spot"] is not None]
        agrees = sum(r["deadline_spot"] == (r["semantic_pass"] and r["claims"] > 0
                                           and r["traced_claims"] == r["claims"]) for r in sample)
        print(f"| {name} | {sum(r['deadline_spot'] for r in sample)}/{len(sample)} | {agrees}/{len(sample)} |")
    rows_by_system = {name: [r for run in runs.values() for r in run[name]["rows"]] for name in systems}
    if any("format_retries" in r["response"] for rows in rows_by_system.values() for r in rows):
        print("\n## Answer format and tool usage\n")
        print("| System | Answer retries | Invalid after retry | Search calls | Open calls | Successful opens |")
        print("|---|---:|---:|---:|---:|---:|")
        for name, rows in rows_by_system.items():
            responses = [r["response"] for r in rows]
            retries = sum(r.get("format_retries", 0) for r in responses)
            invalid = sum(r.get("format_invalid", False) for r in responses)
            calls = [step for r in responses for step in r.get("tools", ())]
            opens = [step for step in calls if step["tool"] == "open"]
            print(f"| {name} | {retries} | {invalid} | {sum(s['tool'] == 'search' for s in calls)} | "
                  f"{len(opens)} | {sum(bool(s['results']) for s in opens)} |")
    print("\n## Ingest and usage\n")
    print("| Seed | System | Ingest seconds | Median retrieval | Answer/tool summed seconds | Ingest input / output tokens | Ingest cost | Answer cost | Judge cost |")
    print("|---|---|---:|---:|---:|---:|---:|---:|---:|")
    spend = 0
    for seed, run in runs.items():
        for name in systems:
            result = run[name]
            checkpoints = result["checkpoints"].values()
            seconds = sum(block.get("ingest_seconds", 0) for block in checkpoints)
            shared = " shared" if any(block.get("shared_index") for block in checkpoints) else ""
            counts = [sum(c.get("ingest_usage", {}).get(key, 0) for c in checkpoints)
                      for key in ("prompt_tokens", "completion_tokens", "cost")]
            answer, judge = [sum(row[k].get("usage", {}).get("cost", 0) or 0 for row in result["rows"])
                             for k in ("response", "judge")]
            spend += counts[2] + answer + judge
            retrieval = median(r["retrieval_ms"] for r in result["rows"])
            answer_seconds = sum(r["response"]["seconds"] for r in result["rows"])
            print(f"| {seed} | {name} | {seconds:.2f}{shared} | {retrieval:.2f} ms | {answer_seconds:.2f} | "
                  f"{counts[0]:,} / {counts[1]:,} | "
                  f"${counts[2]:.4f} | ${answer:.4f} | ${judge:.4f} |")
    print(f"\nProvider-reported total: ${spend:.4f}")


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
    parser.add_argument("--timeline", action="store_true")
    parser.add_argument("--local-only", action="store_true", help="report a five-system local timeline run")
    args = parser.parse_args()
    if args.local_only and not args.timeline:
        parser.error("--local-only requires --timeline")
    (report_timeline if args.timeline else report)(load_runs(args.root, args.seeds, local_only=args.local_only))


if __name__ == "__main__":
    main()
