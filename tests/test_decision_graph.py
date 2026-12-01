"""Occurrence identity and downstream impact in the disposable decision graph."""
import sys
import unittest
from pathlib import Path
from types import SimpleNamespace

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "skills/research-map/scripts"))
import contracts
import decision_graph


class DecisionGraphTests(unittest.TestCase):
    def test_distinct_occurrences_keep_their_own_dependents(self):
        first = {"kind": "argument", "logical_id": "rationale", "path": "paper.md",
                 "revision": "a" * 40, "sha256": "b" * 64, "locator": "paragraph 1"}
        second = {**first, "locator": "paragraph 2"}
        for resource in (first, second):
            self.assertEqual(contracts.check(resource, contracts.RESOURCE), [])
        records = {}
        for index, descriptor in enumerate((first, second), 1):
            records[f"DEC-{index}"] = {
                "schema_version": "decision@1", "project_id": "project",
                "resources": {"RES-ARG": descriptor},
                "target": {"resource_ref": "RES-ARG", "binding": "pinned"},
                "basis": {"routes": [], "origin_refs": []}, "judgments": [],
            }
        graph = decision_graph.build(SimpleNamespace(records=records, state=lambda _: ("ADOPTED", [])))
        occurrences = [node for node in graph["nodes"] if node["kind"] == "argument"]
        self.assertEqual({node["locator"] for node in occurrences}, {"paragraph 1", "paragraph 2"})
        for index, descriptor in enumerate((first, second), 1):
            impact = decision_graph.affected(graph, decision_graph.key("project", descriptor))
            self.assertEqual(impact["affected_candidates"], [f"DEC-{index}"])

    def test_identity_preserves_versions_and_deduplicates_same_occurrence(self):
        descriptor = {"kind": "argument", "logical_id": "rationale", "path": "paper.md",
                      "revision": "a" * 40, "sha256": "b" * 64, "locator": "paragraph 1"}
        original = decision_graph.key("project", descriptor)
        self.assertEqual(original, decision_graph.key("project", dict(reversed(list(descriptor.items())))))
        for field, value in (("revision", "c" * 40), ("sha256", "d" * 64), ("locator", "paragraph 2")):
            with self.subTest(field=field):
                self.assertNotEqual(original, decision_graph.key("project", {**descriptor, field: value}))
        self.assertNotEqual(original, decision_graph.key("another project", descriptor))


if __name__ == "__main__":
    unittest.main()
