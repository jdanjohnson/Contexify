"""Materialize claims and relationships from skill-proposed observations."""

from collections import Counter, defaultdict
from dataclasses import dataclass, replace
from datetime import date, datetime, timedelta, timezone
from hashlib import sha256
from math import exp
import re


def normalized(text: str) -> str:
    return " ".join(text.casefold().split())


def fingerprint(text: str) -> str:
    return sha256(normalized(text).encode()).hexdigest()


def utc(value: str) -> datetime:
    parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    if parsed.tzinfo is None:
        return parsed.replace(tzinfo=timezone.utc)
    return parsed.astimezone(timezone.utc)


@dataclass(frozen=True)
class Source:
    id: str
    text: str
    observed: str
    kind: str
    tags: tuple[str, ...] = ()
    copy_of: str | None = None
    link: str | None = None


@dataclass(frozen=True)
class Observation:
    subject: str
    field: str
    value: str
    source: str
    kind: str = "fact"
    direct: bool = False
    expires: str | None = None
    status: str | None = None


@dataclass(frozen=True)
class Touch:
    person: str
    source: str
    subject: str
    channel: str
    direction: str
    attendees: int = 1
    others: tuple[str, ...] = ()


def visible_sources(sources, *, allowed=(), forgotten=()):
    """Fail closed for missing copy provenance and unknown privacy tags."""
    indexed = {}
    for source in sources:
        if source.id in indexed:
            raise ValueError(f"duplicate source ID: {source.id}")
        indexed[source.id] = source
    allowed, forgotten = set(allowed), set(forgotten)
    restricted = forgotten | {
        fingerprint(source.text) for source in indexed.values()
        if set(source.tags) - allowed or source.id in forgotten
    }
    visible = {}
    roots = {}
    for source in indexed.values():
        ancestor = source
        seen = set()
        while ancestor is not None and ancestor.id not in seen:
            seen.add(ancestor.id)
            if (ancestor.id in restricted or fingerprint(ancestor.text) in restricted
                    or set(ancestor.tags) - allowed):
                break
            if not ancestor.copy_of:
                visible[source.id] = source
                roots[source.id] = fingerprint(ancestor.text)
                break
            ancestor = indexed.get(ancestor.copy_of)
    return visible, roots


def resolve_identities(sources, observations, touches, *, as_of, overrides=None, forgotten_fields=()):
    records = [obs for obs in observations if obs.kind == "identity"
               and obs.source in sources and not sources[obs.source].copy_of
               and sources[obs.source].kind == "owner" and obs.direct
               and utc(sources[obs.source].observed).date() <= as_of
               and obs.field in {"same person", "different people"}]
    key = normalized
    parent, display, decisions = {}, {}, {}
    for name in sorted({obs.subject for obs in observations if obs.kind != "identity"} |
                       {name for touch in touches for name in (touch.person, *touch.others)}):
        display.setdefault(key(name), name)

    def root(name):
        while name in parent:
            name = parent[name]
        return name

    for obs in sorted(records, key=lambda r: (utc(sources[r.source].observed), r.source,
                                               r.field == "different people", r.subject, r.value)):
        pair = frozenset((key(obs.subject), key(obs.value)))
        if len(pair) == 2:
            decisions[pair] = obs
    splits = {pair for pair, obs in decisions.items() if obs.field == "different people"}
    for obs in sorted(decisions.values(), key=lambda r: (utc(sources[r.source].observed),
                                                         r.source, r.subject, r.value), reverse=True):
        if obs.field != "same person":
            continue
        left, right = root(key(obs.subject)), root(key(obs.value))
        if left == right or any({root(a) for a in pair} == {left, right} for pair in splits):
            continue
        parent[left] = right
        display[right] = obs.value

    def canonical(name):
        return display.get(root(key(name)), name)

    corrected = [replace(obs, subject=canonical(obs.subject))
                 for obs in observations if obs.kind != "identity"]
    for obs in decisions.values():
        if obs.field == "different people":
            corrected.append(replace(obs, subject=canonical(obs.subject), value=canonical(obs.value),
                                     kind="fact"))
    owner = defaultdict(dict)
    for name, values in sorted((overrides or {}).items(),
                               key=lambda item: (item[0] == canonical(item[0]), item[0])):
        owner[canonical(name)].update(values)
    blocked = {(normalized(canonical(subject)), normalized(field)) for subject, field in forgotten_fields}
    names = {obs.subject for obs in observations if obs.kind != "identity"}
    names.update(overrides or {})
    names.update(name for obs in records for name in (obs.subject, obs.value))
    aliases = {name: canonical(name) for name in names if name != canonical(name)}
    return corrected, [replace(touch, person=canonical(touch.person),
                               others=tuple(canonical(other) for other in touch.others))
                       for touch in touches], dict(owner), blocked, aliases


def materialize(sources, observations, *, as_of: date, allowed=(), forgotten=()):
    sources, roots = visible_sources(sources, allowed=allowed, forgotten=forgotten)
    observations = [
        obs for obs in observations if obs.source in sources and not sources[obs.source].copy_of
        and utc(sources[obs.source].observed).date() <= as_of
    ]
    action_kinds = {"request", "followup", "commitment"}
    parties = defaultdict(set)
    corrected = set()
    for obs in observations:
        person = re.fullmatch(r".+ \(([^()]+)\)", obs.subject)
        if not person or obs.kind not in action_kinds:
            continue
        key = normalized(person[1]), normalized(obs.field)
        parties[key].add(obs.subject)
        if obs.direct and sources[obs.source].kind == "owner":
            corrected.add(key)
    conflicts = defaultdict(lambda: defaultdict(list))
    for obs in observations:
        subject = obs.subject
        key = normalized(subject), normalized(obs.field)
        if obs.kind in action_kinds and key in corrected and len(parties[key]) == 1:
            subject = next(iter(parties[key]))
        conflicts[subject, normalized(obs.field)][normalized(obs.value)].append(obs)
    result = []
    for (subject, _), candidates in sorted(conflicts.items()):
        rows = []
        owner_choices = []
        for _, records in sorted(candidates.items()):
            records = sorted(
                records, key=lambda o: (utc(sources[o.source].observed), o.source,
                                        o.value, o.kind, o.direct, o.expires or "", o.status or "")
            )
            owner = [o for o in records if o.direct and sources[o.source].kind == "owner"]
            latest = (owner or records)[-1]
            state = "guess"
            evidence = {roots[o.source]: o.source for o in records}
            if owner:
                state = "confirmed"
                owner_choices.append((utc(sources[latest.source].observed), latest.source, latest.value))
            elif any(o.direct for o in records) or (
                latest.kind == "fact" and len(evidence) >= 2
            ):
                state = "supported"
            expiry = utc(latest.expires).date() if latest.expires else None
            if expiry is not None and expiry < as_of:
                state = "stale"
            rows.append({
                "subject": subject, "field": latest.field, "value": latest.value,
                "kind": latest.kind, "state": state,
                "sources": sorted(set(evidence.values()) | {latest.source}),
                "last_seen": utc(sources[latest.source].observed).date().isoformat(),
                "expires": expiry.isoformat() if expiry else None,
                "status": latest.status,
            })
        if owner_choices:
            current = max(owner_choices)[2]
            for row in rows:
                if row["value"] != current:
                    row["state"] = "superseded"
        elif any(o.direct and o.status for records in candidates.values() for o in records):
            current = max((o for records in candidates.values() for o in records if o.direct and o.status),
                          key=lambda o: (utc(sources[o.source].observed), o.source, o.value))
            for row in rows:
                if normalized(row["value"]) != normalized(current.value):
                    row["state"] = "superseded"
        elif sum(row["state"] != "stale" for row in rows) > 1:
            for row in rows:
                if row["state"] != "stale":
                    row["state"] = "conflicted"
        result.extend(rows)
    return result


def relationships(sources, touches, *, as_of: date, overrides=None, allowed=(), forgotten=()):
    sources, roots = visible_sources(sources, allowed=allowed, forgotten=forgotten)
    grouped = defaultdict(list)
    seen = set()
    for touch in sorted(touches, key=lambda t: (
        utc(sources[t.source].observed) if t.source in sources else utc("9999-01-01"),
        t.source, t.person, t.subject, t.channel, t.direction, t.attendees, tuple(t.others)
    )):
        source = sources.get(touch.source)
        if not source or source.copy_of or touch.attendees > 25 or utc(source.observed).date() > as_of:
            continue
        when = utc(source.observed)
        by_time = touch.person, touch.channel, when.replace(second=0, microsecond=0), normalized(touch.subject)
        by_copy = touch.person, touch.channel, roots[touch.source]
        if by_time in seen or by_copy in seen:
            continue
        seen.update((by_time, by_copy))
        grouped[touch.person].append((when.date(), touch))

    def score(items, reference):
        ages = [(reference - day).days for day, _ in items]
        if not ages:
            return 0
        incoming = sum(t.direction == "in" for _, t in items)
        outgoing = sum(t.direction == "out" for _, t in items)
        balance = (2 * min(incoming, outgoing) / (incoming + outgoing)
                   if incoming + outgoing else 0)
        one_on_one = sum(t.attendees <= 2 for _, t in items) / len(items)
        return round(40 * exp(-min(ages) / 45) + 30 * (1 - exp(-len(items) / 10))
                     + 15 * balance + 10 * one_on_one
                     + 5 * min(len({t.channel for _, t in items}) / 3, 1))

    earlier = as_of - timedelta(days=90)
    result = []
    overrides = overrides or {}
    for person in grouped.keys() | overrides.keys():
        items = grouped.get(person, ())
        owner = overrides.get(person, {})
        strength = score(items, as_of)
        history = score([(day, t) for day, t in items if day <= earlier], earlier)
        recent = [(day, t) for day, t in items if (as_of - day).days <= 21]
        last = max((day for day, _ in items), default=None)
        contacted = owner.get("contacted_at")
        try:
            contacted = utc(contacted).date() if isinstance(contacted, str) else None
        except ValueError:
            contacted = None
        if contacted and contacted <= as_of and (last is None or contacted > last):
            last = contacted
        cadence = owner.get("cadence_days")
        days_since = (as_of - last).days if last else None
        overdue = type(cadence) is int and cadence > 0 and days_since is not None and days_since >= cadence
        result.append({
            "person": person, "strength": strength, "trend_90d": strength - history,
            "last_touch": last.isoformat() if last else None,
            "days_since_touch": days_since,
            "followup_due": overdue and not owner.get("hidden", False),
            "recent_channels": sorted({t.channel for _, t in recent}),
            "recent_sources": sorted({t.source for _, t in recent} |
                                     {t.source for day, t in items if day == last}),
            "count": len(items), "channels": dict(sorted(Counter(t.channel for _, t in items).items())),
            "co_attendees": sorted({other for _, t in items for other in t.others if other != person}),
            "sources": sorted(t.source for _, t in items),
            "owner": owner,
        })
    return sorted(result, key=lambda row: (-row["strength"], row["person"]))
