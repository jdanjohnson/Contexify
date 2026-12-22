"""Run independent answer calls against incrementally updated memory."""

from time import perf_counter

from contexify.search import Index
from contexify.workspace import atomic_write, build, documents, dumps, write_view

from .run import assess, extraction, raw_docs, usable
from .timeline import timeline


def checkpoints(records, stages):
    seen = set()
    for name, day, tasks in stages:
        visible = [row for row in records if row["observed"][:10] <= str(day)]
        eligible = {row["id"]: row for row in usable(visible)}
        if not seen <= eligible.keys():
            raise ValueError("timeline requires append-only eligibility")
        delta = [row for key, row in eligible.items() if key not in seen]
        seen = set(eligible)
        yield name, day, tasks, visible, eligible, delta


def run_timeline(args, embedder):
    records, stages = timeline(args.size, args.seed)
    destination = args.output / f"{args.systems}-results.json"
    if destination.exists():
        raise FileExistsError(f"Use a new output directory: {destination}")
    summary = {}
    proposals = {"observations": [], "touches": []}

    def evaluate(system, lookup, ingest=None):
        result = assess(system, tasks, lookup, path, args.model, as_of=day, trace_sources=eligible)
        block = summary.setdefault(system, {"rows": [], "checkpoints": {}})
        block["rows"].extend(dict(row, checkpoint=name) for row in result["rows"])
        block["checkpoints"][name] = {"new_eligible": len(delta), "eligible": len(eligible),
                                      **(ingest or {})}
        print(f"{system} {name}: {result['metrics']['passed']}/{len(tasks)} rule passes", flush=True)

    if args.systems == "local":
        with Index([], embedder) as raw:
            for name, day, tasks, visible, eligible, delta in checkpoints(records, stages):
                path = args.output / name
                update, extraction_usage, extraction_seconds = extraction(delta, path, args.model, eligible=delta)
                for key in ("observations", "touches"):
                    proposals[key].extend(update[key])
                t = perf_counter()
                view = build(dict(proposals, sources=visible), as_of=day)
                write_view(path / "workspace", view)
                with Index(documents(view), embedder) as memory:
                    evaluate("contexify", lambda q: [doc for doc, _ in memory.query(q, mode="hybrid")], {
                        "ingest_seconds": perf_counter() - t + extraction_seconds,
                        "ingest_usage": extraction_usage,
                    })
                t = perf_counter()
                raw.add(raw_docs(delta, eligible=delta))
                seconds = perf_counter() - t
                for mode in ("keyword", "vector", "hybrid"):
                    evaluate(mode, lambda q: [doc for doc, _ in raw.query(q, mode=mode)],
                             {"ingest_seconds": seconds, "shared_index": True})
                evaluate("none", lambda _: [])
                save_checkpoint(args, name, summary)
    else:
        from .protocols import protocol_store

        with protocol_store(args, embedder) as (ingest, lookup):
            for name, day, tasks, _, eligible, delta in checkpoints(records, stages):
                path = args.output / name
                evaluate(args.systems, lookup, ingest(delta))
                save_checkpoint(args, name, summary)
    atomic_write(destination, dumps(summary))


def save_checkpoint(args, checkpoint, summary):
    atomic_write(args.output / checkpoint / f"{args.systems}-progress.json", dumps(summary))
