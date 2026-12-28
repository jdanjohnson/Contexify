# Run Contexify

Read new or edited items in the owner's recorded scope. Keep existing evidence references for unchanged items, replace proposals for edited items, and reconcile before rebuilding. Apply owner corrections first. Update people and follow-ups before business facts and the owner profile. Make the proposed changes and new source coverage visible. Never send anything.

1. Compare source IDs and content with `inputs/proposals.json`. Reimport local exports into a separate input before merging. Retain previous owner corrections, workspace overrides, and any `forgotten_fields` exclusions; do not resurrect forgotten IDs. Remove prior observations and touches for edited or deleted items before proposing replacements.
2. Follow `consolidate.md` and rebuild from the merged proposals using the current reference date. Refresh or remove any weekly synthesis that predates the rebuild.
3. Report added, updated and skipped sources. For a fresh question, use `contexify search --workspace WORKSPACE --input WORKSPACE/inputs/proposals.json "YOUR QUESTION"`; optionally add `--model MODEL_DIR --mode hybrid`. Open the cited original when needed. Raw evidence is not current state; preserve claim labels and prefer explicit corrections.

For shared Drive backups, keep the agent folder intact: back up `exports/<agent>/`, not the standalone `exports/context.md`.
