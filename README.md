# Contexify

[![CI](https://github.com/jdanjohnson/Contexify/actions/workflows/tests.yml/badge.svg)](https://github.com/jdanjohnson/Contexify/actions/workflows/tests.yml)
[![PyPI](https://img.shields.io/badge/PyPI-not%20yet%20published-lightgrey)](CHANGELOG.md)
[![Python 3.10–3.13](https://img.shields.io/badge/Python-3.10%E2%80%933.13-blue)](#install)
[![License: MIT](https://img.shields.io/badge/License-MIT-green)](LICENSE)

**Local, relationship-first memory for your personal agent.**

Contexify is the **compounding memory loop** for busy professionals and their personal agents. Start with the people you work with: who you last spoke to, who needs a follow-up, and what was actually agreed. Then capture the business facts and working preferences that help your agent make sense of those relationships. What you clarify today improves the next answer or brief.

**v0:** Install the engine, initialize your agent's workspace, or try the full fictional loop with no model or API key. Chase and Morning Brief are included as optional local example apps.

```text
Sources → Skills + automations → Artifacts → Recall and use
                   ↑                                 |
                   +-------- owner corrections ------+
```

Contexify ships a folder of **agent assets** and a local engine, not a service. Your agent runs the skills using its own tools and permissions. That could be Claude Code, Zo, OpenClaw, Codex, or another agent that can read and write workspace files and follow instructions. There's no separate server to set up.

## Install

With Python 3.10 or newer, run `python -m pip install .` from this checkout. The package is not yet published to PyPI. If you only want the skills, copy the [agent assets](src/contexify/agent_assets/README.md) by hand instead.

The engine uses only Python's standard library by default. For local semantic search, install `python -m pip install '.[search]'` and make a Model2Vec snapshot available locally.

- **Hybrid search:** Find relevant memory in a big archive by words and meaning.
- **Lesson recall:** Surface approved lessons when they match the current prompt, with a test for missed and unwanted matches.
- **Relationship scoring:** Deduplicate interactions and turn that history into a relationship map Chase can use.
- **Evidence checks:** Apply rules for sufficient support and flag stale claims.

See the [engine input example](src/contexify/agent_assets/templates/input.md) for how skills call it and [benchmark reproduction instructions](BENCHMARKS.md) for the optional embedding model setup.

To bring your own sources, see the guides for [Markdown](src/contexify/agent_assets/sources/markdown.md), [Gmail and mail exports](src/contexify/agent_assets/sources/gmail.md), and [Google Calendar and ICS exports](src/contexify/agent_assets/sources/google-calendar.md). The agent uses its own permissions; local import preserves source records without drawing conclusions.

## Five-minute quickstart

**Try it without an agent first:**

```sh
contexify demo
contexify serve chase --workspace Contexify-demo
```

Open the printed loopback URL. The demo replays a tentative request, supporting email, and owner correction, then prints the corrected recall and the artifact and context pack paths. It does not send anything or call a model.

<!-- Demo GIF placeholder: add a recording of the fictional demo when one is available. -->

**Set it up for your own agent:**

1. **Run `contexify init` from your agent's workspace.** This creates the `Contexify/` folder without replacing existing files. Tell the agent to read `Contexify/skills/backfill.md`.
2. **Point your agent at a client call note.** For example, put this fictional note in `notes/northside-call.md`: “Dana at Northside Dental might want a proposal by Friday. I moved this call and another client call to the morning.” Give the note a `date: YYYY-MM-DD` front-matter date or tell your agent when the call happened.
3. **Ask it to read the history.**

   > Run Contexify backfill on `notes/`. Read the last 90 days. Tell me what you've learned about how I work, flag possible follow-ups, and export a context pack I can review.

   Backfill is the first read through your history. In the Contexify folder, the agent writes `artifacts/profile.md`, `artifacts/open-follow-ups.md`, and a pack at `exports/context.md`. The profile can note that you **might** prefer morning calls. The follow-up is a guess, too:

   ```markdown
   # Open follow-ups

   - **Guess:** Dana at Northside Dental might want a proposal by Friday.
     Source: notes/northside-call.md
   ```

4. **Bring in a second source.** Point your agent at a later email from Dana, or give it a saved copy: “Could you send me a proposal by Friday?”

   > Run Contexify. Read Dana's email and update my follow-ups.

   The email **supports** the request and the Friday deadline. It doesn't mean you promised to send it.
5. **Correct the details and export again.**

   > Dana needs the proposal Monday, not Friday, and it's for two locations. Put it on my follow-up list, remember the correction, and refresh the context pack.

   The updated pack shows:

   ```markdown
   - **Confirmed follow-up:** Send Dana at Northside Dental a proposal for two locations by Monday.
     Sources: Dana's email (proposal request); your correction (scope and deadline).
   ```

   Review the pack before sharing it with Muse, a Grok bot, or another agent. Copy the pack, not the whole workspace. In a fresh chat, ask, “What's my next step with Dana?” The answer should use Monday, not Friday. Ask it to **“Run Contexify”** again later, or on a schedule, to pick up changes without undoing your correction.

## How it works

These are the files you keep and can move to another agent. Reconnect any sources separately; don't copy credentials.

```text
Contexify/
  sources.json    # Which sources you authorize
  sources/        # Source setup guides
  skills/         # Instructions your agent follows
  automations/    # Instructions for scheduled runs
  artifacts/      # Profile, people notes, commitments, and briefs
  inputs/         # Local proposals, including owner corrections
  exports/        # Context packs for you to review
```

### 1. Sources: what your agent can already read

A source is anything your agent can already read. Point it at the notes you want it to learn from, or ask it to use the email, calendar, or meeting tools you've already set up. You choose what's in scope. The source gives the agent material to read; the agent decides what to remember by following a skill.

Start with a Markdown folder. Later you might add Gmail for direct replies, Google Calendar for dates and attendees, Granola for meeting summaries (not transcripts), or chat and task-board feedback for things you've said, changed, or finished.

### 2. Skills and automations: how your agent learns

A skill is a plain Markdown file that tells your agent what to read, what to look for, and which files to update. You can edit the starter skills or write your own. An automation is a saved instruction to run a skill when something changes or on a schedule your agent supports.

- **Backfill** is the starter skill that reads the history you choose and produces a first profile and context pack.
- **Run Contexify** looks for new or changed material, checks it against what the agent already learned, and applies your corrections.
- **Meeting learning, consolidation, and weekly synthesis** turn recaps into possible follow-ups, check for support or disagreement, and summarize what changed.

### 3. Artifacts: what your agent writes

Artifacts are readable files, not a hidden memory store. Start with people notes, a relationship map, and open follow-ups. Add business and project notes, then a profile and briefs as you need them. Each claim says what the agent thinks it knows and where it got that idea.

Skills interpret what they read. The engine can index the resulting files and rebuild the relationship map from logged interactions without asking a chat model. The “graph” is people and project files plus a relationship map, not a graph database. See [what runs in code and what runs as a skill](SPEC.md#what-runs-in-code-and-what-runs-as-a-skill).

Dana's call note starts a **guess**. Her later email **supports** the proposal request; a forwarded copy doesn't add support. Your correction **confirms** the Monday deadline and two-location scope. If sources disagree and you haven't settled it, the agent should say so, not quietly pick a date.

### 4. Recall: how your agent uses what it learned

Ask a question the way you normally would. Your agent can start with your profile, corrections, and approved lessons, then search both the original records and Contexify's files. That lets it recover details the skills didn't put into a dossier. Raw records are evidence, not the current state: when an old note conflicts with your correction, the correction wins.

Ordinary file search is enough to start. For larger archives, the engine can rank eligible records and current artifacts together in one local hybrid index: `contexify search --workspace WORKSPACE --input proposals.json --model MODEL_DIR --mode hybrid "What changed?"`. Use the same proposal input you built the workspace from. Without `--input`, search looks at derived artifacts only.

Your sharing rules apply to answers, briefs, and exports, including any source links or details that would give away private information. Those rules aren't a sandbox: if the agent shouldn't read something at all, don't give it access.

## For operators

| If you're trying to… | Point your agent at… | Ask for… |
| --- | --- | --- |
| Start the day | Calendar, inbox, and planning notes | “Write my morning brief. Include the Northside proposal if it's due today, and show me why.” |
| Follow up with clients | Email and call notes | “What should I send Dana, and when?” |
| Prepare for a meeting | Calendar, email, and project notes | “Catch me up before my next Northside call. What did Dana ask for, and what's still open?” |

## Example apps

Both apps read the same generated workspace. Start with the fictional `contexify demo`; for Morning Brief, run `contexify serve morning-brief --workspace Contexify-demo`. They bind to loopback only and do not modify your files.

- **Chase** is a follow-up board. It ranks open follow-ups by deadline and relationship strength and shows a draft for manual review. It has no send feature.
- **Morning Brief** shows one follow-up at a time. Advancing to the next card leaves the task open. Correct the underlying detail through the agent's correction skill and rebuild to update both views.

Chase can list **Send Dana the two-location proposal by Monday**, and Morning Brief can show it on Monday. Both can point to Dana's request and your correction.

**Memory Audit** lets you review and edit stored facts. Stop the other app or choose another port, then run `contexify serve memory --workspace Contexify-demo`. Confirm a guess, correct a value, forget a field, or resolve two names for the same person. See [Memory Audit](docs/memory-audit.md) for how edits persist.

## FAQ

**Is this just search?** Search finds the note. Contexify keeps track of what that note supports, what is still a guess, and what you corrected. The test is whether the next brief or follow-up gets better.

**Can I share just part of my memory?** Yes. Ask your agent for a shorter pack based on the permitted artifacts, then review it before handing it to another agent. The engine writes a default pack; it doesn't send it for you.

**Does forgetting delete the original?** No. It removes the material from the files and search data Contexify manages, not from the original email, event, or note. It can't erase copies you've already shared.

## Benchmarks: can the agent finish the task?

The benchmark separates three questions: **Did the system retrieve the right evidence? Did the agent get the facts right? Can you trace each claim to a source that supports it?** The [incremental workload](benchmarks/TIMELINE-RUBRIC.md) keeps the original 72 questions per seed and adds 30 name-free questions across three checkpoints, testing how answers change as relationships cool, commitments change, and owner corrections encounter conflicting records.

In the completed **Claude Opus agent-mode** run on one fictional seed, Contexify searched its artifacts and passed **25/30** loop questions under the strict rules, versus **29/30** for both BM25 and raw hybrid. Contexify and BM25 tied on semantic passes (**26/30**), and **80.6%** of Contexify's loop claims had a supporting citation. The new version also searches the raw records in the same index. Its Opus rerun stopped during ingestion when the provider returned a credit error, so those scores describe **artifact-only recall**, not the new combined search. See [the benchmark report](BENCHMARKS.md) for both suites, costs, reproduction commands, and the separate one-shot comparisons with Mem0 and Graphiti.

## Roadmap

- **Available in v0:** Starter skills, local engine, deterministic file import, offline demo, and local Chase and Morning Brief examples.
- **Next:** Agent-specific setup examples and additional source adapters.

## Contributing

Start with the [documentation](docs/README.md), [runnable example](examples/README.md), and [contribution guide](CONTRIBUTING.md). See the [changelog](CHANGELOG.md) for releases, the [Code of Conduct](CODE_OF_CONDUCT.md) for community standards, and the [security policy](SECURITY.md) for private reporting. Please don't submit real inboxes, calendars, or meeting notes.

## License

[MIT](LICENSE).
