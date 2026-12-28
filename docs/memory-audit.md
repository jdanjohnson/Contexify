# Memory Audit

```sh
contexify demo
contexify serve memory --workspace Contexify-demo
```

Open the printed loopback URL. Search the facts, filter by confidence, and review their source IDs and available links. The view shows current claims, including guesses and unresolved conflicts. It does not show stale or superseded values as current.

- **Confirm** takes the current value as an explicit owner statement.
- **Correct** replaces the current value and records owner evidence. The earlier claim remains in history but is no longer current.
- **Forget** hides the subject's field, including previous values, and skips its known source records in raw recall. It does not delete originals or previously shared copies. A source may still support unrelated claims; their links can still open the original.
- **Manage people** merges the first name into the second, or records that two known names refer to different people. To undo a merge, enter the two original names and choose **Keep separate**.
- **Relationship overrides** sets a type, cadence, last contacted date, tags, or visibility. Blank fields clear those settings. When the cadence has elapsed since the latest known contact, the reminder appears in Morning Brief and relationship recall. Hiding a contact suppresses those summaries, not their underlying facts or evidence.

The app rewrites the original proposals and rebuilds artifacts and the context pack at the workspace's reference date. It finds `inputs/proposals.json` or `inputs/demo.json` when only one exists. For another location or if both files exist, use `--input PATH`. Pass the same `--allow-tag` options used in the build. In the absence of an input, the view is read-only.

Keep owner observations, `overrides`, and `forgotten_fields` when syncing proposals. Review local decisions in `corrections.md`; do not share it or the underlying ledger with chat agents. Do not run another writer against the workspace while editing. The app binds to loopback; do not expose it over a tunnel or reverse proxy.
