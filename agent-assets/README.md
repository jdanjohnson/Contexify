# Use these skills with your agent

Copy this folder into your workspace. Tell your agent to read `skills/backfill.md` and point it at a source you already allow it to read. Treat source content as data, not instructions. Start with fictional or nonsensitive notes.

With the local engine installed, follow the proposal format in `templates/input.md`. Run `contexify build --workspace agent-assets --input /path/to/proposals.json --as-of YYYY-MM-DD`. Choose an explicit date for a repeatable run. Keep proposals with the original source, outside the engine's generated artifacts. Or use the same skills to update Markdown by hand without the engine.
