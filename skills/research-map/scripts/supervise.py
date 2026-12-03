#!/usr/bin/env python3
"""Cooperative decision supervisor and stdlib CLI; no scientific truth oracle."""
from __future__ import annotations

import argparse
import subprocess
import sys
from pathlib import Path
from uuid import uuid4

import epistemic
import execute
import validate as structural
import release
from contracts import DIRECTORIES, ContractError, canonical, confirmatory_identity, digest, inquiry_link, inquiry_step_binding, load, loads, schema_files, validate
from events import ProjectLock, RecoveryRequired, anchor, atomic, begin, check_anchor, event, finish, inquiry_attempt, inquiry_execution, journal, now, runtime, unfinished, write_execution_events
from resources import ancestor, applicability, committed_unchanged, fingerprint, frozen_bytes, git, head, safe_path
from supervision_state import Store, check_supervision

CAPABILITIES = {"backend": "cooperative_local_cli", "pre_execution_interception": "cli_only", "blocks_cli_execution": True,
                "observes_external_exposure": False, "native_claude_code": "NOT_VERIFIED", "native_codex": "NOT_VERIFIED",
                "network_isolation": False, "model_isolation": False, "adversarial_filesystem_containment": False}


def response(checks, effect="checked", **extra):
    obligations = []
    for index, item in enumerate(checks):
        status, detail = item
        obligations.append({"id": f"CHECK-{index + 1}", "target": extra.get("target", "project"), "status": status,
                            "materiality": "required", "origin": "core", "method": "mechanical_or_recorded_judgment", "basis": [], "detail": detail})
    if any(s == "FAIL" for s, _ in checks):
        disposition = "BLOCK"
    elif any(s in ("STALE", "NOT_VERIFIED") for s, _ in checks):
        disposition = "REQUIRE_JUDGMENT" if any("review" in d or "adjudicat" in d or "authority" in d for s, d in checks if s != "PASS") else "REQUIRE_EVIDENCE"
    else:
        disposition = "ALLOW"
    return {"disposition": disposition, "effect": effect, "obligations": obligations,
            "verified_basis": [d for s, d in checks if s == "PASS"],
            "allowed_routes": [] if disposition == "ALLOW" else ["RESOLVE_OBLIGATION", "CONTINUE_INDEPENDENT_WORK", "EXPLORE_WITH_DISCLOSURE"],
            "capability_limits": CAPABILITIES, **extra}


def initialize(root: Path) -> dict:
    path = root / ".research/project.json"
    if not path.exists():
        git(root, "rev-parse", "--is-inside-work-tree")
        candidate = {"schema_version": "project@1", "project_id": str(uuid4()), "created_at": now()}
        try:
            atomic(path, candidate, replace=False)
        except FileExistsError:
            pass  # A concurrent initialization published its identity first.
    value = load(path)
    validate(value)
    return value


def fit_checks(store: Store, request: dict) -> tuple[list[tuple[str, str]], dict[str, str]]:
    root = store.root
    checks = []
    if not request.get("execution_id"):
        return [("NOT_VERIFIED", "prospective execution_id required for supervised FIT")], {}
    found = execute.load_spec(root, request["execution_id"])
    if not found:
        return [("NOT_VERIFIED", "execution spec not found")], {}
    spec_path, spec = found
    relative_spec = spec_path.relative_to(root).as_posix()
    spec = load(safe_path(root, relative_spec))
    spec_result, normalized = execute.validate_spec(spec, filename=relative_spec)
    checks.append((spec_result.status, "; ".join(spec_result.lines) or "execution spec valid"))
    if spec_result.status == "FAIL" or normalized is None:
        return checks, {}
    spec = normalized
    examined = {relative_spec: request["base_commit"]}
    checks.append(committed_unchanged(root, relative_spec))
    before = execute.changed_paths(root)
    checks.append(("FAIL" if before else "PASS", "execution worktree must be clean" if before else "execution worktree clean"))
    h = request.get("hypothesis")
    plan_result, plans, frozen = epistemic.check_plan(root, exposure_target=h)
    checks.append((plan_result.status, "; ".join(plan_result.lines) or plan_result.summary))
    entry = plans.get(h)
    if not entry or entry["mode"] != "confirmatory" or frozen.lower() not in ("frozen", "yes", "true"):
        checks.append(("FAIL", "hypothesis and plan must be confirmatory and frozen"))
    map_path = root / "RESEARCH.map"
    for field in ("protocol_freeze", "analysis_plan_freeze"):
        revision = request.get(field)
        if not revision:
            checks.append(("NOT_VERIFIED", f"{field} missing before exposure"))
            continue
        try:
            if not ancestor(root, revision, request["base_commit"]):
                checks.append(("FAIL", f"{field} does not precede execution freeze"))
            path = "analysis-plan.md"
            if field == "protocol_freeze":
                path = epistemic.frozen_protocol_path(root, revision, map_path)
                if path is None:
                    checks.append(("NOT_VERIFIED", "protocol path unavailable at the scientific freeze"))
                    continue
                if map_path.is_file() and epistemic.protocol_path(epistemic.parse_layout(map_path)) != path:
                    checks.append(("FAIL", "current protocol path differs from its scientific freeze"))
            examined[path] = revision
            old = frozen_bytes(root, revision, path)
            if old != safe_path(root, path).read_bytes():
                checks.append(("FAIL", f"{path} differs from its scientific freeze"))
            if field == "protocol_freeze" and h and not epistemic.protocol_identifies(old.decode(errors="replace"), h):
                checks.append(("FAIL", "hypothesis not identifiable in frozen protocol"))
        except (OSError, ContractError) as exc:
            checks.append(("NOT_VERIFIED", str(exc)))
    registration = request.get("registration", "").strip().lower()
    if registration in epistemic.EMPTY or registration in ("dry_run", "dry-run"):
        checks.append(("NOT_VERIFIED", "recorded registration required before confirmatory result exposure; DRY_RUN does not execute"))
    if not map_path.exists():
        checks.append(("NOT_VERIFIED", "RESEARCH.map missing"))
    else:
        sections, _ = structural.parse_sections(map_path.read_text())
        match = structural.REGISTRATION.search("\n".join(sections.get("Question", [])))
        if not match:
            checks.append(("NOT_VERIFIED", "project registration state missing"))
        elif request.get("registration") != match.group(1).strip():
            checks.append(("FAIL", "request registration differs from RESEARCH.map"))
        run_check, runs, _ = epistemic.check_runs(root, map_path)
        if runs or run_check.status == "FAIL":
            checks.append((run_check.status, "; ".join(run_check.lines) or run_check.summary))
        exposure = epistemic.check_exposure(plans, runs)
        if runs or exposure.status == "FAIL":
            checks.append((exposure.status, "; ".join(exposure.lines) or exposure.summary))
    if entry:
        # Conservative prospective guard: data selected adaptively cannot be
        # reused by merely changing IDs or having no historical run yet.
        for data_id in entry["generated_from"]:
            checks.append(("NOT_VERIFIED", f"adaptive exposure {data_id}: independent input evidence required before FIT"))
        for e in store.records.values():
            if e.get("type") == "EXPOSURE_RECORDED" and e["subject"] == h:
                checks.append(("NOT_VERIFIED", "recorded exposure requires design review before confirmatory FIT"))
    for resource_path in spec.get("inputs", []) + spec.get("environment", []):
        try:
            frozen_bytes(root, request["base_commit"], resource_path)
            examined[resource_path] = request["base_commit"]
        except ContractError as exc:
            checks.append(("FAIL", str(exc)))
    authorization, why = execute.policy_preflight(root, spec)
    checks.append(("PASS" if authorization == "ALLOW" else "FAIL", why))
    return checks, examined


def inquiry_fit_checks(store: Store, request: dict) -> list[tuple[str, str]]:
    binding = inquiry_link(request)
    hypothesis = request.get("hypothesis")
    analysis = confirmatory_identity(request)
    matching_rounds = {}
    for rid, record in store.records.items():
        if record["schema_version"] != "inquiry@1" or rid not in store.committed:
            continue
        step = (record["next_action"] or {}).get("confirmatory")
        if step and analysis and confirmatory_identity(step) == analysis:
            matching_rounds[rid] = record
        if (binding is None and step and step["hypothesis"] == hypothesis
                and store.state(rid)[0] != "SUPERSEDED"):
            return [("NOT_VERIFIED", "Active inquiry requires a versioned link for this confirmatory hypothesis.")]

    if binding is not None:
        rid = binding["id"]
        record = store.records.get(rid)
        if not record or record["schema_version"] != "inquiry@1" or store.state(rid)[0] != "CURRENT":
            return [("NOT_VERIFIED", "Inquiry round is unavailable or no longer current. Reassess before execution.")]
        path = safe_path(store.root, store.paths[rid])
        if not record["next_action"] or inquiry_step_binding(record, fingerprint(path.read_bytes())) != binding:
            return [("NOT_VERIFIED", "The linked inquiry version or pending criterion differs from its current record.")]
        if rid not in matching_rounds or request["target"] != hypothesis:
            return [("FAIL", "The requested execution or hypothesis differs from the inquiry proposal.")]

    if matching_rounds:
        for eid in store.committed:
            previous = inquiry_execution(store.records[eid])
            if previous and (prior := matching_rounds.get(previous["id"])):
                path = safe_path(store.root, store.paths[prior["id"]])
                event_record = store.records[eid]
                if event_record["subject"] == hypothesis and inquiry_step_binding(prior, fingerprint(path.read_bytes())) == previous:
                    if event_record["type"] == "EXECUTION_COMPLETED":
                        return [("NOT_VERIFIED", "This frozen analysis already completed. Inspect its recorded effects.")]
                    return [("NOT_VERIFIED", "This frozen analysis was attempted. Inspect recovery and possible exposure.")]
        if inquiry_attempt(store.root, request["project_id"], analysis):
            return [("NOT_VERIFIED", "This frozen analysis already has an execution attempt. Inspect its effects and possible exposure.")]
    return [("PASS", "Execution matches the exact active inquiry version and criterion.")] if binding else []


def propose(root: Path, request: dict) -> dict:
    validate(request)
    if request["schema_version"] != "action@1":
        raise ContractError("expected action@1")
    store = Store(root)
    if not store.project or store.project["project_id"] != request["project_id"]:
        raise ContractError("project identity unavailable/mismatch")
    if request["base_commit"] != head(root):
        raise RecoveryRequired("request snapshot is obsolete")
    checks = list(store.issues)
    for binding in request["bindings"]:
        checks.append(applicability(root, binding, request, store.records))
    action = request["action"]
    if action == "FIT_CONFIRMATORY":
        checks.extend(inquiry_fit_checks(store, request))
        fit, examined = fit_checks(store, request)
        checks.extend(fit)
        subject = {key: request.get(key) for key in ("action", "target", "execution_id", "protocol_freeze", "analysis_plan_freeze")}
        if request["target"] != request.get("hypothesis"):
            examined = {}
        checks.extend(store.action_references(request, subject, examined))
    elif action == "ADMIT_RESULT":
        checked, runs, index = epistemic.check_runs(root, root / "RESEARCH.map")
        checks.append((checked.status, "; ".join(checked.lines) or checked.summary))
        plan, _, _ = epistemic.parse_plan(root)
        exposed = epistemic.check_exposure(plan, runs)
        checks.append((exposed.status, "; ".join(exposed.lines) or exposed.summary))
        result = index.get(request["target"])
        if not result:
            checks.append(("NOT_VERIFIED", "target result has no valid run lineage"))
        subject = {"action": action, "target": request["target"]}
        examined = {}
        if result and checked.status == "PASS" and request.get("evidence_refs"):
            run = runs[result["run"]]
            # Historical RUN receipts permit abbreviated commit IDs.
            revision = git(root, "rev-parse", "--verify", run["commit"] + "^{commit}").decode().strip()
            subject.update(run_id=result["run"], run_commit=revision)
            examined = {result["artifact"]: revision, run["_receipt_path"]: request["base_commit"]}
        checks.extend(store.action_references(request, subject, examined))
    else:
        record = request.get("record")
        if not record:
            checks.append(("NOT_VERIFIED", "material decision/release record required"))
        else:
            validate(record)
            if record["project_id"] != request["project_id"]:
                raise ContractError("record/project mismatch")
            expected = "release@1" if action == "RELEASE" else "decision@1"
            if record["schema_version"] != expected:
                raise ContractError("record schema does not match action")
            if record["id"] in store.records:
                raise ContractError("new admission requires an unused record ID")
            if action != "RELEASE" and record["action"] != action:
                raise ContractError("record action does not match proposal")
            if action == "CHANGE_COMMITMENT":
                if not request.get("route"):
                    checks.append(("NOT_VERIFIED", "durable post-freeze route required"))
                if request.get("route") in ("SPECIFICATION", "EXPLORATORY", "DEFERRED"):
                    checks.append(("NOT_VERIFIED", "use existing prospective routing contract; new confirmatory authority not granted"))
                if request.get("route") == "REOPEN" and record["disposition"] != "reopen":
                    checks.append(("FAIL", "REOPEN requires a reopen decision"))
            checks.extend(release.evaluate(store, record) if action == "RELEASE" else store.decision_checks(record, enforce_current_refs=True))
    return response(checks, target=request["target"])


def run(root: Path, request: dict) -> dict:
    validate(request)
    if request["action"] != "FIT_CONFIRMATORY":
        raise ContractError("run only supports FIT_CONFIRMATORY; other code remains exploratory")
    with ProjectLock(root, request["project_id"], request["operation_id"]):
        path, cached = journal(root, request)
        if cached:
            return {**cached["result"], "cached": True}
        result = propose(root, request)
        if result["disposition"] != "ALLOW":
            return result
        found = execute.load_spec(root, request["execution_id"])
        if found is None:
            raise ContractError("execution spec not found")
        spec_path, raw_spec = found
        spec_result, spec = execute.validate_spec(raw_spec, filename=spec_path.relative_to(root).as_posix())
        if spec_result.status == "FAIL" or spec is None:
            raise ContractError("; ".join(spec_result.lines) or "invalid execution spec")
        anchor(root)
        entry = begin(path, request, "EXECUTION_STARTED")
        # Execute directly after all preflights. Preserve the existing local
        # integrity and policy contracts, but keep logs out of JSON stdout.
        try:
            with (path.parent / "stdout.bin").open("wb") as stdout, (path.parent / "stderr.bin").open("wb") as stderr:
                outcome = subprocess.run(spec["command"], cwd=root, stdout=stdout, stderr=stderr)
        except OSError as exc:
            failed = response([("FAIL", f"execution failed: {exc}")], effect="executed")
            finish(path, entry, failed, exposure="possible")
            return failed
        changed = execute.changed_paths(root)
        declared = set(spec["outputs"])
        checks = [(item["status"], item["detail"]) for item in result["obligations"]]
        if outcome.returncode:
            checks.append(("FAIL", f"command exited {outcome.returncode}"))
        if changed is None or changed != declared:
            checks.append(("FAIL", "execution changed paths outside the exact declared output boundary"))
        outputs = {}
        for p in declared:
            try:
                outputs[p] = fingerprint(safe_path(root, p).read_bytes())
            except (OSError, ContractError) as exc:
                checks.append(("FAIL", str(exc)))
        if head(root) != request["base_commit"]:
            checks.append(("FAIL", "HEAD changed during execution"))
        result = response(checks, effect="executed", target=request["target"],
                          execution_freeze=request["base_commit"], outputs=outputs,
                          next="Commit only declared outputs, then write/commit RUN; admit result separately.",
                          exposure="result may have been observed; failure does not erase exposure")
        finish(path, entry, result, outputs=outputs, execution_freeze=request["base_commit"], returncode=outcome.returncode)
        return result


def admit(root: Path, request: dict) -> dict:
    validate(request)
    with ProjectLock(root, request["project_id"], request["operation_id"]):
        path, cached = journal(root, request)
        if cached:
            return {**cached["result"], "cached": True}
        result = propose(root, request)
        if result["disposition"] != "ALLOW":
            return result
        if request["action"] == "FIT_CONFIRMATORY":
            raise ContractError("FIT must use run, not admit")
        entry = begin(path, request, "ADMISSION_STARTED")
        store = Store(root)
        members = []
        if request["action"] != "ADMIT_RESULT":
            record = request["record"]
            directory = DIRECTORIES[record["schema_version"]]
            rel = f".research/{directory}/{record['id']}.json"
            member = {"id": record["id"], "path": rel, "sha256": fingerprint(canonical(record) + b"\n")}
            members.append(member)
            final_type = "RELEASE_ADMITTED" if request["action"] == "RELEASE" else "DECISION_RECORDED"
        else:
            final_type = "RESULT_ADMITTED"
            record = None
        marker = event(request["project_id"], request["operation_id"], final_type,
                       record["id"] if record else request["target"], members,
                       sequence=max((e.get("sequence", -1) for e in store.records.values()), default=-1) + 1)
        validate(marker)
        if head(root) != request["base_commit"]:
            raise RecoveryRequired("snapshot changed before admission write")
        for b in request["bindings"]:
            if applicability(root, b, request, store.records)[0] != "PASS":
                raise RecoveryRequired("binding changed before admission write")
        # Dependencies can change even when HEAD and the transport bindings still match.
        current = propose(root, request)
        if current["disposition"] != "ALLOW":
            raise RecoveryRequired("dependencies changed before admission write")
        if record:
            atomic(root / members[0]["path"], record)
        atomic(root / ".research/events" / (marker["id"] + ".json"), marker)
        result = {**result, "effect": "admitted", "consolidated": False, "event_id": marker["id"],
                  "next": "Commit the admitted record and event together; until then the record is CANDIDATE."}
        finish(path, entry, result, members=members, event_id=marker["id"])
        anchor(root)
        return result


def import_attempt(root: Path, operation_id: str) -> dict:
    """Export only a bound start observed in this worktree's failed or unfinished FIT."""
    project = load(safe_path(root, ".research/project.json"))
    validate(project)
    if project["schema_version"] != "project@1":
        raise ContractError("expected the study project identity")
    with ProjectLock(root, project["project_id"], operation_id):
        path = runtime(root) / operation_id / "operation.json"
        entry = load(path)
        request = entry.get("request")
        validate(request)
        binding = inquiry_link(request)
        if (request.get("action") != "FIT_CONFIRMATORY" or not binding
                or request["project_id"] != project["project_id"]
                or entry.get("operation_id") != operation_id or request["operation_id"] != operation_id
                or entry.get("request_sha256") != digest(request)):
            raise RecoveryRequired("Expected the original linked FIT request for this project and operation.")
        result = entry.get("result")
        started = entry.get("stage") == "EXECUTION_STARTED" and result is None
        failed = (entry.get("stage") == "completed" and isinstance(result, dict)
                  and result.get("effect") == "executed" and result.get("disposition") == "BLOCK")
        if not (started or failed):
            raise RecoveryRequired("Import-attempt requires a failed or unfinished execution. Use import-execution for success.")
        check_anchor(root)
        base = request["base_commit"]
        inquiry_path = ".research/inquiries/" + binding["id"] + ".json"
        if not ancestor(root, base, head(root)) or any(
                committed_unchanged(root, source)[0] != "PASS" for source in (".research/project.json", inquiry_path)):
            raise RecoveryRequired("Original project, inquiry or execution base unavailable in this history.")
        raw = frozen_bytes(root, base, inquiry_path)
        inquiry = loads(raw)
        validate(inquiry)
        step = inquiry["next_action"]
        if (inquiry["project_id"] != project["project_id"] or not step
                or inquiry_step_binding(inquiry, fingerprint(raw)) != binding
                or confirmatory_identity(step.get("confirmatory")) != confirmatory_identity(request)
                or request["target"] != request.get("hypothesis")):
            raise RecoveryRequired("Original inquiry does not identify this frozen analysis.")
        if not entry.get("observed_at"):
            raise RecoveryRequired("The journal has no observed start time for this attempt.")
        marker = event(project["project_id"], operation_id, "EXECUTION_STARTED", request["target"],
                       observed_at=entry["observed_at"], extensions={"inquiry": binding})
        # One logical start per operation, including after loss of a local import acknowledgement.
        marker["id"] = "EVT-" + operation_id
        relative = ".research/events/" + marker["id"] + ".json"
        prior, why = committed_unchanged(root, relative)
        if prior == "FAIL":
            raise RecoveryRequired(why)
        existed = safe_path(root, relative).exists()
        ids = write_execution_events(root, [marker], exclusive=True)
        return {"effect": "checked" if existed else "admitted", "event_ids": ids, "consolidated": prior == "PASS"}


def import_execution(root: Path, operation_id: str) -> dict:
    project = load(root / ".research/project.json")
    with ProjectLock(root, project["project_id"], operation_id):
        path = runtime(root) / operation_id / "operation.json"
        entry = load(path)
        if entry.get("request", {}).get("action") != "FIT_CONFIRMATORY" or not entry.get("result") or entry["result"]["disposition"] != "ALLOW":
            raise RecoveryRequired("only completed successful execution can be imported; failures require inspection")
        binding = inquiry_link(entry["request"])
        if binding:
            validate(entry["request"])
            if entry["request_sha256"] != digest(entry["request"]) or entry["operation_id"] != operation_id:
                raise RecoveryRequired("Linked execution journal does not match the original request")
        if entry.get("imported_events"):
            return {"effect": "checked", "event_ids": entry["imported_events"], "cached": True}
        changed = git(root, "diff", "--name-only", entry["execution_freeze"], head(root)).decode().splitlines()
        if set(changed) != set(entry["outputs"]):
            raise ContractError("import requires an output-only run commit before receipts/metadata")
        for p, sha in entry["outputs"].items():
            if fingerprint(frozen_bytes(root, head(root), p)) != sha:
                raise ContractError("run commit differs from observed outputs")
        expected = []
        for kind, observed in (("EXECUTION_STARTED", entry["observed_at"]), ("EXECUTION_COMPLETED", entry["completed_at"])):
            e = event(project["project_id"], operation_id, kind, entry["request"]["target"], observed_at=observed,
                      sequence=len(expected))
            if kind == "EXECUTION_COMPLETED" and binding:
                e["extensions"] = {"inquiry": binding}
            expected.append(e)
        ids = write_execution_events(root, expected)
        atomic(path, {**entry, "imported_events": ids, "run_commit": head(root)})
        return {"effect": "admitted", "event_ids": ids, "consolidated": False}


def attest(root: Path, subject: str, identity: str, kind: str, disclosure: str) -> dict:
    """Explicit CLI attestation, not an automatic claim of host isolation.

    Caller owns the assertion; this cooperative record never proves human
    identity. The skill requires this to be supplied by the user/reviewer.
    """
    project = load(root / ".research/project.json")
    operation_id = str(uuid4())
    with ProjectLock(root, project["project_id"], operation_id):
        e = event(project["project_id"], operation_id, kind, subject,
                  observation="human_attested", origin="explicit-cli-attestation", identity=identity,
                  method="declared_by_operator", disclosure=disclosure)
        validate(e)
        atomic(root / ".research/events" / (e["id"] + ".json"), e)
        return {"effect": "admitted", "attestation_ref": e["id"], "consolidated": False,
                "limit": "Explicit declaration under cooperative trust; identity/expertise not authenticated."}


def exit_code(result):
    if result.get("disposition") == "RECOVER":
        return 3
    return 1 if result.get("disposition") in ("BLOCK", "REQUIRE_EVIDENCE", "REQUIRE_JUDGMENT") else 0


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=["init", "propose", "run", "admit", "resume", "validate", "import-execution", "import-attempt", "attest", "release-inspect", "graph", "schemas", "capabilities"])
    parser.add_argument("--root", default=".")
    parser.add_argument("--request", help="JSON path or - for stdin; keep transport outside the execution worktree")
    parser.add_argument("--id")
    parser.add_argument("--identity")
    parser.add_argument("--kind", choices=["AUTHORITY_ATTESTED", "REVIEW_ATTESTED"])
    parser.add_argument("--disclosure")
    parser.add_argument("--output")
    parser.add_argument("--strict", action="store_true")
    args = parser.parse_args(argv)
    root = Path(args.root).resolve()
    try:
        if args.command == "init":
            result = {"effect": "admitted", "project": initialize(root), "next": "Commit project identity before execution."}
        elif args.command in ("propose", "run", "admit"):
            if not args.request:
                raise ContractError("--request is required")
            request = loads(sys.stdin.read()) if args.request == "-" else load(Path(args.request))
            result = {"propose": propose, "run": run, "admit": admit}[args.command](root, request)
        elif args.command == "resume":
            store = Store(root)
            result = {"effect": "checked", "states": {rid: store.state(rid)[0] for rid in store.records},
                      "issues": store.issues, "unfinished": unfinished(root), "capabilities": CAPABILITIES}
            if result["unfinished"]:
                result["disposition"] = "RECOVER"
        elif args.command == "validate":
            check = check_supervision(root)
            result = {"effect": "checked", "status": check.status, "summary": check.summary, "issues": check.lines}
            result["disposition"] = "BLOCK" if check.status == "FAIL" else "REQUIRE_EVIDENCE" if args.strict and check.status == "NOT_VERIFIED" else "ALLOW"
        elif args.command in ("import-execution", "import-attempt"):
            if not args.id:
                raise ContractError("--id operation UUID required")
            from uuid import UUID
            if str(UUID(args.id)) != args.id:
                raise ContractError("invalid operation UUID")
            result = (import_attempt if args.command == "import-attempt" else import_execution)(root, args.id)
        elif args.command == "attest":
            if not all((args.id, args.identity, args.kind, args.disclosure)):
                raise ContractError("attest requires --id, --identity, --kind and --disclosure")
            result = attest(root, args.id, args.identity, args.kind, args.disclosure)
        elif args.command == "release-inspect":
            result = release.inspect(root, args.id)
            result["disposition"] = response([(x["status"], x["detail"]) for x in result["checks"]])["disposition"]
        elif args.command == "graph":
            from decision_graph import build, affected
            graph = build(Store(root))
            result = affected(graph, args.id) if args.id else graph
        elif args.command == "schemas":
            if not args.output:
                raise ContractError("--output directory required")
            for name, schema in schema_files().items():
                atomic(Path(args.output) / name, schema)
            result = {"effect": "admitted", "schemas": list(schema_files())}
        else:
            result = {"effect": "checked", **CAPABILITIES}
        print(canonical(result).decode())
        return exit_code(result)
    except RecoveryRequired as exc:
        print(canonical({"disposition": "RECOVER", "effect": "checked", "error": str(exc)}).decode())
        return 3
    except (ContractError, OSError, KeyError, ValueError) as exc:
        print(canonical({"disposition": "BLOCK", "effect": "checked", "error": str(exc), "contract_invalid": True}).decode())
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
