from contextlib import contextmanager, redirect_stderr, redirect_stdout
from datetime import date
from io import StringIO
from json import loads
from pathlib import Path
from shutil import which
from subprocess import TimeoutExpired, run
from tempfile import TemporaryDirectory
import unittest
from threading import Thread
from urllib.error import HTTPError
from urllib.request import Request, urlopen

from contexify.apps import brief_server
from contexify.cli import main
from contexify.workspace import atomic_write, dumps, rebuild


MAIL = """From: dana@example.invalid
To: owner@example.invalid
Date: Wed, 15 May 2030 09:00:00 -0400
Message-ID: <proposal@example.invalid>
Subject: Proposal
MIME-Version: 1.0
Content-Type: multipart/mixed; boundary=sep

--sep
Content-Type: text/plain

Please send the proposal.
--sep
Content-Type: text/plain
Content-Disposition: attachment; filename=secret.txt

ATTACHMENT
--sep--
"""

CALENDAR = r"""BEGIN:VCALENDAR
BEGIN:VEVENT
UID:call@example.invalid
DTSTART;TZID=America/New_York:20300515T090000
SUMMARY:Clie
 nt call
DESCRIPTION:Proposal\, two locations\nAgenda
RRULE:FREQ=WEEKLY
BEGIN:VALARM
DESCRIPTION:This is not the event description
END:VALARM
END:VEVENT
END:VCALENDAR
"""


class ReleaseTest(unittest.TestCase):
    def setUp(self):
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name)

    def cli(self, *args):
        output = StringIO()
        with redirect_stdout(output):
            main([str(arg) for arg in args])
        return loads(output.getvalue())

    def test_init_installs_assets_preserves_owner_files_and_rejects_file_target(self):
        workspace = self.root / "Memory"
        self.assertFalse(workspace.exists())
        self.assertEqual(self.cli("init", workspace)["workspace"], str(workspace))
        self.assertEqual(loads((workspace / "sources.json").read_text()), {"sources": [], "allowed_tags": []})
        self.assertEqual(list((workspace / "artifacts").iterdir()), [])
        self.assertEqual({path.name for path in (workspace / "skills").iterdir()}, {
            "backfill.md", "consolidate.md", "correct-forget.md", "export.md",
            "learn-from-meetings.md", "run.md", "weekly-synthesis.md",
        })
        self.assertIn("contexify build", (workspace / "skills/backfill.md").read_text())
        self.assertIn(".mbox", (workspace / "sources/gmail.md").read_text())
        (workspace / "sources.json").write_text("owner settings")
        self.cli("init", workspace)
        self.assertEqual((workspace / "sources.json").read_text(), "owner settings")
        target = self.root / "file"
        target.write_text("owner content")
        with redirect_stderr(StringIO()) as error, self.assertRaises(SystemExit) as exc:
            self.cli("init", target)
        self.assertEqual(exc.exception.code, 2)
        self.assertIn("File exists", error.getvalue())
        self.assertEqual(target.read_text(), "owner content")

    def test_dated_exports_separate_agents_and_reference_days(self):
        for name, slug in (("../Northside / Sales", "northside-sales"), ("Follow-up Bot", "follow-up-bot")):
            workspace = self.root / slug
            self.cli("init", "--agent", name, workspace)
            self.cli("init", workspace)
            self.assertEqual(loads((workspace / ".contexify" / "workspace.json").read_text()), {"agent": slug})
            for day in (date(2030, 5, 17), date(2030, 5, 18)):
                rebuild(workspace, {}, as_of=day)
                dated = workspace / "exports" / slug / day.isoformat() / "context.md"
                self.assertIn(f"Current as of {day}.", dated.read_text())
                self.assertEqual(dated.read_bytes(), (workspace / "exports" / "context.md").read_bytes())
            self.assertIn("Current as of 2030-05-17.",
                          (workspace / "exports" / slug / "2030-05-17" / "context.md").read_text())
        invalid = self.root / "invalid"
        with redirect_stderr(StringIO()) as error, self.assertRaises(SystemExit) as exc:
            self.cli("init", "--agent", "../..", invalid)
        self.assertEqual(exc.exception.code, 2)
        self.assertIn("agent name must contain", error.getvalue())
        self.assertFalse(invalid.exists())

    def test_narrowing_allowed_tags_invalidates_older_dated_exports(self):
        proposals = {
            "sources": [{"id": "internal", "text": "Fictional internal detail", "kind": "email",
                         "observed": "2030-05-17", "tags": ["internal"]}],
            "observations": [{"subject": "Dana", "field": "project", "value": "Fictional internal detail",
                              "source": "internal"}],
        }
        first = date(2030, 5, 17)
        second = date(2030, 5, 18)
        third = date(2030, 5, 19)
        packs = self.root / "exports" / "agent"
        rebuild(self.root, proposals, as_of=first, allowed=["internal"])
        rebuild(self.root, {}, as_of=second, allowed=["internal", "extra"])
        old = packs / first.isoformat() / "context.md"
        self.assertIn("Fictional internal detail", old.read_text())
        rebuild(self.root, {}, as_of=third, allowed=["extra"])
        self.assertFalse(old.exists())
        self.assertFalse((packs / second.isoformat() / "context.md").exists())
        latest = self.root / "exports" / "context.md"
        clean = packs / third.isoformat() / "context.md"
        self.assertEqual(latest.read_bytes(), clean.read_bytes())
        self.assertNotIn("Fictional internal detail", clean.read_text())

    def test_ingest_local_formats_dates_tags_and_attachment_filter(self):
        folder = self.root / "notes"
        folder.mkdir()
        (folder / "call.md").write_text("---\ndate: 2030-05-14\n---\nProposal note")
        (folder / "ignore.txt").write_text("not Markdown")
        eml = self.root / "proposal.eml"
        eml.write_text(MAIL)
        archive = self.root / "export.mbox"
        archive.write_text("From dana@example.invalid Wed May 15 13:00:00 2030\n" + MAIL)
        event = self.root / "calendar.ics"
        event.write_text(CALENDAR)
        target = self.root / "raw.json"
        self.assertEqual(self.cli("ingest", folder, archive, event, eml, "--tag", "private",
                                  "--output", target)["sources"], 3)
        result = target.read_text()
        rows = {row["kind"]: row for row in loads(result)["sources"]}
        self.assertEqual(rows["note"]["observed"], "2030-05-14T00:00:00+00:00")
        self.assertEqual(rows["email"]["observed"], "2030-05-15T13:00:00+00:00")
        self.assertIn("Please send the proposal.", rows["email"]["text"])
        self.assertNotIn("ATTACHMENT", result)
        self.assertNotIn("not Markdown", result)
        self.assertIn("SUMMARY: Client call", rows["calendar"]["text"])
        self.assertIn("DESCRIPTION: Proposal, two locations\nAgenda", rows["calendar"]["text"])
        self.assertIn("RRULE: FREQ=WEEKLY", rows["calendar"]["text"])
        self.assertNotIn("not the event description", result)
        self.assertEqual(rows["calendar"]["observed"], "2030-05-15T13:00:00+00:00")
        self.assertTrue(all(row["tags"] == ["private"] for row in rows.values()))
        self.cli("ingest", eml, event, archive, folder, "--tag", "private", "--output", target)
        self.assertEqual(target.read_text(), result)

    def test_ingest_rejects_undated_markdown_without_replacing_previous_output(self):
        note, target = self.root / "call.md", self.root / "raw.json"
        note.write_text("Proposal note")
        target.write_text("previous contents")
        with redirect_stderr(StringIO()) as error, self.assertRaises(SystemExit) as exc:
            self.cli("ingest", note, "--output", target)
        self.assertEqual(exc.exception.code, 2)
        self.assertIn("missing date; supply --observed", error.getvalue())
        self.assertEqual(target.read_text(), "previous contents")
        self.cli("ingest", note, "--observed", "2030-05-01", "--output", target)
        self.assertEqual(loads(target.read_text())["sources"][0]["observed"], "2030-05-01T00:00:00+00:00")

    def test_ingest_errors_report_the_bad_record_and_leave_no_partial_output(self):
        primary = self.root / "first.eml"
        primary.write_text(MAIL)
        target = self.root / "raw.json"
        for name, contents, message in (
            ("changed.eml", MAIL.replace("send the proposal", "call instead"), "conflicting records"),
            ("malformed.eml", MAIL.replace("Wed, 15 May 2030 09:00:00 -0400", "tomorrow"), "invalid email Date"),
            ("bad.ics", "BEGIN:VCALENDAR\nBEGIN:VEVENT\nEND:VCALENDAR\n", "unterminated VEVENT"),
            ("missing.eml", None, "No such file or directory"),
        ):
            with self.subTest(name=name):
                path = self.root / name
                if contents is not None:
                    path.write_text(contents)
                with redirect_stderr(StringIO()) as error, self.assertRaises(SystemExit) as exc:
                    self.cli("ingest", primary, path, "--output", target)
                self.assertEqual(exc.exception.code, 2)
                self.assertIn(name, error.getvalue())
                self.assertIn(message, error.getvalue())
                self.assertFalse(target.exists())

    def test_demo_replays_commitment_states_and_refuses_overwrite(self):
        workspace = self.root / "demo"
        output = self.cli("demo", workspace)
        self.assertEqual([(r["state"], r["deadline"]) for r in output["stages"]],
                         [("guess", "2030-05-17"), ("supported", "2030-05-17"), ("confirmed", "2030-05-20")])
        pack = Path(output["pack"]).read_text()
        self.assertIn("2030-05-20 (Monday)", output["recall"])
        self.assertIn("Two locations", pack)
        self.assertNotIn("2030-05-17 (Friday)", pack)
        with redirect_stderr(StringIO()) as error, self.assertRaises(SystemExit):
            self.cli("demo", workspace)
        self.assertIn("choose a fresh workspace for the demo", error.getvalue())
        self.assertEqual(Path(output["pack"]).read_text(), pack)
        existing = self.root / "existing"
        existing.mkdir()
        owner_file = existing / "owner.md"
        owner_file.write_text("owner content")
        with redirect_stderr(StringIO()) as error, self.assertRaises(SystemExit):
            self.cli("demo", existing)
        self.assertIn("choose a fresh workspace", error.getvalue())
        self.assertEqual(list(existing.iterdir()), [owner_file])
        self.assertEqual(owner_file.read_text(), "owner content")

    def test_morning_brief_serves_current_cards_and_never_accepts_writes(self):
        workspace = self.root / "demo"
        self.cli("demo", workspace)
        state = workspace / "artifacts" / "memory.json"
        original = state.read_bytes()
        with self.live_app(workspace) as base:
            with urlopen(base + "/", timeout=3) as response:
                self.assertIn(b'"/theme.css"', response.read())
            with urlopen(base + "/theme.css", timeout=3) as response:
                self.assertIn(b"prefers-color-scheme: light", response.read())
            url = base + "/api/data"
            with urlopen(url, timeout=3) as response:
                card, = loads(response.read())["cards"]
            self.assertEqual(card["person"], "Dana (Northside Dental)")
            self.assertEqual(card["deadline"], "2030-05-20")
            self.assertEqual({r["value"] for r in card["items"]}, {"2030-05-20", "Two locations"})
            self.assertNotIn("draft", card)
            with self.assertRaises(HTTPError) as blocked:
                urlopen(Request(url, headers={"Host": "foreign.example.invalid"}), timeout=3)
            self.assertEqual(blocked.exception.code, 403)
            with self.assertRaises(HTTPError) as blocked:
                urlopen(Request(url, method="POST"), timeout=3)
            self.assertEqual(blocked.exception.code, 501)
        self.assertEqual(state.read_bytes(), original)

    @contextmanager
    def live_app(self, workspace, wrap=lambda handler: handler):
        with brief_server(workspace, 0) as server:
            server.RequestHandlerClass = wrap(server.RequestHandlerClass)
            thread = Thread(target=server.serve_forever)
            thread.start()
            try:
                yield f"http://127.0.0.1:{server.server_port}"
            finally:
                server.shutdown()
                thread.join()

    def test_overrides_hide_contacts_without_touches_and_keep_visible_followups(self):
        proposals = {
            "sources": [
                {"id": "owner", "text": "Follow up on both proposals.", "kind": "owner",
                 "observed": "2030-05-17", "link": "https://example.invalid/owner-note"},
                {"id": "unsafe", "text": "Another follow-up.", "kind": "owner",
                 "observed": "2030-05-17", "link": "javascript:alert(1)"},
            ],
            "observations": [
                {"subject": person, "field": "proposal", "value": "Review", "kind": "followup",
                 "source": source, "direct": True}
                for person, source in (("Hidden", "owner"), ("Visible", "owner"), ("Other", "unsafe"))
            ],
            "overrides": {"hidden": {"hidden": True, "cadence_days": 30},
                          "Visible": {"hidden": False, "cadence_days": 14}},
        }
        view = rebuild(self.root, proposals, as_of=date(2030, 5, 17))
        hidden, visible = view["relationships"]
        self.assertEqual([(r["person"], r["count"], r["last_touch"]) for r in (hidden, visible)],
                         [("Hidden", 0, None), ("Visible", 0, None)])
        self.assertEqual(hidden["owner"], {"hidden": True, "cadence_days": 30})
        self.assertEqual(visible["owner"], {"hidden": False, "cadence_days": 14})
        self.assertIn("Hidden", {row["subject"] for row in view["claims"]})

        # Exercise the direct app filter even when the relationship row isn't present.
        view["relationships"] = [visible]
        state = self.root / "artifacts" / "memory.json"
        atomic_write(state, dumps(view))
        original = state.read_bytes()
        with self.live_app(self.root) as url, urlopen(url + "/api/data", timeout=3) as response:
            other, shown = loads(response.read())["cards"]
            self.assertEqual((other["person"], shown["person"]), ("Other", "Visible"))
            self.assertIsNone(shown["last_touch"])
            self.assertNotIn("source_links", shown["items"][0])
        self.assertEqual(state.read_bytes(), original)

    @unittest.skipUnless(which("google-chrome") or which("chromium"), "Chrome or Chromium required")
    def test_brief_wraps_long_contact_and_next_leaves_followup_open(self):
        name = "W" * 184
        rebuild(self.root, {
            "sources": [{"id": "owner", "text": "Review the proposal.", "kind": "owner",
                         "observed": "2030-05-17", "link": "https://example.invalid/proposal"}],
            "observations": [{"subject": name, "field": "proposal", "value": "Review",
                              "kind": "followup", "source": "owner", "direct": True}],
        }, as_of=date(2030, 5, 17))

        state = self.root / "artifacts" / "memory.json"
        original = state.read_bytes()

        def harness(handler):
            class LayoutCheck(handler):
                def send_header(self, keyword, value):
                    if self.path == "/" and keyword == "Content-Security-Policy":
                        value = value.removesuffix("; frame-ancestors 'none'")
                    super().send_header(keyword, value)

                def do_GET(self):
                    if self.path == "/layout-check":
                        html = """<!doctype html><meta charset="utf-8">
<iframe width="320" height="800" src="/"></iframe><output>waiting</output>
<script>
const timer = setInterval(() => {
  const doc = document.querySelector('iframe').contentDocument;
  const title = doc.querySelector('article h2');
  if (!title) return;
  clearInterval(timer);
  const card = title.closest('article');
  const page = doc.documentElement;
  const result = {
    name: title.textContent,
    fits: [title, card, page].every(node => node.scrollWidth <= node.clientWidth),
    link: card.querySelector('small a')?.href ?? null
  };
  card.querySelector('button').click();
  result.advanced = doc.querySelector('#cards').textContent;
  document.querySelector('output').textContent = JSON.stringify(result);
}, 20);
</script>"""
                        self.send_response(200)
                        self.send_header("Content-Type", "text/html; charset=utf-8")
                        self.end_headers()
                        self.wfile.write(html.encode())
                    else:
                        super().do_GET()

            return LayoutCheck

        chrome = which("google-chrome") or which("chromium")
        with self.live_app(self.root, harness) as url:
            for attempt in range(2):
                try:
                    result = run([chrome, "--headless", "--no-sandbox", "--disable-dev-shm-usage",
                                  "--disable-background-networking", "--dump-dom", "--virtual-time-budget=5000",
                                  f"--user-data-dir={self.root / f'chrome-{attempt}'}", url + "/layout-check"],
                                 text=True, capture_output=True, check=True, timeout=60)
                    break
                except TimeoutExpired:
                    if attempt == 1:
                        raise
            output = result.stdout.split("<output>", 1)[1].split("</output>", 1)[0]
            self.assertNotEqual(output, "waiting", result.stderr[-2000:])
            self.assertEqual(loads(output), {
                "name": name, "fits": True, "link": None, "advanced": "No more open follow-ups.",
            })
        self.assertEqual(state.read_bytes(), original)
