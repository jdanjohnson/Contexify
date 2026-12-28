<p align="center">
  <img src="docs/assets/contexify-wordmark.svg" width="302" alt="Contexify">
</p>

<h1 align="center">Memory that gets better every time you use your agent.</h1>

<p align="center">Open-source memory for Claude Code and Codex, with portable context packs for Grok and other chat agents.</p>

<p align="center">
  <a href="https://github.com/jdanjohnson/Contexify/actions/workflows/tests.yml"><img src="https://github.com/jdanjohnson/Contexify/actions/workflows/tests.yml/badge.svg" alt="CI"></a>
  <a href="#60-second-quickstart"><img src="https://img.shields.io/badge/Python-3.10%2B-3776ab" alt="Python 3.10+"></a>
  <a href="LICENSE"><img src="https://img.shields.io/badge/License-MIT-2da44e" alt="MIT license"></a>
</p>

<p align="center">
  <a href="#60-second-quickstart">Try the demo</a> ·
  <a href="#run-it-with-your-agent">Set up your agent</a> ·
  <a href="#see-it-in-action">See the apps</a> ·
  <a href="#the-skills">Browse the skills</a> ·
  <a href="#benchmarks">Benchmarks</a> ·
  <a href="docs/README.md">Docs</a>
</p>

Your agent shouldn't need the same briefing twice. Contexify turns the notes, mail, and calendar your agent can already read into editable memory about who matters, what you agreed to, and what to do next.

![The compounding memory loop: sources feed skills and automations, which produce artifacts for recall. Your corrections feed back into the next run.](docs/assets/memory-loop.svg)

## Why Contexify?

- **Start with people, not documents.** See who's going quiet, which relationships matter, and what you owe someone before the next call.
- **Know what’s a guess.** A note can suggest a fact; a second source can support it; you can confirm or correct it. When evidence conflicts, Contexify can show the conflict instead of treating everything as settled.
- **Correct it once.** Owner corrections take precedence in current artifacts and context packs. Old records can remain as evidence without becoming current facts again.
- **Keep the files.** Read and edit the skills, inspect the Markdown artifacts, and take a reviewed context pack to another agent. No hosted memory service, separate database server, or MCP server required.

Plain RAG is often all you need to find the right email. Contexify adds a place to track what that email supports and what still holds after you've corrected it. Mem0 and Graphiti are other ways to add memory to an agent; Contexify's starting point is **owner-reviewed files and workflows** you can use across agents, not just a memory API or graph.

## 60-second quickstart

Python 3.10+. Install from the checkout; PyPI publishing isn't live yet.

```sh
git clone https://github.com/jdanjohnson/Contexify.git
cd Contexify
python -m pip install .
contexify demo
contexify serve memory --workspace Contexify-demo
```

Open the printed local URL. Search for **scheduling preference**, click **Correct**, and save a new value. Contexify writes the owner correction and rebuilds the artifacts and `Contexify-demo/exports/context.md`. The demo is fictional and runs offline without an API key.

## Run it with your agent

**Does your agent have a terminal and file access?** Let it run the skills and update memory. **Chat only?** Give it a reviewed context pack instead.

| Agent | How to start |
| --- | --- |
| **Claude Code** | In your project, run `contexify init`, then open Claude Code and give it the prompt below. Add the [`CLAUDE.md` snippet](docs/agents/claude-code.md) for future sessions. |
| **Codex CLI** | In your repo, run `contexify init`, then open Codex and give it the same prompt. Add the [`AGENTS.md` snippet](docs/agents/codex.md) for future sessions. |
| **Grok bot, Muse, or another chat-only agent** | Run backfill with Claude Code, Codex, or another local agent. Review `Contexify/exports/context.md`, then paste or upload it to the chat. Follow the [context-pack guide](docs/agents/grok-and-chat-agents.md) to refresh it after corrections. |
| **OpenClaw, Zo, Cursor, or another tool-enabled agent** | Run `contexify init` in a workspace the agent can read and write. Give it the prompt below, with the CLI available in its terminal. Use its own scheduler if it has one. |

**Backing up several agents to one Drive folder?** Give each workspace a unique name with `contexify init --agent NAME` and back up `Contexify/exports/<agent>/` with its dated subfolders. The local `exports/context.md` still points to the latest build.

**First prompt** (put a few dated Markdown notes in `notes/` first):

> Follow `Contexify/skills/backfill.md` using only the last 90 days of `notes/`. Build the memory, show me open follow-ups and uncertain facts, and tell me where the context pack is. Don't send anything.

Start with [Markdown](agent-assets/sources/markdown.md). Add [Gmail or mail exports](agent-assets/sources/gmail.md) or [Google Calendar or ICS](agent-assets/sources/google-calendar.md) only when you're ready. Contexify doesn't grant access to these accounts; your agent uses permissions you already gave it.

## The skills

These are plain Markdown instructions your agent runs—not prompts hidden in a service. Browse the [agent-assets folder](agent-assets/) or follow a skill directly:

| Skill | What it does |
| --- | --- |
| [Backfill](agent-assets/skills/backfill.md) | Read a slice of history and build the first set of people notes, follow-ups, and facts. |
| [Run / sync](agent-assets/skills/run.md) | Process new or changed sources without undoing your earlier corrections. |
| [Learn from meetings](agent-assets/skills/learn-from-meetings.md) | Turn meeting notes into sourced facts and potential follow-ups. |
| [Consolidate](agent-assets/skills/consolidate.md) | Review repeated, conflicting, or stale evidence and rebuild the affected artifacts. |
| [Weekly synthesis](agent-assets/skills/weekly-synthesis.md) | Summarize what's changed, who's drifting, and what needs attention. |
| [Correct or forget](agent-assets/skills/correct-forget.md) | Record an owner correction or remove material from managed memory. |
| [Export](agent-assets/skills/export.md) | Build a portable context pack for review before handing it to another agent. |

Also included: [automation recipes](agent-assets/automations/), [source guides](agent-assets/sources/), and [templates](agent-assets/templates/).

## How one correction changes the next answer

![Dana’s proposal: a call note suggests Friday, an email supports Friday, and the owner confirms Monday for two locations.](docs/assets/fact-lifecycle.svg)

Ask *“What’s my next step with Dana?”* and the updated pack gives your agent **Monday, for two locations**. The email remains evidence that Dana requested a proposal, not proof that Friday is still the deadline. Give another agent that reviewed pack and it can start from the same corrected facts.

The same loop applies to relationships and working preferences: run the [sync skill](agent-assets/skills/run.md) as new records arrive, and review what changed.

## See it in action

**Memory Audit** — Review what the agent believes, correct or forget a fact, and set relationship types, contact cadence, and visibility. Owner decisions appear in a local correction log.

![Memory Audit demo showing an inline owner correction and the confirmed result.](docs/assets/memory-edit.gif)

[View the Memory Audit screenshot](docs/assets/memory-audit.webp) · [Memory Audit guide](docs/memory-audit.md)

**Morning Brief** — Review one person’s open follow-ups at a time, with their sources. Moving on doesn’t close them.

![Morning Brief showing Dana’s confirmed follow-up and its evidence](docs/assets/morning-brief.webp)

Both apps are optional and bind to loopback. To open Morning Brief, stop Memory Audit or choose a different `--port`, then replace `memory` in the command with `morning-brief`.

## What’s in the box

![Your agent reads sources and runs Markdown skills; the local engine builds files and retrieves evidence; you review and correct the results.](docs/assets/local-architecture.svg)

| Piece | What you get |
| --- | --- |
| **Skills and automations** | Plain Markdown for backfill, sync, meeting learning, nightly consolidation, weekly synthesis, correction and forgetting, and export. Run them on your agent and schedule them where your agent supports it. |
| **Local engine** | Deterministic evidence rules, relationship scoring, local import and search. Optional hybrid search ranks eligible raw records and current artifacts together when you supply the original proposal input and a local Model2Vec model. |
| **Portable workspace** | Readable people notes, profile, follow-ups, relationship map, and a context pack to review before sharing. Your agent's credentials stay separate. |

<details>
<summary>View the loop as a Mermaid diagram</summary>

```mermaid
flowchart LR
    S["Notes · email · calendar"] --> A["Agent runs skills + automations"]
    A --> F["Local artifacts + context pack"]
    F --> R["Recall · briefs · follow-ups"]
    R --> C["Owner reviews + corrects"]
    C --> A
```

</details>

[Engine reference](docs/engine.md) · [Write a skill](docs/writing-a-skill.md) · [Add a source](docs/adding-a-source.md) · [FAQ](docs/faq.md)

## Benchmarks

**Cheaper than the tested learned-memory systems, better loop recall in one comparison, not a universal accuracy win.** On fictional data, with the same GPT‑4.1 mini model, the tested Contexify setup passed **128/144** tasks vs. **98/144** for Mem0 and **75/144** for Graphiti. Model ingestion cost per variant was about **$0.10** vs. **$1.71–$1.72** and **$2.98–$3.08**, respectively, excluding answering.

In a separate one-shot loop suite, Contexify had the highest **Recall@8 (0.842)**, but BM25 got more answers right. Simple search also led on the original, name-heavy suite (**134/144** for BM25). In a single-seed Opus tool-use run, Contexify passed **25/30** loop tasks under strict grading vs. **29/30** for BM25; **80.6%** of Contexify’s factual claims had supporting citations. That run used artifact-only recall. The current combined raw-and-artifact search has not been scored in that setup.

[Full results, methods, and limitations →](BENCHMARKS.md)

## Roadmap & contributing

**Available now:** local engine, offline demo, starter skills, Memory Audit, and Morning Brief. **Next:** more agent-specific setup examples and source adapters.

Try [the runnable example](examples/README.md), read the [contribution guide](CONTRIBUTING.md), or open an issue with a fictional reproduction. Please don’t attach real inboxes, calendars, or meeting notes. For private reporting, see the [security policy](SECURITY.md).

[MIT license](LICENSE) · [Changelog](CHANGELOG.md) · [Code of Conduct](CODE_OF_CONDUCT.md)
