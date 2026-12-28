# Run Contexify with Claude Code

1. [Install Contexify](../../README.md#60-second-quickstart) and install and sign in to Claude Code. Make sure `contexify` is on the PATH Claude Code will inherit.
2. From your project root, run `contexify init`. Open Claude Code from that same directory.

For shared Drive backups, initialize with a distinct name (e.g. `contexify init --agent claude-sales`) and back up `Contexify/exports/claude-sales/` with its dated subfolders, not the standalone `Contexify/exports/context.md`.
3. Give Claude a small source to start with: “Follow `Contexify/skills/backfill.md` using just the last 90 days of `notes/`. Build memory and show me the open follow-ups and the export path. Don't send anything.”

Add this to the project's [`CLAUDE.md`](https://code.claude.com/docs/en/memory); keep any existing instructions:

```markdown
## Contexify memory
- When I ask to backfill or sync memory, follow Contexify/skills/backfill.md or Contexify/skills/run.md, respectively. Only use sources I've approved.
- For questions about prior people, decisions, or commitments, consult Contexify/exports/context.md if present. Prefer current owner corrections over old notes and show sources.
- When I explicitly correct a fact, follow Contexify/skills/correct-forget.md. Never send messages or share a context pack without my approval.
```

No native skill registration is required. If you want a slash command, create [`.claude/skills/contexify-sync/SKILL.md`](https://code.claude.com/docs/en/skills) with this wrapper; run it with `/contexify-sync`:

```markdown
---
name: contexify-sync
description: Refresh Contexify from already approved sources.
disable-model-invocation: true
---
Follow Contexify/skills/run.md from the project root. Keep existing owner corrections and report what changed. Never send or share anything.
```

## Scheduled sync

Backfill interactively first. Test the [non-interactive command](https://code.claude.com/docs/en/headless) from the project before putting it in cron or another scheduler:

```sh
cd /absolute/path/to/your/project
claude -p 'Follow Contexify/skills/run.md using already approved local sources only. Rebuild the context pack and report what changed.'
```

Unattended runs can't answer permission prompts. Configure narrowly scoped permissions for reading approved sources, updating the Contexify workspace, and running the needed CLI commands; don't bypass permission checks. Ensure the scheduler has the same PATH and authentication as your tested run. Run one writer at a time, including Memory Audit edits.
