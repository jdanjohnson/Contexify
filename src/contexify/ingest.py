"""Normalize local exports without interpreting what their content means."""

from dataclasses import asdict
from datetime import datetime, timezone
from email import policy
from email.parser import BytesParser
from email.utils import parsedate_to_datetime
from hashlib import sha256
import mailbox
import re
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from .memory import Source, utc


def source_id(kind, key):
    return f"{kind}-{sha256(key.encode()).hexdigest()[:24]}"


def markdown(path, key, fallback):
    body = path.read_text(encoding="utf-8-sig").strip()
    if not body:
        return None
    header = re.match(r"\A---\n(.*?)\n---(?:\n|$)", body, re.S)
    dated = re.search(r"""^date:\s*['"]?([\dTtZz:+ .-]+)""", header[1], re.M) if header else None
    observed = utc(dated[1].strip()) if dated else fallback
    return Source(source_id("md", key), body, require_date(observed, path), "note", link=str(path))


def require_date(observed, path):
    if observed is None:
        raise ValueError(f"{path}: missing date; supply --observed")
    return observed.isoformat()


def mail_record(message, path, fallback):
    if message.defects:
        raise ValueError(f"{path}: malformed email ({type(message.defects[0]).__name__})")
    plain = message.get_body(preferencelist=("plain",))
    content = plain.get_content().strip() if plain else ""
    headers = "\n".join(f"{name}: {message[name]}" for name in ("From", "To", "Subject") if message[name])
    body = "\n\n".join(filter(None, (headers, content)))
    if not body:
        return None
    raw_date = message.get("Date")
    try:
        observed = parsedate_to_datetime(str(raw_date)) if raw_date else fallback
    except ValueError as exc:
        raise ValueError(f"{path}: invalid email Date header") from exc
    if observed is not None:
        observed = utc(observed.isoformat())
    key = str(message.get("Message-ID", "")).strip() or f"{raw_date}\n{body}"
    return Source(source_id("mail", key), body, require_date(observed, path), "email", link=str(path))


def calendar_time(value, params):
    if len(value) == 8:
        return datetime.strptime(value, "%Y%m%d").replace(tzinfo=timezone.utc)
    local = datetime.strptime(value.removesuffix("Z"), "%Y%m%dT%H%M%S")
    try:
        zone = ZoneInfo(params["TZID"].strip('"')) if "TZID" in params and not value.endswith("Z") else timezone.utc
    except ZoneInfoNotFoundError as exc:
        raise ValueError(f"unknown calendar time zone: {params['TZID']}") from exc
    return local.replace(tzinfo=zone).astimezone(timezone.utc)


def calendar_records(path, fallback):
    props = None
    nested = 0
    raw = re.sub(r"\n[ \t]", "", path.read_text(encoding="utf-8-sig"))
    lines = raw.strip().splitlines()
    if not lines or lines[0].upper() != "BEGIN:VCALENDAR" or lines[-1].upper() != "END:VCALENDAR":
        raise ValueError(f"{path}: expected a VCALENDAR")
    for line in lines[1:-1]:
        header, sep, value = line.partition(":")
        if not sep:
            continue
        name, *options = header.split(";")
        name, marker = name.upper(), value.upper()
        if name == "BEGIN" and marker == "VEVENT" and props is None:
            props = {}
        elif props is None:
            continue
        elif name == "BEGIN":
            nested += 1
        elif name == "END" and nested:
            nested -= 1
        elif name == "END" and marker == "VEVENT":
            yield calendar_record(props, path, fallback)
            props = None
        elif not nested:
            params = dict(option.split("=", 1) for option in options if "=" in option)
            props.setdefault(name, []).append((value, params))
    if props is not None:
        raise ValueError(f"{path}: unterminated VEVENT")


def calendar_record(props, path, fallback):
    def first(name):
        return props.get(name, [("", {})])[0][0]

    observed = fallback
    for field in ("LAST-MODIFIED", "CREATED", "DTSTART", "DTSTAMP"):
        if props.get(field):
            observed = calendar_time(*props[field][0])
            break
    lines = []
    for field in ("SUMMARY", "DTSTART", "DTEND", "STATUS", "ORGANIZER", "ATTENDEE", "LOCATION", "DESCRIPTION",
                  "RRULE", "RECURRENCE-ID"):
        for value, params in props.get(field, ()):
            if field in {"DTSTART", "DTEND", "RECURRENCE-ID"}:
                value = calendar_time(value, params).isoformat()
            else:
                value = re.sub(r"\\([nN,;\\])", lambda m: "\n" if m[1].lower() == "n" else m[1], value)
            lines.append(f"{field}: {value}")
    body = "\n".join(lines)
    key = "\n".join((first("UID") or body, first("RECURRENCE-ID")))
    return Source(source_id("event", key), body, require_date(observed, path), "calendar", link=str(path))


def ingest(paths, *, fallback=None, tags=()):
    rows = {}
    parser = BytesParser(policy=policy.default)
    for root in paths:
        items = sorted(p for p in root.rglob("*")
                       if p.suffix.lower() == ".md" and p.is_file() and not p.is_symlink()) if root.is_dir() else [root]
        for path in items:
            ext = path.suffix.lower()
            if ext == ".md":
                key = f"{root.name}/{path.relative_to(root).as_posix()}" if root != path else path.name
                records = [markdown(path, key, fallback)]
            elif ext == ".eml":
                records = [mail_record(parser.parsebytes(path.read_bytes()), path, fallback)]
            elif ext == ".mbox":
                if not path.is_file():
                    raise FileNotFoundError(path)
                box = mailbox.mbox(path, factory=parser.parse, create=False)
                try:
                    records = [mail_record(message, path, fallback) for message in box]
                finally:
                    box.close()
            elif ext == ".ics":
                records = calendar_records(path, fallback)
            else:
                raise ValueError(f"{path}: expected a Markdown folder, .md, .eml, .mbox, or .ics")
            for record in records:
                if record is None:
                    continue
                row = {**asdict(record), "tags": sorted(set(tags))}
                old = rows.setdefault(record.id, row)
                if (old["text"], old["observed"]) != (row["text"], row["observed"]):
                    raise ValueError(f"{path}: conflicting records for {record.id}; import the intended version")
                old["link"] = min(old["link"], row["link"])
    return {"sources": [rows[key] for key in sorted(rows)]}
