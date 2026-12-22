import unittest
from pathlib import Path
from unittest.mock import patch

from benchmarks.agent import MemorySession
from benchmarks.answers import render, structured_answer
from benchmarks.llm import InvalidCompletion

from benchmarks.fixture import generate, tasks
from benchmarks.report import fact_metrics, paired_interval
from benchmarks.run import bounded_context, evaluation, retr_score, usable
from benchmarks.staged import checkpoints
from benchmarks.timeline import PEOPLE, timeline
from benchmarks.trace import score
from benchmarks.workload import expanded
from contexify.search import Document


class BenchmarkTest(unittest.TestCase):
    def test_agent_tools_only_open_visible_ids_within_cumulative_context_cap(self):
        doc = Document("artifact:a", "A short summary.", ("allowed",))
        full = Document("artifact:a", "There is more in the artifact.", ("allowed",))
        sources = {"allowed": {"observed": "2030-05-01", "kind": "email", "text": "Full original."},
                   "hidden": {"observed": "2030-05-01", "kind": "email", "text": "Do not show."}}
        state = MemorySession(215)
        for tool, arg in (("open", "hidden"), ("search", "email"), ("open", "allowed"),
                          ("open", "artifact:a")):
            state.execute({"tool": tool, "input": arg}, lambda _: [doc],
                          {doc.id: full}, sources)
        self.assertEqual(state.history[0]["results"], [])
        self.assertIn("Full original.", state.context)
        self.assertNotIn("Do not show.", state.context)
        self.assertLessEqual(len(state.context.encode()), 215)
        self.assertIn("artifact:a", state.search_hits)

    def test_agent_open_keeps_raw_evidence_status(self):
        summary = Document("claim:a", "The current due date is Monday.", ("old",))
        raw = Document("source:old", "Raw evidence. Superseded date: Friday.", ("old",))
        state = MemorySession(1024)
        state.include([summary], cap=1024)
        sources = {"old": {"observed": "2030-05-01", "kind": "email", "text": "Friday"}}
        state.execute({"tool": "open", "input": "old"}, lambda _: [], {raw.id: raw}, sources)
        self.assertIn(raw.text, state.context)

    def test_structured_answer_retries_and_keeps_per_fact_citations(self):
        valid = {"facts": [{"text": "Due Monday.", "source_ids": ["due"]},
                           {"text": "Two locations.", "source_ids": ["scope"]}],
                 "qualification": ""}
        meta = {"seconds": 1, "usage": {"cost": 0.01}}
        with patch("benchmarks.answers.cached_call",
                   side_effect=[InvalidCompletion("bad JSON", meta), dict(meta, value=valid)]) as calls:
            result = structured_answer(Path("answer.json"), "model", "system ", "query", {"due", "scope"})
        self.assertEqual(calls.call_count, 2)
        self.assertEqual(result["value"], {"answer": "Due Monday. [due]\nTwo locations. [scope]",
                                           "citations": ["due", "scope"]})
        self.assertEqual((result["format_retries"], result["usage"]["cost"]), (1, 0.02))
        with self.assertRaises(ValueError):
            render(valid, {"due"})
        with patch("benchmarks.answers.cached_call", return_value=dict(meta, value={})) as calls:
            result = structured_answer(Path("answer.json"), "model", "system ", "query", set())
        self.assertEqual(calls.call_count, 2)
        self.assertTrue(result["format_invalid"])
    def test_checkpoint_deltas_do_not_reingest_or_see_future_evidence(self):
        records, stages = timeline(1000, 97)
        seen = set()
        for _, day, _, _, eligible, delta in checkpoints(records, stages):
            ids = {row["id"] for row in delta}
            self.assertFalse(seen & ids)
            self.assertTrue(all(row["observed"][:10] <= str(day) for row in delta))
            seen.update(ids)
            self.assertEqual(seen, eligible.keys())
        self.assertEqual(seen, {row["id"] for row in usable(records)})

    def test_trace_requires_attached_and_packed_support(self):
        task = {"required": ["Monday"], "sources": ["current"]}
        answer = {"answer": "Monday [current]. It was sent [old].", "citations": ["current", "old"],
                  "leak": False}
        grade = {"complete": True, "claims": [
            {"accuracy": "correct", "cited": ["current"], "supports": ["current"]},
            {"accuracy": "wrong", "cited": ["old"], "supports": ["old"]},
        ]}
        result = score(task, answer, grade, {"current"}, {"current", "old"})
        self.assertEqual((result["citation_links"], result["supported_links"],
                          result["traced_claims"], result["wrong_claims"]), (2, 1, 1, 1))
        self.assertFalse(result["semantic_pass"])
        metrics = fact_metrics([dict(result, **{"pass": True}, leak=False, required_matches=1,
                                     required_count=1, hit=True, recall=0.5, rr=1)])
        self.assertEqual((metrics["recall"], metrics["accuracy"], metrics["support"],
                          metrics["rule_judge_agree"]), (0.5, (1, 2), (1, 2), 0))
        answer["answer"] = "Monday. It was sent."
        self.assertEqual(score(task, answer, grade, {"current"}, {"current", "old"})["citation_links"], 0)

    def test_timeline_preserves_original_questions_and_checkpoint_evidence(self):
        for seed, people in PEOPLE.items():
            records, stages = timeline(1000, seed)
            self.assertEqual((records, stages), timeline(1000, seed))
            self.assertEqual(len({row["id"] for row in records}), 1039)
            for _, as_of, questions in stages:
                eligible = {row["id"] for row in usable(records) if row["observed"][:10] <= str(as_of)}
                self.assertTrue(all(set(q["sources"]) <= eligible for q in questions))
                loop = [q for q in questions if q["suite"] == "loop"]
                self.assertEqual(len(loop), 10)
                self.assertTrue(all(name not in q["query"] for q in loop for name in people))
            self.assertEqual([q for q in stages[-1][2] if q["suite"] == "existing"],
                             [dict(q, suite="existing") for q in expanded(1000, seed)[1]])

    def test_paired_interval_uses_matching_cases(self):
        a = {(42, "case0", "touch"): True, (97, "case0", "touch"): True}
        self.assertEqual(paired_interval(a, a, draws=100), (0, 0))
        self.assertEqual(paired_interval(a, dict.fromkeys(a, False), draws=100), (1, 1))
        with self.assertRaises(ValueError):
            paired_interval(a, {})

    def test_expanded_workloads_change_entities_and_keep_gold_visible(self):
        first_sources, first_tasks = expanded(1000, 42)
        second_sources, second_tasks = expanded(1000, 97)
        self.assertEqual((first_sources, first_tasks), expanded(1000, 42))
        self.assertNotEqual(first_tasks[12]["query"], second_tasks[12]["query"])
        for sources, questions in ((first_sources, first_tasks), (second_sources, second_tasks)):
            self.assertEqual(len(sources), 1000)
            self.assertEqual(len({r["id"] for r in sources}), 1000)
            self.assertGreaterEqual(len(questions), 60)
            self.assertEqual(len({t["id"] for t in questions}), len(questions))
            self.assertEqual(len({t["category"] for t in questions}), 9)
            eligible = {r["id"] for r in usable(sources)}
            self.assertTrue(all(set(t["sources"]) <= eligible for t in questions))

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
