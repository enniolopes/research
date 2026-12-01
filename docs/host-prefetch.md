# Experimental host acquisition of study views

`tools/prefetch_study_view.py` lets a host acquire already determined study views before asking a model to interpret them. It is an optional repository tool, not a new scientific entry point or the default skill route. Its interface is experimental. The motivation and empirical limits are in the [E4 integration decision](study-view-pilot.md#integration-decision-after-e4).

## Native sessions are the primary product workflow

Research is primarily used as an installed plugin inside Codex or Claude Code with the user's normal host account, including subscription-backed sessions. This tool is auxiliary acquisition tooling; it is not a required external service or an API-key prerequisite for using Research.

E2–E4 used a custom API executor. That executor could acquire evidence before a model generation and enforce its own token ledger. Those properties are not evidence of subscription-session behavior, quota savings or latency improvements. This component does not install a native pre-generation hook: if a native agent invokes it as a tool, that invocation still belongs to the agent's normal tool flow. The intended improvement in native use must be measured there, including skill activation, tool selection, a fresh-session restart and the host's actually observable limits.

Do not make this helper the default native workflow or treat the API experiment as validation of the subscription experience. Native Codex and Claude Code observations must be recorded separately; an unavailable host or unobservable quota is a gap, not a successful test.

## Ownership

- The existing Research CLI owns source authorization, phase filtering, query semantics and each query's read consistency.
- This component owns a temporary batch of model-audience CLI reports and its acquisition deadline; it writes no study state.
- The calling host owns permissions to invoke the tool, model dispatch, transcript construction and the shared token/tool/time envelope.
- The model interprets the evidence; successful acquisition does not approve scientific conclusions.

The component never reads study documents directly. It does not supply raw-source fallback, summarize passages, replace native selectors with short references, manufacture model tool calls or persist a cache.

## Use

Run from a Research checkout, selecting an explicit study or manuscript and the queries already needed for the task:

```sh
python3 tools/prefetch_study_view.py --root /path/to/study --explain C1 --impact C1
python3 tools/prefetch_study_view.py --document /path/to/manuscript.md --explain j1 --timeout 30 --max-bytes 1000000
```

The component always invokes the existing dispatcher with `--audience model --format json`. It queries status, the requested explanations and impacts, and status again. The last status is a consistency check, not another source of scientific evidence. A complete bundle retains the returned native report objects. Read their coverage, issues, versions and interpretation limits; `complete` describes successful acquisition, not scientific validity. The initial status can contain previews: request an appropriate explanation when complete grounds are needed. This component does not select missing scientific queries for the user.

A nonzero exit or `partial` bundle means the host must not dispatch this batch as complete evidence. Incomplete, ambiguous, missing or incompatible snapshots, CLI failure, acquisition timeout and excessive serialized size discard accumulated reports. Diagnostics are generic and do not forward raw subprocess stderr or failed-query contents. The host may report the acquisition gap and arrange an authorized follow-up; it must not fill that gap by opening withheld documents.

## Host integration

Start the host's shared deadline before acquisition. Invoke this component through the same accounted tool boundary as other study tools, and count its actual subprocess operations separately if that is part of the experiment. The bundle records attempted CLI dispatches, including a timeout or launch error; it does not redefine a host's tool unit or reset remaining quotas. Set the acquisition timeout no higher than the host's remaining time.

Only after a complete bundle should the host build a clearly identified host-provided evidence message. Preserve the native reports and references. Count the **entire** prospective model input, including instructions and history, then reserve the configured output allowance against the existing shared ledger before dispatch. `--max-bytes` limits serialized bundle size; a value too small for the generic failure envelope is rejected before acquisition. It is not a token count or a bound on subprocess peak memory. This tool performs no model/network request and cannot enforce model quotas, credentials isolation or native agent interception.

For a restart, preserve the actual prior answer without repairing it, start a fresh model context under the same declared envelope where required, and acquire views again at the permitted phase. Native selectors are local: use the existing [same-claim procedure](../skills/research-map/SKILL.md#find-the-same-claim-in-another-clone) to resolve a passage in another checkout. Do not turn a selector, short ID or local path into invented portable provenance.

## Consistency and evaluation limits

The adapter conservatively requires the same non-null observable snapshot identity across its queries and closing check. Queries that legitimately inspect different sets of inputs may be rejected; perform a separately scoped acquisition instead of weakening identity checks silently. Matching observed identities is not an atomic transaction, a filesystem lock or proof against a change that occurred and reverted between observations. The runtime's per-query consistency remains its own guarantee.

The E4 result concerns a different, private helper with preauthorized full documents. It does not measure this component's token cost or demonstrate that this component improves scientific answers. Its reusable boundary is assessed by offline regressions, including access restriction, source change, deadline, outbound-size and restart identity cases. Any later participant evaluation needs its own identified inputs, prospective criterion and budget screen. See the [conditional withdrawal-of-support probe](study-view-pilot.md#integration-decision-after-e4); do not rerun completed reserved cases.
