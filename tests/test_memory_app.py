from contextlib import contextmanager
from datetime import date
from json import loads
from pathlib import Path
from shutil import which
from subprocess import TimeoutExpired, run
from tempfile import TemporaryDirectory
from threading import Thread
import unittest
from urllib.error import HTTPError
from urllib.request import Request, urlopen

from contexify.apps import brief_data
from contexify.demo import demo
from contexify.memory import Source
from contexify.memory_app import memory_server
from contexify.workspace import atomic_write, dumps, raw_evidence_documents, read_json, rebuild


TODAY = date(2030, 5, 17)


class MemoryAppTest(unittest.TestCase):
    def setUp(self):
        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.workspace = Path(folder.name)
        self.input = self.workspace / "inputs" / "proposals.json"
        self.pack = self.workspace / "exports" / "context.md"

    @contextmanager
    def server(self, proposal_path=None, harness=None):
        with memory_server(self.workspace, 0, proposal_path) as server:
            if harness is not None:
                server.RequestHandlerClass = harness(server.RequestHandlerClass)
            thread = Thread(target=server.serve_forever)
            thread.start()
            try:
                yield f"http://127.0.0.1:{server.server_port}"
            finally:
                server.shutdown()
                thread.join()

    def get(self, url, path="/api/data"):
        with urlopen(url + path, timeout=3) as response:
            return response.read().decode()

    def post(self, url, snapshot, action, *, origin=None, **details):
        request = Request(url + "/api/edit",
                          data=dumps({"action": action, "revision": snapshot["revision"], **details}).encode(),
                          headers={"Content-Type": "application/json", "Origin": origin or url})
        with urlopen(request, timeout=3) as response:
            return loads(response.read())

    def fact(self, snapshot, field):
        return next(row for row in snapshot["facts"] if row["field"] == field)

    def relationship_browser(self, scenario):
        chrome = which("google-chrome") or which("chromium")
        if not chrome:
            self.skipTest("Chrome or Chromium required")

        def harness(handler):
            class BrowserScenario(handler):
                def send_header(self, keyword, value):
                    if self.path == "/" and keyword == "Content-Security-Policy":
                        value = value.replace("frame-ancestors 'none'", "frame-ancestors 'self'")
                    super().send_header(keyword, value)

                def do_GET(self):
                    if self.path == "/relationship-check":
                        html = """<!doctype html><meta charset="utf-8">
<iframe src="/"></iframe><output>waiting</output>
<script>
const output = document.querySelector('output');
const wait = async condition => {
  for (let i = 0; i < 100; i++) {
    if (condition()) return;
    await new Promise(resolve => setTimeout(resolve, 25));
  }
  throw new Error('UI did not reach expected state');
};
(async () => {
  const frame = document.querySelector('iframe');
  await wait(() => frame.contentDocument.querySelector('#relationship-settings')?.hidden === false);
  const doc = frame.contentDocument;
  const settings = doc.querySelector('#relationship-settings');
  const overrides = doc.querySelector('#relationship-form');
  const identity = doc.querySelector('#identity-form');
  const changes = doc.querySelector('#notice');
  const choose = async name => {
    if (!settings.open) {
      const opened = new Promise(resolve => settings.addEventListener('toggle', resolve, {once: true}));
      settings.querySelector('summary').click();
      await opened;
    }
    overrides.elements.person.value = name;
    overrides.elements.person.dispatchEvent(new Event('change'));
  };
  const distinguish = async action => {
    identity.elements.person.value = 'D. Lane';
    identity.elements.other.value = 'Dana Lane';
    identity.requestSubmit(identity.querySelector('button[value="' + action + '"]'));
    await wait(() => changes.textContent ===
      (action === 'merge' ? 'People merged.' : 'People kept separate.'));
  };
  const result = await (async () => {
""" + scenario + """
  })();
  output.textContent = JSON.stringify(result);
})().catch(error => { output.textContent = JSON.stringify({error: error.message}); });
</script>"""
                        self.send_response(200)
                        self.send_header("Content-Type", "text/html; charset=utf-8")
                        self.end_headers()
                        self.wfile.write(html.encode())
                    else:
                        super().do_GET()

            return BrowserScenario

        with self.server(harness=harness) as url:
            for attempt in range(2):
                try:
                    result = run([chrome, "--headless", "--no-sandbox", "--disable-dev-shm-usage",
                                  "--disable-background-networking", "--dump-dom", "--virtual-time-budget=5000",
                                  f"--user-data-dir={self.workspace / f'chrome-{attempt}'}",
                                  url + "/relationship-check"],
                                 text=True, capture_output=True, check=True, timeout=60)
                    break
                except TimeoutExpired:
                    if attempt == 1:
                        raise
        output = result.stdout.split("<output>", 1)[1].split("</output>", 1)[0]
        self.assertNotEqual(output, "waiting", result.stderr[-2000:])
        return loads(output)

    def fixture(self):
        data = {
            "sources": [
                {"id": "check-in", "text": "Dana likes tea, and Dana will check the draft.", "kind": "email",
                 "observed": "2030-05-14", "link": "https://example.invalid/check-in"},
                {"id": "copy", "text": "Forwarded: Dana likes tea.", "kind": "email",
                 "observed": "2030-05-15", "copy_of": "check-in"},
                {"id": "meeting", "text": "D. Lane works with three teams.", "kind": "meeting",
                 "observed": "2030-05-15"},
                {"id": "private", "text": "Do not expose this record.", "kind": "note",
                 "observed": "2030-05-16", "tags": ["private"]},
            ],
            "observations": [
                {"subject": "Dana Lane", "field": "drink", "value": "Tea", "source": "check-in", "direct": True},
                {"subject": "Dana Lane", "field": "next step", "value": "Check the draft", "source": "check-in",
                 "kind": "commitment", "direct": True, "status": "open"},
                {"subject": "D. Lane", "field": "work", "value": "Three teams", "source": "meeting"},
                {"subject": "Dana Lane", "field": "private", "value": "Private", "source": "private"},
            ],
        }
        atomic_write(self.input, dumps(data))
        rebuild(self.workspace, data, as_of=TODAY)
        return data

    def test_reads_demo_and_confirms_then_corrects_with_owner_evidence(self):
        demo(self.workspace)
        self.input = self.workspace / "inputs" / "demo.json"
        with self.server() as url:
            self.assertIn("What Contexify remembers", self.get(url, "/"))
            self.assertIn('fetch("/api/edit"', self.get(url, "/memory.js"))
            state = loads(self.get(url))
            preference = self.fact(state, "scheduling preference")
            self.assertEqual((preference["state"], preference["sources"]), ("guess", ["call"]))
            self.assertEqual(self.fact(state, "proposal deadline")["value"], "2030-05-20")
            confirmed = self.post(url, state, "confirm", id=preference["id"])
            self.assertEqual(self.fact(confirmed, "scheduling preference")["state"], "confirmed")
            self.assertIn("owner-confirmed", (self.workspace / "artifacts" / "profile.md").read_text())

            with self.assertRaises(HTTPError) as stale:
                self.post(url, state, "correct", id=preference["id"], value="Stale value")
            self.assertEqual(stale.exception.code, 409)
            current = self.fact(confirmed, "scheduling preference")
            original = self.input.read_bytes()
            with self.assertRaises(HTTPError) as empty:
                self.post(url, confirmed, "correct", id=current["id"], value=" ")
            self.assertEqual(empty.exception.code, 400)
            self.assertEqual(self.input.read_bytes(), original)

            corrected = self.post(url, confirmed, "correct", id=current["id"], value="Prefers afternoon calls")
            fact = self.fact(corrected, "scheduling preference")
            self.assertEqual((fact["state"], fact["value"]), ("confirmed", "Prefers afternoon calls"))
        data = read_json(self.input)
        self.assertEqual([(s["id"], s["kind"]) for s in data["sources"][-1:]],
                         [(fact["sources"][0], "owner")])
        rebuild(self.workspace, data, as_of=TODAY)
        self.assertIn("Prefers afternoon calls", self.pack.read_text())
        self.assertNotIn("May prefer morning client calls", self.pack.read_text())

    def test_forget_persists_without_deleting_other_claims_or_originals(self):
        before = self.fixture()
        with self.server() as url:
            state = loads(self.get(url))
            drink = self.fact(state, "drink")
            self.assertEqual(drink["source_links"], {"check-in": "https://example.invalid/check-in"})
            self.assertNotIn("Private", dumps(state))
            updated = self.post(url, state, "forget", id=drink["id"])
            self.assertEqual({r["field"] for r in updated["facts"]}, {"next step", "work"})
        data = read_json(self.input)
        self.assertEqual(data["sources"], before["sources"])
        self.assertEqual(data["forgotten_fields"], [["Dana Lane", "drink"]])
        view = rebuild(self.workspace, data, as_of=TODAY)
        self.assertEqual([doc.id for doc in raw_evidence_documents(view, [Source(**s) for s in data["sources"]])],
                         ["source:meeting"])
        self.assertIn("Check the draft", self.pack.read_text())
        self.assertNotIn("Tea", self.pack.read_text())

    def test_merge_and_split_people_rematerialize_both_dossiers(self):
        self.fixture()
        with self.server() as url:
            state = loads(self.get(url))
            self.assertEqual(state["people"], ["D. Lane", "Dana Lane"])
            merged = self.post(url, state, "merge", person="D. Lane", other="Dana Lane")
            self.assertEqual(merged["people"], ["Dana Lane"])
            self.assertEqual(self.fact(merged, "work")["subject"], "Dana Lane")
            self.assertNotIn("D. Lane", self.pack.read_text())
            forgotten = self.post(url, merged, "forget", id=self.fact(merged, "work")["id"])
            split = self.post(url, forgotten, "split", person="D. Lane", other="Dana Lane")
            self.assertEqual(split["people"], ["D. Lane", "Dana Lane"])
            self.assertEqual(self.fact(split, "different people")["subject"], "D. Lane")
            self.assertNotIn("work", {row["field"] for row in split["facts"]})
        data = read_json(self.input)
        self.assertEqual([row["field"] for row in data["observations"][-2:]], ["same person", "different people"])
        rebuild(self.workspace, data, as_of=TODAY)
        self.assertIn("D. Lane · different people: Dana Lane", self.pack.read_text())
        self.assertNotIn("Three teams", self.pack.read_text())
        self.assertIn("## Dana Lane", (self.workspace / "artifacts" / "dossiers.md").read_text())

    def test_edit_rejects_cross_origin_and_wrong_input(self):
        self.fixture()
        pack = self.pack.read_bytes()
        original = self.input.read_bytes()
        with TemporaryDirectory() as folder:
            wrong = Path(folder) / "other.json"
            atomic_write(wrong, dumps({"sources": []}))
            with self.server(wrong) as url:
                snapshot = loads(self.get(url))
                fact = self.fact(snapshot, "drink")
                with self.assertRaises(HTTPError) as foreign:
                    self.post(url, snapshot, "forget", id=fact["id"], origin="https://example.invalid")
                self.assertEqual(foreign.exception.code, 403)
                with self.assertRaises(HTTPError) as mismatch:
                    self.post(url, snapshot, "forget", id=fact["id"])
                self.assertEqual(mismatch.exception.code, 409)
            self.assertEqual(read_json(wrong), {"sources": []})
        self.assertEqual(self.input.read_bytes(), original)
        self.assertEqual(self.pack.read_bytes(), pack)

    def test_override_cadence_on_boundary_persists_and_hides_without_touches(self):
        self.fixture()
        state_file = self.workspace / "artifacts" / "memory.json"
        fields = {"ptype": "Client", "cadence_days": 7, "contacted_at": "2030-05-10",
                  "tags": ["Northside", "Northside"], "hidden": False}
        with self.server() as url:
            state = loads(self.get(url))
            self.assertEqual(state["overrides"], {})
            original = self.input.read_bytes()
            for invalid in ({"cadence_days": True}, {"contacted_at": "2030-02-30"}, {"tags": [False]}):
                with self.assertRaises(HTTPError) as error:
                    self.post(url, state, "override", person="D. Lane", fields=invalid)
                self.assertEqual(error.exception.code, 400)
            with self.assertRaises(HTTPError) as error:
                self.post(url, state, "override", person="D. Lane", fields=fields, origin="https://example.invalid")
            self.assertEqual(error.exception.code, 403)
            self.assertEqual(self.input.read_bytes(), original)
            updated = self.post(url, state, "override", person="D. Lane", fields=fields)
            self.assertEqual(updated["overrides"]["D. Lane"], {**fields, "tags": ["Northside"]})
            relation = read_json(state_file)["relationships"][0]
            self.assertEqual((relation["count"], relation["days_since_touch"], relation["followup_due"]), (0, 7, True))
            card = next(row for row in brief_data(read_json(state_file))["cards"] if row["person"] == "D. Lane")
            self.assertEqual((card["items"], card["cadence_days"], card["relationship_type"]), ([], 7, "Client"))
            self.assertIn("Follow-up due: owner cadence is 7 days.", self.pack.read_text())
            self.assertIn("Owner relationship type: Client.", self.pack.read_text())
            dated = self.workspace / "exports" / "agent" / "2030-05-17" / "context.md"
            self.assertEqual(dated.read_bytes(), self.pack.read_bytes())
            with self.assertRaises(HTTPError) as stale:
                self.post(url, state, "override", person="D. Lane", fields={"hidden": True})
            self.assertEqual(stale.exception.code, 409)
            self.post(url, updated, "override", person="D. Lane", fields={"hidden": True})
        data = read_json(self.input)
        view = rebuild(self.workspace, data, as_of=TODAY)
        self.assertEqual(view["overrides"]["D. Lane"], {**fields, "tags": ["Northside"], "hidden": True})
        self.assertEqual([card["person"] for card in brief_data(view)["cards"]], ["Dana Lane"])
        self.assertNotIn("Current relationship status: D. Lane", self.pack.read_text())
        self.assertNotIn("Client", self.pack.read_text())
        data["overrides"]["D. Lane"].update(hidden=False, contacted_at="2030-05-11")
        view = rebuild(self.workspace, data, as_of=TODAY)
        self.assertFalse(view["relationships"][0]["followup_due"])

    def test_relationship_editor_refreshes_when_merge_replaces_selected_person(self):
        data = self.fixture()
        data["overrides"] = {"D. Lane": {"ptype": "Client"}, "Dana Lane": {"ptype": "Partner"}}
        atomic_write(self.input, dumps(data))
        rebuild(self.workspace, data, as_of=TODAY)
        result = self.relationship_browser("""
      await choose('D. Lane');
      const before = overrides.elements.ptype.value;
      await distinguish('merge');
      return {before, person: overrides.elements.person.value, role: overrides.elements.ptype.value};
""")
        self.assertEqual(result, {"before": "Client", "person": "Dana Lane", "role": "Partner"})
        self.assertEqual(read_json(self.input)["overrides"], data["overrides"])

    def test_relationship_editor_only_saves_changed_fields_on_merged_contact(self):
        data = self.fixture()
        data["overrides"] = {"D. Lane": {"ptype": "Client", "cadence_days": 7, "hidden": True,
                                       "tags": ["Northside"], "contacted_at": "2030-05-14"}}
        atomic_write(self.input, dumps(data))
        rebuild(self.workspace, data, as_of=TODAY)
        result = self.relationship_browser("""
      await distinguish('merge');
      await choose('Dana Lane');
      const fields = overrides.elements;
      const inherited = [fields.ptype.value, fields.cadence_days.value, fields.hidden.checked];
      fields.cadence_days.value = '';
      overrides.requestSubmit();
      await wait(() => changes.textContent === 'Relationship saved.');
      const cleared = fields.cadence_days.value;
      await distinguish('split');
      return {inherited, cleared, roleAfterSplit: fields.ptype.value};
""")
        self.assertEqual(result, {"inherited": ["Client", "7", True], "cleared": "", "roleAfterSplit": ""})
        self.assertEqual(read_json(self.input)["overrides"],
                         {**data["overrides"], "Dana Lane": {"cadence_days": None}})

    def test_fact_save_keeps_unsaved_relationship_changes(self):
        self.fixture()
        result = self.relationship_browser("""
      await choose('Dana Lane');
      const fields = overrides.elements;
      fields.ptype.value = 'Client';
      const fact = Array.from(doc.querySelectorAll('article')).find(row =>
        row.querySelector('.claim-field').textContent === 'drink');
      Array.from(fact.querySelectorAll('button')).find(button => button.textContent === 'Correct').click();
      fact.querySelector('textarea').value = 'Water';
      fact.querySelector('form').requestSubmit();
      await wait(() => changes.textContent === 'Correction saved.');
      return {person: fields.person.value, draft: fields.ptype.value};
""")
        self.assertEqual(result, {"person": "Dana Lane", "draft": "Client"})
        data = read_json(self.input)
        self.assertEqual(data["observations"][-1]["value"], "Water")
        self.assertNotIn("overrides", data)

    def test_relationship_save_displays_server_normalized_tags(self):
        data = self.fixture()
        data["overrides"] = {"Dana Lane": {"tags": ["Northside"]}}
        atomic_write(self.input, dumps(data))
        rebuild(self.workspace, data, as_of=TODAY)
        result = self.relationship_browser("""
      await choose('Dana Lane');
      const tags = overrides.elements.tags;
      const before = tags.value;
      tags.value = 'Northside, Northside';
      overrides.requestSubmit();
      await wait(() => changes.textContent === 'Relationship saved.');
      return {before, after: tags.value};
""")
        self.assertEqual(result, {"before": "Northside", "after": "Northside"})
        self.assertEqual(read_json(self.input)["overrides"], data["overrides"])

    def test_first_logged_decision_preserves_handwritten_corrections(self):
        self.fixture()
        readable = self.workspace / "corrections.md"
        original = "# Owner corrections\n\n- Handwritten decision.\n"
        readable.write_text(original)
        with self.server() as url:
            state = loads(self.get(url))
            state = self.post(url, state, "correct", id=self.fact(state, "drink")["id"], value="Water")
            first = readable.read_text()
            self.assertTrue(first.startswith(original))
            self.assertIn('"Tea" → "Water"', first)
            self.post(url, state, "forget", id=self.fact(state, "drink")["id"])
        updated = readable.read_text()
        self.assertTrue(updated.startswith(original))
        self.assertEqual(updated.count("Handwritten decision."), 1)
        self.assertNotIn("Water", updated)

    def test_forget_replaces_unmarked_generated_correction_history(self):
        self.fixture()
        readable = self.workspace / "corrections.md"
        with self.server() as url:
            state = loads(self.get(url))
            state = self.post(url, state, "correct", id=self.fact(state, "drink")["id"], value="Water")
            generated = readable.read_text()
            self.assertIn('"Tea" → "Water"', generated)
            legacy = generated[generated.index("# Owner corrections"):]
            readable.write_text(legacy)
            self.post(url, state, "forget", id=self.fact(state, "drink")["id"])
        updated = readable.read_text()
        self.assertNotIn("Tea", updated)
        self.assertNotIn("Water", updated)
        self.assertEqual(updated.count("# Owner corrections"), 1)
        self.assertIn("**forget**", updated)

    def test_corrections_append_and_forget_revokes_values_from_local_history(self):
        data = self.fixture()
        ledger = self.workspace / "corrections.jsonl"
        readable = self.workspace / "corrections.md"
        values = self.workspace / ".contexify" / "correction-values.json"
        rebuild(self.workspace, data, as_of=date(2030, 5, 18))
        archive = self.workspace / "exports" / "agent" / "2030-05-18" / "context.md"
        self.assertIn("Tea", archive.read_text())
        self.assertFalse(ledger.exists())
        with self.server() as url:
            current = loads(self.get(url))
            prefix = b""
            for action, args in (
                ("confirm", {"id": self.fact(current, "drink")["id"]}),
                ("correct", {"id": self.fact(current, "drink")["id"], "value": "Water"}),
                ("merge", {"person": "D. Lane", "other": "Dana Lane"}),
                ("split", {"person": "D. Lane", "other": "Dana Lane"}),
                ("override", {"person": "Dana Lane", "fields": {"ptype": "Client"}}),
            ):
                current = self.post(url, current, action, **args)
                updated = ledger.read_bytes()
                self.assertTrue(updated.startswith(prefix))
                self.assertEqual(loads(updated[len(prefix):])["action"], action)
                prefix = updated
            self.assertIn('"Tea" → "Water"', readable.read_text())
            self.assertIn('{"ptype": "Client"}', readable.read_text())
            self.post(url, current, "forget", id=self.fact(current, "drink")["id"])
        self.assertTrue(ledger.read_bytes().startswith(prefix))
        forget = loads(ledger.read_bytes()[len(prefix):])
        self.assertEqual((forget["action"], forget["target"], forget["source"]),
                         ("forget", {"subject": "Dana Lane", "field": "drink"}, "memory-audit"))
        self.assertTrue(forget["timestamp"].endswith("+00:00"))
        for path in (ledger, readable, values, self.pack):
            self.assertNotIn("Tea", path.read_text(), path.name)
            self.assertNotIn("Water", path.read_text(), path.name)
        self.assertFalse((self.workspace / "exports" / "agent" / "2030-05-17" / "context.md").exists())
        self.assertNotIn("Water", archive.read_text())
        unchanged = ledger.read_bytes()
        rebuild(self.workspace, read_json(self.input), as_of=date(2030, 5, 18))
        self.assertEqual(ledger.read_bytes(), unchanged)
