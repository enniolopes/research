from __future__ import annotations

import importlib.util
import sys
import json
import subprocess
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def load(name: str, relative: str):
    spec = importlib.util.spec_from_file_location(name, ROOT / relative)
    module = importlib.util.module_from_spec(spec)
    assert spec.loader
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


graph = load("research_graph", "skills/research-graph/scripts/graph.py")


class GraphTests(unittest.TestCase):
    def test_projection_has_only_derived_entities_and_writes_no_cache(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / ".research" / "runs").mkdir(parents=True)
            (root / "paper").mkdir()
            (root / "analysis-plan.md").write_text(
                "## H1\nEstimand: E1\nPrimary test: T1\nMode: confirmatory\n"
                "Generated from: DATA1\n| A1 | assumption | K1 | BLOCKED |\n",
                encoding="utf-8",
            )
            (root / ".research" / "runs" / "RUN-1.json").write_text(
                json.dumps({
                    "id": "RUN-1", "mode": "confirmatory", "hypothesis": "H1",
                    "estimand": "E1", "test": "T1",
                    "inputs": [{"id": "DATA2", "path": "data.csv", "role": "confirmatory"}],
                    "outputs": [{"result": "R1", "artifact": "aggregates/r1.csv"}],
                }),
                encoding="utf-8",
            )
            (root / "paper" / "paper.md").write_text(
                "Result. <!-- claim:C1 result:R1 -->\n"
                "Legacy. <!-- claim:C2 inference:I9 result:R1 -->\n",
                encoding="utf-8",
            )
            (root / "RESEARCH.map").write_text(
                "## Layout\n- documents: paper/\n- references: refs.bib\n",
                encoding="utf-8",
            )
            built = graph.build(root / "RESEARCH.map")
            ids = {node["id"] for node in built["nodes"]}
            self.assertIn("C1", ids)
            self.assertIn("C2", ids)
            self.assertIn("R1", ids)
            self.assertNotIn("I9", ids)
            self.assertFalse(any(node["kind"] == "SRC" for node in built["nodes"]))
            self.assertEqual(graph.main(["build", str(root / "RESEARCH.map")]), 0)
            self.assertFalse((root / ".research" / "graph.json").exists())

    def test_trace_binds_assumptions_to_each_runs_declared_plan(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)

            def git(*args):
                return subprocess.check_output(["git", "-c", "user.name=Fixture", "-c",
                                                "user.email=fixture@example.org", *args], cwd=root,
                                               text=True).strip()

            def query(command, node):
                return subprocess.check_output([sys.executable, graph.__file__,
                                                command, node, "RESEARCH.map"], cwd=root, text=True)

            plan = root / "analysis-plan.md"
            git("init", "-q")
            doc = root / "paper.md"
            doc.write_text("First. <!-- claim:C1 result:R1 -->\nSecond. <!-- claim:C2 result:R2 -->\n")
            (root / "RESEARCH.map").write_text("## Layout\n- documents: paper.md\n")
            header = "## H1\nPrimary test: T1\nEstimand: E1\n"
            freezes = []
            for wording in ("Independent sensors", "Correlated instruments"):
                plan.write_text(header + f"| A1 | {wording} | K1 | recheck |\n")
                git("add", ".")
                git("commit", "-qm", wording)
                freezes.append(git("rev-parse", "HEAD"))
            git("commit", "--allow-empty", "-qm", "outputs")
            outputs = git("rev-parse", "HEAD")
            runs = root / ".research/runs"
            runs.mkdir(parents=True)
            for n, revision in enumerate(freezes, 1):
                receipt = {"id": f"RUN-{n}", "hypothesis": "H1", "test": "T1", "estimand": "E1",
                           "analysis_plan_freeze": revision, "commit": outputs,
                           "inputs": [{"id": "DATA1"}], "outputs": [{"result": f"R{n}"}]}
                (runs / f"RUN-{n}.json").write_text(json.dumps(receipt))
            plan.write_text(header + "| A9 | Present-day choice | K9 | inspect |\n")
            for n, wording in enumerate(("Independent sensors", "Correlated instruments"), 1):
                trace = query("trace", f"C{n}")
                self.assertIn(freezes[n - 1], trace)
                self.assertIn(wording, trace)
                self.assertIn("A1", trace)
                self.assertIn("K1", trace)
                self.assertIn("DATA1", trace)
                self.assertNotIn("A9", trace)
                self.assertNotIn("RUN-" + str(3 - n), trace)
            self.assertIn("current plan", query("why", "T1").lower())
            self.assertIn("A9", query("why", "T1"))
            self.assertIn("C1", query("changed", "A9"))
            plan.rename(root / "new-plan.md")
            self.assertIn("Independent sensors", query("why", "C1"))
            receipt["execution_freeze"] = freezes[0]
            (runs / "RUN-2.json").write_text(json.dumps(receipt))
            self.assertIn("NOT_VERIFIED", query("trace", "C2"))
            del receipt["execution_freeze"]
            for freeze in (None, "e" * 40, outputs):
                receipt["analysis_plan_freeze"] = freeze
                if freeze == outputs:
                    receipt["commit"] = freezes[0]  # The named plan postdates the output.
                (runs / "RUN-2.json").write_text(json.dumps(receipt))
                self.assertIn("NOT_VERIFIED", query("trace", "C2"))


if __name__ == "__main__":
    unittest.main()
