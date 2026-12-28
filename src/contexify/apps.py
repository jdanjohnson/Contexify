"""Local, read-only Morning Brief for a built workspace."""

from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from importlib.resources import files
import re
from urllib.parse import urlsplit

from .workspace import active_claims, dumps, read_json


def web_link(link):
    if not link or not link.startswith(("https://", "http://")):
        return False
    try:
        url = urlsplit(link)
        return bool(url.hostname) and url.username is None
    except ValueError:
        return False


def brief_data(view):
    people = {row["person"]: row for row in view["relationships"]}
    overrides = view.get("overrides", {})
    cards = {}
    for row in active_claims(view):
        person = row["subject"]
        relation = people.get(person, {})
        if (row["kind"] not in {"request", "commitment", "followup"}
                or row.get("status") in {"completed", "cancelled"}
                or overrides.get(person, {}).get("hidden")
                or relation.get("owner", {}).get("hidden")):
            continue
        card = cards.setdefault(person, {
            "person": person, "strength": relation.get("strength"),
            "last_touch": relation.get("last_touch"), "items": [],
        })
        item = {key: row[key] for key in ("field", "value", "kind", "state", "sources")}
        card["items"].append(item)
    for person, relation in people.items():
        if relation.get("followup_due") and not overrides.get(person, {}).get("hidden"):
            card = cards.setdefault(person, {"person": person, "strength": relation["strength"],
                                            "last_touch": relation["last_touch"], "items": []})
            card["cadence_days"] = relation["owner"]["cadence_days"]
    for person, card in cards.items():
        owner = overrides.get(person, {})
        role = owner.get("ptype", owner.get("relationship_type"))
        if role:
            card["relationship_type"] = role
    for card in cards.values():
        dates = [
            day for item in card["items"]
            if item["state"] in {"confirmed", "supported"} and "deadline" in item["field"].casefold()
            for day in re.findall(r"\b\d{4}-\d{2}-\d{2}\b", item["value"])
        ]
        card["deadline"] = min(dates, default=None)
    ranked = sorted(cards.values(), key=lambda c: (c["deadline"] or "9999-12-31",
                                                    -(c["strength"] or 0), c["person"]))
    return {"as_of": view["as_of"], "cards": ranked}


def brief_server(workspace, port):
    state = workspace / "artifacts" / "memory.json"
    if not state.is_file():
        raise ValueError("build the workspace or run contexify demo first")
    assets = files("contexify").joinpath("memory_ui")
    pages = {"/": ("brief.html", "text/html"), "/theme.css": ("theme.css", "text/css"),
             "/brief.js": ("brief.js", "text/javascript")}

    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):
            if self.headers.get("Host") not in {f"127.0.0.1:{self.server.server_port}",
                                                f"localhost:{self.server.server_port}"}:
                self.send_error(403)
                return
            if self.path in pages:
                name, mime = pages[self.path]
                self.respond(mime, assets.joinpath(name).read_text(encoding="utf-8"))
            elif self.path == "/api/data":
                try:
                    body = dumps(brief_data(read_json(state)))
                except (ValueError, KeyError, OSError):
                    self.send_error(503, "Workspace artifacts unavailable")
                    return
                self.respond("application/json", body)
            else:
                self.send_error(404)

        def respond(self, mime, body):
            contents = body.encode()
            self.send_response(200)
            self.send_header("Content-Type", mime + "; charset=utf-8")
            self.send_header("Content-Length", str(len(contents)))
            self.send_header("Cache-Control", "no-store")
            self.send_header("X-Content-Type-Options", "nosniff")
            self.send_header("Content-Security-Policy",
                             "default-src 'none'; script-src 'self'; connect-src 'self'; "
                             "style-src 'self'; frame-ancestors 'none'")
            self.end_headers()
            self.wfile.write(contents)

    return ThreadingHTTPServer(("127.0.0.1", port), Handler)
