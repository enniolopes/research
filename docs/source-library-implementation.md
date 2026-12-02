# Source-library implementation evidence

This map relates the issue #60 acceptance IDs to inspectable tests. A mapped test establishes only its assertions; it is not a declaration that every requirement or scientific use case is complete. Runtime ownership remains in [architecture](architecture.md), operational procedure in [sources](../skills/research-map/reference/sources.md), and empirical admission in the [pilot protocol](source-library-pilot.md).

## Delivery and pending work

The implementation provides optional local registration, normalized ingestion, bounded lexical search/read, retained document/extraction identities, reported evidence uses, correction relations and opt-in explanation/impact. It does not initialize supervision. Source uses preserve the target document for historical origin checks. Existing scientific records remain their own authority.

The optional Poppler adapter supplies text and whole-page renders with explicit coverage/limitations. It does not provide OCR, semantic equation/table extraction or independent evidence assessment. Its availability, synthetic integration and bounded development comparison are distinct from S3 empirical admission. Detailed corpus results belong in the local evaluation project. Representative fidelity evaluation and scientific answer keys remain pending. S5 reserved utility evaluation is not complete; no improvement in scientific outcomes is claimed.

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
