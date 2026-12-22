# Morning Brief

```sh
contexify demo
contexify serve morning-brief --workspace Contexify-demo
```

Open the printed local URL. Morning Brief reads `artifacts/memory.json` and exposes the displayed data at `/api/data`. It doesn't send messages or write workspace files.

Morning Brief ranks open follow-ups by deadline and relationship strength, then shows one person’s follow-ups at a time. **Next** advances the view without completing or dismissing any underlying tasks.

To correct evidence, use [Memory Audit](memory-audit.md) or run the workspace's correction skill and rebuild, then reload the brief. Start with the fictional demo and don't expose the local server to other users or a public network.
