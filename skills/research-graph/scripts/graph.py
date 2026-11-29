#!/usr/bin/env python3
"""Derive/query disposable research lineage from authoritative artifacts. Standard library only."""

from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
from collections import deque
from pathlib import Path

# Reuse the installed map runtime from both the standalone CLI and imports by path.
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "research-map/scripts"))
try:
    import epistemic
    from git_integrity import offline_tree_git
    from research_markdown import claim_annotations
finally:
    sys.path.pop(0)


def add_node(nodes: dict[str, dict], node_id: str, kind: str, **meta) -> None:
    current = nodes.setdefault(node_id, {"id": node_id, "kind": kind})
    for key, value in meta.items():
        if value not in (None, "", []):
            current[key] = value


def add_edge(edges: set[tuple[str, str, str]], source: str, relation: str, target: str) -> None:
    edges.add((source, relation, target))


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


def layout_from_map(path: Path) -> dict[str, list[str]]:
    return epistemic.parse_layout(path)



def parse_plan(root: Path, nodes: dict[str, dict], edges: set[tuple[str, str, str]]) -> None:
    plans, _, _ = epistemic.parse_plan(root)
    for hypothesis, entry in plans.items():
        estimand = entry["estimand"]
        test = entry["primary_test"]
        mode = entry["mode"]
        add_node(nodes, hypothesis, "H", artifact="analysis-plan.md", mode=mode)
        if re.fullmatch(r"E\d+", estimand):
            add_node(nodes, estimand, "E", artifact="analysis-plan.md")
        if re.fullmatch(r"T\d+", test):
            add_node(nodes, test, "T", artifact="analysis-plan.md")
            add_edge(edges, test, "tests", hypothesis)
            if estimand:
                add_edge(edges, test, "estimates", estimand)
        for data_id in entry["generated_from"]:
            add_node(nodes, data_id, "DATA")
            add_edge(edges, hypothesis, "generated_from", data_id)
        for row in entry["assumptions"]:
            assumption, check, action = row["id"], row["check"], row["failure"]
            add_node(nodes, assumption, "A", artifact="analysis-plan.md")
            add_node(nodes, check, "K", artifact="analysis-plan.md")
            if test:
                add_edge(edges, test, "requires", assumption)
            add_edge(edges, assumption, "checked_by", check)
            fallback = re.search(r"\b(T\d+)\b", action, re.I)
            if fallback and test:
                fallback_id = fallback.group(1).upper()
                add_node(nodes, fallback_id, "T", artifact="analysis-plan.md")
                add_edge(edges, test, "fallback_to", fallback_id)



def parse_runs(root: Path, nodes: dict[str, dict], edges: set[tuple[str, str, str]]) -> None:
    run_dir = root / ".research" / "runs"
    if not run_dir.is_dir():
        return
    for path in sorted(run_dir.glob("*.json")):
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            continue
        run_id = str(data.get("id", "")).upper()
        if not re.fullmatch(r"RUN-\d+", run_id):
            continue
        hypothesis = str(data.get("hypothesis", "")).upper()
        estimand = str(data.get("estimand", "")).upper()
        test = str(data.get("test", "")).upper()
        add_node(nodes, run_id, "RUN", artifact=str(path.relative_to(root)), mode=data.get("mode"), commit=data.get("commit"),
                 analysis_plan_freeze=data.get("analysis_plan_freeze"), execution_freeze=data.get("execution_freeze"),
                 hypothesis=hypothesis, test=test)
        if test:
            add_node(nodes, test, "T")
            add_edge(edges, test, "executed_as", run_id)
        if hypothesis:
            add_node(nodes, hypothesis, "H")
            add_edge(edges, run_id, "tests", hypothesis)
        if estimand:
            add_node(nodes, estimand, "E")
            add_edge(edges, run_id, "estimates", estimand)
        for input_item in data.get("inputs", []):
            if isinstance(input_item, str):
                data_id, data_path, role = "", input_item, ""
            elif isinstance(input_item, dict):
                data_id = str(input_item.get("id", "")).upper()
                data_path = str(input_item.get("path", ""))
                role = str(input_item.get("role", ""))
            else:
                continue
            if re.fullmatch(r"DATA\d+", data_id):
                add_node(nodes, data_id, "DATA", path=data_path, role=role)
                add_edge(edges, run_id, "uses", data_id)
        for output in data.get("outputs", []):
            if not isinstance(output, dict):
                continue
            result = str(output.get("result", "")).upper()
            artifact = str(output.get("artifact", ""))
            if not re.fullmatch(r"R\d+", result):
                continue
            add_node(nodes, result, "R", artifact=artifact)
            add_edge(edges, run_id, "produces", result)



def document_files(root: Path, layout: dict[str, list[str]]) -> list[Path]:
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


def parse_claims(root: Path, layout: dict[str, list[str]], nodes: dict[str, dict], edges: set[tuple[str, str, str]]) -> None:
    for path in document_files(root, layout):
        text = path.read_text(encoding="utf-8", errors="replace")
        for _, _, match in claim_annotations(text.splitlines(), path):
            claim, _legacy_inference, result, decides = [x.upper() if x else "" for x in match.groups()]
            rel = str(path.relative_to(root))
            add_node(nodes, claim, "C", artifact=rel, decides=decides or None)
            add_node(nodes, result, "R")
            add_edge(edges, result, "supports", claim)


def build(map_path: Path, *, include_current_plan: bool = True) -> dict:
    map_path = map_path.resolve()
    root = map_path.parent
    layout = layout_from_map(map_path)
    nodes: dict[str, dict] = {}
    edges: set[tuple[str, str, str]] = set()
    if include_current_plan:
        parse_plan(root, nodes, edges)
    parse_runs(root, nodes, edges)
    parse_claims(root, layout, nodes, edges)
    return {
        "version": 2,
        "nodes": [nodes[key] for key in sorted(nodes)],
        "edges": [
            {"from": source, "relation": relation, "to": target}
            for source, relation, target in sorted(edges)
        ],
    }



def adjacency(graph: dict, reverse: bool = False, relations: set[str] | None = None) -> dict[str, list[tuple[str, str]]]:
    out: dict[str, list[tuple[str, str]]] = {}
    for edge in graph.get("edges", []):
        relation = edge["relation"]
        if relations and relation not in relations:
            continue
        source, target = edge["from"], edge["to"]
        if reverse:
            source, target = target, source
        out.setdefault(source, []).append((relation, target))
    for key in out:
        out[key].sort()
    return out


def dependency_graph(graph: dict) -> dict:
    """Project relation semantics to prerequisite -> potential consequence.

    A fallback is an alternative, not evidence that it was executed. Do not
    propagate through it or through mere co-occurrence/source bibliography.
    This is navigation over recorded artifacts, never truth propagation.
    """
    forward = {"supports", "produces", "executed_as"}
    inverse = {
        "uses": "used_by",
        "requires": "required_by",
        "checked_by": "checks",
        "generated_from": "generated",
        "tests": "tested_by",
        "estimates": "estimated_by",
    }
    edges = []
    for edge in graph.get("edges", []):
        relation = edge["relation"]
        if relation in forward:
            edges.append(edge)
        elif relation in inverse:
            edges.append({"from": edge["to"], "relation": inverse[relation], "to": edge["from"]})
    return {**graph, "edges": edges}


def walk(graph: dict, start: str, reverse: bool, relations: set[str] | None = None, max_depth: int | None = None,
         *, visited: set[str] | None = None) -> list[str]:
    adj = adjacency(graph, reverse=reverse, relations=relations)
    lines: list[str] = []
    seen = visited if visited is not None else set()
    seen.add(start)
    queue = deque([(start, 0)])
    while queue:
        node, depth = queue.popleft()
        if max_depth is not None and depth >= max_depth:
            continue
        for relation, other in adj.get(node, []):
            connector = f"<--{relation}--" if reverse else f"--{relation}-->"
            lines.append(f"{'  ' * depth}{node} {connector} {other}")
            if other not in seen:
                seen.add(other)
                queue.append((other, depth + 1))
    return lines


def frozen_assumptions(root: Path, run: dict) -> list[str]:
    run_id = run["id"]
    freeze, commit = run.get("analysis_plan_freeze"), run.get("commit")
    revisions = [freeze, commit]
    if run.get("execution_freeze"):
        revisions.insert(1, run["execution_freeze"])
    if not all(isinstance(ref, str) and epistemic.COMMIT.fullmatch(ref) for ref in revisions):
        return [f"{run_id}: frozen plan NOT_VERIFIED (missing or invalid revision in receipt)"]
    source = f"analysis-plan.md@{freeze}"
    try:
        if Path(offline_tree_git(root, "rev-parse", "--show-toplevel").decode().strip()).resolve() != root:
            raise ValueError("study is not the Git root")
        commits = offline_tree_git(root, "rev-parse", *(ref + "^{commit}" for ref in revisions)).decode().splitlines()
        if commits[-2] == commits[-1]:
            raise ValueError("the freeze must precede the output commit")
        for older, newer in zip(commits, commits[1:]):
            offline_tree_git(root, "merge-base", "--is-ancestor", older, newer)
        tree = offline_tree_git(root, "ls-tree", "-z", freeze, "--", "analysis-plan.md")
        if not tree.startswith((b"100644 blob ", b"100755 blob ")):
            raise ValueError("frozen plan is not a regular file")
        text = offline_tree_git(root, "cat-file", "blob", f"{freeze}:analysis-plan.md").decode()
    except (OSError, ValueError, subprocess.CalledProcessError):
        return [f"{run_id}: frozen plan NOT_VERIFIED ({source} unavailable or outside run history)"]
    hypothesis = run.get("hypothesis")
    blocks = [body for hid, body in epistemic.h_blocks(text) if hid == hypothesis]
    if len(blocks) != 1:
        return [f"{run_id}: frozen plan NOT_VERIFIED ({hypothesis} missing or ambiguous in {source})"]
    entry = epistemic.plan_entry(blocks[0])
    if run.get("test") not in entry["tests"]:
        return [f"{run_id}: frozen plan NOT_VERIFIED ({run.get('test')} not identified in {hypothesis} at {source})"]
    lines = [f"{run_id}: {hypothesis} in the declared frozen plan {source}"]
    for row in entry["assumptions"]:
        lines.append(f"  {row['id']}: {row['text']} | {row['check']} | {row['failure']}")
    if not entry["assumptions"]:
        lines.append("  No assumption rows recorded for this hypothesis.")
    for data_id in entry["generated_from"]:
        lines.append(f"  {hypothesis} generated from {data_id} in the frozen plan")
    return lines


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Derive and query research lineage from authoritative artifacts.")
    parser.add_argument("command", choices=["build", "trace", "why", "changed"])
    parser.add_argument("node", nargs="?", help="node id for a query")
    parser.add_argument("map", nargs="?", default="RESEARCH.map")
    args = parser.parse_args(argv)

    if args.command == "build" and args.node and args.node.endswith(".map") and args.map == "RESEARCH.map":
        args.map, args.node = args.node, None
    map_path = Path(args.map)
    if not map_path.is_file():
        print(f"research-graph: {map_path} not found")
        return 1
    node = (args.node or "").upper()
    # An executed test ID can be reused in a newer plan. Historic traces get plan
    # evidence only from the receipts they reach, never from the working tree.
    historic = args.command in {"trace", "why"} and re.fullmatch(r"(?:C|R|RUN-)\d+", node)
    graph = build(map_path, include_current_plan=not historic)

    if args.command == "build":
        print(f"research-graph: {len(graph['nodes'])} nodes, {len(graph['edges'])} edges (derived in memory; no cache written)")
        return 0

    if not args.node:
        parser.error(f"{args.command} requires NODE")
    nodes = {n["id"]: n for n in graph["nodes"]}
    if node not in nodes:
        print(f"research-graph: unknown node {node}")
        return 1

    if args.command in {"trace", "why"}:
        if historic:
            visited = set()
            lines = walk(dependency_graph(graph), node, reverse=True, visited=visited)
            for rid in sorted(visited):
                if nodes[rid]["kind"] == "RUN":
                    lines.extend(frozen_assumptions(map_path.resolve().parent, nodes[rid]))
        else:
            print("Current plan and recorded prerequisites (working tree)")
            lines = walk(dependency_graph(graph), node, reverse=True)
    elif args.command == "changed":
        lines = walk(dependency_graph(graph), node, reverse=False)
        print("Potential consequences only; inspect each dependency and surviving support. "
              "Current plan relations can differ from the plan recorded for a historical run.")
    print("\n".join(lines) if lines else f"{node}: no matching relations")
    return 0


if __name__ == "__main__":
    sys.exit(main())
