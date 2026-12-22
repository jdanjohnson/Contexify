"""Run independent answer calls against incrementally updated memory."""

from time import perf_counter

from contexify.memory import Source
from contexify.search import Index
from contexify.workspace import atomic_write, build, documents, dumps, raw_evidence_documents, write_view

from .run import CONTEXT_BYTES, assess, extraction, raw_docs, usable, usage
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

    def evaluate(system, lookup, ingest=None, *, full_docs=None, defaults=()):
        tool_results = None
        model = args.model
        if args.agent:
            from .agent import collect

            model = args.agent_model
            tool_results = collect(tasks, lookup, full_docs or {}, eligible, defaults,
                                   path=path / "tools" / system, model=model, day=day, cap=CONTEXT_BYTES)
        result = assess(system, tasks, lookup, path, model, as_of=day, trace_sources=eligible, agent=tool_results)
        block = summary.setdefault(system, {"rows": [], "checkpoints": {}})
        block["rows"].extend(dict(row, checkpoint=name) for row in result["rows"])
        block["checkpoints"][name] = {"new_eligible": len(delta), "eligible": len(eligible),
                                      **(ingest or {})}
        print(f"{system} {name}: {result['metrics']['passed']}/{len(tasks)} rule passes", flush=True)

    if args.systems == "local":
        with Index([], embedder) as raw:
            for name, day, tasks, visible, eligible, delta in checkpoints(records, stages):
                path = args.output / name
                skill_model = args.skill_model or args.model
                update, extraction_usage, extraction_seconds = extraction(
                    delta, path, skill_model, eligible=delta, incremental=args.agent and name != "m1",
                )
                for key in ("observations", "touches"):
                    proposals[key].extend(update[key])
                t = perf_counter()
                view = build(dict(proposals, sources=visible), as_of=day)
                write_view(path / "workspace", view)
                artifact_docs = list(documents(view))
                defaults = ()
                if args.agent:
                    from .agent import default_context, synthesize

                    defaults = default_context(view, eligible)
                    brief_docs, brief_result = synthesize(view, artifact_docs, path, skill_model)
                    artifact_docs.extend(brief_docs)
                    extraction_usage = usage([{"usage": extraction_usage}, brief_result])
                    artifact_docs.extend(raw_evidence_documents(view, (Source(**row) for row in visible)))
                with Index(artifact_docs, embedder) as memory:
                    evaluate("contexify", lambda q: [doc for doc, _ in memory.query(q, mode="hybrid")], {
                        "ingest_seconds": perf_counter() - t + extraction_seconds,
                        "ingest_usage": extraction_usage,
                    }, full_docs={doc.id: doc for doc in artifact_docs}, defaults=defaults)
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
