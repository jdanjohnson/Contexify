# Export a context pack

Use only current, allowed artifacts. Put relationships and next steps first, then relevant business detail and owner preferences. The Markdown pack should contain status and source references, but no credentials, forgotten material, or private facts or clues. Put it in `exports/context.md` and ask the owner to review it; never share it automatically.

The engine writes the same pack to `exports/<agent>/<YYYY-MM-DD>/context.md`, using the build's reference date and the agent slug in `.contexify/workspace.json`. If you customize the pack, update both paths with the same reviewed content. For a shared Drive folder, back up the whole `exports/<agent>/` directory and preserve its folder structure, not the standalone `exports/context.md`.

Put status and type first: owner-confirmed request, supported commitment, guess, or unresolved conflict. Exclude superseded dates, scope, and stale claims. Copy exact current dates; only give a weekday if verified. A request does not mean the owner promised or completed it.

The engine rebuild in `consolidate.md` writes the default pack. Inspect it with the owner, especially when tags were enabled during build. For sharing, rebuild into a workspace scoped to the recipient or prepare a separate reviewed excerpt; never assume a locally allowed tag is shareable.
