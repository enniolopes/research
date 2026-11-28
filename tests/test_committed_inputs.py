"""Committed comparisons use the frozen receipt and tree entries, never working data."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "skills/research-map/scripts"))
import view_native
from view_reader import Reader


class CommittedInputsTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.git("init", "-q")
        self.git("config", "user.name", "Research fixture")
        self.git("config", "user.email", "test@example.invalid")
        self.file = self.root / "data" / "table [2].csv"
        self.file.parent.mkdir()
        self.file.write_text("one\n")
        self.path = self.file.relative_to(self.root).as_posix()
        self.freeze = self.commit("freeze")
        (self.root / "aggregate").write_text("summary\n")
        self.run_commit = self.commit("output")

    def git(self, *args):
        return subprocess.check_output(["git", *args], cwd=self.root, text=True).strip()

    def commit(self, message):
        self.git("add", ".")
        self.git("commit", "-qm", message)
        return self.git("rev-parse", "HEAD")

    def prepare(self, *, root=None, **fields):
        root = root or self.root
        receipt = dict(id="RUN-1", inputs=[{"id": "DATA1", "path": self.path}],
                       outputs=[{"result": "R1", "artifact": "aggregate"}],
                       commit=self.run_commit, **fields)
        path = root / ".research/runs/RUN-1.json"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(receipt))
        reader = Reader()
        reader.input_versions = {}
        reader.incomplete_input_runs = set()
        revision = reader.watch_git(root)
        items = list(view_native.receipt_entries(reader, root, controlled=False))
        return reader, items, revision

    def compare(self, *, root=None, **fields):
        root = root or self.root
        reader, items, revision = self.prepare(root=root, **fields)
        self.assertTrue(hasattr(view_native, "committed_inputs"), "no directed input check is available")
        rows = view_native.committed_inputs(reader, root, items, revision)
        self.assertEqual(len(rows), 1)
        self.assertEqual(set(rows[0]), {"selector", "label", "state", "basis"})
        self.assertEqual(rows[0]["label"], "DATA1")
        self.assertNotIn(self.file, reader._files, "the comparison must not read working data")
        return rows[0]["state"], rows[0]["basis"]

    def test_working_change_and_committed_change_have_different_meanings(self):
        self.file.write_text("two\n")
        self.assertEqual(self.compare(execution_freeze=self.freeze), ("same", "execution_freeze"))
        self.commit("correct input")
        self.assertEqual(self.compare(execution_freeze=self.freeze), ("changed", "execution_freeze"))
        self.file.unlink()
        self.commit("remove input")
        self.assertEqual(self.compare(execution_freeze=self.freeze), ("absent", "execution_freeze"))

    def test_legacy_basis_is_explicit_and_an_invalid_freeze_never_falls_back(self):
        self.assertEqual(self.compare(), ("same", "run_commit"))
        for value in ("not-a-revision", "9" * 40, None):
            with self.subTest(value=value):
                self.assertEqual(self.compare(execution_freeze=value)[0], "unverified")

    def test_archive_cannot_substitute_for_a_different_execution_input(self):
        self.file.write_text("already different at archive\n")
        self.run_commit = self.commit("archive altered input")
        self.assertEqual(self.compare(execution_freeze=self.freeze)[0], "unverified")

    def test_freeze_and_archive_must_be_commit_objects_in_prospective_order(self):
        archived = self.run_commit
        self.git("branch", "deadbee", self.freeze)
        self.git("tag", "-a", "frozen", "-m", "annotated label", self.freeze)
        tag = self.git("rev-parse", "refs/tags/frozen")
        for freeze, archive in [(self.freeze, self.freeze), (archived, self.freeze),
                                ("deadbee", archived), (tag, archived)]:
            with self.subTest(freeze=freeze, archive=archive):
                self.run_commit = archive
                self.assertEqual(self.compare(execution_freeze=freeze)[0], "unverified")
        self.run_commit = tag
        self.assertEqual(self.compare()[0], "unverified")

    def test_unambiguous_abbreviated_ids_and_a_divergent_current_branch(self):
        self.git("checkout", "-q", "-b", "different-analysis", self.freeze)
        self.file.write_text("a divergent committed observation\n")
        self.commit("different study branch")
        self.run_commit = self.run_commit[:12]
        self.assertEqual(self.compare(execution_freeze=self.freeze[:12]), ("changed", "execution_freeze"))

    def test_non_regular_entries_and_wrong_repository_are_unverified(self):
        self.file.unlink()
        self.file.symlink_to("../aggregate")
        self.commit("replace input with link")
        self.assertEqual(self.compare(execution_freeze=self.freeze)[0], "unverified")
        nested = self.root / "other"
        nested.mkdir()
        self.assertEqual(self.compare(root=nested, execution_freeze=self.freeze)[0], "unverified")

    def test_missing_historical_blob_is_unverified_even_if_the_trees_agree(self):
        object_id = self.git("rev-parse", f"{self.freeze}:{self.path}")
        (self.root / ".git/objects" / object_id[:2] / object_id[2:]).unlink()
        self.assertEqual(self.compare(execution_freeze=self.freeze)[0], "unverified")

    def test_repeated_occurrences_share_git_queries_but_keep_separate_selectors(self):
        reader, items, revision = self.prepare(execution_freeze=self.freeze)
        receipt = self.root / ".research/runs/RUN-1.json"
        run = json.loads(receipt.read_text())
        run["inputs"] *= 20
        receipt.write_text(json.dumps(run))
        items = list(view_native.receipt_entries(reader, self.root, controlled=False))
        with patch.object(view_native, "offline_tree_git", wraps=view_native.offline_tree_git) as queries:
            results = view_native.committed_inputs(reader, self.root, items, revision)
        self.assertEqual(len({r["selector"] for r in results}), 20)
        self.assertEqual({r["state"] for r in results}, {"same"})
        self.assertEqual(sum("ls-tree" in c.args for c in queries.call_args_list), 2)

    def test_selected_run_can_distinguish_partial_and_empty_input_lists(self):
        reader, _, _ = self.prepare(execution_freeze=self.freeze)
        path = self.root / ".research/runs/RUN-1.json"
        for n, inputs in [(1, []), (2, [self.path, {}]), (3, None)]:
            run = {"id": f"RUN-{n}", "outputs": []}
            if inputs is not None:
                run["inputs"] = inputs
            path.with_name(f"RUN-{n}.json").write_text(json.dumps(run))
        visible = list(view_native.receipt_entries(reader, self.root, controlled=False))
        labels = [entry["label"] for entry in visible if entry["selector"] in reader.incomplete_input_runs]
        self.assertEqual(labels, ["RUN-2", "RUN-3"])

    def test_policy_checks_the_full_receipt_filename(self):
        self.path = "data/observations#appendix.csv"
        reader, _, revision = self.prepare(execution_freeze=self.freeze)
        with patch.object(reader, "permits", side_effect=lambda path: path.name != "observations#appendix.csv"):
            visible = list(view_native.receipt_entries(reader, self.root, controlled=True))
        self.assertEqual(visible, [])
        self.assertNotIn("observations", str(reader.issues))
        self.assertEqual(view_native.committed_inputs(reader, self.root, visible, revision), [])

    def test_treeless_clone_stays_offline_even_with_transport_specific_allow(self):
        self.git("config", "uploadpack.allowFilter", "true")
        with tempfile.TemporaryDirectory() as tmp:
            clone = Path(tmp) / "partial"
            subprocess.run(["git", "clone", "-q", "--filter=tree:0", "--no-checkout",
                            self.root.as_uri(), str(clone)], check=True)
            subprocess.run(["git", "-C", str(clone), "config", "protocol.file.allow", "always"], check=True)
            pack_dir = clone / ".git/objects/pack"
            before = set(pack_dir.glob("*.pack"))
            objects = view_native.input_objects(clone, {self.freeze: {self.path}})
            self.assertEqual(set(pack_dir.glob("*.pack")), before)
            self.assertIsNone(objects.get((self.freeze, self.path)))
            self.assertIsNone(view_native.frozen_hypothesis(Reader(), clone, self.freeze, "H1"))
            self.assertEqual(set(pack_dir.glob("*.pack")), before)

    def test_unselected_occurrences_trigger_no_git_comparisons(self):
        reader, items, revision = self.prepare(execution_freeze=self.freeze)
        selected = [item for item in items if item["kind"] == "result"]
        self.assertTrue(hasattr(view_native, "committed_inputs"), "no directed input check is available")
        with patch.object(view_native, "offline_tree_git", side_effect=AssertionError("unnecessary Git query")):
            self.assertEqual(view_native.committed_inputs(reader, self.root, selected, revision), [])
