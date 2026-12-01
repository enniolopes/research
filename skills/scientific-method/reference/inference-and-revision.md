# Inference and local revision

Read when a claim interprets a measure, attributes a mechanism, compares explanations, or must be revised after evidence changes. Store the work in the existing protocol/analysis plan, manuscript inference and decision log; do not create a parallel knowledge ledger.

## Start a documentary inquiry

Use this route when the question concerns the meaning of an identifiable set of sources. A numerical question such as how often a population holds a view still needs an appropriate sample and design, even when the input consists of interviews.

Start with the question, the available corpus and why those sources can speak to it. If the sources have yet to be obtained, record the gap and the next feasible action. Keep the working account in `RESEARCH-STUDY.md` at the study root. In an existing project, resume its current records before choosing where to write. Use headings such as Question, Method, C1, C2, Uncertainty and Next action when there is something to report. Early work may consist of just the question and next action.

For each material interpretation, cite the passage using an inline Markdown link to the local source and a locator such as the speaker turn or section. Explain whose words they are, your reasoning and its scope. Check a conflicting passage or plausible alternative when available. Cite all material origins in the section that uses them so the study policy can be applied. Use authorized material throughout. Version the account and the sources or their permitted references in Git.

On a correction, follow [impact requires a recorded relationship](../../research-map/SKILL.md#impact-requires-a-recorded-relationship) to locate candidate interpretations where links exist. Inspect the corrected passage in context before updating the account. Preserve separately supported readings and leave a reason for the revision in the study history. Seek separate-context review before releasing material claims. The study view supports navigation here; quantitative validators and run receipts apply when there is an actual quantitative analysis.

## Close a documentary inquiry

In `RESEARCH-STUDY.md`, answer the question for the identified corpus. Link each material interpretation to its source passage, explain how it supports the reading, and record any contrary passage or unresolved ambiguity that affects the answer. Name any material limit and the evidence that would warrant revisiting the reading. A later session can resume from this account with `view status` and inspect its cited sections with `view explain`. If the user requests release, obtain the separate-context review described above before releasing material claims.

## Choose criteria for the question and design

When a methodological choice could change the answer, identify the claim at stake and what would justify it under the study's approach. The National Research Council develops two useful principles for empirical education research: choose a method capable of investigating the question and make the reasoning from evidence to conclusion explicit. In qualitative psychology, Levitt and colleagues assess methodological integrity through fidelity to the phenomenon and usefulness for the study's goals. [National Research Council, chapter 3](https://www.nationalacademies.org/read/10236/chapter/5) · [Levitt et al.](https://doi.org/10.1037/qup0000082)

For example, before criticizing a thematic analysis for lacking agreement between coders, identify the approach the authors used. In reflexive thematic analysis, examine how the researchers developed their interpretation and how the material supports it. Applying a coding-reliability criterion here can misjudge the work. [Braun and Clarke](https://doi.org/10.1080/14780887.2020.1769238)

When appraising empirical studies in a mixed studies review, the MMAT starts with the clarity of the question and the capacity of the collected data to answer it. Then use the criteria for the relevant design, including integration when appraising mixed methods. Its development study examined the content validity of appraisal criteria. [MMAT user guide](https://bmjopen.bmj.com/content/bmjopen/11/2/e039246/DC3/embed/inline-supplementary-material-3.pdf) · [Hong et al.](https://pubmed.ncbi.nlm.nih.gov/30905698/)

If a source informs a material choice, cite the passage you inspected in the existing plan, decision or review and explain why it applies here. Use the study's own material to support its findings.

## Make the inferential bridge inspectable

Before adopting an interpretation, distinguish the observation from what it is said to mean. In the claim's interpretation boundary or nearby manuscript reasoning, record only the links material to this claim:

- construct and operational measure, with the evidence and conditions allowing that interpretation;
- target population, context and predicted observable consequence;
- a plausible rival that could produce the same result, and an observation or comparison where predictions differ;
- what the current design can distinguish, what remains unidentified, and the resulting permitted wording.

For construct-dependent work, a small table of construct → measure → prediction → rival → discriminating observation is a usable nomological representation. It records a theory's commitments, not established truth. Do not require a network for a directly operational descriptive claim, or invent a rival just to fill a field. Record a missing discriminator rather than pretending the available data identify one explanation.

Before attributing a gain to a proposed mechanism, compare with a credible simpler explanation under comparable information, resources and evaluation. A privileged diagnostic baseline can locate an explanation without demonstrating a deployable alternative. Preserve that distinction. Judge a representation by its contribution to the question, not by its philosophical vocabulary.

Do not count multiple papers, reviewers or measurements as independent support without examining shared data, sources and assumptions. A source can be reliable for one proposition and inadequate for another. Criticism is a proposal to inspect, not an instruction to change the conclusion.

## Choose the next useful check

Within the declared budget, prefer the feasible observation that could change the consequential inference over repeated checks of already settled details. State the rival predictions, approximate cost and decision consequence. If no available check can distinguish them, narrow the claim or retain uncertainty. Do not invent numerical information-gain estimates, require endless objections, or block work whose relevant conditions are already satisfied.

## Revise only what the correction warrants

1. Identify the changed source/data/assumption/result and retain its previous identity/version. Corrected computed results receive a new run/result identity under the existing run contract.
2. Use graph `changed` where native lineage exists; for documents follow [the view's relationship boundary](../../research-map/SKILL.md#impact-requires-a-recorded-relationship). During authorized revision, inspect the permitted manuscript, figures, summaries and shared assumptions too. Navigation is incomplete, not proof that an unlisted claim is unaffected.
3. For each affected claim inspect the actual inference and any remaining independent support. Record whether its scope/support is retained, narrowed, withdrawn or pending reassessment. These are revision dispositions, not new hypothesis terminal states. Loss of one support does not prove falsity; do not withdraw an unaffected empirical result merely because its preferred explanation failed.
4. Append a decision naming the changed evidence, affected claim IDs, old/new evaluation, surviving support, unresolved checks and revision condition. If superseding a decision, name it explicitly. Update the authoritative manuscript/plan and map pointers; preserve history. A deferred reassessment must remain visible and cannot silently pass CLAIM/PUBLISH.
5. Rerun only affected computations/checks and obtain fresh review of material changes. Unrelated supported work can proceed.

The scientific adequacy of these links requires judgment. A parser can check identity or reachability, not establish construct validity, causal identification or truth.
