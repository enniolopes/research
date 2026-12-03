"""Instruction navigation must resolve in the installed plugin, not the project."""
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]


class InstructionTopologyTests(unittest.TestCase):
    def test_status_dispatches_directly_to_model_view_in_both_skills(self):
        public = (ROOT / "skills/scientific-method/SKILL.md").read_text()
        operational = (ROOT / "skills/research-map/SKILL.md").read_text()
        for instructions in (public, operational):
            with self.subTest(skill=instructions.splitlines()[1]):
                status = re.search(r"^- `status`[^\n]*", instructions, re.M)
                self.assertIsNotNone(status)
                self.assertRegex(status.group(), r"view status\b[^`\n]*--audience model\b")
                self.assertNotRegex(status.group(), r"resume and validate|validate_all|supervise resume")
                self.assertNotIn("before the first research action", instructions.lower())

    def test_bare_invocation_enters_through_the_read_only_status_route(self):
        public = (ROOT / "skills/scientific-method/SKILL.md").read_text()
        routes = public.split("## Arguments and session UX", 1)[1].split("## ", 1)[0]
        default = re.search(r"^- No arguments[^\n]*", routes, re.M)
        self.assertIsNotNone(default, "the public skill needs an explicit default route")
        self.assertRegex(default.group(), r"— `status` → \[Guided continuation\]\(#guided-continuation\)")
        self.assertIn("\n### Guided continuation\n", public)
        self.assertLess(default.start(), routes.index("- anything else"))

    def test_documented_status_runs_from_study_without_host_variables(self):
        skill = ROOT / "skills/research-map"
        example, = (line for line in (skill / "SKILL.md").read_text().splitlines()
                    if line.startswith('"${RESEARCH_PYTHON}" ') and " view status --root " in line)
        with tempfile.TemporaryDirectory(prefix="research study ") as tmp:
            study = Path(tmp)
            (study / "RESEARCH.map").write_text(
                "## Layout\n- protocol: protocol.md\n## Question\n"
                "Timing? → `protocol.md#question`\n## Last session\n- Next: Obtain timestamps.\n")
            (study / "protocol.md").write_text("## Question\nAre departures late?\n")
            env = {**os.environ, "RESEARCH_MAP_DIR": str(skill), "RESEARCH_PYTHON": sys.executable}
            env.pop("CLAUDE_SKILL_DIR", None)
            result = subprocess.run(["sh", "-c", example], cwd=study, env=env,
                                    text=True, capture_output=True)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertIn("Are departures late?", result.stdout)
            self.assertIn("Obtain timestamps.", result.stdout)

    def test_public_closure_routes_reach_each_procedure(self):
        skill = ROOT / "skills/scientific-method"
        instructions = (skill / "SKILL.md").read_text()
        section = re.search(r"^## Closing the study deliverable\n(.*?)(?=^## |\Z)",
                            instructions, re.M | re.S)
        self.assertIsNotNone(section, "public skill needs a closure entry point")
        links = re.findall(r"\]\((reference/[\w-]+\.md)#([\w-]+)\)", section[1])
        self.assertEqual({path for path, _ in links}, {
            "reference/inference-and-revision.md", "reference/08-publication.md",
            "reference/external-review.md",
        })
        for path, anchor in links:
            headings = re.findall(r"^## (.+)$", (skill / path).read_text(), re.M)
            with self.subTest(path=path):
                self.assertIn(anchor, {heading.lower().replace(" ", "-") for heading in headings})

    def test_source_examples_use_the_selected_runtime(self):
        skill = ROOT / "skills/research-map"
        instructions = (skill / "reference/sources.md").read_text()
        commands = [line for line in instructions.splitlines()
                    if '"${RESEARCH_MAP_DIR}/scripts/research.py" ' in line]
        self.assertTrue(commands)
        with tempfile.TemporaryDirectory(prefix="research runtime ") as tmp:
            study = Path(tmp)
            # No python/python3 command is available; only the resolved interpreter is usable.
            env = {**os.environ, "PATH": tmp, "RESEARCH_MAP_DIR": str(skill),
                   "RESEARCH_PYTHON": sys.executable}
            for command in commands:
                with self.subTest(command=command):
                    # Exercise the documented launcher and subcommand, without publishing artifacts.
                    invocation = re.match(r'^(.+?scripts/research\.py"\s+\S+\s+\S+)', command)[1] + ' --help'
                    result = subprocess.run(["/bin/sh", "-c", invocation], cwd=study, env=env,
                                            text=True, capture_output=True)
                    self.assertEqual(result.returncode, 0, result.stderr)

    def test_phase_and_skill_reference_paths_resolve(self):
        surfaces = list((ROOT / "skills").glob("*/SKILL.md"))
        surfaces += list((ROOT / "skills/scientific-method/reference").glob("*.md"))
        surfaces += list((ROOT / "agents").glob("*.md"))
        for surface in surfaces:
            # Phase references are written relative to their parent skill.
            home = surface.parent.parent if surface.parent.name == "reference" else surface.parent
            pattern = r"(?<![\w/])(?:skills/[\w-]+/|research-map/|(?:\.\./)+[\w-]+/)?(?:reference|scripts|templates)/[\w./-]+\.(?:md|py|json|map)"
            for target in re.findall(pattern, surface.read_text()):
                base = ROOT if target.startswith("skills/") else surface.parent if target.startswith("../") else home
                with self.subTest(surface=surface.relative_to(ROOT), target=target):
                    self.assertTrue((base / target).is_file(), f"unreachable instruction: {target}")

    def test_frontmatter_plain_scalars_are_valid_yaml(self):
        # Hosts parse SKILL/agent frontmatter as YAML: an unquoted value containing ": " or " #" breaks loading.
        for surface in list((ROOT / "skills").glob("*/SKILL.md")) + list((ROOT / "agents").glob("*.md")):
            frontmatter = surface.read_text().split("---\n")[1]
            for key, value in re.findall(r"^([\w-]+):[ \t]+(.+)$", frontmatter, re.M):
                if value[0] in "'\"|>[{":
                    continue
                with self.subTest(surface=surface.relative_to(ROOT), key=key):
                    self.assertNotRegex(value, r": |:$| #", "quote this frontmatter value")

    def test_runtime_contracts_do_not_import_orchestration(self):
        import ast
        low_level = ["contracts.py", "git_integrity.py", "resources.py", "events.py", "review.py", "decision_graph.py"]
        forbidden = {"supervise", "research", "validate_all", "release", "supervision_state"}
        for name in low_level:
            tree = ast.parse((ROOT / "skills/research-map/scripts" / name).read_text())
            imports = set()
            for node in ast.walk(tree):
                if isinstance(node, ast.Import):
                    imports.update(x.name.split(".")[0] for x in node.names)
                elif isinstance(node, ast.ImportFrom) and node.module:
                    imports.add(node.module.split(".")[0])
            self.assertFalse(imports & forbidden, f"{name}: domain depends on orchestration")

    def test_readme_plugin_install_ids_match_marketplace(self):
        import json
        marketplace = json.loads((ROOT / ".claude-plugin/marketplace.json").read_text())
        plugin_names = {entry["name"] for entry in marketplace["plugins"]}
        install_ids = re.findall(r"(?:\bplugin\s+install\s+|\binstall\s+`)([\w-]+)@([\w.-]+)", (ROOT / "README.md").read_text())
        self.assertTrue(install_ids, "README has no plugin install IDs")
        for plugin, source in install_ids:
            with self.subTest(plugin=plugin, marketplace=source):
                self.assertIn(plugin, plugin_names)
                self.assertEqual(source, marketplace["name"])

    def test_marketplace_sources_are_relative_paths_or_objects(self):
        # Marketplace sync treats a string not starting with "./" (e.g. ".") as an external source and skips the plugin.
        import json
        marketplace = json.loads((ROOT / ".claude-plugin/marketplace.json").read_text())
        for entry in marketplace["plugins"]:
            with self.subTest(plugin=entry["name"]):
                source = entry["source"]
                self.assertTrue(source.startswith("./") if isinstance(source, str) else "source" in source, source)
