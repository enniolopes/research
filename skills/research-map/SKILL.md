---
name: research-map
description: Operational memory and mechanical validation across sessions for one research repository. Keeps a small RESEARCH.map pointing to authoritative artifacts, resumes state before work, updates on observable state changes, and composes structural and epistemic integrity checks. Normally invoked internally by scientific-method; direct modes remain available for debugging and power users.
when_to_use: Use internally at the start of an existing research session, after gate/hypothesis/registration/corrected-number changes, and before commits or release. Direct triggers include resume, status, validate, update the map, or initialize an existing research.
license: CC-BY-NC-4.0
metadata:
  version: 0.12.0
argument-hint: 'status|init|resume|update|validate [path to study]'
---

# Research map

`RESEARCH.map` is the one-screen operational index of a research. It is not a second copy of protocol, analysis plan, results, lineage or history. The repository artifacts remain authoritative; the map says where they are and what state the research is in.

`scientific-method` normally invokes this skill automatically. Do not require the user to perform a session ritual manually.

For script calls in any mode below, first use [runtime invocation](#runtime-invocation) to resolve the installed script directory and an available interpreter.

- `status` — select the input using [Study views](#study-views), then call `view status --audience model` directly, including for the first request. Explanation and impact requests use the same input and audience.

## Map contract

The grammar and examples live in `reference/map-schema.md`; a blank map is `templates/RESEARCH.map`.

Fixed sections, in order:

| Section | Holds |
|---|---|
| `## Layout` | `protocol`, `decisions`, `aggregates`, `documents`, `notebooks`, `references`; optional disclosure `floor` |
| `## Question` | question pointer; `Problem:` state/brief; `Registration:` state |
| `## Hypotheses` | prediction, refutation, terminal state and pointer; keep the active portfolio intentionally small |
| `## Gates` | one row for 1A, 1B and phases 2–8; state plus evidence for every reached gate |
| `## Deferred` | ideas set aside during exploration or after freeze, dated with entry condition |
| `## Last session` | dated state changes and exactly one `Next:` line |

Do not add analysis-plan contents, run manifests or graph edges to the map. `analysis-plan.md` is authoritative for analytic commitment; `.research/runs/` for executions; `research-graph` derives lineage.

## `init`

Build a map from an existing protocol and decision log. Fill only state that belongs in the map. Every gate starts `pending` and becomes `reached` only when the artifact the gate produces exists and the gate row points to it. Finish with `validate`.

## `resume`

Use this mode when resuming active research work. Consult the map and the authoritative artifacts permitted for the action, phase and audience. Return the question, permitted conclusion, decisive evidence, main limitation, next action, material blockers and last change. Run the fast integrity subset `--only map,plan,runs,exposure`. Full validation is reserved for commits, native review and publication. Do not imply a conclusion merely from a gate state.

A stale map never outranks current executable/source evidence. If map narrative conflicts with current code/data/artifacts, surface the contradiction, use verifiable current evidence and preserve the correction.

## Study views

For optional external literature registration, passage retrieval and recorded-use tracing, follow [the source-library procedure](reference/sources.md). It owns source commands and explicit library integration with explanation/impact views.

From the study directory, use the installed dispatcher to inspect recorded material offline. In the commands below, set `RESEARCH_MAP_DIR` to the absolute parent directory of this installed `SKILL.md`. Resolve it from the skill path supplied by your host. In Claude Code you can use `RESEARCH_MAP_DIR="${CLAUDE_SKILL_DIR}"` while this skill is active. Keep the study as the working directory. For any output sent to a model, select `--audience model` in either format. Use `--audience local` for direct human inspection. Apply the study's [capability policy](reference/capability-policy.md) to sources and quoted material.

Choose the input before querying:

- For a supplied manuscript or ordinary study document, use `--document FILE` directly, even when several related files share the directory. Select the document the user wants assessed or revised, not an arbitrary neighboring file. Set `RESEARCH_DOCUMENT` to that file's path for the example below.
- For the recorded study as a whole, use `--root .`. This reads native records or the existing `RESEARCH-REVIEW.md` / `RESEARCH-STUDY.md` account. A folder containing ordinary documents alone is not an indexed study. Do not create a map or review history merely to make a query succeed.
- If no target is established and several studies or documents could match, ask for the intended target. Do not inspect their contents to guess. Missing or withheld material is a coverage limit, not permission to switch inputs and bypass it.

For status, explanation and impact, answer solely from the view, including when coverage is partial or a source is unsupported. The view applies source permissions and phase boundaries. Opening the map, manuscripts or results separately, invoking operational resume or running validators to complete the answer can expose blinded or restricted outcomes.

### Runtime invocation

Resolve `RESEARCH_MAP_DIR` from this installed skill as described above. Before the first runtime call, select an available Python 3.10+ interpreter. In a POSIX shell, run this probe and retain the resolved `RESEARCH_PYTHON` path for subsequent calls (shell variables may not persist between host tool calls). Use it for the installed scripts and local Python checks; do not assume a `python` alias exists or install one. If neither name works, report that runtime execution is unavailable and continue only work that does not require it.

```bash
RESEARCH_PYTHON=
for research_candidate in python3 python; do
    if "$research_candidate" -c 'import sys; sys.exit(sys.version_info < (3, 10))' 2>/dev/null; then
        RESEARCH_PYTHON="$(command -v "$research_candidate")"
        break
    fi
done
if [ -z "$RESEARCH_PYTHON" ]; then
    printf '%s\n' 'Research runtime requires an available Python 3.10+ interpreter.' >&2
    exit 1
fi
```

With the interpreter and the intended input selected, use the corresponding command:

```bash
"${RESEARCH_PYTHON}" "${RESEARCH_MAP_DIR}/scripts/research.py" view status --document "${RESEARCH_DOCUMENT}" --audience model
```

For recorded study state and native claims:

```bash
"${RESEARCH_PYTHON}" "${RESEARCH_MAP_DIR}/scripts/research.py" view status --root . --audience model
"${RESEARCH_PYTHON}" "${RESEARCH_MAP_DIR}/scripts/research.py" view explain C1 --root . --audience model --format json
"${RESEARCH_PYTHON}" "${RESEARCH_MAP_DIR}/scripts/research.py" view explain C1 --check-inputs committed --root . --audience model
```

The status field describes query coverage. For visible native runs or claims, `input_scope: not_checked` records that the status query did not compare input versions. A scientific judgment needs a source, scope and author. Use the selector from the response when a short ID identifies several occurrences. For a changed study resource, pass its selector to `view impact` with the same root and audience. Inspect the reported support paths, remaining evidence and coverage before recording a revised judgment. A newly discovered dependency may need to be recorded first.

When asked whether a native claim still applies, use the committed-input check on that claim. It compares each visible run input at its recorded path with the file in the current Git commit. In JSON, `input_check.coverage` describes the comparison and each entry in `input_check.inputs` gives its state and basis. Use the selector to find the receipt and input path in the explanation. An absent file in the current commit is distinct from an input whose identity could not be verified. A matching execution-freeze comparison identifies the same file bytes as the declared pre-execution version. Evidence that the analysis actually used those bytes comes from the execution and its review. A legacy run commit identifies the archived version only. Uncommitted data edits are outside this check. If the target is ambiguous, use its returned occurrence selector. When a phase, access restriction or incomplete receipt limits the comparison, report what remains unknown.

A changed input calls for checking whether the estimate or its interpretation changes. Preserve the historical receipt and give a new execution its own run and result identifiers. An authorship erratum can require a citation update while the reported table retains its scope. A causal reading of an unchanged coefficient still requires support from the study design. Historical replay separately tests regeneration at the recorded freeze.

### Impact requires a recorded relationship

For a documentary inquiry or standalone document, `view impact PATH --document FILE --audience model` traces declared inline citations relative to that document. Use a cited path or a selector returned by the view, not the filename of a new correction merely because it is nearby. The correction may revise a source already cited under another path; identify that source from the permitted view before querying impact. Keep the same input and audience.

When no corresponding relationship is recorded, an impact query cannot locate the affected reasoning. Do not repeat the query with guessed filenames or add a link just to obtain a result. Report the missing relationship for a status/impact request. For an authorized substantive review or revision, follow the [external review procedure](../scientific-method/reference/external-review.md) and assess the supplied evidence under its access and exposure constraints. Record any newly justified relation as part of that work, not as pre-existing provenance. `not_found` or an empty impact result never establishes that a claim is unaffected.

For a standalone manuscript, use `view status --document FILE --audience model` or `view explain SELECTOR --document FILE --audience model`. The dispatcher reads UTF-8 text directly. An optional `--review REPORT` supplies a separate text review whose first nonblank line is `Document-SHA256: <64 hex digits>` for the exact manuscript bytes. Distinguish what the author reported, what the reviewer reconstructed and what a recorded execution reproduced. A missing judgment is a gap. When the user requests an assessment, follow the appropriate study or [external review procedure](../scientific-method/reference/external-review.md). For a PDF review, inspect authorized pages and cite their locations.

### Find the same claim in another clone

1. Use clean clones of the same study, with the files used by the view at their committed versions and no untracked or ignored files affecting the study. Give the recipient the full study commit SHA, the visible claim entry's repository-relative `source` and its exact `locator`, including any column (for example, `L2:196`). Share these fields only with an authorized audience. If the model view withholds the revision, an authorized human can compare the commits locally.
2. In the receiving clone, check that `git rev-parse HEAD` equals the supplied SHA. A location at a different revision can identify a different claim. At the matching revision, run `"${RESEARCH_PYTHON}" "${RESEARCH_MAP_DIR}/scripts/research.py" view status --root . --audience model --format json` with the same study input and audience as the sender.
3. Find the entry in `entries` matching both `source` and `locator`. For exactly one match, pass **its local selector** to `view explain SELECTOR --root . --audience model`. Selectors can change between clones and two claims can share `C1`. Report multiple matches as ambiguous. If the view omits or withholds the entry, report that limit and keep the same access boundary.

## `update`

Update only on observable events: gate state/evidence changed, hypothesis terminal state changed, registration changed, a material number was corrected, or a commit is about to record those changes. Keep `Gates`, `Hypotheses`, `Question` state and `Last session` synchronized with their authoritative artifacts; never copy result prose into the map. Run `validate` after the update.

## `validate`

Run the composed validator:

```bash
"${RESEARCH_PYTHON}" "${RESEARCH_MAP_DIR}/scripts/validate_all.py" RESEARCH.map --offline
```

Structural checks:

- `map` — minimal schema, pointers, distinct 1A/1B/2–8 gates, problem-before-protocol and state integrity;
- `numbers` — document and locally computed problem-brief numbers are present in committed aggregates at quoted precision (presence, not provenance);
- `decisions` — decision block IDs/order, supersession references and revision conditions; Git preserves the edit history, but this check does not prove block immutability;
- `disclosure` — no count cell below the map floor under documents;
- `citations` — bibliographic resolution; offline is `NOT_VERIFIED`;
- `notebooks` — no committed notebook outputs/execution counts.

The epistemic checks add:

- `plan` — stable H/E/T IDs, decision rules, assumptions/checks/failure actions, dependence and interpretation boundary;
- `runs` — append-only run receipts, result artifacts, confirmatory plan/execution freeze ancestry, and a freeze→run diff containing only declared outputs;
- `lineage` — material claim annotations resolve through result/run and hypothesis-deciding claims use the planned primary test;
- `exposure` — data whose observed content generated or selected a non-precommitted confirmatory choice are not silently reused as independent confirmatory or validation evidence. Triggering an already-frozen rule is not adaptive generation.

When `.research/assessments/` exists, full validation also checks `assessments`: schema, versioned answer domain, exact evidence-text digest and append-only history. When `.research/executions/` exists, it checks `executions`: prospective command/resource/output contracts and append-only history. When `.research/policy.json` exists, it checks `policy`: unambiguous repository-relative resource selectors and explicit egress decisions. Projects without these optional artifacts keep the previous validation behavior.

A check with nothing to examine reports `NOT_VERIFIED`, never `PASS`. Exit is nonzero on `FAIL`; `--strict` also treats `NOT_VERIFIED` as failure.

Use `--only` to isolate checks, for example:

```bash
"${RESEARCH_PYTHON}" "${RESEARCH_MAP_DIR}/scripts/validate_all.py" RESEARCH.map --offline --only plan,runs,lineage,exposure
```

Mechanical `PASS` means only that those invariants passed. It never means the design, method or claim is scientifically true.

For a run with a recorded replay recipe, computational regeneration is a separate check:

```bash
"${RESEARCH_PYTHON}" "${RESEARCH_MAP_DIR}/scripts/replay.py" RUN-4 --root .
```

It returns `EXACT`, `DRIFT`, `ERROR`, or `NOT_VERIFIED`. If a matching output already contained the reported bytes at the execution freeze, regeneration of that output is `NOT_VERIFIED`. Freeze a new run with a fresh output path to demonstrate regeneration. Replay is useful evidence, not a prerequisite for a scientifically valid run; restricted data, expensive computation or unavailable historical environments may legitimately remain `NOT_VERIFIED`.

## Boundaries

A number belongs in an aggregate; a scientific commitment in protocol/analysis plan; a methodological choice in the decision log; an execution in a run receipt; a claim in the manuscript. Lineage is derived on demand. The map only points to current state and next action.

## Versioned decision supervision (opt-in)

The runtime and schemas belong to this skill. In initialized projects, read `reference/supervision.md`; the public runtime dispatcher is `scripts/research.py`. Resume also calls `supervise resume` to expose changed eligibility and unfinished operations; include `supervision` in the fast validation subset. Full validation automatically includes it when project identity exists. Preserve the distinction between historical, pending and current state when updating the map.
