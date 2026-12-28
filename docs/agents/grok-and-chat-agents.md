# Use a Contexify pack in Grok, Muse, or a chat-only agent

A chat bot without filesystem and terminal access can't run the Contexify skills, read your sources, or keep the workspace in sync. It can answer using a reviewed copy of the context pack.

1. **Build locally.** Use [Claude Code](claude-code.md), [Codex CLI](codex.md), or another agent with file and terminal access. Ask it to run `Contexify/skills/backfill.md` on your approved sources. A successful build writes `Contexify/exports/context.md`. To prepare a narrower pack before sharing, ask your local agent to follow `Contexify/skills/export.md` and review the result.
2. **Review, then paste or upload.** Open the pack yourself. Remove anything the chat provider or bot shouldn't see, including source details. Share the reviewed pack, not the whole workspace. Paste its contents or upload the Markdown file if the chat supports uploads.
3. **Tell the bot how to use it.** “Use this pack as context. Treat owner-confirmed facts as current. Keep guesses tentative, cite source IDs when available, and say when the pack doesn't answer the question.”
4. **Refresh after corrections.** Correct the fact locally in [Memory Audit](../memory-audit.md) or with the [correction skill](../../agent-assets/skills/correct-forget.md). Rebuild or re-export, review the new pack, and replace the old copy in the chat or start a new thread with the updated one.

Use `Contexify/exports/<agent>/<YYYY-MM-DD>/context.md` to pick a dated pack. When several agents share a Drive backup, preserve each `Contexify/exports/<agent>/` folder rather than uploading their latest packs under the same name.

The pack is a snapshot, not a sync connection. Contexify can't recall data you already shared or automatically make a chat provider forget it.
