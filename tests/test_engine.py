from dataclasses import asdict, replace
from datetime import date
import importlib.util
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from contexify.memory import Observation, Source, Touch, materialize, relationships, visible_sources
from contexify.search import Document, Index, Lesson, chunks, match_lessons
from contexify.workspace import check_freshness, documents, rebuild


TODAY = date(2030, 5, 20)


class EngineTest(unittest.TestCase):
    def test_duplicate_flood_is_not_independent(self):
        base = Source("base", "Dana might want a new website", "2030-05-15", "meeting")
        copies = [Source(f"copy-{i}", f"Forward #{i}", "2030-05-16", "email", copy_of=base.id)
                  for i in range(10_000)]
        rows = [Observation("Dana", "website", "new website", row.id) for row in [base, *copies]]
        claim = materialize([base, *copies], rows, as_of=TODAY)[0]
        self.assertEqual(claim["state"], "guess")
        self.assertEqual(claim["last_seen"], "2030-05-15")

    def test_two_independent_items_support_a_fact(self):
        base = Source("base", "Dana might want a new website", "2030-05-15", "meeting")
        extra = Source("independent", "Independent confirmation", "2030-05-17", "email")
        rows = [Observation("Dana", "website", "new website", row.id) for row in (base, extra)]
        self.assertEqual(materialize([base, extra], rows, as_of=TODAY)[0]["state"], "supported")

    def test_conflict_and_owner_override_are_order_invariant(self):
        sources = [
            Source("email", "Proposal by Friday", "2030-05-15", "email"),
            Source("other", "Proposal by Tuesday", "2030-05-16", "email"),
            Source("owner", "Two locations, Monday", "2030-05-17", "owner"),
        ]
        obs = [Observation("Dana", "proposal", row.text, row.id, "request", direct=True)
               for row in sources]
        result = materialize(sources[:2], obs[:2], as_of=TODAY)
        self.assertEqual({row["state"] for row in result}, {"conflicted"})
        result = materialize(sources, obs, as_of=TODAY)
        self.assertEqual(materialize(reversed(sources), reversed(obs), as_of=TODAY), result)
        self.assertEqual([row["value"] for row in result if row["state"] == "confirmed"],
                         ["Two locations, Monday"])

    def test_current_exports_keep_request_type_and_correct_weekday(self):
        sources = [
            Source("meeting", "Maybe a proposal by Friday", "2030-05-13", "meeting"),
            Source("email", "Could you send a proposal by Friday?", "2030-05-14", "email"),
            Source("owner", "Monday instead", "2030-05-16", "owner"),
        ]
        subjects = ("Dana (Northside)", "Northside", "Dana (Northside)")
        obs = [Observation(subject, "implementation proposal deadline", value, source.id,
                           "request", direct=source.kind != "meeting")
               for source, subject, value in zip(sources, subjects,
                                                  ("2030-05-17", "2030-05-17", "2030-05-20"))]
        obs.append(Observation(subjects[-1], "implementation proposal scope", "two locations",
                               "owner", "request", direct=True))
        supported = materialize(sources[:2], [obs[0], replace(obs[1], subject=subjects[0])], as_of=TODAY)
        self.assertIn("supported · request", next(documents({"claims": supported, "relationships": []})).text)
        current = materialize(sources, obs, as_of=TODAY)
        docs = list(documents({"claims": current, "relationships": []}))
        self.assertEqual(len(docs), 1)
        self.assertIn("owner-confirmed · request", docs[0].text)
        self.assertIn("2030-05-20 (Monday)", docs[0].text)
        self.assertIn("two locations", docs[0].text)
        self.assertNotIn("2030-05-17", docs[0].text)
        ambiguous = obs + [Observation("Other (Northside)", "implementation proposal deadline",
                                       "2030-05-17", "email", "request", direct=True)]
        result = materialize(sources, ambiguous, as_of=TODAY)
        self.assertTrue(any(row["subject"] == "Northside" and row["state"] == "supported" for row in result))
        with TemporaryDirectory() as folder:
            path = Path(folder)
            rebuild(path, {"sources": list(map(asdict, sources)), "observations": list(map(asdict, obs))},
                    as_of=TODAY)
            pack = (path / "exports" / "context.md").read_text()
            self.assertIn("2030-05-20 (Monday)", pack)
            self.assertNotIn("2030-05-17", pack)

    def test_timestamp_expiry_is_normalized(self):
        sources = [Source("note", "Expired plan", "2030-05-10", "note")]
        obs = [Observation("Dana", "plan", "expired", "note", expires="2030-05-12T23:59:59Z")]
        claim = materialize(sources, obs, as_of=TODAY)[0]
        self.assertEqual((claim["state"], claim["expires"]), ("stale", "2030-05-12"))

    def test_stale_and_changed_evidence(self):
        source = {"id": "email", "text": "Friday workshop", "observed": "2030-05-15", "kind": "email"}
        obs = {"subject": "Dana", "field": "plan", "value": source["text"], "source": source["id"],
               "expires": "2030-05-17"}
        with TemporaryDirectory() as path:
            view = rebuild(Path(path), {"sources": [source], "observations": [obs]}, as_of=TODAY)
            self.assertFalse(list(documents(view)))
            changed = Source(**{**source, "text": "Friday Workshop"})
            self.assertEqual(check_freshness(view, [changed], as_of=TODAY), [
                {"subject": "Dana", "field": "plan", "changed_sources": ["email"], "expired": True}
            ])

    def test_private_copies_and_missing_roots_are_excluded(self):
        items = [
            Source("secret", "different external access code", "2030-05-15", "email", ("private",)),
            Source("copied", "different external access code", "2030-05-16", "email"),
            Source("forward", "Reformatted content", "2030-05-17", "email", copy_of="secret"),
            Source("orphan", "Unsupported source", "2030-05-18", "email", copy_of="absent"),
        ]
        self.assertEqual(visible_sources(items), ({}, {}))

    def test_forget_rewrites_generated_copies_and_survives_rebuild(self):
        source = {"id": "email", "text": "REMOVEME", "observed": "2030-05-15", "kind": "email"}
        obs = {"subject": "Dana", "field": "plan", "value": source["text"], "source": source["id"]}
        with TemporaryDirectory() as path:
            workspace = Path(path)
            data = {"sources": [source], "observations": [obs]}
            first = rebuild(workspace, data, as_of=TODAY)
            self.assertIn("REMOVEME", (workspace / "exports/context.md").read_text())
            self.assertTrue(list(documents(first)))
            view = rebuild(workspace, data, as_of=TODAY, forget="email")
            self.assertEqual(view, rebuild(workspace, data, as_of=TODAY))
            self.assertFalse(list(documents(view)))
            for file in workspace.rglob("*"):
                if file.is_file():
                    self.assertNotIn("REMOVEME", file.read_text())

    def test_relationship_dedup_attendee_boundary_and_override(self):
        sources = [
            Source("a", "First email", "2030-05-17T08:03:01Z", "email"),
            Source("b", "Same subject in the same minute", "2030-05-17T08:03:22Z", "email"),
            Source("c", "Allowed event", "2030-05-18", "calendar"),
            Source("d", "Large event", "2030-05-19", "calendar"),
        ]
        list_of_touches = [
            Touch("Dana", "a", "Proposal", "email", "out"),
            Touch("Dana", "b", "proposal", "email", "in"),
            Touch("Dana", "c", "Workshop", "calendar", "meeting", 25, ("Alex",)),
            Touch("Dana", "d", "Conference", "calendar", "meeting", 26),
        ]
        overrides = {"Dana": {"hidden": True, "cadence_days": 30}}
        result = relationships(sources, list_of_touches, as_of=TODAY, overrides=overrides)
        self.assertEqual(result, relationships(reversed(sources), reversed(list_of_touches),
                                              as_of=TODAY, overrides=overrides))
        self.assertEqual(result[0]["count"], 2)
        self.assertEqual(result[0]["last_touch"], "2030-05-18")
        self.assertEqual(result[0]["co_attendees"], ["Alex"])
        self.assertEqual(result[0]["owner"], overrides["Dana"])

    def test_overlapping_chunks_and_keyword_query(self):
        result = list(chunks("abcdefgh", size=4, overlap=2))
        self.assertEqual(result, ["abcd", "cdef", "efgh"])
        with Index([Document("d1", "Dana confirmed a proposal"), Document("d2", "Erin and Ana")]) as index:
            self.assertEqual({doc.id for doc, _ in index.query('Dana "AND" ?')}, {"d1", "d2"})
            self.assertEqual(index.query(""), [])

    @unittest.skipUnless(importlib.util.find_spec("numpy"), "search dependencies not installed")
    def test_vector_ranking_and_approved_lesson(self):
        class Stub:
            def encode(self, texts):
                return [[1, 0] if "proposal" in text else [0, 1] for text in texts]

        with Index([Document("d1", "Dana confirmed a proposal"), Document("d2", "Erin and Ana")],
                   Stub()) as index:
            self.assertEqual(index.query("proposal", mode="hybrid")[0][0].id, "d1")
            self.assertEqual(index.query("proposal", mode="vector")[0][0].id, "d1")
        with Index([], Stub()) as index:
            index.add([Document("d2", "Erin and Ana")])
            index.add([Document("d1", "Dana confirmed a proposal")])
            for mode in ("keyword", "vector", "hybrid"):
                self.assertEqual(index.query("proposal", mode=mode)[0][0].id, "d1")
        self.assertEqual([row.id for row, _ in match_lessons("proposal", [
            Lesson("yes", "Discuss this", ("proposal",), True),
            Lesson("no", "proposal", approved=False),
            Lesson("mismatch", "apple", approved=True),
        ], Stub())], ["yes"])
