"""The public input check is scoped to one permitted, stable explanation."""
import io
import json
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
import subprocess
import sys
import unittest
from unittest.mock import patch

import test_view_native as native_cases

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "skills/research-map/scripts"))
import view


class InputCheckConsistencyTests(unittest.TestCase):
    def setUp(self):
        study = native_cases.NativeStudyTests()
        study.setUp()
        self.addCleanup(study.doCleanups)
        self.root = study.root
        study.completed()
        (self.root / "paper/b.md").unlink()
        self.git("init", "-q")
        self.input = self.root / "measurement.csv"
        self.input.write_text("5\n")
        self.commit()
        freeze = self.git("rev-parse", "HEAD")
        study.write("out.csv", "recorded\n")
        self.commit()
        self.receipt = ".research/runs/RUN-1.json"
        study.write(self.receipt, json.dumps({
            "id": "RUN-1", "execution_freeze": freeze, "commit": self.git("rev-parse", "HEAD"),
            "inputs": [{"id": "DATA1", "path": self.input.name}],
            "outputs": [{"result": "R1", "artifact": "out.csv"}],
        }))
        self.allowed = ["RESEARCH.map", "study/protocol.md", "paper/a.md", self.receipt,
                        self.input.name, "out.csv"]
        self.policy()
        self.commit()

    def git(self, *args):
        return subprocess.check_output(["git", "-C", str(self.root), "-c", "user.name=Fixture",
                                       "-c", "user.email=test@example.org", *args], text=True).strip()

    def commit(self):
        self.git("add", ".")
        self.git("commit", "-qm", "study update")

    def policy(self):
        (self.root / ".research/policy.json").write_text(json.dumps({
            "version": 1, "resources": [{"match": path, "class": "public"} for path in self.allowed],
            "rules": {"public": {"model_egress": True, "network_egress": False}},
        }))

    def explain(self, target="C1"):
        out, err = io.StringIO(), io.StringIO()
        with redirect_stdout(out), redirect_stderr(err):
            try:
                code = view.main(["explain", target, "--root", str(self.root), "--audience", "model",
                                  "--format", "json", "--check-inputs", "committed"])
            except SystemExit as exc:
                self.fail(f"public input check rejected: {exc.code}: {err.getvalue()}")
        self.assertIn(code, (0, 1), err.getvalue())
        return json.loads(out.getvalue())

    def test_one_matching_input_cannot_complete_an_incomplete_receipt(self):
        (self.root / ".research/policy.json").unlink()
        receipt = self.root / self.receipt
        data = json.loads(receipt.read_text())
        data["inputs"].append({"role": "confirmatory"})
        receipt.write_text(json.dumps(data))
        report = self.explain()
        self.assertEqual(report["status"], "complete")
        check = report["input_check"]
        self.assertEqual([item["state"] for item in check["inputs"]], ["same"])
        self.assertEqual(check.get("coverage"), "partial")
        self.assertIn("incomplete", check["guidance"].lower())

    def test_model_snapshot_changes_only_with_observable_input_state(self):
        first = self.explain()
        self.assertEqual([r["state"] for r in first["input_check"]["inputs"]], ["same"])
        (self.root / "unlisted.txt").write_text("unrelated update\n")
        self.commit()
        hidden = self.explain()
        self.assertIsNone(hidden["snapshot"]["revision"])
        self.assertNotIn(self.git("rev-parse", "HEAD"), json.dumps(hidden))
        self.assertNotIn(self.git("rev-parse", "HEAD:unlisted.txt"), json.dumps(hidden))
        self.assertEqual(first["snapshot"]["id"], hidden["snapshot"]["id"])
        self.input.write_text("6\n")
        self.commit()
        changed = self.explain()
        self.assertEqual([r["state"] for r in changed["input_check"]["inputs"]], ["changed"])
        self.assertNotEqual(hidden["snapshot"]["id"], changed["snapshot"]["id"])

    def test_pending_denied_and_ambiguous_explanations_do_not_inspect_input_metadata(self):
        map_path = self.root / "RESEARCH.map"
        reached = map_path.read_text()
        for situation in ("pending", "denied", "ambiguous"):
            with self.subTest(situation=situation):
                map_path.write_text(reached.replace("5 Analysis | reached", "5 Analysis | pending")
                                    if situation == "pending" else reached)
                if situation == "denied":
                    self.allowed.remove(self.input.name)
                if situation == "ambiguous":
                    self.allowed.extend([self.input.name, "paper/b.md"])
                    (self.root / "paper/b.md").write_text((self.root / "paper/a.md").read_text())
                self.policy()
                with patch.object(subprocess, "run", wraps=subprocess.run) as commands:
                    report = self.explain()
                self.assertFalse(report.get("input_check", {}).get("inputs"))
                self.assertTrue(all(self.input.name not in str(call.args) for call in commands.call_args_list))
                if situation == "ambiguous":
                    self.assertEqual(report["status"], "ambiguous")
                else:
                    self.assertNotIn(self.input.name, json.dumps(report))

    def test_nested_receipt_origin_protects_affected_claims_and_global_revision(self):
        (self.root / ".research/policy.json").unlink()
        folder = self.root / "restricted"
        (folder / ".research").mkdir(parents=True)
        (folder / ".research/policy.json").write_text(json.dumps({
            "version": 1, "resources": [{"match": "private.csv", "class": "public"}],
            "rules": {"public": {"model_egress": False, "network_egress": False}},
        }))
        (folder / "private.csv").write_text("private observations")
        manuscript = self.root / "paper/a.md"
        manuscript.write_text("Duplicated result. <!-- claim:C1 result:R1 -->\n"
                              "Independent estimate. <!-- claim:C2 result:R2 -->\n"
                              "Private result. <!-- claim:C3 result:R3 -->\n")
        runs = self.root / ".research/runs"
        public = json.loads((self.root / self.receipt).read_text())
        (runs / "RUN-2.json").write_text(json.dumps(dict(
            public, id="RUN-2", outputs=[{"result": "R2", "artifact": "out.csv"}])))
        for origin in ("input", "output"):
            with self.subTest(origin=origin):
                in_path = "restricted/private.csv" if origin == "input" else "measurement.csv"
                out_path = "restricted/private.csv" if origin == "output" else "out.csv"
                (runs / "RUN-3.json").write_text(json.dumps(dict(
                    public, id="RUN-3", inputs=[{"id": "DATA9", "path": in_path}],
                    outputs=[{"result": label, "artifact": out_path} for label in ("R1", "R3")])))
                self.commit()
                for claim in ("C1", "C3"):
                    hidden = self.explain(claim)
                    self.assertEqual(hidden["entries"], [])
                    self.assertEqual(hidden["status"], "partial")
                    self.assertFalse(hidden["input_check"]["inputs"])
                    self.assertNotIn("private.csv", json.dumps(hidden))
                visible = self.explain("C2")
                self.assertEqual([r["state"] for r in visible["input_check"]["inputs"]], ["same"])
                self.assertIsNone(visible["snapshot"]["revision"])
                self.assertNotIn(self.git("rev-parse", "HEAD"), json.dumps(visible))
                with (folder / "private.csv").open("a") as stream:
                    stream.write(" more")
                self.commit()
                self.assertEqual(visible["snapshot"]["id"], self.explain("C2")["snapshot"]["id"])

    def test_unobservable_receipt_makes_result_identity_inconclusive(self):
        hidden = self.root / ".research/runs/notes.json"
        hidden.write_text("unrelated")
        self.assertEqual([r["state"] for r in self.explain()["input_check"]["inputs"]], ["same"])
        hidden = hidden.with_name("run-9.json")
        hidden.write_text((self.root / self.receipt).read_text().replace("RUN-1", "RUN-9"))
        before = self.explain()
        self.assertEqual(before["entries"], [])
        self.assertFalse(before["input_check"]["inputs"])
        self.assertEqual(before["status"], "partial")

    def test_unrelated_nested_policy_preserves_partially_identified_legacy_input_in_either_order(self):
        policy = self.root / ".research/policy.json"
        policy.unlink()
        restricted = self.root / "restricted/.research"
        restricted.mkdir(parents=True)
        (restricted / "policy.json").write_text(json.dumps({
            "version": 1, "resources": [{"match": "private.csv", "class": "private"}],
            "rules": {"private": {"model_egress": False, "network_egress": False}},
        }))
        receipt = self.root / self.receipt
        public = json.loads(receipt.read_text())
        for number, private_number in ((1, 2), (2, 1)):
            with self.subTest(order=number):
                public_id, private_id = f"RUN-{number}", f"RUN-{private_number}"
                receipt.with_name(public_id + ".json").write_text(json.dumps(dict(
                    public, id=public_id, inputs=[*public["inputs"], {}])))
                receipt.with_name(private_id + ".json").write_text(json.dumps(dict(
                    public, id=private_id, outputs=[{"result": "R2", "artifact": "restricted/private.csv"}])))
                report = self.explain()
                self.assertEqual([r["state"] for r in report["input_check"]["inputs"]], ["same"])
                self.assertEqual(report["input_check"]["coverage"], "partial")

    def test_changed_head_retries_then_discards_unstable_comparisons(self):
        stable = view.Reader.stable
        for invalidate in (1, 2):
            with self.subTest(invalidate=invalidate):
                calls = []

                def switch_before_stability_check(reader):
                    calls.append(None)
                    if len(calls) <= invalidate:
                        with self.input.open("a") as stream:
                            stream.write("more observations\n")
                        self.commit()
                    return stable(reader)

                with patch.object(view.Reader, "stable", switch_before_stability_check):
                    report = self.explain()
                self.assertEqual(len(calls), 2)
                if invalidate == 1:
                    self.assertEqual([r["state"] for r in report["input_check"]["inputs"]], ["changed"])
                else:
                    self.assertEqual(report["status"], "partial")
                    self.assertFalse(report["entries"])
                    self.assertFalse(report.get("input_check", {}).get("inputs"))
