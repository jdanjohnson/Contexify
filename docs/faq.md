# FAQ

**Do I need MCP or a hosted service?** No. Use an agent that can follow Markdown and read and write local files. The demo needs neither an agent nor a model.

**Can I use only Markdown?** Yes. Copy the starter assets and let your agent maintain Markdown using the templates. The engine is optional for this workflow; the example apps need its generated artifacts.

**Is search the memory system?** Search helps your agent find evidence. Contexify also tracks whether that evidence supports a current claim and whether the owner corrected it.

**Will a local import create follow-ups?** No. It creates normalized source records. Your agent proposes follow-ups, and the engine derives their state when building.

**Can I move workspaces between agents?** Yes. Copy the assets and authorized artifacts, then reconnect source tools separately. Don't copy credentials. Review exported context before handing it over.

**Does forgetting erase the original record?** No. It excludes evidence from managed recall and regenerated outputs. Delete originals, scratch files, or shared copies separately where appropriate.
