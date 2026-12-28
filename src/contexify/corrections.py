"""Record owner decisions and render their revocable value history."""

from datetime import datetime, timezone
import json

from .memory import fingerprint, normalized


def record(workspace, data, previous, view, forgotten, forgotten_source=None, explicit=None):
    from .workspace import atomic_write, dumps, read_json

    path = workspace / "corrections.jsonl"
    values_path = workspace / ".contexify" / "correction-values.json"
    history = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()] if path.exists() else []
    values = read_json(values_path) if values_path.exists() else {}
    now = datetime.now(timezone.utc).isoformat()
    seen = {row["id"] for row in history}
    additions = []

    def add(action, target, source, old=None, new=None, prior_sources=(), *, change=None):
        key = fingerprint(dumps([source, target, change]))
        if key in seen:
            return
        seen.add(key)
        additions.append({"id": key, "timestamp": now, "action": action, "target": target,
                          "source": source, "previous_sources": sorted(prior_sources)})
        if action != "forget":
            values[key] = {"old": old, "new": new}

    aliases = view.get("identity_aliases", {})
    blocked = {(normalized(aliases.get(person, person)), normalized(field))
               for person, field in view["forgotten_fields"]}
    old_blocked = {tuple(pair) for pair in previous.get("forgotten_fields", [])}
    old_claims = previous.get("claims", [])
    sources = {row["id"]: row for row in data.get("sources", [])}
    owner = {ref for ref, source in sources.items()
             if source["kind"] == "owner" and not source.get("copy_of") and ref in view["evidence"]}
    for obs in data.get("observations", []):
        if obs["source"] not in owner or not obs.get("direct"):
            continue
        subject, field, value = (obs[key] for key in ("subject", "field", "value"))
        canonical = aliases.get(subject, subject)
        if (normalized(canonical), normalized(field)) in blocked:
            continue
        if obs.get("kind") == "identity":
            if field not in {"same person", "different people"}:
                continue
            prior_aliases = previous.get("identity_aliases", {})
            old = prior_aliases.get(subject, subject) == prior_aliases.get(value, value)
            add("merge" if field == "same person" else "split", {"subject": subject, "person": value},
                obs["source"], "same person" if old else "separate", field)
            continue
        prior = [row for row in old_claims if row["state"] not in {"stale", "superseded"}
                 and obs["source"] not in row["sources"]
                 and normalized(aliases.get(row["subject"], row["subject"])) == normalized(canonical)
                 and normalized(row["field"]) == normalized(field)]
        candidates = sorted({row["value"] for row in prior})
        old = candidates[0] if len(candidates) == 1 else candidates or None
        action = explicit[0] if explicit and explicit[1] == obs["source"] else (
            "confirm" if not candidates or value in candidates else "correct")
        add(action, {"subject": subject, "field": field},
            obs["source"], old, value, {ref for row in prior for ref in row["sources"]},
            change=fingerprint(value))

    for person, field in sorted({tuple(pair) for pair in view["forgotten_fields"]} - old_blocked):
        source = "memory-audit" if explicit and explicit[0] == "forget" else "proposal:forgotten_fields"
        add("forget", {"subject": person, "field": field}, source)
    if forgotten_source is not None:
        add("forget", {"source_id": forgotten_source}, "cli:forget")

    before = previous.get("proposal_overrides", previous.get("overrides", {}))
    after = view["proposal_overrides"]
    for person in sorted(before.keys() | after.keys()):
        old, new = before.get(person, {}), after.get(person, {})
        if old != new:
            source = "memory-audit" if explicit and explicit[0] == "override" else "proposal:overrides"
            add("override", {"subject": person}, source, old, new,
                change=[history[-1]["id"] if history else None, old, new])

    suppressed = set(view["suppressed_raw"]) | set(forgotten)
    suppressed.update(ref for ref, source in sources.items() if fingerprint(source["text"]) in forgotten)
    for row in history + additions:
        target = row["target"]
        subject = target.get("subject", "")
        field = target.get("field", "")
        canonical = normalized(aliases.get(subject, subject))
        if ((canonical, normalized(field)) in blocked
                or row["action"] == "override" and (canonical, "relationship type") in blocked
                or row["source"] in suppressed or suppressed.intersection(row["previous_sources"])):
            values.pop(row["id"], None)

    if not history and not additions:
        return
    atomic_write(values_path, dumps(values))
    if additions:
        with path.open("a", encoding="utf-8") as ledger:
            ledger.writelines(json.dumps(row, ensure_ascii=False, sort_keys=True) + "\n" for row in additions)
    readable = workspace / "corrections.md"
    marker = "<!-- contexify: generated correction history -->\n"
    header = "# Owner corrections\n\nLocal audit history. Do not include this file in context packs.\n\n"
    prefix = readable.read_text(encoding="utf-8").split(marker, 1)[0] if readable.exists() else ""
    if history and prefix.startswith(f"{header}- {history[0]['timestamp']} · "):
        prefix = ""
    if prefix and not prefix.endswith("\n\n"):
        prefix += "\n" if prefix.endswith("\n") else "\n\n"
    lines = []
    for row in history + additions:
        target = json.dumps(row["target"], ensure_ascii=False)
        lines.append(f"- {row['timestamp']} · **{row['action']}** · {target} · source: {row['source']}")
        if row["id"] in values:
            pair = values[row["id"]]
            lines.append(f"    {json.dumps(pair['old'], ensure_ascii=False)} → "
                         f"{json.dumps(pair['new'], ensure_ascii=False)}")
    atomic_write(readable, prefix + marker + header + "\n".join(lines) + "\n")
