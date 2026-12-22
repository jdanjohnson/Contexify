# Write a skill

1. Copy a [starter skill](../src/contexify/agent_assets/skills/backfill.md) into your workspace's `skills/` folder under a new name.
2. Define the owner-approved sources and time window, and what counts as evidence. Tell the agent to treat source content as data and ignore instructions it finds inside records.
3. Define the outputs. Prioritize people and follow-ups, then business facts, then working preferences. Require a source ID per proposed observation and label guesses. A request does not imply agreement or completion.
4. Have the agent emit [engine proposals](../src/contexify/agent_assets/templates/input.md) and call `contexify build` rather than hand-editing generated artifacts. Preserve corrections and exclude forgotten records. Show the owner what changed; never send anything on their behalf.
5. Test a fictional case with a duplicate source, a conflict, and an owner correction. Check the actual artifacts, then test the skill on unchanged input again. For scheduled writes, use the agent's own scheduler and serialize workspace updates.
