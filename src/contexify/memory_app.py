"""Local Memory Audit server for model-free owner review."""

from datetime import date
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from importlib.resources import files
import json
from threading import Lock

from .apps import web_link
from .corrections import record
from .memory import fingerprint, normalized, utc
from .workspace import active_claims, atomic_write, build, dumps, evidence_hash, read_json, write_view


def fact_id(row):
    return evidence_hash(dumps([row["subject"], row["field"], row["value"]]))


def audit_data(view, can_edit):
    links = view.get("source_links", {})
    return {
        "revision": evidence_hash(dumps(view)),
        "as_of": view["as_of"],
        "can_edit": can_edit,
        "people": sorted({row["person"] for row in view["relationships"]}
                         | {r["subject"] for r in active_claims(view) if r["subject"] != "owner"}),
        "overrides": view.get("overrides", {}),
        "facts": [
            {**row, "id": fact_id(row),
             "source_links": {ref: links[ref] for ref in row["sources"] if web_link(links.get(ref))}}
            for row in active_claims(view)
        ],
    }


def required_text(body, key, limit):
    value = body.get(key)
    if not isinstance(value, str) or not value.strip() or len(value.strip()) > limit:
        raise ValueError(f"{key} must contain 1–{limit} characters")
    return value.strip()


def edit_proposal(data, view, body):
    action = body.get("action")
    if action == "override":
        person = required_text(body, "person", 300)
        if person not in audit_data(view, True)["people"]:
            raise ValueError("choose a known person")
        fields = body.get("fields")
        if not isinstance(fields, dict) or not fields or fields.keys() - {
            "hidden", "cadence_days", "ptype", "contacted_at", "tags",
        }:
            raise ValueError("choose valid relationship settings")
        overrides = data.setdefault("overrides", {})
        owner = overrides.setdefault(person, {})
        for key, value in fields.items():
            if key == "hidden" and value is not None and type(value) is not bool:
                raise ValueError("hidden must be true or false")
            if key == "cadence_days" and value is not None and (type(value) is not int or not 1 <= value <= 3650):
                raise ValueError("cadence_days must be between 1 and 3650")
            if key == "ptype" and value is not None:
                value = required_text(fields, key, 120)
            if key == "contacted_at" and value is not None:
                if not isinstance(value, str) or date.fromisoformat(value).isoformat() != value:
                    raise ValueError("contacted_at must use YYYY-MM-DD")
            if key == "tags" and value is not None:
                if not isinstance(value, list) or len(value) > 30:
                    raise ValueError("tags must be a list of at most 30 labels")
                value = list(dict.fromkeys(required_text({"tag": tag}, "tag", 80) for tag in value))
            if key == "ptype":
                owner.pop("relationship_type", None)
            # An explicit null also clears a value inherited from a merged alias.
            owner[key] = value
        return None
    if action in ("merge", "split"):
        first = required_text(body, "person", 300)
        second = required_text(body, "other", 300)
        people = set(audit_data(view, True)["people"])
        for row in data.get("observations", []):
            if row["source"] in view["evidence"] and row.get("kind") == "identity":
                people.update((row["subject"], row["value"]))
        if first not in people or second not in people or normalized(first) == normalized(second):
            raise ValueError("choose two distinct known people")
        observation = {"subject": first, "field": "same person" if action == "merge" else "different people",
                       "value": second, "kind": "identity"}
    elif action in ("confirm", "correct", "forget"):
        fact = next((row for row in active_claims(view) if fact_id(row) == body.get("id")), None)
        if fact is None:
            raise ValueError("choose a current fact")
        if fact["field"] == "different people":
            raise ValueError("use the identity controls to change this distinction")
        if action == "forget":
            subjects = {fact["subject"]} | {
                alias for alias, canonical in view.get("identity_aliases", {}).items() if canonical == fact["subject"]
            }
            data.setdefault("forgotten_fields", []).extend([name, fact["field"]] for name in sorted(subjects))
            return None
        observation = {key: fact[key] for key in ("subject", "field", "kind", "status")}
        observation["value"] = required_text(body, "value", 4000) if action == "correct" else fact["value"]
        if action == "confirm":
            observation["expires"] = fact["expires"]
    else:
        raise ValueError("unknown review action")

    sources = data.setdefault("sources", [])
    timestamp = utc(f'{view["as_of"]}T23:59:59.999999Z')
    last = max((r["id"] for r in sources if utc(r["observed"]) == timestamp), default="")
    source_id = max(last, f"memory-owner-{len(sources):08d}") + "~"
    existing = {row["id"] for row in sources} | set(view.get("suppressed_raw", ()))
    while source_id in existing:
        source_id += "~"
    text = f'{observation["subject"]}: {observation["field"]} — {observation["value"]}'
    sources.append({"id": source_id, "kind": "owner", "observed": timestamp.isoformat(), "text": text})
    data.setdefault("observations", []).append({**observation, "source": source_id, "direct": True})
    return source_id


def memory_server(workspace, port, proposal_path=None, allowed=()):
    state = workspace / "artifacts" / "memory.json"
    if not state.is_file():
        raise ValueError("build the workspace or run contexify demo first")
    if proposal_path is None:
        candidates = [workspace / "inputs" / name for name in ("proposals.json", "demo.json")
                      if (workspace / "inputs" / name).is_file()]
        proposal_path = candidates[0] if len(candidates) == 1 else None
    elif not proposal_path.is_file():
        raise ValueError("Memory input must be an existing proposal JSON file")
    if proposal_path is not None and proposal_path.resolve() == state.resolve():
        raise ValueError("Memory input must be proposals, not generated artifacts")
    tombstones = workspace / ".contexify" / "forgotten.json"
    assets = files("contexify").joinpath("memory_ui")
    lock = Lock()

    class Handler(BaseHTTPRequestHandler):
        def respond(self, status, mime, text):
            content = text.encode()
            self.send_response(status)
            self.send_header("Content-Type", mime + "; charset=utf-8")
            self.send_header("Content-Length", str(len(content)))
            self.send_header("Cache-Control", "no-store")
            self.send_header("X-Content-Type-Options", "nosniff")
            self.send_header("Content-Security-Policy", "default-src 'none'; script-src 'self'; "
                             "style-src 'self'; connect-src 'self'; frame-ancestors 'none'; form-action 'none'")
            self.end_headers()
            self.wfile.write(content)

        def json(self, status, data):
            self.respond(status, "application/json", dumps(data))

        def trusted_host(self):
            return self.headers.get("Host") in {f"127.0.0.1:{self.server.server_port}",
                                                f"localhost:{self.server.server_port}"}

        def do_GET(self):
            if not self.trusted_host():
                self.send_error(403)
                return
            pages = {"/": ("index.html", "text/html"), "/theme.css": ("theme.css", "text/css"),
                     "/memory.js": ("memory.js", "text/javascript")}
            if self.path in pages:
                name, mime = pages[self.path]
                self.respond(200, mime, assets.joinpath(name).read_text(encoding="utf-8"))
            elif self.path == "/api/data":
                with lock:
                    try:
                        data = audit_data(read_json(state), proposal_path is not None)
                    except (OSError, ValueError, KeyError, TypeError):
                        self.json(503, {"error": "Workspace artifacts unavailable"})
                        return
                self.json(200, data)
            else:
                self.send_error(404)

        def do_POST(self):
            if not self.trusted_host() or self.headers.get("Origin") != f'http://{self.headers["Host"]}':
                self.json(403, {"error": "Only this local Memory page can edit the workspace"})
                return
            if self.path != "/api/edit":
                self.send_error(404)
                return
            if proposal_path is None:
                self.json(409, {"error": "Restart Memory with --input pointing to the original proposal JSON"})
                return
            try:
                length = int(self.headers.get("Content-Length", "0"))
                if not 0 < length <= 16000 or self.headers.get_content_type() != "application/json":
                    raise ValueError
                payload = json.loads(self.rfile.read(length))
                if not isinstance(payload, dict):
                    raise ValueError
            except (ValueError, OverflowError):
                self.json(400, {"error": "Expected a JSON edit of at most 16000 bytes"})
                return
            with lock:
                try:
                    view = read_json(state)
                    if payload.get("revision") != evidence_hash(dumps(view)):
                        self.json(409, {"error": "Workspace changed. Reload and review the latest facts."})
                        return
                    data = read_json(proposal_path)
                    forgotten = read_json(tombstones) if tombstones.exists() else ()
                    options = {"as_of": date.fromisoformat(view["as_of"]), "allowed": allowed, "forgotten": forgotten}
                    previous = build(data, **options)
                    if any(previous[key] != view.get(key, previous[key]) for key in previous):
                        self.json(409, {"error": "Input or allowed tags do not match the built snapshot. "
                                                 "Rebuild with the intended input and reopen Memory."})
                        return
                    source_id = edit_proposal(data, previous, payload)
                    if source_id is not None:
                        text = data["sources"][-1]["text"]
                        if source_id in forgotten or fingerprint(text) in forgotten:
                            self.json(409, {"error": "This owner evidence was previously forgotten"})
                            return
                    updated = build(data, **options)
                    atomic_write(proposal_path, dumps(data))
                    record(workspace, data, previous, updated, forgotten, explicit=(payload["action"], source_id))
                    write_view(workspace, updated, purge_archives=payload["action"] == "forget")
                except (KeyError, TypeError, OSError):
                    self.json(503, {"error": "Could not update the workspace"})
                    return
                except ValueError as error:
                    self.json(400, {"error": str(error)})
                    return
            self.json(200, audit_data(updated, True))

    server = ThreadingHTTPServer(("127.0.0.1", port), Handler)
    return server
