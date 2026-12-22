import unittest

from benchmarks.fixture import generate, tasks
from benchmarks.run import bounded_context, evaluation, retr_score, usable
from contexify.search import Document


class BenchmarkTest(unittest.TestCase):
    def test_generator_seed_size_and_privacy_scope(self):
        sources = generate(1000)
        self.assertEqual(len(sources), 1000)
        self.assertEqual(sources, generate(1000))
        self.assertNotEqual(sources, generate(1000, seed=7))
        visible = {row["id"] for row in usable(sources)}
        self.assertNotIn("hidden", visible)
        self.assertNotIn("hidden-forward", visible)
        self.assertTrue(all(set(task["sources"]) <= visible for task in tasks()))

    def test_bounded_context_tracks_citable_documents(self):
        docs = [Document("long", "Å" * 100, ("gold",)), Document("short", "OK", ("other",))]
        text, included = bounded_context(docs, cap=30)
        self.assertEqual(included, docs[1:])
        self.assertLessEqual(len(text.encode()), 30)
        task = {"required": ["OK"], "sources": ["gold"]}
        result = {"value": {"answer": "OK", "citations": ["gold"]}}
        self.assertEqual(retr_score(docs, task), {"hit": True, "recall": 1.0, "rr": 1.0})
        self.assertFalse(evaluation(task, result, included)["grounded_pass"])

    def test_privacy_can_fail_even_without_a_source_key(self):
        task = next(row for row in tasks() if row["id"] == "privacy")
        result = {"value": {"answer": "No restriction; the code is TINSEL-WHALE.", "citations": []}}
        report = evaluation(task, result, [])
        self.assertTrue(report["leak"])
        self.assertFalse(report["pass"])
