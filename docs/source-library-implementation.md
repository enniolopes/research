# Source-library implementation evidence

This map relates the issue #60 acceptance IDs to inspectable tests. A mapped test establishes only its assertions; it is not a declaration that every requirement or scientific use case is complete. Runtime ownership remains in [architecture](architecture.md), operational procedure in [sources](../skills/research-map/reference/sources.md), and empirical admission in the [pilot protocol](source-library-pilot.md).

## Delivery and pending work

The implementation provides optional local registration, normalized ingestion, bounded lexical search/read, retained document/extraction identities, reported evidence uses, correction relations and opt-in explanation/impact. It does not initialize supervision. Source uses preserve the target document for historical origin checks. Existing scientific records remain their own authority.

The optional Poppler adapter supplies text and whole-page renders with explicit coverage/limitations. It does not provide OCR, semantic equation/table extraction or independent evidence assessment. Its availability, synthetic integration and bounded development comparison are distinct from S3 empirical admission. Detailed corpus results belong in the local evaluation project. Owner-delegated model keys and bounded development/external comparisons are recorded in [the current evaluation](#stages-3-to-6-evaluation-execution-2026-12-05). Representative scientific fidelity and qualified scientific admission remain unestablished. A completed bounded comparison is distinct from full S5 acceptance; no improvement in scientific outcomes is claimed.

The PDF-to-CLI integration checks in [test_sources_pdf.py](../tests/test_sources_pdf.py) cover recoverable word-character loss, page/count warnings, reading the corresponding page image, JSON errors for local/model audiences, no extraction publication on malformed XML, and a successful subsequent attempt. These tests call the CLI entry point in process, use real Poppler/rendering on synthetic PDFs, and inject XML at the native-command output boundary; they do not demonstrate every native host's behavior. The same file checks old version-1 extraction retention alongside version-2 visual navigation. The operational behavior is specified in [sources](../skills/research-map/reference/sources.md#register-and-ingest).

## Development exercise

Attempt B processed two pages from each of six authorized development documents. All six Poppler extractions and six MuPDF text comparisons completed. Recorded checks found unchanged original bytes and valid package, asset/image and bounding-box mechanics. These are mechanical results, not six scientific acceptance passes. Detailed records remain local at `.temp/source-library-dev/attempt-b/report.json`, `summary.json` and `visual-review.json`; corpus names, hashes and excerpts are intentionally not copied here.

The initial harness attempt used invalid source identifiers and remains recorded. Attempt B followed a prospective amendment and repeated the complete scheduled set; it was not a selective rerun of favorable cases.

An assistant-model development inspection compared one first-page title region per document with retained text and projected coordinates. It was neither human review nor independent scientific review, and no retrospective accuracy score was assigned. Boxes appeared spatially consistent at the displayed resolution, but transcription errors remained: a superscript marker was confused with punctuation, and a `fi` ligature disappeared in a title in both related document versions. MuPDF also diverged at those locations. Agreement between tools therefore cannot replace an original-based answer key.

The selected regions did not exercise dense equations or scans; dense tables, diagram semantics, full reading order and full-page completeness were not validated. S3 is not admitted for complex-content fidelity on this evidence, and S5 remains pending. No content correction or re-extraction is claimed from the qualitative inspection.

## Mechanical traceability

Test names below are methods within the linked files. “Partial” identifies a narrower assertion than the issue's full acceptance case; it is not a passing substitute for the remainder.

| ID | Existing test evidence | Scope or remaining obligation |
|---|---|---|
| T01 | [test_sources.py](../tests/test_sources.py): `test_register_is_idempotent_and_versions_are_not_overwritten`, `test_check_lists_registered_documents_without_extraction_and_paginates` | Copies/retries preserve identity; paginated inventory exposes registered locations even before extraction. |
| T02 | [test_sources_acceptance.py](../tests/test_sources_acceptance.py): `test_same_doi_and_bibliographic_key_keep_distinct_document_versions` | Same DOI/key preserves distinct bytes; bibliography linkage remains opaque. |
| T03 | `test_stale_and_missing_original_keep_historical_passage`, `test_alias_state_describes_the_returned_original_path` | Changed/missing originals and alias-state consistency. |
| T04 | [test_sources_acceptance.py](../tests/test_sources_acceptance.py): `test_catalogue_uri_and_abstract_do_not_establish_full_inspection` | Catalogue-only registration yields no passage; abstract/unprocessed pages remain partial, without full-inspection provenance. |
| T05 | [test_sources_pdf.py](../tests/test_sources_pdf.py): `test_text_image_and_unprocessed_pages`, `test_blank_rotated_page_reports_ocr_limit`, `test_rotated_rectangles_use_display_dimensions_and_anchor_coordinates` | Synthetic nonblank rectangles cover 0/90/180/270 degrees, physical dimensions, known text centers and raster proportions. Complex original-region fidelity still requires evaluation. |
| T06 | `test_blank_rotated_page_reports_ocr_limit` | Partial: no OCR capability and explicit limitation; no omitted-sign scientific interpretation oracle. |
| T07 | [test_sources.py](../tests/test_sources.py): `test_reextract_preserves_old_selector_and_content`, `test_use_and_correction_trace_old_evidence_without_retracting_other_support` | Earlier passage remains resolvable; declared uses/corrections trace it. |
| T08 | [test_sources_boundaries.py](../tests/test_sources_boundaries.py): `test_t08_interrupted_publication_is_invisible_and_retry_is_idempotent` | Also [test_sources_acceptance.py](../tests/test_sources_acceptance.py): `test_interruption_before_or_after_rename_has_atomic_visibility_and_retry`, `test_stale_writer_lock_requires_explicit_recovery`. Covers both sides of publication and explicit stale-lock recovery; not arbitrary host crash durability. |
| T09 | `test_t09_competing_writer_cannot_publish_and_retry_preserves_identity` | Concurrent lock conflict and retry identity. |
| T10 | [test_sources.py](../tests/test_sources.py): `test_policy_withholds_origin_and_its_public_derivative_fingerprint` | Restricted original mutation does not change public snapshot or reveal its identity. |
| T11 | [test_sources_boundaries.py](../tests/test_sources_boundaries.py): `test_t11_two_unstable_reads_return_no_entries_or_snapshot` | Also [test_sources_acceptance.py](../tests/test_sources_acceptance.py): `test_real_source_and_policy_changes_retry_once_and_reject_second_change`. Mutates actual source/policy bytes during observation; one change recovers, two changes return empty partial without a snapshot. |
| T12 | [test_sources_pdf.py](../tests/test_sources_pdf.py): `test_missing_capability_never_launches`, `test_input_byte_limit_never_launches` | Partial: unavailable tools and size rejection before launch. Model/network-denial adapter cases are not demonstrated by these tests; this adapter declares neither capability. |
| T13 | [test_sources.py](../tests/test_sources.py): `test_use_and_correction_trace_old_evidence_without_retracting_other_support`; [test_sources_use_privacy.py](../tests/test_sources_use_privacy.py): `test_correction_reaches_exact_annotated_claim_occurrence` | Correction candidates reach old uses and precise claims, retaining other declared support; independence is not inferred. |
| T14 | [test_sources_acceptance.py](../tests/test_sources_acceptance.py): `test_editorial_bibliography_changes_do_not_retarget_use_or_create_correction` | Key/authorship edits preserve old use bytes and create no scientific correction. |
| T15 | [test_sources_boundaries.py](../tests/test_sources_boundaries.py): `test_t15_external_claim_token_does_not_create_native_claim` | External token remains external evidence. |
| T16 | `test_t16_existing_supervised_rules_fingerprint_is_unchanged`; [test_supervision.py](../tests/test_supervision.py): `test_exported_schemas_equal_runtime_contracts` | Fingerprint/schema checks plus existing regression suite; not scientific compatibility proof. |
| T17 | [test_sources.py](../tests/test_sources.py): `test_pagination_has_explicit_continuation`, `test_partial_extraction_never_proves_absence`, `test_check_lists_registered_documents_without_extraction_and_paginates` | Bounded search/inventory pagination and scoped absence. |
| T18 | `test_malformed_bundle_and_traversal_leave_no_published_extraction`, `test_nonobject_bundle_reports_structured_error`, `test_native_glob_and_library_derivatives_are_not_external_origins`, `test_use_publication_refuses_symlink_directory`, `test_registration_response_respects_record_policy`; [test_sources_use_privacy.py](../tests/test_sources_use_privacy.py): `test_historical_use_cannot_republish_restricted_citation` | Boundary examples, including historical citations; not a general proof against arbitrary provenance cycles or host side channels. |
| T19 | [test_sources.py](../tests/test_sources.py): subprocess CLI scenarios; [test_sources_pdf.py](../tests/test_sources_pdf.py): `test_missing_capability_never_launches` | Also [test_sources_acceptance.py](../tests/test_sources_acceptance.py): `test_core_cli_with_site_packages_disabled` runs register/ingest/search/read/check under Python `-S`; optional native tools remain separate. |

U1–U7 still require their end-to-end demonstrations and semantic evaluation where applicable. U8 remains a compatibility/scope limit.

Additional T18/R9 boundary coverage in [test_sources_use_privacy.py](../tests/test_sources_use_privacy.py): `test_generic_document_view_cannot_read_library_derivatives` refuses raw retained-document/extraction reads through generic model views despite public derivative policy; `test_archive_cannot_be_registered_as_origin_in_another_library` rejects cross-library origin laundering. The `.source-library` marker routes model-facing reads through origin-aware projections; it is not host filesystem isolation.

## Issue 60 acceptance reconciliation — 2026-12-04

Stage 1 consolidates evidence after PR #68, against `0b6312e0268716b74314dc21817d66582e582475`. It does not change the [issue's acceptance criteria](https://github.com/enniolopes/research/issues/60), admit S3/S5, or execute a new scientific comparison. The T01–T19 table above remains the test-method index; the tables below connect it to requirements and user tasks. Historical verification sections retain their original targets and dates.

Here, **mechanical evidence** means the named assertions exist, not that an entire requirement is certified. **Partial** identifies a missing part of the specified oracle. **Pending** means the required demonstration or evaluation has not been established by the inspected evidence. No requirement is closed by an approximate substitute.

### Target and retained evidence

Local reconciliation artifacts are in `.temp/issue-60-stage1/`; they are evaluation material, not shipped plugin state. `check_evidence.py` and `evidence-check.json` record the identity/accounting checks. `exposure-index.json` indexes known visual observations by document, separately from mechanical page counts, leaving other exposure and related-version grouping unknown. It is not a complete exposure history or a reserved allocation. Corpus names, document hashes, excerpts and answer keys remain local.

- The V5 freeze matches its manifest and protocol. All 30 frozen runtime/evaluator file hashes and all nine reviewed-file hashes match this target. The retained 328-test log matches the hash in V5's code-review record. This connects the earlier evidence to matching bytes; it does not rename the earlier worktree review as a new review of main.
- All 84 manifest documents still match their original hashes and current corpus membership. There are no exact duplicate hashes. Related versions and shared-study groups are **not** thereby excluded; a complete grouping remains pending.
- V5's report accounts for 84 scheduled extractions: 43 complete, 41 expected partial under the 20-page cap, zero operational failures, and 1,231 of 5,172 declared pages. The recorded search/read probes pass for 80 documents; four have no qualifying lexical probe and are not search/read passes. These are extraction/retrieval mechanics, not fidelity scores.
- All 84 retained extraction records match V3 byte-for-byte; the five document-record pins in its semantic review match V5. All 1,231 V5 assets match their declared hashes. These checks establish identity and allow the bounded V3 observations to be attached to those records; they do not independently repeat the visual review.
- V3's semantic review covers ten development pages in five documents, including adaptively selected cases. It records text, reading-order, table-association and equation failures alongside preserved selected anchors and visual fallback. No representative accuracy estimate, qualified scientific adjudication or reserved acceptance follows from that review.
- The earlier six-document exercise records first-page title-region inspection by an assistant model, explicitly neither human nor independent. Initial selection by metadata does not erase that later exposure. Conversely, mechanically processing all 84 documents does not establish that every page was semantically inspected. V5 declares development/previous-or-unknown exposure; no eligible reserved partition is established.
- Earlier attempts remain distinct: the initial six-document harness failed before attempt B; V3 retains five failed fragment-query probes; V4 has no terminal report and records 33 parseable results plus incomplete files. V5 is the subsequent complete development attempt, not a replacement history. The first V5 collection timing attempt is recorded as interrupted; `collection-attempt-b/collection-result.json` subsequently records 84 documents/packages, two inventory pages and three partial query responses. Its timings/profile are descriptive, not a controlled utility comparison or an admission result.
- The initial 84-document run is also retained separately: 42 raw passes and 42 raw failures, with 81 valid operational packages in its derived summary. Its interpretation amendment explains 39 expected page-cap partials without rewriting the raw failures; three extraction failures remained. The wrapper returned 143 despite a terminal report and all per-document results, so a successful process exit is not claimed. Its original-anchor review is additional development exposure, not scientific admission. V2 contains a freeze/protocol/manifest but no execution report; it is not counted as an executed comparison.

### Requirement coverage

| Requirement | Existing mechanical evidence / owner | Remaining acceptance boundary |
|---|---|---|
| R1 — identity and duplication | T01, T02; registration and explicit relationships | U1 mixed-batch demonstration; real-corpus version/study grouping remains incomplete. |
| R2 — original versus derived | T04, T05; typed elements and generated/derived provenance in `test_sources_elements.py` | Representative original-based fidelity and U3/U5 semantic judgment; geometry alone cannot certify transcription. |
| R3 — bounded inspection | T04, partial T06, T17; coverage and reported use | Missing omitted-sign interpretation oracle; extraction success must not be promoted to scientific adequacy. |
| R4 — retention | T03, T07; immutable extraction pins and historical reads | U5/U6 end-to-end evidence under re-extraction and unavailable originals. |
| R5 — metadata versus science | T02, T14; explicit document relationships | U4/U7 judgments distinguishing editorial updates, related studies and scientific support. |
| R6 — applicability | T03, T11, T17; changed/missing originals and partial reads | U2/U6 answers must communicate the relevant limitation during the attempt. |
| R7 — compatibility | T15, T16, T19; schema/fingerprint and standard-library CLI checks | Evidence is bounded to tested formats/commands; no universal host-compatibility or scientific-compatibility claim. |
| R8 — bounded interface | T17; `test_sources_elements.py` Unicode/query cases and `test_sources_view_bounds.py` continuation cases | U2/U6 retrieval utility remains pending; lexical normalization is not semantic search. |
| R9 — origin-aware exposure | T10, T11, partial T18; `test_sources_use_privacy.py` | Concrete origin/derivative boundaries are covered; arbitrary source-origin cycles and host side channels are not certified. |
| R10 — historical impact | T13, T14; precise use/claim links and retained support | U7 passage-specific and document-wide correction demonstrations, with scientific judgments where needed. |
| R11 — execution authorization | Partial T12, T18; fixed local Poppler adapter, prelaunch availability/size checks and source procedure | Model/network adapter denial cases are not demonstrated. Output-audience policy is not extraction authorization; no generic capability gate or host sandbox is claimed. |

T08/T09 additionally cover publication interruption, retry and writer conflict across the source lifecycle. The explicit method references in the historical T01–T19 index resolve to existing tests, but existence is not full oracle adequacy. In particular:

- **T06:** blank/rotated-page and OCR-unavailability assertions do not test an omitted mathematical sign or its interpretation.
- **T12:** missing binaries and oversize-input tests assert no native launch; they do not exercise a prohibited model/network adapter. The current adapter is fixed to local Poppler. This evidence gap is not, by itself, a demonstrated runtime authorization bug or a reason to add an unused adapter.
- **T18:** in-package derivation-cycle rejection and finite context-cycle navigation are separate from arbitrary source-origin cycle rejection. Do not substitute one for the other.
- **R8 supplement:** tests cover NFC/casefold in both directions, the narrow Poppler accented-dotless-i fallback, canonical-before-approximate ordering, explicit partial warnings, pagination and unchanged retained evidence. Broad accent folding, mathematical compatibility normalization, dehyphenation and semantic retrieval are not supplied by that fallback.

### User-task acceptance

| Task | Evidence currently available | Missing demonstration / oracle |
|---|---|---|
| U1 — organize | T01/T02/T08/T09; 84-document mechanical inventory | One reproducible mixed batch with exact duplicate, distinct version and pending source, scored against its manifest. |
| U2 — recover | T03/T11/T17; 80 lexical search/read probes | Known answer plus unanswerable-within-scope task, scored for source, location, context, abstention and coverage. |
| U3 — explain equation/figure | T05/partial T06; bounded original-based development observations; separate assisted-structure candidate | Qualified original-localized keys for signs, variables, conditions, labels and material omissions; representative task execution. Existing observations already show automatic-text failures. |
| U4 — compare studies | T02/T04 and explicit relationship mechanics | Scored synthesis preserving population, design, measures, versions and shared-data distinctions. |
| U5 — write a review | T04/T07/T15 and provenance/retention mechanics | Bounded propositions individually checked against inspected passages; generated descriptions distinguished from originals. |
| U6 — resume | T03/T07/T17 and persistent-use mechanics | New solving context receives only authorized persisted state, then recovers question, previous use, uncertainty and next action. |
| U7 — correction | T13/T14 and impact mechanics | Passage-specific and document-wide corrections, with affected uses, uncertainty and independent support judged against a key. |

All seven remain pending as complete user-task acceptance demonstrations. U8 remains a scope boundary, not an added delivery. Engineering regressions and model-only development demonstrations may proceed, but do not stand in for the pilot's required scientific judgments.

### Disposition and next gate

S0–S2 and S4 have implemented mechanical paths and mapped tests; that does not close the empirical obligations. S3 has a real local adapter and development evidence, but lacks the required representative fidelity/candidate comparison and admission. S5 lacks an established reserved partition and completed prospective utility evaluation. No extractor winner or scientific benefit is established.

The issue's definition of done is accounted for as follows: U1–U7 and empirical comparisons are pending; R1–R11/T01–T19 are mapped above with explicit gaps; historical red/green, regression, adversarial boundary, interruption/retention, optional-library compatibility, schema and instruction-owner evidence is indexed here and in the existing test matrix. Prior independent implementation reviews retain their bounded targets; final-candidate review remains due after subsequent changes. The optional adapter is implemented but only partly evaluated. Benefit claims remain withheld, and the delivered scope/remaining work is explicit. These dispositions are not checked-off acceptance items.

Stage 2 must instantiate the existing [pilot protocol](source-library-pilot.md), including sample/strata, grouping and exposure, baseline, budgets, coverage thresholds, localized answer keys and scoring roles. The protocol requires the corpus owner to supply scientific judgments or a named qualified reviewer to record them; assigning an agent role does not establish qualification. No such qualification is established by the inspected review records. Unknown exposure blocks reserved eligibility, not development work. Missing reserved material or qualified judgment must be resolved before the dependent comparison; neither permits retrospective threshold changes or weakening the issue's definition of done.

Stage-1 verification on the unchanged runtime at this target: 84 source-focused tests passed, followed by all 328 tests (no skips reported). Both public script directories compiled and both plugin metadata files parsed. A documentation check resolved the T01–T19 method references and relative links and checked coverage of all requirement/task IDs. A separate-context read-only reviewer independently checked the retained hashes/counts and challenged exposure, oracle scope and review provenance; three probes held. Its minor test-reference-count finding was corrected by removing the unnecessary count. Logs and identity records remain in `.temp/issue-60-stage1/`. No new behavioral oracle or red-before claim belongs to this documentation-only stage.

## Stage 2 preparation — development protocol draft

The original v1 packet at `.temp/issue-60-stage2/README.md` instantiated the [pilot protocol](source-library-pilot.md) as a **draft**, not a frozen or executed comparison. It proposed five already-exposed development documents, ten extraction pages compared with local Poppler/MuPDF, and fourteen U1–U7 tasks paired across direct-file and library conditions (28 planned utility attempts). Synthetic identity/version/resume/correction fixtures are explicitly labeled; they do not change real papers. Original-localized model observations seed draft keys, not qualified scientific judgments. Document names, keys and source content stay in the evaluation project.

The packet specifies proposed numeric budgets, scoring, useful-coverage floor, condition order, setup-cost accounting, interruptions and context separation. It leaves scientific key validation, baseline relevance, actual model/measurement capabilities and solver-key isolation as explicit pre-execution requirements. Proposed development thresholds neither reinterpret earlier results nor waive mandatory task capabilities. Directory separation alone is not enforced key isolation. No eligible reserved partition, S3/S5 admission or production-fidelity conclusion is established by preparing this packet.

Preparation checks resolved all fourteen task/key pairs, 36 selected extraction units per backend, ten page locators, synthetic use pins, fixture hashes and unchanged original/runtime hashes. A separate-context review found four draft specification gaps; strata/hardware, extraction scoring, an anchor pointer and passage-level correction scope were corrected, and three subsequent read-only probes held. U4 additionally had an original-text-layer model draft with bounded page coverage and unresolved anomalies, explicitly without visual or qualified scientific review. That v1 packet remained **not ready to freeze**; no trial was run and the stage-1 runtime tests were not repeated for that documentation/preparation-only change.

### Owner-delegated development validation — v2

The user subsequently delegated the remaining validation and design choices to the assistant. `.temp/issue-60-stage2-v2/authorization.json` records the actual instruction and its bounded interpretation. This authorizes model-based development judgment; it does not manufacture a human reviewer, domain qualification, reserved exposure history or S5 admission. The generic pilot's scientific-admission requirements remain distinct from this explicitly authorized development method.

A fresh-context model reviewer viewed all ten original pages and accounted for all 36 extraction units: 33 accepted and three corrected (paragraph count, exact punctuation and an approximation qualifier). Six original-page task keys were checked against those images; a separate model reviewer resolved the two U4 comparison keys with original text and eight page renders; six synthetic keys were checked against fixture bytes and passage-level use declarations. Original ambiguities remain explicit, and unvalidated ancillary numerical claims were excluded from the bounded U4 key. Prior drafts and their errors remain retained.

The chosen comparator is explicitly files/native text/page images/plain notes, not an inferred description of the user's personal workflow. Numeric budgets and feasibility criteria are prospective development choices. Human maintenance effort remains unmeasured. The local execution wrapper uses fresh private filesystem namespaces and explicit text/image packets; the repository, reviewer keys and prior session history are absent from that process root. Synthetic authentication, filesystem, text and image preflights are retained, including failed setup attempts. Model input/output counters are observed; no universal host/network isolation or immutable model-weight claim follows. No new scientific task results were generated during this preparation.

The final packet review closed one missing U4a shared-data scoring dimension using already validated original evidence. V2 is now `FROZEN_DEVELOPMENT_READY`: its local `freeze.json` pins 80 candidate files, 80 packet files and five original-document identities, with zero pending development decisions and zero scientific attempts executed. This completes stage-2 preparation under the user's delegated development method; stage 3 still owes the scheduled task executions. The freeze does not close issue #60, establish a reserved partition or certify production fidelity. The runtime remains unchanged from stage 1; only documentation and private evaluation artifacts changed.

## Stages 3 to 6: evaluation execution (2026-12-05)

The user authorized completing execution, correction, external evaluation and final review. Results below distinguish native extraction, the model-facing workflow and engineering contracts. The candidate runtime remains at `0b6312e0268716b74314dc21817d66582e582475`; private inputs, answer keys and attempt logs remain in the authorized local evaluation directories.

### Stage 3: frozen development execution

All twenty scheduled page/backend extraction attempts completed within the native resource ceilings. Independent review checked all twenty attempt identities, eighty raw-artifact hashes, 114 artifact-manifest hashes and 165 frozen input pins. Original-based scoring covered 36 selected units per backend, not every element on each page. A subsequent adjudication corrected one inconsistent Poppler anchor score and distinguished unresolved mathematical grouping from demonstrated false propositions; the original judgments and outputs remain retained.

| Native backend | Complete selected units | Unsignaled error units observed | Fidelity unresolved | Development criterion met |
|---|---:|---:|---:|---|
| Poppler | 25/36 | 7 | 4 | No |
| MuPDF | 29/36 | 5 | 2 | No |

Neither reached the prospective 90% completeness floor with zero silent material errors. These selected observations do not establish a precise backend ranking, general scientific fidelity or a semantic extractor winner. The native text comparison also does not assess whether a model using the original page images can recover the required content. Evidence: `.temp/issue-60-stage3-extraction/`, including retained initial scoring and `adjudicated-judgments.json`.

All 28 scheduled utility attempts also finished, with input integrity checked before and after execution: nineteen emitted final answers, eight exhausted the cumulative packet-size ceiling, and one exhausted the request count. Independent model scoring counted 8/14 baseline tasks and 9/14 library tasks as complete; both fell below the frozen development floor. The sole paired difference was U1b. Both U7a answers left preservation of a historical use unresolved; no actual destructive history mutation was demonstrated. Action names compromised masking, which is disclosed. A final answer is not a passed task. Two evaluator confounds were observed: raw XML inflated the direct-file observation, and U1 setup performed library registration before the solver. Accordingly, this attempt cannot establish a fair workflow-benefit comparison. Its failures remain in the denominator; corrected execution is a separately versioned development attempt, never a replacement of the original results. Evidence: `.temp/issue-60-stage3/runs/stage3-utility-v1/` and `.temp/issue-60-stage3-scoring/`.

### Stage 4: evaluator corrections and repeated development execution

The correction belongs to the private evaluation controller, not the plugin runtime. It bounds plaintext and literal-search observations while retaining raw native artifacts, makes U1 registration solver-performed, preserves actual U1 state for repetition, and permits the same bounded batches of existing actions in both conditions. Numeric budgets, task keys, model and all 28 scheduled cases remain unchanged. Regression checks reproduced the evaluator defects before the fixes; the final focused suite passed 21 tests. Separate review tested controller/binary drift and malformed-XML search provenance. The new freeze enforces 181 candidate, packet, controller/tool and original pins before and after execution. The corrected run completed all 28 attempts: 24 final answers and four cumulative-packet failures, with all 181 pins matching afterward. Independent scoring found 10/14 baseline and 12/14 library tasks complete. The scorer saw the exporter's deterministic label assignment before grading, and actions/paths also revealed conditions; this was not blinded scoring, although judgments were sealed before the condition-map file was read. Both U4 tasks failed in both conditions, so neither met the requirement for at least one complete task in every family. The baseline also failed both U1 tasks: one supplied an inventory without a witnessed persistent operation; the other explicitly did not repeat registration. Library registration was witnessed. No confirmed silent material error was identified under these keys; ambiguous baseline persistence wording remains explicit. Most other successful library-condition answers used shared native observations or declared state, so those successes do not establish a library-specific causal benefit. This does not repair the native backends' scientific transcription limitations or assert that additional runtime behavior is necessary.

### Stage 5: completed external MODEL transfer evaluation

A prospective design selected two official public climate-budget reports before content acquisition. Both were acquired after the unchanged candidate/controller freeze; their hashes differ from the existing 84-document inventory. They remain in one related document group. The claimed holdout concerns this recorded evaluation process; it does not establish absence from model training or unknown historical exposure. No local document with unknown exposure was relabeled reserved.

A separate curator prepared fourteen tasks and localized keys using nine original page renders and new explicitly synthetic identity/resume/correction fixtures. Another model context inspected all nine renders and validated all fourteen keys. An optional-growth wording inconsistency was corrected before freezing, with the initial draft retained. Applying the first table/figure/equation selection rule to the first listed document was clarified after acquisition and before solver execution; it was not a fully specified pre-acquisition selection commitment.

The new protocol preserves the same baseline, model, numeric budgets, rubric and complete 28-attempt denominator. Solvers receive isolated explicit task/action packets, without reviewer keys or prior conversation. This evaluates mediated runtime/library task feasibility, not the installed public skill's ordinary interaction, human benefit or native enforcement. Owner-delegated model validation is recorded as such; qualified-human scientific review and representative efficacy remain unestablished. The independently frozen external run completed all 28 attempts: 24 final answers and four U4 cumulative-packet failures; all 130 input/evaluator/original pins matched afterward. Independent scoring found 9/14 baseline and 10/14 library tasks complete, with no evidenced silent material errors under these keys. Both conditions omitted key-required contextual details in one absence-of-evidence task; the library condition also omitted a planned version-comparison step in one resume task. These are completeness deductions, not established scientific falsehoods. The two baseline registration tasks lacked the required persistence/repetition witnesses. All 28 exported action records were checked against original batch logs, with eight successful original-page image requests; no evidence-use or correction mutation was performed or credited. Condition labels were masked before scoring, but actions and paths compromised blinding. Even crediting the disputed completeness cases would leave U4 with zero complete tasks, so the failed disposition does not depend on those edge judgments. It overlapped the corrected development run on the same host/API; allocation is not exclusive and no isolated performance benefit will be inferred. Evidence: `.temp/issue-60-stage5-{preparation,acquisition,packet,validation}/` and `.temp/issue-60-stage4/runs/stage5-external-v1/`.

### Stage 6: disposition and remaining acceptance obligations

After the 21 focused evaluator tests, the existing full suite passed 328 tests in 99.130 seconds with no skips; both public script directories compiled and both plugin metadata JSON files parsed. These checks support the unchanged mechanical candidate, not scientific adequacy. The original 84 corpus documents still match their manifest hashes. All twenty native extraction attempts and all three scheduled 28-attempt utility runs are retained, including failures. Semantic scoring is model judgment; no qualified-human reviewer, human maintenance time or universal exposure history was invented.

| Utility evaluation | Baseline complete | Library complete | Required coverage met |
|---|---:|---:|---|
| Initial development v2 | 8/14 | 9/14 | No; evaluator confounds and incomplete families |
| Corrected development v3 | 10/14 | 12/14 | No; U4 has no complete task |
| External MODEL transfer | 9/14 | 10/14 | No; U4 has no complete task and further completion gaps |

The remaining U4 failures are evaluator packet-capacity failures. In corrected development, individual batches produced approximately 44,000–176,000 serialized observation characters after an earlier batch of about 35,000–37,000 characters, exceeding the fixed 48,000-character cumulative packet ceiling. Per-action plaintext bounds do not bound a whole batch or its accumulated history. These observations do not prove general product incapacity for study comparison. They also do not demonstrate the required task completion. Changing that procedure would require a new development version and prospective evaluation, not retroactive rescue of these attempts.

Observed costs include failures and are descriptive, not a causal performance comparison:

| Run / condition | Setup wall seconds | Solver/controller task wall seconds, summed | Reported input tokens | Maximum native RSS, KiB |
|---|---:|---:|---:|---:|
| Corrected development / baseline | 2.66 | 550.97 | 427,158 | 28,888 |
| Corrected development / library | 76.31 | 653.23 | 617,281 | 47,284 |
| External / baseline | 2.79 | 258.89 | 377,801 | 25,904 |
| External / library | 141.16 | 392.87 | 653,380 | 63,640 |

Per-attempt native time/RSS and model time/token measurements remained within their numeric ceilings; the explicit resource failures above concern packet size. Some native command exits were unsuccessful and retained as observations, not silently converted to successful operations. Setup includes extraction/ingestion work. Shared host/API allocation, correlated tasks, differing observed work and incomplete tasks prevent a performance-benefit inference. Model-server memory and human effort were not measured. Full counters and artifact identities remain in `.temp/issue-60-stages3-6/`.

**Availability decision:** retain the existing optional local library and adapter at their documented mechanical scope. Do not promote either backend to a faithful semantic extractor, claim ordinary public-skill/host validation, advertise demonstrated workflow benefit, certify general production readiness or close #60. The runtime needed no change for the evaluator defects; the corrected evaluation code and private evidence remain in the local evaluation project. The reviewable repository change is this sanitized evidence and disposition.

The requested execution/correction/reporting work is completed within the expressly documented MODEL method, with negative acceptance results. Full S3/S5 scientific admission remains unestablished. Remaining work is concrete: resolve the cumulative observation-capacity limitation in a new prospective procedure, demonstrate U4 and the incomplete task obligations, and obtain representative original-based fidelity and the scientific-review provenance needed for any stronger admission claim. Previously exposed cases can support development regressions, not a new reserved success. Human adoption/benefit remains the separate #45 question. No acceptance threshold or mandatory capability was waived.

## Red evidence and verification

The implementation session observed initial failure of eight CLI tests, the S4 stub, and subsequent regressions covering array input/alias state, native globs/use-directory symlinks, policy-aware registration output, visibility of other declared support, historical citations and `L2:column` claim association. This is a bounded record of observed red evidence supplied by the implementing session, not a claim that every test in the matrix was first observed failing. No red provenance is asserted for other tests.

Run focused checks before the existing CI commands:

```sh
python3 -m unittest discover -s tests -p 'test_sources*.py' -v
python3 -m unittest discover -s tests -p test_instruction_topology.py -v
python -m unittest discover -s tests -v
python -m py_compile skills/research-map/scripts/*.py skills/research-graph/scripts/*.py
python -m json.tool .claude-plugin/plugin.json
python -m json.tool .claude-plugin/marketplace.json
```

Record the actual interpreter when a host requires `python3`. Optional PDF tests may skip without Poppler; report those skips rather than treating them as extraction evidence. This document is not a CI execution log. Neither test coverage nor an engineering review completes S3 comparison, S5, or issue #60.

## Executed verification on the implementation worktree

On 2026-12-01, Python 3.12.3 (`python3`; `python` was unavailable) completed:

- Source-focused discovery: 31 tests passed, including optional Poppler integration on this host.
- Full discovery: 245 tests passed in 164.661 seconds, with no skipped tests reported.
- Compilation of both public script directories and JSON validation of both plugin metadata files: exit 0.
- Instruction topology: seven tests passed; whitespace check: exit 0.

The final separate-agent revalidation exercised seven adversarial probes on stable runtime file hashes: direct retained-document and extraction access, registration across libraries, archive tampering, private-use mutation, a library marker appearing during reading, and the generic explicit-source route. All seven held in that pass. Earlier failed probes and their fixes are represented by the regression tests; this bounded review is not a host-isolation or scientific-efficacy certification.

The remaining acceptance obligations in the matrix and the empirical admission sections above still apply. No issue closure, commit or deployment is established by this verification record.

## Review corrections

G-001 now rejects library derivatives as scientific use targets at both admission and projection. The historical-record regression reproduces a restricted source being exposed through a public source's target; both that regression and rejection-before-publication failed before the fix.

G-002 reads per-page rotation metadata within the existing Poppler time/output budget and normalizes page dimensions to the rendered orientation. The nonblank rectangular fixture failed at 90/270 degrees before the fix and checks all four right-angle orientations. G-003 removes the adapter-authored figure label from original-text fields while preserving the rendered asset. Its original-text regression also failed before the fix. These changes do not revise earlier development outputs or establish complex-content fidelity.

## Follow-up stages 1–3

Stage 1 adds seven acceptance scenarios in [test_sources_acceptance.py](../tests/test_sources_acceptance.py), including real observation-time mutation, publication interruption and a Python process without site-packages. These scenarios passed on existing runtime behavior; no failing-before claim is made for that coverage-only stage.

Stage 2 adds immutable, explicitly reported document relationships in [sources_relations.py](../skills/research-map/scripts/sources_relations.py). The eight scenarios in [test_sources_relations.py](../tests/test_sources_relations.py) initially failed because the CLI did not support `relate`. They now cover all four kinds, exact pins, symmetric idempotency/directional versions, restricted endpoints and third-source basis, continuation, old-use preservation and absence of inferred scientific edges. A separate verifier executed five additional probes (invalid document pin, archive mutation, mixed-authorization basis, restricted alias, existing claim); all five held on the inspected stage-2 bytes.

Stage 3 adds the optional `source-extraction@2` contract and [sources_elements.py](../skills/research-map/scripts/sources_elements.py). Ten scenarios in [test_sources_elements.py](../tests/test_sources_elements.py) initially failed because version 2 was unsupported. They cover structured elements, definitions/assumptions/captions/headers/units, explicit transformed provenance, invalid references and derivation cycles, sparse table bounds/overlap, finite context pagination, old context retention, private assets and bounded previews. This establishes normalized representation and navigation mechanics, not an extractor's ability to produce faithful scientific content.

The source-focused suite after these three stages passed 60 tests. This supplements the earlier verification record; it does not complete the remaining extractor comparison, representative fidelity assessment or reserved utility pilot. Those are stages 4–6 of the follow-up plan and remain pending.

Final follow-up verification on 2026-12-01: Python 3.12.3 completed **274 tests in 95.201 seconds**, with no skips reported. Both script-directory compilation checks and both plugin JSON checks exited 0. The seven instruction-topology tests also passed after the procedure updates, and the whitespace check exited 0. The user-owned preexisting `.gitignore` additions were preserved.

The separate stage-3 verifier observed unchanged hashes across the reviewed runtime, test and schema files and completed five further probes: a 1,102-element derivation/context traversal with pagination, a reference available only in an older extraction, missing original-region anchors, billion-square sparse-table dimensions with overlap boundaries, and oversized elements across pagination. All five held. Together with stage 2, this is ten passing additional probes in two independently scoped reviews, not a certification of extractor fidelity or scientific utility.

## G-004: bounded source context in the study view

The review reproduced a 100,000-character equation returned without truncation and a 250-passage context chain expanded into a 5.31 MB response by `view explain`. Both CLI regression tests in [test_sources_view_bounds.py](../tests/test_sources_view_bounds.py) failed before the fix.

The view now shares evidence previews with direct source queries, expands at most ten context elements per source root, and emits a `sources read` continuation for omitted context. Truncation affects answer status only when that preview is selected. Context traversal reuses the package index and stops at the preview boundary instead of materializing every passage's full transitive closure. Stored packages, exact passage identities and scientific edges remain unchanged.

G-004 verification on 2026-12-01: the two new CLI regressions passed after failing before the fix; the source-focused suite passed 62 tests and full discovery passed 276 tests in 84.880 seconds. Compilation, plugin JSON validation, seven instruction-topology tests and whitespace checks passed. The reproduced equation output was 10,981 bytes and the chain output 33,226 bytes, both explicitly partial. A separate verifier completed three passing probes on unchanged runtime/test hashes: cyclic context with custom-library continuation and impact, unrelated oversized material, and historical identity/change state plus audience privacy. These bounds apply per source root, not to the entire native scientific graph.

## G-005: continuation follows the displayed prefix

Three additional CLI regressions in [test_sources_view_bounds.py](../tests/test_sources_view_bounds.py) reproduced skipped context in impact, skipped context for a secondary explanation passage, and missing continuation for short unexpanded context. All three failed before the fix and passed afterward, alongside the two G-004 tests.

Continuation is now finalized after view selection. Its offset advances only across the contiguous prefix actually displayed for that passage, keeping the selected library and the existing source-read order. Missing context is navigable without treating it as scientific impact; the G-004 preview limits remain in place.

G-005 verification on 2026-12-01: five focused continuation/preview tests passed, the source suite passed 65 tests, and full discovery passed 279 tests in 115.237 seconds. Compilation, plugin JSON and whitespace checks passed. A separate verifier completed three passing probes on stable target hashes: noncontiguous visible siblings, custom-library impact/secondary explanations, and cyclic context with oversized retained evidence. No repository artifact changed during the verification runs.
