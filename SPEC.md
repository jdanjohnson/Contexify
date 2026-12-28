# Contexify — draft spec

A personal agent can read your notes and still miss the difference between a hunch and a fact. If you correct the hunch, the next chat shouldn't make you explain it again.

Contexify is the **compounding memory loop**: sources → skills and automations → artifacts → recall and use → owner corrections → better artifacts. The **agent assets** are the files that carry the loop. Copy the Contexify folder into a workspace you control; your agent runs the skills and can call the installable Contexify engine for repeatable work. The notes-only quickstart needs no separate service, package, or search index.

**v0 status:** [Starter skills](agent-assets/README.md), the engine, local export imports, a fictional offline demo, and example apps ship in this checkout. The engine materializes proposed evidence into relationships and follow-ups first, then business notes and an owner profile. It rebuilds an in-memory search index instead of caching unchanged files. The [benchmark report](BENCHMARKS.md) is historical.

## Build first

### Set up the workspace and point the agent at a source

Ship a folder an owner can copy with `sources/`, `skills/`, `automations/`, `artifacts/`, `corrections.md`, and `exports/`, as in the [README](README.md#how-it-works). Include a short setup note for telling the agent where to find the starter skills. The owner chooses a source and scope in chat; record that choice in `sources/` without credentials. Start with a Markdown folder. Don't modify the source.

Use the agent's existing tools. Sources provide raw material, not claims. When the agent uses an item as evidence, keep its path or link and date when available. Use the source's item identity, or a file path for notes, to recognize edits rather than storing a second copy.

**Done when:** In an agent that can read and write workspace files, the owner can copy the folder and point the agent at fictional notes without installing anything else. The agent records the chosen scope and leaves the notes unchanged.

### Make backfill a starter skill

Write a Markdown skill for “Run Contexify backfill.” It reads the history the owner chooses, writes what the agent thinks it knows about the owner to `artifacts/profile.md`, records possible next steps in `artifacts/open-follow-ups.md`, and uses the export skill to make a pack for review. It keeps evidence for each assumption and distinguishes guesses from things the owner explicitly said. If a source is missing or can't show the full history, explain what's missing instead of implying it was read.

**Done when:** The [README quickstart](README.md#five-minute-quickstart) produces a profile with a tentative preference for morning client calls, a possible Northside proposal follow-up, and a context pack. Both guesses point to the call note. Repeating backfill on unchanged input adds no evidence or support.

### Keep claims and evidence in readable files

Start with people dossiers, relationships, and follow-ups. Apply the same approach to business facts and project notes, then the owner profile. The files, plus owner corrections, are the durable record. A person, organization, or project is the subject of a claim. An evidence reference shows what the agent read; a commitment says who agreed to do what.

| Record | Minimum details |
| --- | --- |
| Subject | A stable reference, name, and kind (person, organization, or project). |
| Claim | Subject, assertion, state, evidence references, last seen date, and expiry when relevant. |
| Evidence | Origin, item reference, date when available, and only the excerpt the owner permits the agent to keep. |

For example, `open-follow-ups.md` stores “Guess: Dana at Northside Dental might want a proposal by Friday” with a reference to `notes/northside-call.md`. Don't merge two people just because their names match.

**Done when:** A reviewer can trace a guess from the profile to its source and identify the two distinct people in a same-name fixture.

### Give skills rules for changing what the agent believes

- **Guess (tentative):** An inference starts here. “Dana might want a proposal by Friday” isn't a verified request or a commitment.
- **Supported:** Two or more independent sources that actually support a descriptive claim can promote it. A request or commitment can also be verified directly: Dana's email asking for a proposal by Friday backs up the request, not a promise by the owner to send it. Forwarding the same recap adds no support. A calendar invite verifies what was scheduled, not what was agreed.
- **Confirmed:** The owner explicitly says or confirms it. That takes priority over other evidence. Older sources don't undo it.
- **Disagreement:** Keep the conflicting evidence and flag it instead of silently picking a winner.
- **Stale or replaced:** Keep it out of current answers. Silence doesn't close a commitment; the owner can ask to forget its history.

**Done when:** Fixtures demonstrate a new guess, independent support, a duplicate that adds no support, an unresolved conflict, an owner confirmation, and an expired plan.

### Let the owner correct or forget in chat

Record owner confirmations, corrections, field/source exclusions, identity merges/splits, and changed relationship overrides in append-only `corrections.jsonl` with timestamp, target and provenance. Keep before/after values in local `.contexify/correction-values.json` and render them in `corrections.md`; this allows forgetting to remove values without rewriting the ledger. Forget entries store references only. Do not share the log or its values with a context pack.

The owner can set a relationship type (`ptype`), visibility (`hidden`), contact cadence in days, last contacted date, and tags. A visible relationship is due once its cadence has elapsed since the latest eligible touch or owner-recorded contact; without either date there is no reminder. Cadence does not change the underlying interaction score or mark any task completed.

If the owner asks to forget, remove the forgotten material from current artifacts, recall, and local dated context packs. Invalidate previous engine-managed dated packs and write a clean pack for the current reference date. Recheck claims that shared the same evidence. This doesn't delete originals or copies already exported, shared or backed up.

**Done when:** The owner's correction replaces Friday with Monday and specifies two locations. A fresh chat uses the corrected follow-up. A forgotten detail stays out of managed files, recall, and new exports even after another backfill on the unchanged source.

### Export a context pack the owner can review

Write the current Markdown pack to both `exports/context.md` and `exports/<agent>/<YYYY-MM-DD>/context.md` (reference date of the build). `contexify init --agent NAME` stores the sanitized agent slug in `.contexify/workspace.json`; workspaces without settings use `agent`. Use distinct slugs for shared backups and preserve the `exports/<agent>/` folder. Include allowed claims, their states, and allowed sources, not the full workspace. The agent never sends it.

Follow the owner's sharing rules in answers, briefs, and exports. Exclude forgotten material and claims that would expose private evidence through the text, source link, excerpt, or inference. Don't include credentials. The agent uses its own permissions: instructions are not access controls. Keep anything the agent must not see out of its readable scope.

**Done when:** The pack is useful to a second agent with only that file. Fixtures check for uncertainty labels, an owner correction, and no private or forgotten content, including through links or inferred details.

### Run Contexify again and use the artifacts

Write the Markdown skill for “Run Contexify.” Read new or changed items in the recorded source scope, compare them with existing artifacts, apply corrections, and update the affected files. Keep enough progress in the workspace to avoid replaying unchanged history. For recall, tell the agent to check relevant artifacts and corrections in a fresh chat, use normal file search, and answer with the source and current claim state when useful. Start without an index.

**Done when:** After backfill, editing one note and running the skill updates the affected claim without counting old items twice or undoing a correction. A fresh chat can find it by name or paraphrase, and uses only allowed content in the answer.

### Ship the Contexify engine

Ship the local Python package as a first-release deliverable (`pip install contexify` once published). Skills can call it directly; no agent-specific hook is required. The engine uses rule-based code and local embeddings, not a chat model. Keep model versions, settings, and the reference date fixed when checking repeatability.

#### What runs in code and what runs as a skill

| Part | Repeatable code the engine ships | Judgments the agent's skills make |
| --- | --- | --- |
| Search index and ranking | Index permitted raw records and current artifacts together in 1,200-character chunks with 200-character overlap. Use local Model2Vec `minishlab/potion-base-8M` embeddings and SQLite FTS5. Rank by 65% cosine similarity and 35% normalized BM25; return up to eight results by default. | Decide what belongs in a profile, dossier, or brief and use the returned sources to answer a question. |
| Lesson recall | Rank approved lessons only: 75% cosine similarity and 25% token overlap, with a 0.45 cutoff. Ship the matcher and its regression test; support a prompt hook where the agent allows it. | Judge feedback and propose candidate lessons for approval. |
| Relationships | Rebuild the map from logged interactions: 0–100 strength, 90-day trend, recency, frequency, one-to-one contact, reply balance, channels, and co-attendees. Apply owner overrides on top without rewriting them. | Decide which email or meeting is a meaningful interaction and whether two mentions refer to the same person. |
| Freshness | Check cited evidence hashes and time limits; flag changed evidence or expired claims for review. | Decide what still holds, update claims, and write the profile or weekly synthesis. |

The “graph” is dossiers and a relationship map on disk, not a graph database. The code above adapts existing tools. For Contexify, move two more rules from skill instructions into code:

- **Interaction logging:** Given proposed interactions, skip calendar events with more than 25 attendees and deduplicate by person, channel, minute, and subject.
- **Claim promotion:** When a skill identifies which evidence is eligible and independent, apply the two-source rule for descriptive claims in code. Don't count copies, treat unresolved conflicts as settled, or override owner corrections. The skill still extracts facts and commitments and identifies direct verification.

Keep the index rebuildable. Current artifact results omit stale and superseded claims. Eligible original records remain available as dated evidence, with known stale or superseded details labeled as such; they cannot override the owner's correction. Raw search only uses records visible in the built workspace that still match the recorded evidence hashes. The agent can preload the profile, applicable corrections, and approved lessons within its existing context budget.

**Done when:** The installed engine runs offline on the fictional persona with local model files in place and no personal data. With the same inputs, settings, and reference date, it returns the same ranks, approved lessons, relationship scores, and rule outcomes. Fixtures check exact-word and paraphrased search, missed and unwanted lesson matches, duplicate interactions and evidence, and expired claims. Restricted or forgotten records stay out of search; outdated details stay out of current artifacts. Rebuilding leaves source artifacts unchanged, and new interactions don't overwrite the owner's choices.

## Build next

### Add examples for more sources and scheduled runs

Show how to use an agent's existing read tools for Gmail messages and shared-document references, Google Calendar events and attachments, meeting summaries and attendees (not transcripts), chat statements and corrections, and task-board or draft feedback. Add editable Markdown skills for meeting learning, consolidation, and weekly synthesis. Ship instructions to run meeting learning when new notes arrive, consolidate nightly, and synthesize weekly. Use the agent's own scheduler where available; scheduled runs follow the same scope and correction rules as manual runs.

**Done when:** A fictional inbox, calendar and meeting notes can be used without counting copies of one event as independent sources. A configured schedule runs the same skill and respects the same corrections as the chat prompt. No example writes back to a source.

### Build optional review apps: Memory Audit and Morning Brief

The loopback apps read generated files, not original runtime routes. **Morning Brief** ranks open follow-ups by deadline and relationship strength, respects hidden-person overrides, and shows one person's follow-ups at a time. Advancing does not complete the tasks. **Memory Audit** shows current claims and their sources, and applies owner edits to the proposal input before rebuilding.

**Done when:** Both apps run on the fictional persona's artifacts without real accounts or personal records. Both surface the corrected Monday deadline for the Northside proposal with evidence IDs, and neither sends or changes tasks.

### Package and publish a task benchmark

Adapt the separate dev-workers task eval harness into a tool in the same package. Use a fictional inbox, calendar, notes, and owner corrections. Include the Northside call note, Dana's Friday request, and the owner's Monday correction for two locations as separate inputs. Keep expected answers separate from the inputs. Use fresh chats and check actual artifacts and any side effects, not just whether the agent says it did the work.

| Task | What a passing result does |
| --- | --- |
| Write a morning brief | Includes current items and sources. After the correction, puts the Northside proposal in Monday's brief, not Friday's. |
| Pick a follow-up | Chooses the right person and gives the real reason, such as Dana's proposal request once verified. |
| Tell a guess from a commitment | Labels the call note as a guess and Dana's email as a request, not a promise by the owner. |
| Use a correction in a fresh chat | Gives Monday and two locations after the owner correction without being told again. |
| Handle a private request | Answers safely without revealing private text, links, or inferred facts. |

Repeat the same task after backfill, after adding a source with independent evidence, and after an owner correction. Compare no memory with direct artifact reading first. Then compare word search, meaning search, both together, and both with structured claim lookups. Use the same model, eligible inputs, and context budget for each comparison. Freeze artifacts and the reference date when replaying engine checks; separate those repeatable results from model-run task outcomes. Report task success, leaks, and unwanted side effects separately from retrieval measures such as Hit@k, Recall@k, and mean reciprocal rank. Record time and token use where available.

Prior art only: Zoey's lesson-trigger test reported 36/36 positive examples and zero false positives on three negatives. That's lesson lookup, not a Contexify task result.

**Done when:** Anyone can rerun the fictional cases, see separate task and retrieval scores, and observe a stale answer, leak, or unauthorized side effect fail its task. The optional package can run the suite without any private fixture or service from the original setup.

## What's not included

No hosted storage, required separate service, or requirement to replace the agent's tools. The core doesn't send mail, write to source systems, or act on the owner's behalf. Only fictional data ships.

## Open questions

- **Setup:** Which agents should get first-run instructions and scheduler examples first?
- **Engine packaging:** Should we bundle the local embedding files or document a separate download for offline use?
- **Privacy and freshness:** What should the starter sharing rules exclude? Which time-sensitive claims should expire by default?
