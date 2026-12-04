# Source-library pilot protocol

This protocol must be instantiated in an authorized evaluation project. An authorized local corpus has been supplied, and a development exercise is recorded in `.temp/source-library-dev`. This is development material, not a reserved evaluation partition. Its limited results and observed transcription failures are summarized in [implementation evidence](source-library-implementation.md#development-exercise). Scientific answer keys and a reserved utility evaluation remain pending. S3 admission and S5 remain pending until their required comparison and evaluation evidence exists. Poppler is an optional local baseline; implementation tests do not select an extraction winner or establish benefit.

The user procedure lives in [sources](../skills/research-map/reference/sources.md). This document owns empirical evaluation, not runtime schemas or ordinary research interaction.

## Questions and comparisons

1. Extraction: does a candidate preserve the content and location needed for intended tasks within observed resource budgets?
2. Utility: compared with the project's current organization, does the library improve retrieval, continuity and correction review without increasing unsupported claims or unacceptable maintenance cost?

Select/configure the extractor using development documents. Evaluate workflow utility on reserved documents after freezing the protocol and candidate. Do not reuse reserved comparisons from other projects or historical evaluations.

## Freeze before execution

Create a versioned protocol and corpus manifest in the evaluation project. Record the following before each comparison; unset fields prevent that comparison from starting rather than implying defaults:

| Commitment | Required record |
|---|---|
| Access | Authorized corpus location, permitted audiences/actions, redistribution limits and acquisition facts actually known. |
| Corpus | Hashes, versions, language and relevant strata: digital prose, scans, columns, equations, tables, figures. Explain exclusions and intended generalization. |
| Partition | Development/reserved document IDs; group related versions and duplicates to avoid exposing the same evidence through another file. Record prior exposure. |
| Sample | Document/task counts per stratum, selection rule and treatment of missing/unreadable material. |
| Baseline | Current organization and concrete user steps; same permitted corpus and task budget as the library condition. |
| Candidate | Plugin commit, executable/version/configuration, models if any, hardware, OS and capabilities. |
| Tasks | Prompts, answer keys localized in originals, acceptable alternatives, material-error rubric, scoring and adjudication roles. |
| Resources | Numerical time, memory, context/output and human-maintenance budgets; observation methods. |
| Admission | Numerical useful-coverage floor, accuracy/error criteria and cost ceilings. |
| Execution | Task order/allocation, session-reset procedure, allowed help, repetition rule and interruption/timeout handling. |

The corpus owner supplies scientific judgments or a named qualified reviewer records them; never fabricate authority. Keep answer keys inaccessible to the solving context until scoring. Record actual context/provider separation and its limits; a role name does not establish independence. Archive frozen inputs and outputs in the evaluation project with hashes and version identifiers.

## Task and measure matrix

| Case | Task and observable evidence |
|---|---|
| U1 | Organize a batch containing exact duplicates, distinct versions and a pending source. Compare inventory and retained locations against the manifest. |
| U2 | Recover a known passage and answer an unanswerable-within-scope question. Score source, location, context, abstention and coverage. |
| U3 | Explain an equation/figure against the original, including signs, variables, legend and conditions. Score material omissions and rendered-region fidelity separately from package integrity. |
| U4 | Compare studies against a key of population, design, measures and shared data. Score methodological distinctions and unsupported synthesis. |
| U5 | Draft bounded propositions and check each against inspected evidence; count attribution errors and generated descriptions presented as originals. |
| U6 | Resume in a fresh session with only permitted persisted state. Recover question, previous use, uncertainty and next action without receiving conversation history. |
| U7 | Apply passage-specific and document-level corrections. Score affected historical uses, uncertainty and preservation of independent support. |

U8 limits the claim: this pilot does not demonstrate a systematic-review platform or exhaustive coverage. Include ambiguity, absent evidence, conflicting versions and unavailable originals. Mechanical tests T01–T19 establish runtime contracts, not scientific correctness of these answers.

Measure recovery/location accuracy, fidelity of text/equations/tables/context, unsupported propositions, attribution errors, abstentions, coverage, completed tasks and correction-review accuracy. Record wall time, memory, output/context volume and observed human maintenance effort with collection methods. Keep denominators and all failures/timeouts. Compare conditions at document level and report stratum-specific limits; correlated passages are not independent documents.

## Execute and preserve

For a bounded mechanical development diagnostic, use the repository tool below with
an authorized local corpus and a new attempt directory outside that corpus:

```sh
python3 tools/run_source_corpus.py freeze CORPUS NEW_ATTEMPT --max-pages 20
python3 tools/run_source_corpus.py run NEW_ATTEMPT
```

Freeze records corpus and evaluator/runtime hashes before extraction. Execution
refuses changed inputs or a previously started attempt. Reports distinguish complete
processing, an expected page-budget remainder, and operational failure. Search follows
every result page within one snapshot. Missing lexical probes are reported separately;
fidelity remains `not_assessed`. Optional MuPDF output is a comparison artifact, not
a semantic score. These reports do not satisfy the scientific admission criteria below.
After changing the candidate, freeze a new attempt; retain every earlier attempt.

1. Verify the frozen protocol, authorized partition, exact candidate and baseline. Record missing tools/data as unavailable.
2. Execute every scheduled attempt under assigned conditions and budgets. Preserve original outputs, errors, timeouts, abstentions and resource observations.
3. Score against frozen answer keys and rubric. Record semantic reviewers, disagreements and resolution. Distinguish extraction failure, query coverage, incorrect interpretation and inadequate study evidence.
4. Report the full scheduled denominator, results, uncertainty and deviations. Unexecuted tasks remain unexecuted, not passes or negative evidence.

## Admission and correction after exposure

Admission requires passing critical mechanical contracts, the prospective useful-coverage floor and cost ceilings, and no material silent error on reserved acceptance cases. A limitation counts as signaled only if the attempted answer already stated it. Abstaining on every task cannot satisfy useful coverage.

A reserved failure remains a failure of that version. A correction creates a development candidate; repeating exposed cases provides regression evidence, not new reserved evidence. New admission requires a prospective protocol and still-unexposed cases. Never erase failures, revise thresholds after exposure or select reruns to rescue a recommendation.

Report favorable, unfavorable and inconclusive results alike. A small pilot supports only demonstrated scope. An inconclusive or negative evaluation can be completed without demonstrating benefit, but does not waive required capabilities or complete unperformed work. Record delivered scope and unresolved limits; this protocol alone does not complete S5 or issue #60.
