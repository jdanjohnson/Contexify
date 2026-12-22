# Add a source

Decide what the agent may read: scope, time window, and privacy tags. Record those settings in the workspace's `sources.json`, not credentials. Start with the packaged guides for [Markdown](../src/contexify/agent_assets/sources/markdown.md), [Gmail](../src/contexify/agent_assets/sources/gmail.md), or [Google Calendar](../src/contexify/agent_assets/sources/google-calendar.md).

For a new source, keep stable IDs for edits, preserve the original observed timestamp and path or link, and annotate copied material with its original ID where known. Normalization should not infer facts or decide whether events happened. Keep connector permissions read-only and let the agent transform normalized records into proposals using a skill.

To add an import format to the package, extend [`ingest.py`](../src/contexify/ingest.py) and document what the parser keeps or discards. Add fictional cases for repeated imports, malformed records, missing dates, and conflicting IDs. Check that an invalid input leaves prior output in place.
