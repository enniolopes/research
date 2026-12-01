---
name: research-graph
description: Derive and query claim/result/run/test/data lineage from authoritative research artifacts. Internal navigation utility; it writes no source-of-truth or cache.
license: CC-BY-NC-4.0
metadata:
  version: 0.11.1
argument-hint: '<build | trace NODE | why NODE | changed NODE> [RESEARCH.map]'
---

# Research graph

This is a deterministic projection, not an artifact of record. Every query rebuilds from the current authoritative files; nothing is written to `.research/graph.json`.

The projection contains only identities it can actually derive:

`H` hypothesis · `E` estimand · `T` test · `A` assumption · `K` check · `DATA` input/exposure · `RUN` execution · `R` result · `C` claim.

Relations are limited to:

`estimates`, `tests`, `requires`, `checked_by`, `fallback_to`, `executed_as`, `uses`, `produces`, `supports`, `generated_from`.

Material claim annotations are:

```text
<!-- claim:C1 result:R1 -->
<!-- claim:C2 result:R2 decides:H1 -->
```

The study view, document view, graph and lineage validator read the same annotations. In Markdown manuscripts, place the comment in prose next to its claim. Fenced and indented code blocks and matched inline code spans can illustrate the syntax without creating an evidence link. Text and TeX manuscripts retain their plain annotation syntax.

Legacy annotations containing `inference:I<n>` are accepted but the inference token is ignored; it never carried an independent artifact. Scientific adequacy of the bridge from result/design/checks to wording remains reviewer judgement.

Run these queries from the study directory using the interpreter selected by [runtime invocation](../research-map/SKILL.md#runtime-invocation). Set `RESEARCH_GRAPH_DIR` to the absolute parent directory of this installed `SKILL.md` as located by the host. In Claude Code you can use `RESEARCH_GRAPH_DIR="${CLAUDE_SKILL_DIR}"` while this skill is active.

```bash
"${RESEARCH_PYTHON}" "${RESEARCH_GRAPH_DIR}/scripts/graph.py" trace C1 RESEARCH.map
"${RESEARCH_PYTHON}" "${RESEARCH_GRAPH_DIR}/scripts/graph.py" why T1 RESEARCH.map
"${RESEARCH_PYTHON}" "${RESEARCH_GRAPH_DIR}/scripts/graph.py" changed DATA1 RESEARCH.map
```

For a claim, result or run, `trace` and `why` follow the manuscript annotations and RUN receipts. For each reachable RUN they identify the hypothesis, assumption wording, check and failure action in `analysis-plan.md` at its declared `analysis_plan_freeze`. The freeze must be in the run's history and precede the output commit. A receipt with an `execution_freeze` must also place the plan at or before that execution boundary. An unavailable freeze, hypothesis or test is reported as `NOT_VERIFIED`. A recorded assumption alone gives no evidence that its check passed.

Query the planned test directly with `why T1` for the current working-tree prerequisites. `changed` uses the current recorded relations to locate candidate downstream consequences. Inspect the relevant frozen plan before revising a historical conclusion.

This graph is a local inspection tool. For model-facing reads governed by a study's access policy, use the [study views](../research-map/SKILL.md#study-views) with the model audience.

## Versioned decision and release view

In supervised projects, use `../research-map/scripts/research.py supervise graph --root <project>` for DEC/REVIEW/REF/REL and versioned resource dependencies; add `--id <node>` for affected candidates. This complements the H/E/T/DATA/RUN/R/C view above. Read `../research-map/reference/supervision.md` for binding semantics. Neither view becomes a source of truth or a scientific verdict.
