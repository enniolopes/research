"""The same manuscript drives the two views, validator, and graph."""
import json
import subprocess
import sys
import unittest

import test_epistemic as fixtures


class ManuscriptAnnotations(unittest.TestCase):
    def test_legacy_formats_and_markdown_literals_preserve_source_columns(self):
        read = fixtures.epistemic.claim_annotations
        text = "    é. <!-- claim:C7 inference:I1 result:R1 -->"
        for suffix in (".txt", ".tex"):
            with self.subTest(suffix=suffix):
                [(row, column, match)] = read([text], "archive" + suffix)
                self.assertEqual((row, column, match.groups()), (0, 7, ("C7", "I1", "R1", None)))

        # An escaped backtick next to a literal backtick still allows a later annotation.
        prose = r"É. \`` then <!-- claim:C7 result:R1 -->"
        for suffix in (".md", ".Rmd", ".qmd"):
            with self.subTest(suffix=suffix):
                [(row, column, match)] = read([text, "", prose], "paper" + suffix)
                self.assertEqual((row, column, match[1]), (2, prose.index("<!--"), "C7"))

    def test_only_prose_annotations_create_scientific_claims(self):
        study = fixtures.EpistemicTests()
        study.setUp()
        self.addCleanup(study.tearDown)
        study.make_confirmatory_receipt(execution_spec="EXEC-1")
        with (study.root / "RESEARCH.map").open("a") as mapping:
            mapping.write("## Question\nWhich effect? → `protocol.md#h1`\n"
                          "## Gates\n| 5 Analysis | reached | | |\n")
        doc = study.root / "documents" / "paper.qmd"
        doc.write_text(
            "~~~markdown\n<!-- claim:C1 result:R99 -->\n~~~\n\n"
            "Syntax: `<!-- claim:C90 result:R90 -->`.\n\n"
            "    <!-- claim:C91 result:R1 -->\n\n"
            "Observed effect. <!-- claim:c1 inference:i2\nresult:r1 decides:h1 -->\n\n"
            "> ~~~markdown\n>\n> Example. <!-- claim:C92 result:R1 -->\n> ~~~\n\n"
            "- ~~~markdown\n  Example. <!-- claim:C93 result:R1 -->\n  ~~~\n",
            encoding="utf-8")
        cli = fixtures.ROOT / "skills/research-map/scripts/research.py"
        graph = fixtures.ROOT / "skills/research-graph/scripts/graph.py"

        def run(script, *args):
            return subprocess.run([sys.executable, str(script), *args], cwd=study.root,
                                  capture_output=True, text=True)

        def explain(claim, options):
            report = run(cli, "view", "explain", claim, *options, "--format", "json")
            return json.loads(report.stdout)

        for mode, options in (("native", ["--root", "."]), ("document", ["--document", str(doc)])):
            with self.subTest(surface=mode):
                report = explain("C1", options)
                self.assertEqual(report["status"], "complete", report.get("issues"))
                entry = report["entries"][0]
                self.assertEqual((entry["locator"], entry["text"]), ("L9:18", "Observed effect."))
                for example in ("C90", "C91", "C92", "C93"):
                    self.assertEqual(explain(example, options)["status"], "not_found")
        with self.subTest(surface="impact"):
            result = run(cli, "view", "impact", "R1", "--root", ".", "--format", "json")
            affected = json.loads(result.stdout)["entries"]
            self.assertEqual([e["label"] for e in affected if e["kind"] == "claim"], ["C1"])
        with self.subTest(surface="lineage"):
            result = run(cli, "validate", "--only", "lineage", "--offline", "--strict")
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
            self.assertIn("1 material claim lineage annotation(s)", result.stdout)
        with self.subTest(surface="graph"):
            result = run(graph, "why", "C1")
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertIn("C1 <--supports-- R1\n", result.stdout)
            self.assertNotIn("R99", result.stdout)
            for example in ("C90", "C91", "C92", "C93"):
                self.assertIn("unknown node", run(graph, "why", example).stdout)
