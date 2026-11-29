# Review work produced outside research

Use for a third-party paper, report or historical study without this system's native artifacts. Audit what is available before proposing a new study. Do not manufacture a protocol freeze, run manifest or author history, and do not require migration to RESEARCH.map before useful review can begin.

1. Identify the version reviewed and available manuscript, supplements, data, code and registration. Preserve original material. Record access limits and locators.
2. Extract material claims with source locations; separate the authors' statements, the reviewer's reconstruction and independently reproduced findings. A reported number is a cited result, not a computation executed by this system.
3. Reconstruct the smallest question → measure/design → evidence → inference chain needed to assess each claim. Apply the inference bridge only where relevant. Missing native annotations are not a scientific defect.
4. For each claim distinguish a demonstrated error/overclaim, a plausible unresolved vulnerability, and unavailable verification. Missing information alone establishes neither falsity nor misconduct. Preserve justified conclusions and identify the smallest resolving action; report irreducible disagreement rather than inventing certainty.
5. Send inspectable material to reviewer-2 in external-review mode for a separate-context adversarial review. That separation is procedural, not evidence of independent expertise or independent error sources. If unavailable, label the product an authoring-context assessment with separate-context review NOT_VERIFIED; still deliver the useful inspection.
6. Save the review as its own artifact, linked to the reviewed version. If reanalysis is authorized and feasible, record its own inputs/code/results separately and compare against the authors' claim. Do not silently edit the source or recast a new analysis as reproduction.

Start the user-facing review with the question, conclusion allowed by available evidence, decisive support, main limitation and next resolving action. Follow with claim-level findings and exact locations. Overall verdicts must not conceal that different claims have different evidential status.

When the review turns on a design-specific quality criterion, consult [how to choose criteria for the question and design](inference-and-revision.md#choose-criteria-for-the-question-and-design). Do not impose observational reporting checklists on unrelated designs or claim expertise beyond the material inspected. Material unfamiliar methodology requires primary-source inspection or specialist review; localize that limit rather than blocking unrelated findings.

## Resume an external review from the study directory

When saving the current assessment in a study without native Research records, use
`RESEARCH-REVIEW.md` at the study root. Update this report when the judgment changes.
Use explicit headings such as “Question”, “Method”, “Conclusion”, “Uncertainty” and
“Next action” (or “Pergunta”, “Método”, “Conclusão”, “Incerteza” and “Próxima ação”).
Link each statement to its supporting local files with inline Markdown links.
For an existing report, the root document can cite the detailed assessment in place.

Run `research.py view status --root . --audience model` to resume. Use the returned
selector with `view explain`, or `view impact PATH --root . --audience model` for a
cited study-relative path. Impact shows the sections citing that path. This
declaration alone does not verify the underlying data or their current contents.
Native maps and supervised studies retain their existing visibility rules.

## Close an external review

Deliver the version-linked assessment when the requested claims have a disposition grounded in located evidence. Identify the scope of inspection, unresolved questions and the smallest action that could settle each material uncertainty. Record the separate-context review outcome or its explicit `NOT_VERIFIED` status. A negative or qualified assessment can complete the review assignment. If reproducing a result was also requested, report whether that work was completed and keep any unavailable verification visible.
