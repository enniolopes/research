# Phase 7 — Review

Invoke `reviewer-2` in a separate context and persist its result as `.research/reviews/REVIEW-<n>.md` with the reviewed repository commit and manuscript path.

For a report on a single manuscript, put `Document-SHA256: <64 hex digits>` on its first nonblank line, using the SHA-256 of the exact manuscript bytes inspected. Keep the reviewed commit and path in the report. The study view can then compare those bytes with the available manuscripts. Earlier reports without the header can still be located and inspected. A byte match alone leaves the review’s scope, findings and applicability to the researcher to assess.

The separation is procedural: it prevents the authoring context from silently grading itself, but does not imply independent expertise, sources or model errors. Obtain external/domain review when the claim or institution requires it.

Use reporting checklists that are actually applicable to the design/venue rather than hard-coding one checklist into the core. Every material FAIL is fixed or rebutted durably; rerun affected checks. Material manuscript/result changes make the review stale.

Exit when the current material state has a durable separate-context adversarial review and no unresolved material finding is being hidden by an overall verdict.

In supervised projects, follow the corresponding action and role contract in `../../research-map/reference/supervision.md`.
