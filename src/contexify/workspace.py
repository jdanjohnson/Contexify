"""Read a skill's proposals and write privacy-scoped derived assets."""

from collections import defaultdict
from datetime import date
from hashlib import sha256
import json
import os
from pathlib import Path
import re
from tempfile import NamedTemporaryFile

from .corrections import record
from .memory import (Observation, Source, Touch, fingerprint, materialize, normalized, relationships,
                     resolve_identities, utc, visible_sources)
from .search import Document


def dumps(data):
    return json.dumps(data, indent=2, ensure_ascii=False, sort_keys=True) + "\n"


def atomic_write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    with NamedTemporaryFile(mode="w", encoding="utf-8", dir=path.parent, delete=False) as handle:
        name = handle.name
        try:
            handle.write(text)
            handle.close()
            os.replace(name, path)
        finally:
            Path(name).unlink(missing_ok=True)


def read_json(path):
    return json.loads(path.read_text(encoding="utf-8"))


def agent_slug(name):
    if not isinstance(name, str):
        raise ValueError("agent name must be text")
    slug = re.sub(r"[^a-z0-9]+", "-", name.casefold()).strip("-")[:64].rstrip("-")
    if not slug:
        raise ValueError("agent name must contain a letter or number (a–z, 0–9)")
    return slug


def agent_directory(workspace):
    settings = workspace / ".contexify" / "workspace.json"
    return agent_slug(read_json(settings).get("agent", "agent")) if settings.exists() else "agent"


def evidence_hash(text):
    return sha256(text.encode()).hexdigest()


def display_value(value):
    weekdays = ("Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday")

    def weekday(match):
        try:
            day = date.fromisoformat(match[0][:10])
        except ValueError:
            return match[0]
        return f"{day.isoformat()} ({weekdays[day.weekday()]})"

    return re.sub(r"\b\d{4}-\d{2}-\d{2}\b(?: \((?:" + "|".join(weekdays) + r")\))?",
                  weekday, value)


def claims_markdown(rows):
    labels = {"confirmed": "owner-confirmed", "supported": "supported",
              "guess": "guess", "conflicted": "conflicted — unresolved"}
    return "".join(
        f"- **{labels[r['state']]} · {r['kind']}"
        f"{' · ' + r['status'] if r.get('status') else ''}** · {r['subject']} · "
        f"{r['field']}: {display_value(r['value'])}\n"
        f"  Sources: {', '.join(r['sources'])}\n" for r in rows
    )


def active_claims(view):
    claims = [row for row in view["claims"] if row["state"] not in {"stale", "superseded"}]
    return sorted(claims, key=lambda row: (row["state"] == "confirmed", row["last_seen"]), reverse=True)


def documents(view):
    claims = active_claims(view)
    roles = defaultdict(list)
    for claim in claims:
        if claim["field"].casefold() in {"relationship type", "relationship priority"} and claim["state"] in {
            "confirmed", "supported",
        }:
            roles[claim["subject"]].append(claim)
    for row in view["relationships"]:
        owner = row["owner"]
        relationship_type = owner.get("ptype", owner.get("relationship_type"))
        if owner.get("hidden") or not (row["count"] or relationship_type or row.get("followup_due")):
            continue
        role = roles[row["person"]]
        recent = row.get("recent_channels", [])
        tags = owner.get("tags")
        yield Document(
            f"relationship-current:{row['person']}",
            f"Current relationship status: {row['person']}. " +
            (f"Owner relationship type: {relationship_type}. " if relationship_type else "") +
            (f"Owner tags: {', '.join(tags)}. " if isinstance(tags, list)
             and all(isinstance(tag, str) for tag in tags) and tags else "") +
            (f"Follow-up due: owner cadence is {owner['cadence_days']} days. " if row.get("followup_due") else "") +
            (claims_markdown(role).strip() + "\n" if role else "") +
            f"Last contact / interaction: {row['last_touch']}. " +
            (f"{row['days_since_touch']} days since last contact. "
             f"{'Cooling: no recent contact. ' if not recent else ''}"
             f"Contact channels in the last 21 days: {', '.join(recent) if recent else 'none'}."
             if row.get("days_since_touch") is not None else ""),
            tuple(dict.fromkeys([*row.get("recent_sources", row["sources"]),
                                 *(s for claim in role for s in claim["sources"])])),
        )
        yield Document(
            f"relationship:{row['person']}",
            f"{row['person']} relationship strength {row['strength']}/100. "
            f"Last contact / interaction: {row['last_touch']}. "
            f"{row['count']} touches. 90-day trend {row['trend_90d']:.1f}. "
            f"Channels: {', '.join(row['channels'])}.",
            tuple(row["sources"]),
        )
    grouped = defaultdict(list)
    for row in claims:
        if row["state"] == "confirmed" and row["kind"] in {"request", "followup", "commitment"}:
            grouped[row["subject"], row["kind"], tuple(row["sources"])].append(row)
            continue
        yield Document(
            f"claim:{row['subject']}:{row['field']}:{fingerprint(row['value'])[:12]}",
            claims_markdown([row]), tuple(row["sources"]),
        )
    for (subject, kind, sources), rows in grouped.items():
        yield Document(f"confirmed:{subject}:{kind}:{fingerprint(dumps(rows))[:12]}",
                       claims_markdown(rows), sources)


def raw_evidence_documents(view, sources, *, allowed=(), forgotten=()):
    visible, roots = visible_sources(sources, allowed=allowed, forgotten=forgotten)
    historical = defaultdict(set)
    for claim in view["claims"]:
        if claim["state"] in {"stale", "superseded"}:
            for ref in claim["sources"]:
                historical[ref].add(f"{claim['state']}: {claim['subject']} · {claim['field']}")
    as_of = date.fromisoformat(view["as_of"])
    suppressed = {roots[ref] for ref in view.get("suppressed_raw", ()) if ref in roots}
    for ref, source in visible.items():
        if (roots[ref] in suppressed or utc(source.observed).date() > as_of
                or view["evidence"].get(ref) != evidence_hash(source.text)):
            continue
        status = historical[ref] | historical.get(source.copy_of, set())
        notice = " Contains " + "; ".join(sorted(status)) + "." if status else ""
        yield Document(
            f"source:{ref}",
            f"Raw evidence, not current state on its own.{notice}\n"
            f"{source.observed[:10]} · {source.kind} · {source.text}",
            (ref,),
        )


def build(data, *, as_of: date, allowed=(), forgotten=()):
    allowed = sorted(set(allowed))
    sources = [Source(**row) for row in data.get("sources", [])]
    observations = [Observation(**row) for row in data.get("observations", [])]
    touches = [Touch(**row) for row in data.get("touches", [])]
    visible, _ = visible_sources(sources, allowed=allowed, forgotten=forgotten)
    dated = {key: source for key, source in visible.items() if utc(source.observed).date() <= as_of}
    observations, touches, overrides, blocked, aliases = resolve_identities(
        dated, [row for row in observations if row.source in dated],
        [row for row in touches if row.source in dated], as_of=as_of, overrides=data.get("overrides"),
        forgotten_fields=data.get("forgotten_fields", ()),
    )
    suppressed = {row.source for row in observations
                  if (normalized(row.subject), normalized(row.field)) in blocked}
    observations = [row for row in observations
                    if (normalized(row.subject), normalized(row.field)) not in blocked]
    claims = materialize(sources, observations, as_of=as_of, allowed=allowed, forgotten=forgotten)
    for person, owner in overrides.items():
        if (normalized(person), "relationship type") in blocked:
            owner.pop("relationship_type", None)
            owner.pop("ptype", None)
    for claim in claims:
        owner = overrides.get(claim["subject"], {})
        role = owner.get("ptype", owner.get("relationship_type"))
        if role and normalized(claim["field"]) == "relationship type" and claim["value"] != role:
            claim["state"] = "superseded"
    claim_sources = {ref for claim in claims if claim["state"] not in {"stale", "superseded"}
                     for ref in claim["sources"]}
    return {
        "as_of": as_of.isoformat(),
        "allowed_tags": allowed,
        "claims": claims,
        "relationships": relationships(sources, touches, as_of=as_of, overrides=overrides,
                                       allowed=allowed, forgotten=forgotten),
        "overrides": overrides,
        "proposal_overrides": {person: {key: value for key, value in config.items()
                                        if key not in {"ptype", "relationship_type"} or
                                        (normalized(aliases.get(person, person)), "relationship type") not in blocked}
                               for person, config in (data.get("overrides") or {}).items()},
        "identity_aliases": aliases,
        "forgotten_fields": sorted(data.get("forgotten_fields", ())),
        "evidence": {source.id: evidence_hash(source.text) for source in dated.values()},
        "source_links": {ref: dated[ref].link for ref in claim_sources if dated[ref].link},
        "suppressed_raw": sorted(suppressed),
    }


def check_freshness(view, sources, *, as_of: date):
    latest = {source.id: evidence_hash(source.text) for source in sources}
    warnings = []
    for claim in view["claims"]:
        changed = [ref for ref in claim["sources"] if latest.get(ref) != view["evidence"][ref]]
        expired = claim["expires"] is not None and date.fromisoformat(claim["expires"]) < as_of
        if changed or expired:
            warnings.append({"subject": claim["subject"], "field": claim["field"],
                             "changed_sources": changed, "expired": expired})
    return warnings


def write_view(workspace, view, *, purge_archives=False):
    day = date.fromisoformat(view["as_of"]).isoformat()
    exports = workspace / "exports"
    dated = exports / agent_directory(workspace) / day / "context.md"
    state = workspace / "artifacts" / "memory.json"
    previous_scope = read_json(state).get("allowed_tags") if state.exists() else None
    if purge_archives or previous_scope is None or set(previous_scope).difference(view["allowed_tags"]):
        for archive in exports.glob("*/*/context.md"):
            if (not archive.parent.is_symlink() and not archive.parent.parent.is_symlink()
                    and re.fullmatch(r"\d{4}-\d{2}-\d{2}", archive.parent.name)):
                archive.unlink()
    claims = active_claims(view)
    grouped = defaultdict(list)
    for row in claims:
        grouped[row["subject"]].append(row)
    people = {row["person"] for row in view["relationships"] if row["count"]}
    dossier = "".join(
        f"\n## {name}\n\n{claims_markdown(grouped[name])}"
        for name in sorted(people | set(grouped), key=lambda n: (n not in people, n))
        if name != "owner"
    )
    followups = [r for r in claims if r["kind"] in {"followup", "request", "commitment"}
                 and r.get("status") not in {"completed", "cancelled"}]
    artifacts = workspace / "artifacts"
    atomic_write(artifacts / "relationship-map.json", dumps(view["relationships"]))
    atomic_write(artifacts / "dossiers.md", "# Dossiers\n" + dossier)
    atomic_write(artifacts / "open-follow-ups.md", "# Open follow-ups\n\n" + claims_markdown(followups))
    atomic_write(artifacts / "profile.md", "# What I think I know about you\n\n" +
                 claims_markdown(grouped["owner"]))
    pack = (
        "# Contexify context\n\n"
        "Owner-confirmed values override earlier claims for the same detail. "
        "Stale and superseded claims are omitted. A request is not a promise; "
        "a guess or unresolved conflict is not settled.\n\n"
        + f"Current as of {view['as_of']}.\n\n"
        + "\n\n".join(d.text for d in documents(view)) + "\n"
    )
    atomic_write(dated, pack)
    atomic_write(exports / "context.md", pack)
    atomic_write(state, dumps(view))


def rebuild(workspace, data, *, as_of: date, allowed=(), forget=None):
    state = workspace / "artifacts" / "memory.json"
    previous = read_json(state) if state.exists() else {}
    tombstones = workspace / ".contexify" / "forgotten.json"
    forgotten = set(read_json(tombstones)) if tombstones.exists() else set()
    if forget is not None:
        items = [row for row in data["sources"] if row["id"] == forget]
        if not items:
            raise ValueError("source to forget is not present in the supplied input")
        for row in items:
            forgotten.update((row["id"], fingerprint(row["text"])))
    view = build(data, as_of=as_of, allowed=allowed, forgotten=forgotten)
    if forget is not None:
        atomic_write(tombstones, dumps(sorted(forgotten)))
    record(workspace, data, previous, view, forgotten, forgotten_source=forget)
    write_view(workspace, view, purge_archives=(forget is not None
              or view["forgotten_fields"] != previous.get("forgotten_fields", [])))
    return view
