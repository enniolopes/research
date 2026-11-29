"""Exercise project review requirements at the two scientific effect boundaries."""
import copy
import json
import subprocess
import sys
import unittest

import test_supervision as fixture


class ActionCriteriaTests(unittest.TestCase):
    setUp = fixture.SupervisionTests.setUp
    tearDown = fixture.SupervisionTests.tearDown
    request = fixture.SupervisionTests.request

    def add_criteria(self, method="independent_review", materiality="required", rid="REF-2", supersedes=None):
        ref = copy.deepcopy(self.ref)
        witness = fixture.supervise.attest(self.root, rid, "owner", "AUTHORITY_ATTESTED",
                                           "Fixture review requirement for this study.")
        ref.update(id=rid, supersedes=supersedes)
        ref["authority"]["attestation_ref"] = witness["attestation_ref"]
        ref["criteria"][0].update(applies_to=["FIT_CONFIRMATORY", "ADMIT_RESULT"], verification=method,
                                  text="Inspect the scientific inputs to this action.", materiality=materiality)
        fixture.write(self.root, f".research/references/{rid}.json", ref)
        return fixture.commit(self.root, "project criteria")

    def observe(self, operation, request):
        process = subprocess.run([sys.executable, str(fixture.SCRIPTS / "research.py"), "supervise", operation,
                                  "--root", str(self.root), "--request", "-"],
                                 input=json.dumps(request), capture_output=True, text=True)
        self.assertIn(process.returncode, (0, 1), process.stdout + process.stderr)
        return json.loads(process.stdout)

    def add_review(self, rid, scope, paths, snapshot):
        report = f".research/reviews/{rid}.md"
        (self.root / report).parent.mkdir(parents=True, exist_ok=True)
        (self.root / report).write_text("Fixture independent review judged the named criterion adequate.\n")
        attested = fixture.supervise.attest(self.root, rid, "reviewer", "REVIEW_ATTESTED",
                                            "Fixture separate inspection of the declared files.")
        documents = {f"RES-{n}": fixture.resources.resource(self.root, "artifact", path, path, snapshot)
                     for n, path in enumerate(paths)}
        record = {"schema_version": "review@1", "id": rid, "project_id": self.project,
                  "core_version": fixture.contracts.CORE_VERSION, "rules_sha256": fixture.contracts.RULES_SHA256,
                  "reviewed_commit": snapshot, "resources": documents,
                  "dependencies": [{"binding": "pinned", "resource_ref": k} for k in documents],
                  "reference_set": ["REF-2"], "coverage": {"documents": list(documents), "claim_ids": [],
                      "limitations": [], "unexamined": [], "material_complete": True},
                  "report": {"path": report, "sha256": fixture.resources.fingerprint((self.root / report).read_bytes())},
                  "claims": [], "findings": [], "checks": [], "verdict": "PASS",
                  "reviewer": {"backend": "external", "identity": "reviewer", "procedure": "fixture@1",
                               "separation": "external_reviewer_attested", "attestation_ref": attested["attestation_ref"]},
                  "extensions": {"action_criteria": scope}}
        fixture.write(self.root, f".research/reviews/{rid}.json", record)
        fixture.commit(self.root, "record independent action review")

    def fit_review(self, snapshot):
        self.add_review("REVIEW-2", {"action": "FIT_CONFIRMATORY", "target": "H1", "execution_id": "EXEC-1",
                        "protocol_freeze": self.freeze, "analysis_plan_freeze": self.freeze,
                        "criteria": ["REF-2#QC-1"]},
                        ["protocol.md", "analysis-plan.md", ".research/executions/EXEC-1.json",
                         "data/input.txt", "analysis/run.py"], snapshot)

    def assert_denied(self, command, request, criterion="REF-2#QC-1"):
        before = set((self.root / ".research/events").glob("*.json"))
        for operation in ("propose", command):
            response = self.observe(operation, request)
            self.assertNotEqual(response["disposition"], "ALLOW", response)
            self.assertEqual(response["effect"], "checked")
            self.assertTrue(any(criterion in x["detail"] and x["status"] != "PASS"
                                for x in response["obligations"]), response)
        self.assertEqual(before, set((self.root / ".research/events").glob("*.json")))
        self.assertFalse((fixture.events.runtime(self.root) / request["operation_id"] / "operation.json").exists())
        if command == "run":
            self.assertFalse((self.root / "aggregates/r1.txt").exists())

    def test_named_review_allows_fit_and_separate_result_review_allows_admission(self):
        snapshot = self.add_criteria()
        self.assert_denied("run", self.request("FIT_CONFIRMATORY", "H1"))
        self.fit_review(snapshot)
        fit = self.request("FIT_CONFIRMATORY", "H1")
        fit.update(reference_set=["REF-2"], evidence_refs=["REVIEW-2"])
        self.assert_denied("run", {**fit, "target": "H2"})
        for cmd in ("propose", "run"):
            outcome = self.observe(cmd, fit)
            self.assertEqual(outcome["disposition"], "ALLOW", outcome)
        self.assertEqual((self.root / "aggregates/r1.txt").read_text(), "2\n")
        self.assertTrue(self.observe("run", fit)["cached"])
        run_commit = fixture.commit(self.root, "outputs only")
        fixture.supervise.import_execution(self.root, fit["operation_id"])
        receipt_path = ".research/runs/RUN-1.json"
        receipt = {"id": "RUN-1", "mode": "confirmatory", "analysis_role": "primary", "hypothesis": "H1",
                   "estimand": "E1", "test": "T1", "commit": run_commit, "protocol_freeze": self.freeze,
                   "analysis_plan_freeze": self.freeze, "execution_freeze": fit["base_commit"],
                   "registration": "test://registered", "execution_spec": "EXEC-1",
                   "inputs": [{"id": "DATA1", "path": "data/input.txt", "role": "confirmatory"}],
                   "outputs": [{"result": "R1", "artifact": "aggregates/r1.txt"}]}
        fixture.write(self.root, receipt_path, receipt)
        snapshot = fixture.commit(self.root, "run and execution evidence")
        admit = self.request("ADMIT_RESULT", "R1")
        self.assert_denied("admit", admit)
        self.assert_denied("admit", {**admit, "reference_set": ["REF-2"], "evidence_refs": ["REVIEW-2"]})
        self.add_review("REVIEW-3", {"action": "ADMIT_RESULT", "target": "R1", "criteria": ["REF-2#QC-1"],
                        "run_id": "RUN-1", "run_commit": run_commit}, [receipt_path, "aggregates/r1.txt"], snapshot)
        admit = self.request("ADMIT_RESULT", "R1")
        admit.update(reference_set=["REF-2"], evidence_refs=["REVIEW-3"])
        for cmd in ("propose", "admit"):
            outcome = self.observe(cmd, admit)
            self.assertEqual(outcome["disposition"], "ALLOW", outcome)
        marker = fixture.contracts.load(self.root / ".research/events" / (outcome["event_id"] + ".json"))
        self.assertEqual((marker["type"], marker["subject"]), ("RESULT_ADMITTED", "R1"))
        repeated = self.observe("admit", admit)
        self.assertTrue(repeated["cached"])
        self.assertEqual(repeated["event_id"], marker["id"])

    def test_changed_fit_input_requires_new_inspection(self):
        snapshot = self.add_criteria()
        self.fit_review(snapshot)
        (self.root / "data/input.txt").write_text("15\n")
        fixture.commit(self.root, "new measurement")
        req = self.request("FIT_CONFIRMATORY", "H1")
        req.update(reference_set=["REF-2"], evidence_refs=["REVIEW-2"])
        self.assert_denied("run", req)

    def test_review_does_not_discharge_a_different_method(self):
        snapshot = self.add_criteria(method="human")
        self.fit_review(snapshot)
        req = self.request("FIT_CONFIRMATORY", "H1")
        req.update(reference_set=["REF-2"], evidence_refs=["REVIEW-2"])
        self.assert_denied("run", req)

    def test_replaced_reference_requires_new_criterion_judgment(self):
        snapshot = self.add_criteria()
        self.fit_review(snapshot)
        self.add_criteria(rid="REF-3", supersedes="REF-2")
        req = self.request("FIT_CONFIRMATORY", "H1")
        req.update(reference_set=["REF-2"], evidence_refs=["REVIEW-2"])
        self.assert_denied("run", req, "REF-3#QC-1")
        req["reference_set"] = ["REF-3"]
        self.assert_denied("run", req, "REF-3#QC-1")

    def test_advisory_reference_needs_no_witness(self):
        self.add_criteria(materiality="advisory")
        req = self.request("FIT_CONFIRMATORY", "H1")
        self.assertEqual(self.observe("run", req)["disposition"], "ALLOW")
