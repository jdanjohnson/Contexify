# Run Contexify with Codex CLI

1. [Install Contexify](../../README.md#60-second-quickstart) and install and sign in to Codex CLI. Make sure both `codex` and `contexify` are on your PATH.
2. From your Git repository root, run `contexify init`, then start `codex` from that same directory.

For shared Drive backups, initialize with a distinct name (e.g. `contexify init --agent codex-ops`) and back up `Contexify/exports/codex-ops/` with its dated subfolders, not the standalone `Contexify/exports/context.md`.
3. Prompt Codex: “Follow `Contexify/skills/backfill.md` using just the last 90 days of `notes/`. Build memory and show me the open follow-ups and the export path. Don't send anything.”

Add this to the repository's [`AGENTS.md`](https://developers.openai.com/codex/guides/agents-md); keep any existing instructions:

```markdown
## Contexify memory
- Read Contexify/exports/context.md when present and relevant to prior people, decisions, or commitments. Cite evidence and prefer owner corrections over older records.
- Backfill with Contexify/skills/backfill.md or refresh with Contexify/skills/run.md only when asked. Use only approved sources.
- For explicit owner corrections, use Contexify/skills/correct-forget.md. Do not send messages or share the pack automatically.
```

Codex can read the supplied Markdown directly; no skill installation is required. If you want an entry in Codex's skill menu, use a wrapper with `name` and `description` front matter at [`.agents/skills/contexify-sync/SKILL.md`](https://developers.openai.com/codex/skills) that tells Codex to follow `Contexify/skills/run.md`.

## Scheduled sync

After an interactive backfill, test this [non-interactive command](https://developers.openai.com/codex/noninteractive) before scheduling it:

```sh
cd /absolute/path/to/your/repo
codex exec --sandbox workspace-write 'Follow Contexify/skills/run.md using already approved local sources only. Rebuild the context pack and report what changed.'
```

`codex exec` is read-only by default; `workspace-write` lets it update the local workspace. Keep approved notes and the Contexify workspace inside the configured sandbox, and ensure Codex and Contexify are available to your scheduler. Preserve permission boundaries and avoid overlapping writes.
