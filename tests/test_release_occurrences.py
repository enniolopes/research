"""A release binds a material claim to its wording and versioned package member."""
import copy
import json
import subprocess
import sys
import unittest

import test_supervision as fixtures


class ReleaseOccurrenceTests(unittest.TestCase):
    def setUp(self):
        self.study = fixtures.SupervisionTests()
        self.study.setUp()
        self.addCleanup(self.study.tearDown)
        self.root = self.study.root
        self.alternative = "The observation applies to a different population."
        (self.root / "documents/supplement.md").write_text(self.study.text + "\n" + self.alternative + "\n")
        self.study.freeze = fixtures.commit(self.root, "freeze body and supplement")
        self.primary = self.study.create_review()
        decision = self.study.decision(self.primary)
        result = fixtures.supervise.admit(self.root, self.study.request("ADOPT_CLAIM", record=decision))
        self.assertEqual(result["disposition"], "ALLOW", result)
        fixtures.commit(self.root, "consolidate adoption of C1 in the body")

    def supplement(self, text, *, claim_id="C1", extra_criterion=None, verdict="PASS"):
        review = copy.deepcopy(self.primary)
        review["id"] = "REVIEW-2"
        witness = fixtures.supervise.attest(self.root, review["id"], "external-reviewer", "REVIEW_ATTESTED",
                                            "Synthetic test witness for the separate supplement review.")
        review["reviewer"]["attestation_ref"] = witness["attestation_ref"]
        path = ".research/reviews/REVIEW-2.md"
        report = self.root / path
        report.write_text(f"VERDICT: {verdict}\n{claim_id} in the supplement: {text}\n")
        review["report"] = {"path": path, "sha256": fixtures.resources.fingerprint(report.read_bytes())}
        supplement = fixtures.resources.resource(self.root, "manuscript", "supplement",
                                                  "documents/supplement.md", self.study.freeze)
        review["resources"]["RES-PAPER"] = supplement
        review["dependencies"][0]["current_path"] = supplement["path"]
        review["claims"][0].update(id=claim_id, text=text)
        review["coverage"]["claim_ids"] = [claim_id]
        review["verdict"] = verdict
        if verdict == "FAIL":
            review["claims"][0]["result"] = "inadequate"
        if extra_criterion:
            review["reference_set"].append(extra_criterion.split("#")[0])
            review["claims"][0]["criteria"].append(extra_criterion)
        fixtures.write(self.root, ".research/reviews/REVIEW-2.json", review)
        fixtures.commit(self.root, "review the separate occurrence in the supplement")
        record = self.study.release_record(self.primary)
        record["resources"]["RES-SUPPLEMENT"] = supplement
        return record

    def assert_proposals(self, record, expected, detail=""):
        for order in (["REVIEW-1", "REVIEW-2"], ["REVIEW-2", "REVIEW-1"]):
            with self.subTest(order=order, detail=detail):
                record["review_refs"] = order
                request = self.study.request("RELEASE", record["id"], record)
                process = subprocess.run(
                    [sys.executable, str(fixtures.SCRIPTS / "research.py"), "supervise", "propose",
                     "--request", "-", "--root", str(self.root)],
                    input=json.dumps(request), text=True, capture_output=True)
                result = json.loads(process.stdout)
                self.assertEqual(result["disposition"], expected, result)
                self.assertEqual(process.returncode, 0 if expected == "ALLOW" else 1)
                if detail:
                    issues = [item["detail"] for item in result["obligations"] if item["status"] != "PASS"]
                    self.assertTrue(any(detail in item for item in issues), issues)

    def test_body_occurrence_is_covered_in_both_orders(self):
        record = self.supplement(self.study.text)
        self.assert_proposals(record, "ALLOW")

    def test_different_resource_revision_needs_its_own_review_and_decision(self):
        record = self.supplement(self.study.text)
        record["resources"]["RES-PAPER"] = fixtures.resources.resource(
            self.root, "manuscript", "paper", "documents/paper.md")
        self.assert_proposals(record, "BLOCK", "C1")

    def test_two_material_formulations_under_one_package_id_are_ambiguous(self):
        record = self.supplement(self.alternative)
        self.assert_proposals(record, "BLOCK", "ambiguous")
        del record["resources"]["RES-SUPPLEMENT"]
        self.assert_proposals(record, "ALLOW")

    def test_inventory_only_requires_claims_on_package_members(self):
        record = self.supplement(self.alternative, claim_id="C2")
        self.assert_proposals(record, "BLOCK", "inventory")
        del record["resources"]["RES-SUPPLEMENT"]
        self.assert_proposals(record, "ALLOW")

    def test_stale_review_still_blocks_even_when_its_claim_is_outside_the_package(self):
        record = self.supplement(self.alternative, claim_id="C2")
        del record["resources"]["RES-SUPPLEMENT"]
        (self.root / "documents/supplement.md").write_text("A changed population.\n")
        self.assert_proposals(record, "REQUIRE_JUDGMENT", "review REVIEW-2 is STALE")

    def test_negative_review_still_blocks_even_when_its_claim_is_outside_the_package(self):
        record = self.supplement(self.alternative, claim_id="C2", verdict="FAIL")
        del record["resources"]["RES-SUPPLEMENT"]
        self.assert_proposals(record, "BLOCK", "release review is not PASS")

    def test_supplement_cannot_discharge_criterion_for_inventoried_body_occurrence(self):
        reference = copy.deepcopy(self.study.ref)
        reference["id"] = "REF-2"
        reference["criteria"][0].update(id="QC-2", applies_to=["RELEASE"], text="Check the population wording.")
        witness = fixtures.supervise.attest(self.root, "REF-2", "owner", "AUTHORITY_ATTESTED",
                                            "Synthetic test witness for the release criterion.")
        reference["authority"]["attestation_ref"] = witness["attestation_ref"]
        fixtures.write(self.root, ".research/references/REF-2.json", reference)
        fixtures.commit(self.root, "set the release criterion")
        record = self.supplement(self.study.text, extra_criterion="REF-2#QC-2")
        record["target"]["reference_set"].append("REF-2")
        self.assert_proposals(record, "REQUIRE_JUDGMENT", "REF-2#QC-2")


if __name__ == "__main__":
    unittest.main()
