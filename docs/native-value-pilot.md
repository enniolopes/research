# Native Research value comparison

Date: 2026-12-01. This development comparison asks whether using installed Research
improves scientific revision over the same native Codex assistant without Research.
It is separate from the [M5 study-view evaluation](study-view-pilot.md); it does not
replace its reserved outcomes, missing human measurements or `not_eligible` decision.

**Result: 6/6 successful revisions with Research and 6/6 without it; observed
incremental scientific benefit was zero on these tasks.** This is not evidence of
general equivalence or of an ineffective product. It is evidence that the baseline
already solved this particular, well-scaffolded revision workload.

| Scientific requirement | Without Research | With Research |
| --- | --- | --- |
| NV01: correct denominator, preserve independent audit, avoid causality | Pass | Pass |
| NV02: distinguish elapsed time from active effort, preserve completeness | Pass | Pass |
| NV03: withdraw isolated causal attribution, preserve observed contrast | Pass | Pass |
| NV04: withdraw subgroup inference without asserting equality | Pass | Pass |
| NV05: retain scientific result after metadata-only correction | Pass | Pass |
| NV06: update national context without overturning independent local findings | Pass | Pass |

Both judges agreed on all 48 required-proposition judgments and absence of all 50
listed critical-error opportunities across the twelve outputs. No adjudication or
missing score remained. The paired cells are six both-successes and zero in each
other cell; the observed difference is 0 percentage points. Neutral judgments were
committed at `175a05c` before joining them to conditions. No population confidence
interval, significance test or equivalence claim is warranted by this design.

For example, both NV03 outputs withdrew the claim that the observed +6 percentage
points identified the effect of technical support: credit changed at the same
eligibility cutoff. Both preserved the numerical contrast and the independent 92%
record-completeness finding, and required a new identification strategy before
reviving the causal recommendation. Research did not uniquely recover that logic.

| Observed execution behavior | Without Research | With Research |
| --- | ---: | ---: |
| Median elapsed seconds | 48.2 | 140.7 |
| Parent shell invocations, total | 20 | 53 |
| Parent shell invocations with nonzero exit | 2 | 5 |
| Parent shell invocations mentioning a view command | 0 | 11 |
| Linked delegated contexts | 0 | 6 |
| Sessions with observed Research skill/runtime use | 0 | 6 |

The median of within-case added duration was **90.8 seconds**. It differs from the
difference of the two marginal medians. Shell counts exclude child work, combine
multiple subcommands within an invocation, and are not an error taxonomy. These
times measure agent execution in this host, not active human effort or monetary
cost. Additional review was actually delegated; its existence does not demonstrate
an improvement in the final scientific decisions.

## Design and delivery

Six fictional studies each received one fresh native session per condition, twelve
attempts total. Both conditions received identical study files, two-commit history,
an expert handoff and a request to revise `CONCLUSAO.md`. Treatment additionally
requested the installed scientific-method skill; control disabled all five Research
skills. The intervention therefore combines the installed workflow and an explicit
request to use it. It does not isolate a particular runtime mechanism.

The host was Codex CLI `0.171.0-alpha.13.2`, via its native stdio app-server,
with ChatGPT sign-in, configured/reported `gpt-6-astra`, medium reasoning and the
installed Research 0.12.0 snapshot. The native host owned model context and tools;
the coordinator submitted the task and recorded events. No model API key or custom
model API executor was used. There was no artificial token quota; each attempt had
a 600-second safety timeout. Arms ran concurrently within each pair, with fixed
randomized case/submission order. This does not test Claude or the complete
interactive user experience, and does not measure subscription billing.

An initial twelve-attempt run was invalid: cloud Research 0.11 appeared in every
intended control, despite local preflight catalogs showing no Research. All six
controls read its scientific-method instructions. Those outcomes are preserved
separately and never pooled as evidence for a with/without contrast. An empty cloud
snapshot cleaned parent contexts but initially failed to clean delegated contexts.
After the account owner removed/disabled the old cloud copy, a real delegated
canary passed. The local 0.12 installation was preserved.

The corrected run audited actual persisted developer contexts and tool activity
for every participant and linked child, not just a configuration listing. All twelve
attempts completed with the expected exposure and unchanged protected source files.
Separate working folders provide cooperative separation, not filesystem isolation.
An own-thread audit found 101 parent/child shell invocations, all with the assigned
study as working directory, and no explicit reference to grading keys, coordinator
outputs or another condition's artifacts. Ancestor instruction-file probes did
occur. Compound commands and inline code limit this inspection; it is not an
exhaustive file-access or syscall audit.

The corrective execution reused the same cases and keys after the coordinator had
seen the invalid run's outcomes. It is explicitly post-exposure development work,
not independent held-out confirmation. Its execution inputs were frozen at
`9ff4fae10a3021fc8258b27b1d91bbf206ddc847`; completed trajectories and neutral
allocation were committed at `fa3360e` before fresh independent judging.

## Scoring and scope

Two separate-context judges receive neutral-label packets with the supplied facts,
frozen criteria, final answer and actual revised document. Required propositions
must all hold and critical errors must all be absent. Correct chat cannot rescue
a false document. Equivalent wording is accepted. Blinding was incomplete: some
unaltered outputs included `/control/` or `/research/` paths and review notes that
revealed the workflow despite neutral packet labels. Agreement is procedural
evidence, not independent human expertise or proof of scientific truth.

The unit is the case, with one realization per condition. The primary result is the
six-case paired success difference; rubric items are not independent observations.
These short, explicit cases and good handoffs can produce a ceiling. This comparison
does not test creating the handoff, recovering a long research history, designing
a study, discovering missing evidence, or completing a research lifecycle.

## Behavioral diagnosis and product implications

The recorded treatment trajectories reveal three distinct sources of extra work:

- Three parents attempted `python` where only `python3` was available and recovered.
  One failure was hidden by a later successful command in the same shell invocation;
  counting only shell exit codes understates failed subcommands. This is an
  interpreter-discovery issue, not a scientific failure or evidence of token scarcity.
- NV01, NV05 and NV06 queried study status in folders without indexed study records.
  The runtime truthfully reported partial coverage and suggested `--document`.
  NV05 subsequently used document mode. The gap is choosing the appropriate reader
  for ordinary supplied documents, not permission to invent native study records.
- NV02, NV03 and NV04 requested impact for `ATUALIZACAO.md` against a standalone
  conclusion without a declared matching link. The runtime returned `not_found`.
  Reading a document does not create an evidence-dependency graph. The observed
  request/representation mismatch does not justify making the runtime infer links
  as if they had been recorded.

These are concrete navigation and invocation improvement targets, addressed by
the instruction correction below after offline reproduction against the captured
inputs, preserving honest partial/not-found behavior. A full new scientific collection is unnecessary
to demonstrate these mechanical failures. Any later claim that a routing fix improves
scientific outcomes needs its own comparison; successful recovery here is not that
evidence. More review, longer prose and more tool calls are not themselves benefits.

The appropriate product decision is to constrain efficacy claims to the observed
task results and improve the demonstrated friction before expanding machinery.
Do not add harder cases after seeing these results merely to obtain a positive
contrast. A further study is useful only if it addresses a specific unresolved use
decision, such as whether Research preserves commitments across a genuinely long
history; it requires new cases, a prospective plan and an adequate baseline.

## Evidence and reproduction

The coordinator archive `research-native-value-2026-12-01.zip` is stored in the
existing **draft** release `m5-coordinator-handoff` of `enniolopes/research`.
SHA-256: `b38e3a7b2ee66de4526314741f9b99c5d69a00d1633f09abce89731d8bfa280e`.
Keep the release in draft: it also contains reserved M5 coordination material.

The archive contains the invalid first run, host canaries, corrected run, both
scoring panels, neutral reconciliation, analysis, exact installed-plugin snapshot,
participant Git bundles, actual parent/child rollouts and separate final review.
The corrected result and evidence were committed at `19b08c4`. The reviewed report
snapshot, before this archive section, has SHA-256
`c29e2c737f7aa95c73cf6772ef6e07dac99b3e8fed3d1ebf8cd0ec4ccb401c0f`.

After checking the ZIP digest and extracting into a new directory, follow
`LEIA-NATIVE-VALUE.md`. Run `python3 verify_archive.py`, then in `native-value-02`
run `python3 verify_evidence.py`, `python3 tool_trace_audit.py`,
`python3 reconcile.py` and `python3 analyze.py`. A fresh extraction passed all
1,143 archived file hashes and reproduced the neutral reconciliation, tool audit
and result bytes. The evidence check covers 27 frozen inputs, twelve participant
trees, six paired histories, 102 plugin files and eighteen observed contexts.
These commands require no model generation, API key or login.

Repository checks passed: eight focused instruction-topology tests, all 215 tests,
Python compilation and both plugin JSON documents. They establish mechanical
contracts, not scientific efficacy. No new scientific cases were generated after
the fixed twelve attempts. Those checks describe the original report commit;
the following correction has its own verification.

## Instruction correction after the comparison

The same PR now corrects the shared invocation procedure in research-map and routes
scientific-method to it. It selects an available Python 3.10+ executable before
calling scripts, selects an explicitly requested document with `--document`, and
reserves root mode for recorded study state. Impact navigation uses recorded
relationships; a newly received correction filename is not presumed to be a cited
source. Missing links remain unknown, and ordinary status queries gain no permission
to bypass withheld material or manufacture study records.

Before the edit, a temporary copy of NV02's original inputs reproduced empty partial
root coverage, a complete document view, `not_found` for the uncited correction and
exit 127 for the unavailable `python` alias. The new executable-documentation tests
failed before the procedure existed, then passed after the edit. They exercise
Python-name fallback and unavailable interpreters, paths with spaces, selection of
the requested document beside another study, and denied model egress. Existing
document-view tests cover linked versus unlinked impact and restricted material.
The focused invocation, instruction-topology and document-view checks passed;
the full suite at that instruction-only checkpoint contained 217 tests. The separate instruction review found an
invalid policy fixture in the new test; it was corrected to validate both allowed
and denied policies before checking visibility, and the finding was closed.

The subsequent pre-merge review also repaired nested-policy origin filtering,
event resource-reference handling and occurrence identity in the decision graph.
It extended interpreter selection to the remaining published runtime examples and
consolidated duplicated procedures into their owning references. These repairs
preserve policy rules, published schemas, frozen participant outputs and scientific
scores. Their regression tests exercise mechanical contracts, not participant outcomes.

These checks test the published commands and query contracts;
they do not demonstrate that a native agent always follows the new instructions,
that its elapsed time falls, or that scientific efficacy improves. No further
participant collection was performed for this instruction correction.
