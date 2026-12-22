from contextlib import contextmanager
from datetime import date
from json import loads
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Thread
import unittest
from urllib.error import HTTPError
from urllib.request import Request, urlopen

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
    def server(self, proposal_path=None):
        with memory_server(self.workspace, 0, proposal_path) as server:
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
