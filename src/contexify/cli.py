"""Small deterministic commands for skills to call."""

import argparse
from datetime import date
from itertools import chain
from pathlib import Path

from .memory import Source
from .search import Index, Lesson, load_embedder, match_lessons
from .workspace import check_freshness, documents, dumps, raw_evidence_documents, read_json, rebuild


def main(argv=None):
    parser = argparse.ArgumentParser(prog="contexify")
    subs = parser.add_subparsers(dest="command", required=True)
    for name in ("build", "forget"):
        command = subs.add_parser(name)
        command.add_argument("--workspace", type=Path, required=True)
        command.add_argument("--input", type=Path, required=True)
        command.add_argument("--as-of", type=date.fromisoformat, required=True)
        command.add_argument("--allow-tag", action="append", default=[])
        if name == "forget":
            command.add_argument("source")
    search = subs.add_parser("search")
    search.add_argument("--workspace", type=Path, required=True)
    search.add_argument("--input", type=Path, help="also search eligible raw sources from the build input")
    search.add_argument("--allow-tag", action="append", default=[])
    search.add_argument("--model", type=Path)
    search.add_argument("--mode", choices=("keyword", "vector", "hybrid"), default="keyword")
    search.add_argument("--limit", default=8, type=int)
    search.add_argument("query")
    lessons = subs.add_parser("lessons")
    lessons.add_argument("--model", type=Path, required=True)
    lessons.add_argument("--input", type=Path, required=True)
    lessons.add_argument("query")
    freshness = subs.add_parser("check-freshness")
    freshness.add_argument("--workspace", type=Path, required=True)
    freshness.add_argument("--input", type=Path, required=True)
    freshness.add_argument("--as-of", type=date.fromisoformat, required=True)
    args = parser.parse_args(argv)
    try:
        if args.command in {"build", "forget"}:
            view = rebuild(args.workspace, read_json(args.input), as_of=args.as_of,
                           allowed=args.allow_tag, forget=getattr(args, "source", None))
            result = {"claims": len(view["claims"]), "relationships": len(view["relationships"])}
        elif args.command == "lessons":
            rows = [Lesson(**{**row, "triggers": tuple(row.get("triggers", ()))})
                    for row in read_json(args.input)]
            result = [{"text": row.text, "id": row.id, "score": score}
                      for row, score in match_lessons(args.query, rows, load_embedder(args.model))]
        else:
            view = read_json(args.workspace / "artifacts" / "memory.json")
            if args.command == "check-freshness":
                sources = (Source(**row) for row in read_json(args.input)["sources"])
                result = check_freshness(view, sources, as_of=args.as_of)
            else:
                docs = documents(view)
                if args.input:
                    sources = (Source(**row) for row in read_json(args.input)["sources"])
                    tombstones = args.workspace / ".contexify" / "forgotten.json"
                    raw = raw_evidence_documents(view, sources, allowed=args.allow_tag,
                                                 forgotten=read_json(tombstones) if tombstones.exists() else ())
                    docs = chain(docs, raw)
                with Index(docs, load_embedder(args.model) if args.model else None) as index:
                    result = [{"id": doc.id, "text": doc.text, "sources": doc.sources, "score": score}
                              for doc, score in index.query(args.query, mode=args.mode, limit=args.limit)]
        print(dumps(result), end="")
    except (ValueError, KeyError, OSError) as error:
        parser.error(str(error))


if __name__ == "__main__":
    main()
