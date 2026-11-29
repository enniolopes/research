#!/usr/bin/env python3
"""Mechanical epistemic checks for Research. Standard library only."""

from __future__ import annotations

import importlib.util
import json
import re
import subprocess
import sys
from dataclasses import dataclass, field
from pathlib import Path

try:
    from research_markdown import prose_lines
except ModuleNotFoundError:
    _md_spec = importlib.util.spec_from_file_location("research_markdown", Path(__file__).with_name("research_markdown.py"))
    assert _md_spec and _md_spec.loader
    _markdown = importlib.util.module_from_spec(_md_spec)
    _md_spec.loader.exec_module(_markdown)
    prose_lines = _markdown.prose_lines


try:
    from git_integrity import unchanged_history
except ModuleNotFoundError:
    _integrity_spec = importlib.util.spec_from_file_location("git_integrity", Path(__file__).with_name("git_integrity.py"))
    assert _integrity_spec and _integrity_spec.loader
    _integrity = importlib.util.module_from_spec(_integrity_spec)
    sys.modules["git_integrity"] = _integrity
    _integrity_spec.loader.exec_module(_integrity)
    unchanged_history = _integrity.unchanged_history


try:
    import execute as execution
except ModuleNotFoundError:
    _execution_spec = importlib.util.spec_from_file_location(
        "execute", Path(__file__).with_name("execute.py")
    )
    assert _execution_spec and _execution_spec.loader
    execution = importlib.util.module_from_spec(_execution_spec)
    sys.modules["execute"] = execution
    _execution_spec.loader.exec_module(execution)

EMPTY = {"", "-", "—", "none", "n/a", "na", "tbd", "?"}
H_HEADING = re.compile(r"^##\s+(H\d+)\s*$", re.M)
ASSUMPTION_ROW = re.compile(r"^\|\s*(A\d+)\s*\|\s*([^|]+?)\s*\|\s*(K\d+)\s*\|\s*([^|]+?)\s*\|\s*$", re.M)
CLAIM = re.compile(r"<!--\s*claim:(C\d+)\s+(?:inference:(I\d+)\s+)?result:(R\d+)(?:\s+decides:(H\d+))?\s*-->", re.I)
COMMIT = re.compile(r"^[0-9a-f]{7,40}$", re.I)
RUN_MODES = {"confirmatory", "exploratory", "validation"}  # validation is accepted for historical receipts
ANALYSIS_ROLES = {"primary", "sensitivity", "specification", "diagnostic"}
DATA_ROLES = {"discovery", "confirmatory", "validation"}


@dataclass
class Result:
    name: str
    status: str = "PASS"
    summary: str = ""
    lines: list[str] = field(default_factory=list)

    def fail(self, line: str) -> None:
        self.status = "FAIL"
        self.lines.append(line)

    def unverified(self, summary: str) -> None:
        if self.status == "PASS":
            self.status = "NOT_VERIFIED"
        self.summary = summary


def field_value(body: str, name: str) -> str:
    match = re.search(r"^ {0,3}" + re.escape(name) + r"[ \t]*:([^\r\n]*)", body, re.I | re.M)
    return match.group(1).strip() if match else ""


def protocol_identifies(text: str, hypothesis: str) -> bool:
    token = re.compile(r"\b" + re.escape(hypothesis) + r"\b")
    return any(token.search(line) for line in prose_lines(text.splitlines(), hide_comments=True)
               if not line.startswith(("    ", "\t")))


def h_blocks(text: str) -> list[tuple[str, str]]:
    text = "\n".join(prose_lines(text.splitlines(), hide_comments=True))
    matches = list(H_HEADING.finditer(text))
    out: list[tuple[str, str]] = []
    for index, match in enumerate(matches):
        end = matches[index + 1].start() if index + 1 < len(matches) else len(text)
        out.append((match.group(1).upper(), text[match.end():end]))
    return out


def parse_layout_text(text: str) -> dict[str, list[str]]:
    match = re.search(r"(?ms)^## Layout\s*$\n(.*?)(?=^## |\Z)", text)
    out: dict[str, list[str]] = {}
    if not match:
        return out
    for line in match.group(1).splitlines():
        item = re.match(r"^\s*[-*]\s*([a-z]+)\s*:\s*(.+)$", line)
        if item:
            out[item.group(1)] = [p.strip().strip("`") for p in item.group(2).split(",") if p.strip()]
    return out


def parse_layout(map_path: Path) -> dict[str, list[str]]:
    return parse_layout_text(map_path.read_text(encoding="utf-8", errors="replace"))


def protocol_path(layout: dict[str, list[str]]) -> str:
    return (layout.get("protocol") or ["protocol.md"])[0]


def frozen_protocol_path(root: Path, revision: str, map_path: Path) -> str | None:
    """Use the map in the freeze. Before a map existed the conventional path was protocol.md."""
    try:
        relative = map_path.absolute().relative_to(root.absolute()).as_posix()
    except ValueError:
        return None
    entry = git(root, "--literal-pathspecs", "ls-tree", "-z", revision, "--", relative)
    if entry.returncode:
        return None
    if not entry.stdout:
        return "protocol.md"
    if not entry.stdout.startswith(("100644 blob ", "100755 blob ")):
        return None
    data = show_bytes(root, revision, relative)
    return protocol_path(parse_layout_text(data.decode("utf-8", errors="replace"))) if data is not None else None


def plan_entry(body: str) -> dict:
    origins = re.findall(r"^ {0,3}Generated from[ \t]*:(.*)$", body, re.I | re.M)
    generated = ", ".join(value.strip() for value in origins)
    generated_ids = re.findall(r"\bDATA\d+\b", generated.upper())
    origin_known = len(origins) == 1 and (
        generated.lower() == "none" or re.fullmatch(r"DATA\d+(?:\s*,\s*DATA\d+)*", generated, re.I) is not None
    )
    assumptions = [
        {"id": assumption.upper(), "text": text.strip(), "check": check.upper(), "failure": failure.strip()}
        for assumption, text, check, failure in ASSUMPTION_ROW.findall(body)
    ]
    primary = field_value(body, "Primary test").upper()
    mentioned_tests = {x.upper() for x in re.findall(r"\bT\d+\b", body, re.I)}
    if primary:
        mentioned_tests.add(primary)
    return {
        "estimand": field_value(body, "Estimand").upper(),
        "primary_test": primary,
        "mode": field_value(body, "Mode").lower(),
        "generated_raw": generated,
        "origin_known": origin_known,
        "generated_from": generated_ids,
        "dependence": field_value(body, "Dependence"),
        "may_claim": field_value(body, "May claim"),
        "may_not_claim": field_value(body, "May not claim"),
        "confirmed": field_value(body, "CONFIRMED when"),
        "refuted": field_value(body, "REFUTED when"),
        "inconclusive": field_value(body, "INCONCLUSIVE when"),
        "assumptions": assumptions,
        "tests": mentioned_tests,
    }


def parse_plan_text(text: str) -> dict[str, dict]:
    return {hypothesis: plan_entry(body) for hypothesis, body in h_blocks(text)}


def parse_plan(root: Path) -> tuple[dict[str, dict], str, str]:
    path = root / "analysis-plan.md"
    if not path.is_file():
        return {}, "", ""
    text = path.read_text(encoding="utf-8", errors="replace")
    return parse_plan_text(text), field_value(text, "Freeze"), text


def is_empty(value: str) -> bool:
    return value.strip().strip("*`").lower() in EMPTY


def check_commitment_fields(result: Result, plan: dict, label: str) -> None:
    for key, display in [
        ("dependence", "Dependence"),
        ("may_claim", "May claim"),
        ("may_not_claim", "May not claim"),
        ("confirmed", "CONFIRMED when"),
        ("refuted", "REFUTED when"),
        ("inconclusive", "INCONCLUSIVE when"),
    ]:
        if is_empty(plan[key]):
            result.fail(f"{label}: `{display}:` is missing or unresolved")


def check_plan(root: Path, *, exposure_target: str | None = None) -> tuple[Result, dict[str, dict], str]:
    result = Result("plan")
    index, freeze, text = parse_plan(root)
    path = root / "analysis-plan.md"
    if not path.is_file():
        result.unverified("no analysis-plan.md; required before an analysis fit")
        return result, index, freeze
    blocks = h_blocks(text)
    if not blocks:
        result.fail("analysis-plan.md: no `## H<n>` hypothesis blocks")
        return result, index, freeze
    block_ids = [hypothesis for hypothesis, _ in blocks]
    duplicates = sorted({item for item in block_ids if block_ids.count(item) > 1})
    for duplicate in duplicates:
        result.fail(f"analysis-plan.md: duplicate hypothesis block {duplicate}")

    for hypothesis, plan in index.items():
        label = f"analysis-plan.md:{hypothesis}"
        estimand = plan["estimand"]
        test = plan["primary_test"]
        if not re.fullmatch(r"E\d+", estimand):
            result.fail(f"{label}: `Estimand:` must be E<n>, not {estimand or 'missing'}")
        if not re.fullmatch(r"T\d+", test):
            result.fail(f"{label}: `Primary test:` must be T<n>, not {test or 'missing'}")
        if plan["mode"] not in {"confirmatory", "exploratory"}:
            result.fail(f"{label}: Mode must be confirmatory or exploratory")
        check_commitment_fields(result, plan, label)
        if not plan["assumptions"]:
            result.fail(f"{label}: no `A<n> | assumption | K<n> | failure action` row")
        seen_a: set[str] = set()
        seen_k: set[str] = set()
        for assumption in plan["assumptions"]:
            if assumption["id"] in seen_a:
                result.fail(f"{label}: duplicate assumption {assumption['id']}")
            if assumption["check"] in seen_k:
                result.fail(f"{label}: duplicate check {assumption['check']}")
            seen_a.add(assumption["id"])
            seen_k.add(assumption["check"])
            if is_empty(assumption["text"]):
                result.fail(f"{label}: {assumption['id']} has no assumption text")
            if is_empty(assumption["failure"]):
                result.fail(f"{label}: {assumption['check']} has no prospective failure action")
        generated_raw = plan["generated_raw"]
        if plan["mode"] == "confirmatory" and not plan["origin_known"]:
            if exposure_target is None or hypothesis == exposure_target:
                result.unverified("confirmatory origin requires clarification")
                result.lines.append(f"{label}: declare one `Generated from: none | DATA<n>, ...` before confirmatory execution")
        elif not generated_raw:
            result.fail(f"{label}: missing `Generated from: none | DATA<n>, ...`")
        elif generated_raw.lower() not in EMPTY and not plan["generated_from"]:
            result.fail(f"{label}: Generated from must use DATA<n> ids or `none`")

    freeze_state = freeze.strip().lower()
    if freeze_state not in {"none", "frozen"}:
        result.fail("analysis-plan.md: `Freeze:` must be `none` or `frozen`; commit identity belongs in run manifests")
    elif freeze_state == "none":
        result.unverified(f"{len(index)} hypothesis block(s); plan is not frozen yet")
    elif result.status == "PASS":
        result.summary = f"{len(index)} hypothesis block(s); freeze marker frozen"
    return result, index, freeze


def git(root: Path, *args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(["git", *args], cwd=root, capture_output=True, text=True)


def repo_path(root: Path, raw: str) -> Path | None:
    path = Path(raw)
    if path.is_absolute():
        return None
    root = root.resolve()
    resolved = (root / path).resolve()
    try:
        resolved.relative_to(root)
    except ValueError:
        return None
    return resolved


def git_available(root: Path) -> bool:
    try:
        return git(root, "rev-parse", "--is-inside-work-tree").returncode == 0
    except OSError:
        return False


def commit_exists(root: Path, ref: str) -> bool:
    return bool(COMMIT.fullmatch(ref)) and git(root, "cat-file", "-e", f"{ref}^{{commit}}").returncode == 0


def is_ancestor(root: Path, ancestor: str, descendant: str) -> bool:
    return git(root, "merge-base", "--is-ancestor", ancestor, descendant).returncode == 0


def show(root: Path, ref: str, path: str) -> str | None:
    result = git(root, "show", f"{ref}:{path}")
    return result.stdout if result.returncode == 0 else None


def show_bytes(root: Path, ref: str, path: str) -> bytes | None:
    result = subprocess.run(["git", "show", f"{ref}:{path}"], cwd=root, capture_output=True)
    return result.stdout if result.returncode == 0 else None


def path_exists_at(root: Path, ref: str, path: str) -> bool:
    return git(root, "cat-file", "-e", f"{ref}:{path}").returncode == 0


def object_id_at(root: Path, ref: str, path: str) -> str:
    result = git(root, "rev-parse", f"{ref}:{path}")
    return result.stdout.strip() if result.returncode == 0 else ""


def first_added_commit(root: Path, path: str) -> str:
    """Return the earliest commit that added this path, or an empty string."""
    result = git(root, "log", "--diff-filter=A", "--format=%H", "--", path)
    if result.returncode != 0:
        return ""
    commits = [line.strip() for line in result.stdout.splitlines() if line.strip()]
    return commits[-1] if commits else ""


def changed_paths(root: Path, before: str, after: str) -> set[str] | None:
    result = git(root, "diff", "--name-only", f"{before}..{after}", "--")
    if result.returncode != 0:
        return None
    return {line.strip() for line in result.stdout.splitlines() if line.strip()}


def load_runs(root: Path) -> tuple[list[tuple[Path, dict]], list[str]]:
    runs: list[tuple[Path, dict]] = []
    errors: list[str] = []
    run_dir = root / ".research" / "runs"
    if not run_dir.is_dir():
        return runs, errors
    for path in sorted(run_dir.glob("*.json")):
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except json.JSONDecodeError as exc:
            errors.append(f"{path.relative_to(root)}: invalid JSON ({exc})")
            continue
        if not isinstance(data, dict):
            errors.append(f"{path.relative_to(root)}: JSON root must be an object")
            continue
        runs.append((path, data))
    return runs, errors


def check_runs(root: Path, map_path: Path) -> tuple[Result, dict[str, dict], dict[str, dict]]:
    result = Result("runs")
    runs, parse_errors = load_runs(root)
    for error in parse_errors:
        result.fail(error)
    if not runs:
        if result.status != "FAIL":
            result.unverified("no .research/runs/*.json manifests")
        return result, {}, {}

    have_git = git_available(root)
    run_index: dict[str, dict] = {}
    result_index: dict[str, dict] = {}
    seen_results: set[str] = set()
    data_fingerprints: dict[str, set[str]] = {}
    temporal_unverified = 0

    for path, data in runs:
        rel = str(path.relative_to(root))
        run_id = str(data.get("id", "")).upper()
        if not re.fullmatch(r"RUN-\d+", run_id):
            result.fail(f"{rel}: id must be RUN-<n>")
            continue
        if run_id in run_index:
            result.fail(f"{rel}: duplicate run id {run_id}")

        mode = str(data.get("mode", "")).lower()
        analysis_role = str(data.get("analysis_role", "")).lower()
        if mode not in RUN_MODES:
            result.fail(f"{rel}: mode must be one of {sorted(RUN_MODES)}")
        if mode == "confirmatory" and analysis_role not in ANALYSIS_ROLES:
            result.fail(f"{rel}: confirmatory analysis_role must be one of {sorted(ANALYSIS_ROLES)}")
        # Historical exploratory/validation receipts may carry analysis_role under the pre-0.10 schema.
        # It has no confirmatory authority and is ignored for those modes.

        hypothesis = str(data.get("hypothesis", "")).upper()
        estimand = str(data.get("estimand", "")).upper()
        test = str(data.get("test", "")).upper()
        if not re.fullmatch(r"H\d+", hypothesis):
            result.fail(f"{rel}: hypothesis must be H<n>")
        if not re.fullmatch(r"E\d+", estimand):
            result.fail(f"{rel}: estimand must be E<n>")
        if not re.fullmatch(r"T\d+", test):
            result.fail(f"{rel}: test must be T<n>")

        commit = str(data.get("commit", ""))
        protocol_freeze = str(data.get("protocol_freeze", ""))
        plan_freeze = str(data.get("analysis_plan_freeze", ""))
        execution_freeze = str(data.get("execution_freeze", ""))
        execution_spec_id = str(data.get("execution_spec", "")).upper().strip()
        registration = str(data.get("registration", "")).strip()
        frozen_primary = ""
        frozen_generated: list[str] = []
        frozen_origin_known = False
        frozen_tests: set[str] = set()
        temporal_ready = False
        execution_ready = False
        frozen_execution_inputs: set[str] | None = None
        frozen_execution_outputs: set[str] | None = None

        if not COMMIT.fullmatch(commit):
            result.fail(f"{rel}: commit must be a git commit id")
        elif have_git and not commit_exists(root, commit):
            result.fail(f"{rel}: git commit {commit} does not exist")

        receipt_commit = first_added_commit(root, rel) if have_git else ""
        legacy_execution_receipt = False
        if receipt_commit:
            history_status, history_detail = unchanged_history(root, rel, receipt_commit)
            if history_status != "PASS":
                result.fail(history_detail)
            first_receipt = show(root, receipt_commit, rel)
            current_receipt = path.read_text(encoding="utf-8", errors="replace")
            if first_receipt is None:
                result.fail(f"{rel}: first receipt commit {receipt_commit} cannot be read")
            else:
                if current_receipt != first_receipt:
                    result.fail(f"{rel}: run receipt changed after first commit {receipt_commit}; create a new RUN id instead of rewriting execution history")
                try:
                    initial_receipt = json.loads(first_receipt)
                except json.JSONDecodeError:
                    result.fail(f"{rel}: first committed run receipt at {receipt_commit} is invalid JSON")
                else:
                    legacy_execution_receipt = (
                        isinstance(initial_receipt, dict)
                        and not str(initial_receipt.get("execution_freeze", "")).strip()
                    )
        elif have_git:
            temporal_unverified += 1
            result.lines.append(f"{rel}: receipt is not yet committed; append-only receipt check NOT_VERIFIED")

        if (
            receipt_commit
            and COMMIT.fullmatch(commit)
            and commit_exists(root, commit)
            and (commit == receipt_commit or not is_ancestor(root, commit, receipt_commit))
        ):
            result.fail(
                f"{rel}: run commit {commit} is not an ancestor of first receipt commit {receipt_commit}; "
                "the receipt must be recorded after the run it describes"
            )

        if mode == "confirmatory":
            if registration.lower() in EMPTY:
                result.fail(f"{rel}: confirmatory run requires a recorded registration reference")
            for label, ref in [("protocol_freeze", protocol_freeze), ("analysis_plan_freeze", plan_freeze)]:
                if not COMMIT.fullmatch(ref):
                    result.fail(f"{rel}: confirmatory {label} must be a git commit id")
            if not COMMIT.fullmatch(execution_freeze):
                if legacy_execution_receipt and not execution_freeze:
                    temporal_unverified += 1
                    result.lines.append(f"{rel}: legacy receipt predates execution-freeze contract; executable commitment NOT_VERIFIED")
                else:
                    result.fail(f"{rel}: confirmatory execution_freeze must be a git commit id")
            if have_git and all(COMMIT.fullmatch(value) for value in (commit, protocol_freeze, plan_freeze)):
                missing = [ref for ref in (protocol_freeze, plan_freeze) if not commit_exists(root, ref)]
                for ref in missing:
                    result.fail(f"{rel}: git commit {ref} does not exist")
                if not missing:
                    temporal_ready = True
                    if not is_ancestor(root, protocol_freeze, commit):
                        result.fail(f"{rel}: protocol freeze {protocol_freeze} does not predate run commit {commit}")
                    if not is_ancestor(root, plan_freeze, commit):
                        result.fail(f"{rel}: analysis-plan freeze {plan_freeze} does not predate run commit {commit}")
                    frozen_plan = show(root, plan_freeze, "analysis-plan.md")
                    if frozen_plan is None:
                        result.fail(f"{rel}: analysis-plan.md does not exist at freeze {plan_freeze}")
                    else:
                        frozen_index = parse_plan_text(frozen_plan)
                        if hypothesis not in frozen_index:
                            result.fail(f"{rel}: {hypothesis} did not exist in the frozen analysis plan")
                        else:
                            frozen_entry = frozen_index[hypothesis]
                            check_commitment_fields(result, frozen_entry, f"{rel}: {hypothesis} at freeze {plan_freeze}")
                            frozen_primary = frozen_entry["primary_test"]
                            frozen_generated = frozen_entry["generated_from"]
                            frozen_origin_known = frozen_entry["origin_known"]
                            frozen_tests = frozen_entry["tests"]
                            if frozen_entry["mode"] != "confirmatory":
                                result.fail(f"{rel}: {hypothesis} was not confirmatory at analysis-plan freeze {plan_freeze}")
                            if estimand != frozen_entry["estimand"]:
                                result.fail(f"{rel}: estimand {estimand} disagrees with frozen {hypothesis} estimand {frozen_entry['estimand']}")
                            if analysis_role == "primary" and test != frozen_primary:
                                result.fail(f"{rel}: primary run uses {test}, but frozen primary test is {frozen_primary or 'missing'}")
                            elif analysis_role != "primary" and test not in frozen_tests:
                                result.fail(f"{rel}: {analysis_role} test {test} was not named in {hypothesis}'s frozen analysis plan")
                    protocol = frozen_protocol_path(root, protocol_freeze, map_path)
                    frozen_protocol = show(root, protocol_freeze, protocol) if protocol is not None else None
                    if protocol is None:
                        temporal_unverified += 1
                        result.lines.append(f"{rel}: protocol path at freeze {protocol_freeze} could not be verified")
                    elif frozen_protocol is None:
                        result.fail(f"{rel}: protocol `{protocol}` does not exist at freeze {protocol_freeze}")
                    elif not protocol_identifies(frozen_protocol, hypothesis):
                        result.fail(f"{rel}: {hypothesis} is not identifiable in frozen protocol `{protocol}`")

                    if COMMIT.fullmatch(execution_freeze):
                        if not commit_exists(root, execution_freeze):
                            result.fail(f"{rel}: git commit {execution_freeze} does not exist")
                        else:
                            ordering_ok = True
                            if execution_freeze == commit:
                                ordering_ok = False
                                result.fail(f"{rel}: execution freeze must strictly predate run commit {commit}")
                            if not is_ancestor(root, protocol_freeze, execution_freeze):
                                ordering_ok = False
                                result.fail(f"{rel}: protocol freeze {protocol_freeze} does not predate execution freeze {execution_freeze}")
                            if not is_ancestor(root, plan_freeze, execution_freeze):
                                ordering_ok = False
                                result.fail(f"{rel}: analysis-plan freeze {plan_freeze} does not predate execution freeze {execution_freeze}")
                            if not is_ancestor(root, execution_freeze, commit):
                                ordering_ok = False
                                result.fail(f"{rel}: execution freeze {execution_freeze} does not predate run commit {commit}")
                            execution_ready = ordering_ok
            elif not have_git:
                temporal_unverified += 1
                result.lines.append(f"{rel}: git unavailable/not a work tree; temporal ancestry NOT_VERIFIED")
        else:
            # Non-confirmatory history is not judged against the current plan: a later REOPEN may
            # legitimately change or remove the hypothesis/estimand that existed when this run occurred.
            if have_git and COMMIT.fullmatch(commit) and commit_exists(root, commit):
                temporal_ready = True
            elif not have_git and COMMIT.fullmatch(commit):
                temporal_unverified += 1
                result.lines.append(f"{rel}: git unavailable/not a work tree; run commit provenance NOT_VERIFIED")

        if execution_spec_id:
            if not execution.EXECUTION_ID.fullmatch(execution_spec_id):
                result.fail(f"{rel}: execution_spec must be EXEC-<n>")
            if not COMMIT.fullmatch(execution_freeze):
                result.fail(f"{rel}: execution_spec requires a valid execution_freeze commit")
            elif have_git and COMMIT.fullmatch(commit) and commit_exists(root, commit):
                if not commit_exists(root, execution_freeze):
                    result.fail(f"{rel}: execution freeze {execution_freeze} does not exist")
                elif mode != "confirmatory":
                    ordering_ok = True
                    if execution_freeze == commit:
                        ordering_ok = False
                        result.fail(f"{rel}: execution freeze must strictly predate run commit {commit}")
                    elif not is_ancestor(root, execution_freeze, commit):
                        ordering_ok = False
                        result.fail(
                            f"{rel}: execution freeze {execution_freeze} does not predate run commit {commit}"
                        )
                    execution_ready = ordering_ok
                if commit_exists(root, execution_freeze):
                    spec_path = f".research/executions/{execution_spec_id}.json"
                    frozen_spec_text = show(root, execution_freeze, spec_path)
                    if frozen_spec_text is None:
                        result.fail(
                            f"{rel}: execution spec {execution_spec_id} does not exist at execution freeze {execution_freeze}"
                        )
                    else:
                        try:
                            frozen_spec_data = json.loads(frozen_spec_text)
                        except json.JSONDecodeError:
                            result.fail(
                                f"{rel}: execution spec {execution_spec_id} is invalid JSON at execution freeze"
                            )
                        else:
                            spec_result, frozen_spec = execution.validate_spec(
                                frozen_spec_data, filename=spec_path
                            )
                            if spec_result.status == "FAIL" or frozen_spec is None:
                                for line in spec_result.lines:
                                    result.fail(f"{rel}: frozen {line}")
                            elif frozen_spec["id"] != execution_spec_id:
                                result.fail(
                                    f"{rel}: frozen execution spec id {frozen_spec['id']} does not match {execution_spec_id}"
                                )
                            else:
                                frozen_execution_inputs = set(frozen_spec["inputs"])
                                frozen_execution_outputs = set(frozen_spec["outputs"])
            elif not have_git:
                temporal_unverified += 1
                result.lines.append(
                    f"{rel}: git unavailable/not a work tree; execution-spec binding NOT_VERIFIED"
                )

        run_record = dict(data)
        run_record["_receipt_path"] = rel
        run_record["_frozen_primary_test"] = frozen_primary
        run_record["_frozen_generated_from"] = frozen_generated
        run_record["_frozen_origin_known"] = frozen_origin_known
        run_index[run_id] = run_record

        inputs = data.get("inputs", [])
        if not isinstance(inputs, list):
            result.fail(f"{rel}: inputs must be a list")
            inputs = []
        input_paths: set[str] = set()
        for item in inputs:
            if not isinstance(item, dict):
                result.fail(f"{rel}: each input must be an object with id/path/role")
                continue
            data_id = str(item.get("id", "")).upper()
            data_path = str(item.get("path", ""))
            role = str(item.get("role", "")).lower()
            if not re.fullmatch(r"DATA\d+", data_id):
                result.fail(f"{rel}: input id must be DATA<n>")
            if not data_path:
                result.fail(f"{rel}: input {data_id or '?'} has no path")
            else:
                input_paths.add(data_path)
                resolved_input = repo_path(root, data_path)
                if resolved_input is None:
                    result.fail(f"{rel}: input {data_id or '?'} path `{data_path}` escapes repository root")
                elif not resolved_input.exists():
                    result.fail(f"{rel}: input {data_id or '?'} path `{data_path}` does not exist")
            if role not in DATA_ROLES:
                result.fail(f"{rel}: input {data_id or '?'} role must be one of {sorted(DATA_ROLES)}")
            if temporal_ready and data_path and not path_exists_at(root, commit, data_path):
                result.fail(f"{rel}: input {data_id or '?'} `{data_path}` did not exist at run commit {commit}")
            elif temporal_ready and data_path and re.fullmatch(r"DATA\d+", data_id):
                fingerprint = object_id_at(root, commit, data_path)
                if fingerprint:
                    data_fingerprints.setdefault(data_id, set()).add(fingerprint)
            if execution_ready and data_path and not path_exists_at(root, execution_freeze, data_path):
                result.fail(f"{rel}: input {data_id or '?'} `{data_path}` did not exist at execution freeze {execution_freeze}")

        if frozen_execution_inputs is not None and input_paths != frozen_execution_inputs:
            result.fail(
                f"{rel}: RUN inputs {sorted(input_paths)} do not match frozen "
                f"{execution_spec_id} inputs {sorted(frozen_execution_inputs)}"
            )

        replay = data.get("replay")
        if replay is not None:
            if not isinstance(replay, dict):
                result.fail(f"{rel}: replay must be an object when present")
            else:
                command = replay.get("command")
                if not (
                    (isinstance(command, str) and command.strip())
                    or (isinstance(command, list) and command and all(isinstance(part, str) and part for part in command))
                ):
                    result.fail(f"{rel}: replay.command must be a non-empty string or argv list")
                environment = replay.get("environment", [])
                if not isinstance(environment, list) or not all(isinstance(item, str) and item for item in environment):
                    result.fail(f"{rel}: replay.environment must be a list of repository-relative paths")
                elif execution_ready:
                    for environment_path in environment:
                        if repo_path(root, environment_path) is None:
                            result.fail(f"{rel}: replay environment `{environment_path}` escapes repository root")
                        elif not path_exists_at(root, execution_freeze, environment_path):
                            result.fail(f"{rel}: replay environment `{environment_path}` did not exist at execution freeze {execution_freeze}")

        outputs = data.get("outputs", [])
        if not isinstance(outputs, list) or not outputs:
            result.fail(f"{rel}: outputs must be a non-empty list")
            outputs = []
        output_artifacts: set[str] = set()
        for item in outputs:
            if not isinstance(item, dict):
                result.fail(f"{rel}: each output must be an object with result/artifact")
                continue
            result_id = str(item.get("result", "")).upper()
            artifact = str(item.get("artifact", ""))
            if artifact:
                output_artifacts.add(artifact)
            if not re.fullmatch(r"R\d+", result_id):
                result.fail(f"{rel}: result id must be R<n>")
                continue
            if result_id in seen_results:
                result.fail(f"{rel}: duplicate result id {result_id}")
            seen_results.add(result_id)
            current_artifact = repo_path(root, artifact) if artifact else None
            if artifact and current_artifact is None:
                result.fail(f"{rel}: {result_id} artifact `{artifact}` escapes repository root")
            elif current_artifact is None or not current_artifact.is_file():
                result.fail(f"{rel}: {result_id} artifact `{artifact or 'missing'}` does not exist")
            if temporal_ready and artifact:
                frozen_artifact = show_bytes(root, commit, artifact)
                if frozen_artifact is None:
                    result.fail(f"{rel}: {result_id} artifact `{artifact}` did not exist at run commit {commit}")
                elif current_artifact is not None and current_artifact.is_file():
                    if current_artifact.read_bytes() != frozen_artifact:
                        result.fail(f"{rel}: {result_id} artifact `{artifact}` drifted after run commit {commit}; create a new result/run id or restore the committed result")
            result_index[result_id] = {
                "run": run_id,
                "test": test,
                "hypothesis": hypothesis,
                "estimand": estimand,
                "artifact": artifact,
                "mode": mode,
                "analysis_role": analysis_role,
                "frozen_primary_test": frozen_primary,
                "analysis_plan_freeze": plan_freeze,
            }

        if frozen_execution_outputs is not None and output_artifacts != frozen_execution_outputs:
            result.fail(
                f"{rel}: RUN outputs {sorted(output_artifacts)} do not match frozen "
                f"{execution_spec_id} outputs {sorted(frozen_execution_outputs)}"
            )

        if mode == "confirmatory":
            overlap_paths = input_paths & output_artifacts
            if overlap_paths:
                result.fail(
                    f"{rel}: confirmatory input/output path overlap: {', '.join(sorted(overlap_paths))}; "
                    "a frozen input cannot also be a mutable result artifact"
                )

        if execution_ready:
            changed = changed_paths(root, execution_freeze, commit)
            if changed is None:
                result.fail(f"{rel}: could not inspect execution-freeze → run-commit diff")
            else:
                extra = changed - output_artifacts
                missing_changes = output_artifacts - changed
                if extra:
                    result.fail(
                        f"{rel}: non-output path(s) changed after execution freeze: {', '.join(sorted(extra))}; "
                        "freeze a new executable state before observing another confirmatory result"
                    )
                if missing_changes:
                    result.fail(
                        f"{rel}: declared output(s) did not change after execution freeze: {', '.join(sorted(missing_changes))}; "
                        "the result must be produced across the execution boundary"
                    )

    stable_fingerprints: dict[str, str] = {}
    for data_id, fingerprints in sorted(data_fingerprints.items()):
        if len(fingerprints) > 1:
            result.fail(
                f"{data_id}: maps to multiple committed input contents across runs; "
                "a changed/versioned dataset needs a new DATA id"
            )
        elif fingerprints:
            stable_fingerprints[data_id] = next(iter(fingerprints))
    for run_record in run_index.values():
        run_record["_data_fingerprints"] = stable_fingerprints

    if result.status == "PASS" and temporal_unverified:
        result.unverified(f"{len(runs)} run(s); {temporal_unverified} temporal check(s) NOT_VERIFIED")
    elif result.status == "PASS":
        result.summary = f"{len(runs)} run(s), {len(result_index)} result(s)"
    return result, run_index, result_index


def iter_documents(root: Path, map_path: Path) -> list[Path]:
    layout = parse_layout(map_path)
    suffixes = {".md", ".qmd", ".rmd", ".tex", ".txt"}
    files: list[Path] = []
    for item in layout.get("documents", []):
        path = repo_path(root, item)
        if path is None:
            continue
        if path.is_file() and path.suffix.lower() in suffixes:
            files.append(path)
        elif path.is_dir():
            files.extend(p for p in sorted(path.rglob("*")) if p.is_file() and p.suffix.lower() in suffixes)
    return files


def check_lineage(root: Path, map_path: Path, result_index: dict[str, dict]) -> Result:
    result = Result("lineage")
    annotations = []
    seen_claims: set[str] = set()
    for path in iter_documents(root, map_path):
        text = path.read_text(encoding="utf-8", errors="replace")
        for match in CLAIM.finditer(text):
            claim, _legacy_inference, result_id, decides = [value.upper() if value else "" for value in match.groups()]
            label = f"{path.relative_to(root)}:{claim}"
            annotations.append((label, claim, result_id, decides))
            if claim in seen_claims:
                result.fail(f"{label}: duplicate claim id {claim}")
            seen_claims.add(claim)
            lineage = result_index.get(result_id)
            if lineage is None:
                result.fail(f"{label}: result {result_id} has no run manifest lineage")
                continue
            if decides:
                if lineage["hypothesis"] != decides:
                    result.fail(f"{label}: {result_id} belongs to {lineage['hypothesis']}, not deciding hypothesis {decides}")
                elif lineage["mode"] != "confirmatory":
                    result.fail(f"{label}: {result_id} comes from a {lineage['mode']} run and cannot decide confirmatory hypothesis {decides}")
                elif lineage["analysis_role"] != "primary":
                    result.fail(f"{label}: {result_id} is a {lineage['analysis_role']} result; only the frozen primary analysis may decide {decides}")
                elif not lineage["frozen_primary_test"]:
                    result.fail(f"{label}: frozen primary test for {decides} is not verifiable from the run lineage")
                elif lineage["test"] != lineage["frozen_primary_test"]:
                    result.fail(f"{label}: {result_id} comes from {lineage['test']}, but the frozen primary test was {lineage['frozen_primary_test']}")
    if not annotations:
        result.unverified("no material claim annotations found under documents")
    elif result.status == "PASS":
        result.summary = f"{len(annotations)} material claim lineage annotation(s)"
    return result


def check_exposure(plan: dict[str, dict], runs: dict[str, dict]) -> Result:
    result = Result("exposure")
    checked = 0
    unverifiable = 0
    for run_id, run in runs.items():
        if str(run.get("mode", "")).lower() != "confirmatory":
            continue
        hypothesis = str(run.get("hypothesis", "")).upper()
        if run.get("_frozen_primary_test"):
            # A successfully recovered frozen plan is authoritative even when Generated from: none.
            generated = set(run["_frozen_generated_from"])
            if not run["_frozen_origin_known"]:
                result.unverified("confirmatory origin unresolved at the analysis-plan freeze")
                result.lines.append(f"{run_id}: {hypothesis} has an unresolved `Generated from` declaration at its freeze")
        else:
            # Best-effort fallback only when temporal plan recovery was unavailable. The runs check
            # already marks temporal provenance NOT_VERIFIED in that case.
            generated = set(plan.get(hypothesis, {}).get("generated_from", []))
            unverifiable += 1
        if not generated:
            continue
        independent_inputs = {
            str(inp.get("id", "")).upper()
            for inp in run.get("inputs", [])
            if isinstance(inp, dict) and str(inp.get("role", "")).lower() in {"confirmatory", "validation"}
        }
        overlap = generated & independent_inputs
        checked += 1
        if overlap:
            result.fail(
                f"{run_id}: {hypothesis} has adaptive exposure to {', '.join(sorted(overlap))} "
                "and reuses the same data as independent confirmatory/validation evidence"
            )
            continue

        fingerprints = run.get("_data_fingerprints", {})
        aliased = sorted(
            (generated_id, independent_id)
            for generated_id in generated
            for independent_id in independent_inputs
            if generated_id != independent_id
            and fingerprints.get(generated_id)
            and fingerprints.get(generated_id) == fingerprints.get(independent_id)
        )
        if aliased:
            pairs = ", ".join(f"{left}={right}" for left, right in aliased)
            result.fail(
                f"{run_id}: {hypothesis} re-labels the same committed input content as independent evidence ({pairs}); "
                "changing a DATA id does not restore independence"
            )
    if not plan and not runs:
        result.unverified("no analysis plan or runs; exposure cannot be checked")
    elif result.status == "PASS" and unverifiable:
        result.unverified(f"{checked} comparison(s); {unverifiable} relied on current rather than frozen exposure state")
    elif result.status == "PASS":
        result.summary = f"{checked} adaptive-exposure/independent-evidence comparison(s)"
    return result


def run(map_path: Path, root: Path, only: set[str] | None = None) -> list[Result]:
    requested = {"plan", "runs", "lineage", "exposure"} if only is None else set(only)
    results: dict[str, Result] = {}

    plan: dict[str, dict] = {}
    if "plan" in requested or "exposure" in requested:
        plan_result, plan, _ = check_plan(root)
        if "plan" in requested:
            results["plan"] = plan_result

    runs: dict[str, dict] = {}
    result_index: dict[str, dict] = {}
    if requested & {"runs", "lineage", "exposure"}:
        run_result, runs, result_index = check_runs(root, map_path)
        if "runs" in requested:
            results["runs"] = run_result

    if "lineage" in requested:
        results["lineage"] = check_lineage(root, map_path, result_index)
    if "exposure" in requested:
        results["exposure"] = check_exposure(plan, runs)

    return [results[name] for name in ("plan", "runs", "lineage", "exposure") if name in results]
