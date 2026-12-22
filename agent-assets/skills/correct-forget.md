# Correct or forget

Record an explicit owner correction as an owner source and replace current views after rebuilding. Never infer an owner correction from someone else's message.

Use the same subject and field as the original observation, the corrected value and `direct: true`. For explicit identity corrections use `kind: "identity"` with `field: "same person"` or `"different people"`; never merge on spelling alone. Run the build command from `consolidate.md` and use search to confirm the current view.

For forgetting, confirm which source should be excluded. Run the engine's `forget` with the same inputs and workspace used to build, or remove the source and derivatives from your managed files and keep a non-content exclusion marker. Recheck anything that shared the evidence. Clean up any additional copies the agent made. This does not delete originals or files already shared.

Run `contexify forget SOURCE_ID --workspace WORKSPACE --input WORKSPACE/inputs/proposals.json --as-of YYYY-MM-DD` before removing the record from the input, so the engine can record its exclusion. Remove the forgotten material from proposals, scratch inputs and any agent-written synthesis, then verify that managed artifacts, search and a rebuilt pack no longer expose it. Reapply any approved `--allow-tag` options consistently.
