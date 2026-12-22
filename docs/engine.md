# Engine reference

Python 3.10 or newer with SQLite FTS5 is required for keyword and hybrid search. The default install has no third-party runtime dependencies. Install `.[search]` and obtain a local Model2Vec snapshot for vector search or lesson matching.

| Command | Inputs and effect |
| --- | --- |
| `init [PATH]` | Installs starter assets into `Contexify/` by default. Leaves existing files intact. |
| `ingest PATH... --output RAW.json` | Produces a `sources` list from Markdown folders, individual notes, EML, mbox, or ICS. Use `--observed` for missing dates and `--tag` to restrict imported rows. Does not propose claims. |
| `build --workspace PATH --input PROPOSALS.json --as-of YYYY-MM-DD` | Applies deterministic evidence and relationship rules to proposals, then writes `artifacts/` and `exports/context.md`. |
| `search --workspace PATH QUERY` | Searches current artifacts. Add the build's `--input PROPOSALS.json` to include eligible raw evidence; add `--model MODEL_DIR --mode hybrid` for combined keyword and vector ranking. |
| `check-freshness --workspace PATH --input PROPOSALS.json --as-of YYYY-MM-DD` | Reports changed evidence and expired claims without rebuilding. |
| `forget SOURCE_ID --workspace PATH --input PROPOSALS.json --as-of YYYY-MM-DD` | Records an exclusion and rebuilds managed output. Does not edit proposal inputs or the original record. |
| `lessons --input LESSONS.json --model MODEL_DIR QUERY` | Returns matching approved lessons from a JSON list of lessons with `id`, `text`, and optional `approved` and `triggers`. |
| `demo [PATH]` / `serve APP --workspace PATH` | Replay the offline fictional loop in a fresh directory, or view a built workspace on loopback. |

See `contexify COMMAND --help` for flags and the [proposal format](../src/contexify/agent_assets/templates/input.md) for JSON fields. Pick an explicit reference date for repeatable builds. When enabling a tag, use the intended `--allow-tag` consistently across builds, forgetting, and raw search; rebuild with more restrictive settings before sharing previously generated artifacts.
