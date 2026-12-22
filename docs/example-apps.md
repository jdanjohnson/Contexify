# Chase and Morning Brief

```sh
contexify demo
contexify serve chase --workspace Contexify-demo
# Stop Chase first, or choose another port:
contexify serve morning-brief --workspace Contexify-demo --port 8766
```

Open the printed local URL. Both apps read `artifacts/memory.json` and expose the displayed data at `/api/data`. Neither sends messages or writes workspace files.

- **Chase** ranks open follow-ups by deadline and relationship strength. Expand a draft to read it; there's no send button.
- **Morning Brief** shows one item at a time. “Next (leave task open)” advances the view without completing or dismissing the underlying task.

To correct evidence, run the workspace's correction skill and rebuild, then reload. Start with the fictional demo and don't expose the local server to other users or a public network.
