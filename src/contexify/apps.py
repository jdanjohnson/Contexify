"""Local, read-only example apps for a built workspace."""

from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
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


def app_data(view, app):
    people = {row["person"]: row for row in view["relationships"]}
    overrides = view.get("overrides", {})
    links = view.get("source_links", {})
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
        if app == "chase":
            item["source_links"] = {ref: links[ref] for ref in item["sources"] if web_link(links.get(ref))}
        card["items"].append(item)
    for person, card in cards.items():
        dates = [
            day for item in card["items"]
            if item["state"] in {"confirmed", "supported"} and "deadline" in item["field"].casefold()
            for day in re.findall(r"\b\d{4}-\d{2}-\d{2}\b", item["value"])
        ]
        card["deadline"] = min(dates, default=None)
        if app == "chase":
            first_name = person.split()[0]
            card["draft"] = f"Hi {first_name}, thanks for connecting. I'd like to follow up on our next steps."
    ranked = sorted(cards.values(), key=lambda c: (c["deadline"] or "9999-12-31",
                                                    -(c["strength"] or 0), c["person"]))
    return {"as_of": view["as_of"], "cards": ranked}


def app_server(workspace, app, port):
    title = {"chase": "Chase", "morning-brief": "Morning Brief"}[app]
    state = workspace / "artifacts" / "memory.json"
    if not state.is_file():
        raise ValueError("build the workspace or run contexify demo first")

    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):
            if self.headers.get("Host") not in {f"127.0.0.1:{self.server.server_port}",
                                                f"localhost:{self.server.server_port}"}:
                self.send_error(403)
                return
            if self.path == "/":
                self.respond("text/html", HTML.replace("APP_TITLE", title))
            elif self.path == "/app.js":
                self.respond("text/javascript", SCRIPT)
            elif self.path == "/api/data":
                try:
                    body = dumps(app_data(read_json(state), app))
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
                             "style-src 'unsafe-inline'; frame-ancestors 'none'")
            self.end_headers()
            self.wfile.write(contents)

    return ThreadingHTTPServer(("127.0.0.1", port), Handler)


HTML = """<!doctype html>
<html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width">
<title>APP_TITLE</title>
<style>
body{max-width:44rem;margin:3rem auto;padding:0 1rem;font:1rem/1.55 system-ui;color:#202a2a;background:#f6f5f0}
article{background:white;padding:1rem 1.5rem;border:1px solid #ddd;border-radius:.7rem;margin:1rem 0;min-width:0;overflow-wrap:anywhere}
button{font:inherit;padding:.35rem .8rem} small{display:block;overflow-wrap:anywhere}
</style>
<h1 id="title">APP_TITLE</h1><p id="date"></p><main id="cards" aria-live="polite"></main>
<script src="/app.js" defer></script></html>
"""

SCRIPT = """'use strict';
const board = document.querySelector('#cards');
const brief = document.querySelector('#title').textContent === 'Morning Brief';
function add(parent, tag, text) {
  const node = document.createElement(tag);
  node.textContent = text;
  parent.append(node);
  return node;
}
fetch('/api/data').then(response => {
  if (!response.ok) throw Error('Workspace unavailable');
  return response.json();
}).then(({as_of, cards}) => {
  document.querySelector('#date').textContent = 'Workspace as of ' + as_of;
  function show(offset) {
    board.replaceChildren();
    const shown = brief ? cards.slice(offset, offset + 1) : cards;
    if (!shown.length) add(board, 'p', 'No more open follow-ups.');
    for (const card of shown) {
      const article = add(board, 'article', '');
      add(article, 'h2', card.person);
      if (card.strength !== null) add(article, 'p', 'Relationship strength: ' + card.strength + '/100');
      if (card.last_touch) add(article, 'p', 'Last contact: ' + card.last_touch);
      for (const item of card.items) {
        add(article, 'p', item.state + ' · ' + item.kind + ' · ' + item.field + ': ' + item.value);
        const sources = add(article, 'small', 'Sources: ');
        for (const [i, ref] of item.sources.entries()) {
          if (i) sources.append(', ');
          const link = Object.hasOwn(item.source_links || {}, ref) && item.source_links[ref];
          if (link) {
            const source = add(sources, 'a', ref);
            source.href = link;
            source.target = '_blank';
            source.rel = 'noopener noreferrer';
          } else {
            sources.append(ref);
          }
        }
      }
      if (card.draft) {
        const details = add(article, 'details', '');
        add(details, 'summary', 'Review draft (not sent)');
        add(details, 'p', card.draft);
      }
    }
    if (brief && shown.length) add(board, 'button', 'Next (leave task open)').onclick = () => show(offset + 1);
  }
  show(0);
}).catch(() => add(board, 'p', 'Could not load this workspace.'));
"""
