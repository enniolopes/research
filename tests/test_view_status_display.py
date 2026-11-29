"""The Markdown summary describes the records the query could actually inspect."""
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

import test_supervision as fixtures
import test_view_native as native_cases
import test_view_revision as revision_cases

CLI = Path(__file__).resolve().parents[1] / "skills/research-map/scripts/research.py"


class StatusDisplayTests(unittest.TestCase):
    def status(self, *args):
        return subprocess.check_output([sys.executable, str(CLI), "view", "status", *map(str, args)],
                                       text=True)

    def test_empty_headings_keep_their_locators_without_becoming_recorded_answers(self):
        with tempfile.TemporaryDirectory() as tmp:
            paper = Path(tmp) / "study.md"
            template = "## C42\n\n## Conclusion\n  \n## Uncertainty\n\n## Next action\n"
            args = ("--document", paper, "--audience", "model")
            for notes in ("", "## Visit notes\nCompare the original accounts next.\n"):
                with self.subTest(notes=bool(notes)):
                    paper.write_text(template + notes)
                    report = self.status(*args)
                    screen = report.split("Evaluated at")[0]
                    self.assertNotIn("| Recorded claims |", screen)
                    self.assertNotIn("| Recorded uncertainty |", screen)
                    if notes:
                        self.assertIn("[Source passages](#source-passages)", screen)
                    else:
                        self.assertIn("| Next action | None indexed in this view |", screen)
                    self.assertIn("No passage text indexed.", report)
                    explanation = subprocess.check_output(
                        [sys.executable, str(CLI), "view", "explain", "C42", *map(str, args),
                         "--format", "json"], text=True)
                    self.assertEqual(json.loads(explanation)["entries"][0]["locator"], "L1")

    def test_unlabeled_action_and_document_bound_review(self):
        with tempfile.TemporaryDirectory() as tmp:
            paper = Path(tmp) / "observations.md"
            paper.write_text("## What the accounts suggest\nRead the original records next.")
            review = Path(tmp) / "assessment.md"
            digest = hashlib.sha256(paper.read_bytes()).hexdigest()
            review.write_text(f"Document-SHA256: {digest}\nAttribution remains uncertain.")
            args = ("--audience", "model", "--document", paper, "--review", review)
            first_screen = self.status(*args).split("Evaluated at")[0]
            self.assertIn("| Query coverage | complete |", first_screen)
            self.assertIn("| Indexed review records | document binding: matched |", first_screen)
            self.assertIn("[Source passages](#source-passages)", first_screen)
            paper.write_text(paper.read_text() + "\n## Conclusion\nOne reader reported a delay."
                             "\n## Uncertainty\nThe attribution is unresolved."
                             "\n## Next action\nCompare both accounts.")
            partial = self.status(*args)
            screen = partial.split("Evaluated at")[0]
            self.assertIn("| Query coverage | partial", screen)
            self.assertIn("[Pending](#pending)", screen)
            self.assertIn("| Indexed review records | None indexed in this view |", screen)
            self.assertIn("| Recorded claims | One reader reported a delay. |", screen)
            self.assertIn("| Recorded uncertainty | The attribution is unresolved. |", screen)
            self.assertIn("| Next action | Compare both accounts. |", screen)
            self.assertNotIn("Attribution remains uncertain.", partial)
            self.assertNotIn("indicators", json.loads(self.status(*args, "--format", "json")))

    def test_stale_inquiry_does_not_present_an_old_action_as_current(self):
        case = revision_cases.RevisionSessionTests()
        case.setUp()
        self.addCleanup(case.doCleanups)
        with (case.root / "RESEARCH.map").open("a") as file:
            file.write("\n## Gates\n| 5 Analysis | reached | | |\n")
        case.study.freeze = fixtures.commit(case.root)
        review = case.study.create_review(source_binding="follow_current")
        case.admit(case.study.decision(review))
        case.inquiry("INQ-1", "DEC-1")
        args = ("--audience", "model", "--root", case.root)
        first = self.status(*args).split("Evaluated at")[0]
        self.assertIn("| Decision applicability | CURRENT: 1 |", first)
        self.assertIn("REVIEW-1 — record applicability: CURRENT", first)
        self.assertIn("| Next by inquiry | Q1 · proposed", first)
        (case.root / "source.txt").write_text("Revised source definition.")
        stale = self.status(*args).split("Evaluated at")[0]
        self.assertIn("| Decision applicability | STALE: 1 |", stale)
        self.assertIn("| Next by inquiry | Q1 · reassess |", stale)

    def test_native_receipt_row_counts_named_outputs_and_respects_planning_boundary(self):
        case = native_cases.NativeStudyTests()
        case.setUp()
        self.addCleanup(case.doCleanups)
        case.write(".research/runs/RUN-1.json", json.dumps({
            "id": "RUN-1", "inputs": [], "outputs": [{"result": "R1", "artifact": "out.csv"}]}))
        args = ("--root", case.root, "--audience", "model")
        self.assertNotIn("| Execution records |", self.status(*args))
        case.completed()
        rendered = self.status(*args).split("Evaluated at")[0]
        self.assertIn("| Execution records | Run receipts: 1 · Results named in receipts: 1 |", rendered)
        self.assertIn("| Next action | inspect coverage |", rendered)

    def test_status_distinguishes_recorded_claims_from_committed_input_checks(self):
        case = native_cases.NativeStudyTests()
        case.setUp()
        self.addCleanup(case.doCleanups)
        args = ("--root", case.root, "--audience", "model")
        self.assertNotIn("input_scope", json.loads(self.status(*args, "--format", "json")))
        case.completed()
        self.assertIn("| Recorded inputs |", self.status(*args))
        report = json.loads(self.status(*args, "--format", "json"))
        self.assertEqual(report.get("input_scope"), "not_checked")
        claims = [e for e in report["entries"] if e["kind"] == "claim"]
        self.assertEqual([e["details"].get("result") for e in claims], ["R1", "R2"])
        self.assertTrue(all(e["details"]["support_status"] == "receipt unavailable" for e in claims))

    def test_native_status_discloses_the_scope_of_its_review_index(self):
        case = native_cases.NativeStudyTests()
        case.setUp()
        self.addCleanup(case.doCleanups)
        args = ("--root", case.root, "--audience", "model")
        before = self.status(*args).split("Evaluated at")[0]
        case.write(".research/reviews/REVIEW-1.md", "# Separate review\nPRIVATE REVIEW OBSERVATION")
        after = self.status(*args)
        self.assertEqual(before, after.split("Evaluated at")[0])
        self.assertIn("| Indexed review records |", before)
        self.assertIn("Standalone Phase 7 Markdown reports are outside this index.", before)
        self.assertNotIn("PRIVATE REVIEW OBSERVATION", after)
