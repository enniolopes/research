"""Execute installed-skill examples; this does not test model adherence."""
import json
import os
from pathlib import Path
import re
import shlex
import subprocess
import sys
import tempfile
import unittest


SKILL = Path(__file__).resolve().parents[1] / "skills/research-map"
sys.path.insert(0, str(SKILL / "scripts"))
import policy


class DocumentedInvocationTests(unittest.TestCase):
    def probe(self):
        text = (SKILL / "SKILL.md").read_text()
        section = re.search(r"### Runtime invocation\n(.*?)(?=\n### |\n## |\Z)", text, re.S)
        self.assertIsNotNone(section, "missing shared interpreter discovery procedure")
        block = re.search(r"```bash\n(.*?)```", section[1], re.S)
        self.assertIsNotNone(block)
        return block[1]

    def document_command(self):
        commands = [line for line in (SKILL / "SKILL.md").read_text().splitlines()
                    if line.startswith('"${RESEARCH_PYTHON}" ') and " view status --document " in line]
        self.assertEqual(len(commands), 1, "need an executable standalone-document example")
        return commands[0]

    def test_interpreter_probe_handles_available_names_and_rejects_unsupported(self):
        probe = self.probe()
        for names, rejected, success in [(("python3",), (), True), (("python",), (), True),
                                         (("python",), ("python3",), True),
                                         ((), ("python3", "python"), False), ((), (), False)]:
            with self.subTest(names=names, rejected=rejected), tempfile.TemporaryDirectory() as tmp:
                root = Path(tmp)
                for name in names:
                    (root / name).symlink_to(sys.executable)
                for name in rejected:
                    stub = root / name
                    stub.write_text("#!/bin/sh\nexec " + shlex.quote(sys.executable)
                                    + " -c 'import sys; sys.version_info = (3, 9); exec(sys.argv[1])' \"$2\"\n")
                    stub.chmod(0o755)
                result = subprocess.run(
                    ["/bin/sh", "-c", probe + '\n"${RESEARCH_PYTHON}" -c "print(73129)"'],
                    env={**os.environ, "PATH": tmp}, text=True, capture_output=True)
                self.assertEqual(result.returncode == 0, success, result.stderr)
                self.assertEqual("73129" in result.stdout, success)
                if not success:
                    self.assertIn("Python 3.10+", result.stderr)

    def test_document_example_selects_requested_file_and_respects_policy(self):
        script = self.probe() + "\n" + self.document_command() + " --format json"
        with tempfile.TemporaryDirectory(prefix="study with spaces ") as tmp:
            root = Path(tmp)
            document = root / "current conclusion.md"
            document.write_text("## Conclusion\nREQUESTED DOCUMENT\n")
            (root / "RESEARCH-STUDY.md").write_text("## Conclusion\nOTHER STUDY\n")
            env = {**os.environ, "RESEARCH_MAP_DIR": str(SKILL), "RESEARCH_DOCUMENT": str(document)}
            (root / ".research").mkdir()
            for denied in (False, True):
                with self.subTest(denied=denied):
                    (root / ".research/policy.json").write_text(json.dumps({
                        "version": 1, "resources": [{"match": document.name, "class": "restricted"}],
                        "rules": {"restricted": {"model_egress": not denied, "network_egress": False}},
                    }))
                    self.assertEqual(policy.load_policy(root)[1].status, "PASS")
                    result = subprocess.run(["/bin/sh", "-c", script], cwd=root, env=env,
                                            text=True, capture_output=True)
                    self.assertEqual(result.returncode, 0, result.stderr)
                    report = json.loads(result.stdout)
                    self.assertEqual(report["snapshot"]["input"], "document")
                    self.assertNotIn("OTHER STUDY", result.stdout)
                    self.assertEqual("REQUESTED DOCUMENT" in result.stdout, not denied)
                    self.assertEqual(report["status"], "partial" if denied else "complete")

    def test_other_runtime_examples_start_with_only_python_available(self):
        sources = [SKILL.parent / "research-graph/SKILL.md"] + [
            SKILL / "reference" / name for name in
            ("supervision.md", "execution-spec.md", "capability-policy.md")]
        with tempfile.TemporaryDirectory() as tmp:
            (Path(tmp) / "python").symlink_to(sys.executable)
            env = {**os.environ, "PATH": tmp, "RESEARCH_MAP_DIR": str(SKILL),
                   "RESEARCH_GRAPH_DIR": str(SKILL.parent / "research-graph")}
            for source in sources:
                commands = [line for line in source.read_text().splitlines()
                            if re.match(r'^(?:python3|"\$\{RESEARCH_PYTHON\}") ', line)]
                self.assertTrue(commands, source)
                for command in commands:
                    with self.subTest(source=source.name, command=command):
                        result = subprocess.run(
                            ["/bin/sh", "-c", self.probe() + "\n" + command + " --help"],
                            cwd=tmp, env=env, text=True, capture_output=True)
                        self.assertEqual(result.returncode, 0, result.stderr)
                        self.assertIn("usage:", result.stdout.lower())


if __name__ == "__main__":
    unittest.main()
