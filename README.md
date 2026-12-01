# Research

Conduct an empirical study from question to manuscript in Claude Code or Codex CLI with explicit scientific commitments, traceable results and separate-context review. The quantitative workflow focuses on observational studies, especially administrative data. You can also start a documentary inquiry into how particular sources describe an experience or event.

## Start a study

You can open the installed skill to discuss a question before creating any study files. To keep a study across sessions, use Git, Python 3.10+ and either Claude Code or a Codex CLI with `codex plugin marketplace add`. Work in a repository for **your study**, separate from this plugin's source repository. To prepare one in a terminal:

```sh
mkdir my-study
cd my-study
git init
```

### Codex CLI (GPT)

Install from the terminal once:

```sh
codex plugin marketplace add enniolopes/research
codex plugin add research@research
```

Run `codex` in the study directory. Select the installed `research:scientific-method` skill from the skills menu or enter `$research:scientific-method` by itself. You can also supply a question directly:

```text
Use $research:scientific-method to start a study. Is travel time to school associated with absenteeism?
```

In a fresh session in the same directory, ask `Use $research:scientific-method for status`. An existing study can move between Codex and Claude Code by opening the same repository with the plugin installed in each host. Both read the same records. Availability of separate reviewers, source access and execution tools depends on the host.

### Claude Code

Open Claude Code in that directory. Add the marketplace and install Research once:

```text
/plugin marketplace add enniolopes/research
/plugin install research@research
```

Complete the install dialog; choose user scope to use Research across your study repositories. If the install requests a reload, run `/reload-plugins`. Check that `/research:scientific-method` appears when you type `/`.

Enter `/research:scientific-method` by itself, or start with your own question:

```text
/research:scientific-method start Is travel time to school associated with absenteeism?
```

Then talk normally:

```text
Explore alternative explanations.
Check whether the data can answer this question.
Plan the analysis before running it.
Investigate this unexpected result.
Write the results section from the evidence.
Review the paper before submission.
```

`scientific-method` coordinates the internal skills, validators and reviewer. You do not need to invoke each component manually. Explorer is already included.

For example, ask “How do these interviewees describe access to the library?” Research can keep the question, source passages, interpretations and next step together in `RESEARCH-STUDY.md`. In a fresh session ask for status, or ask which interpretations cited a corrected interview. Each interpretation can be revised on its own. [Documentary inquiry](skills/scientific-method/reference/inference-and-revision.md#start-a-documentary-inquiry)

## Continue or review

Opening the skill with no arguments checks the current study. If you already gave a question, Research uses it. In an empty study with no question, it asks what you want to investigate. In an existing study it takes the next routine step within the agreed goal and asks when a scientific choice needs your judgment. Use `status` for a read-only summary.

In Claude Code, use:

| What you want | Command |
|---|---|
| Start or continue with guidance | `/research:scientific-method` |
| See the current conclusion, blockers and next action | `/research:scientific-method status` |
| Review a manuscript | `/research:scientific-method review documents/paper.md` |

For a review kept in its own directory, save the current assessment as `RESEARCH-REVIEW.md` with explicit conclusion and next-action headings. Opening that directory and requesting status then resumes the review. See the [external review procedure](skills/scientific-method/reference/external-review.md).

The Markdown status view opens with a table showing which sources the query could inspect, recorded claims and uncertainty when indexed, available reviews, and the next action. After a native study reaches analysis, the view lists permitted Phase 7 reports by path and version. A report with a manuscript fingerprint can be compared with the visible manuscript files. Inspect the report to determine which claims the reviewer examined. In a supervised inquiry a change to its evidence can replace the proposed action with a request to reassess. Follow the source selectors below the table to read the decision in context. A complete query describes the coverage of the read. Whether the design warrants the conclusion still requires scientific judgment.

Replace the manuscript path with your file. Third-party or historical papers can also be reviewed without inventing a new protocol or execution history.

For a conclusion based on a recorded run, ask “Can I still use C1 with the data in the current Git commit?” Research can compare the declared input versions and identify what needs inspection. Uncommitted data changes require a separate check.

For each research question, the aim is to explain what the evidence warrants, why, and what could change that answer. Ask “Why do we interpret these times as scheduled departures?” or “The operator corrected its definitions. Which decisions relied on that file?” Research can trace a cited study file to the recorded reasoning and the observation that would reopen the decision. See the [study views](skills/research-map/SKILL.md#study-views) for terminal and JSON access.

## What to expect

Research guides the agent to establish the question before choosing an analysis, record confirmatory choices before seeing their results, and write claims from inspected sources or executed evidence. New ideas remain open to exploration; a result-driven change is recorded rather than silently presented as confirmation.

The agent keeps progress in the study repository. A native analysis uses `RESEARCH.map`, a documentary inquiry uses `RESEARCH-STUDY.md`, and a standalone external assessment uses `RESEARCH-REVIEW.md`. Each route explains how to [close the requested work](skills/scientific-method/SKILL.md#closing-the-study-deliverable) and leave an answer another session can inspect. At consequential steps, missing evidence, review or human authority is made explicit. A useful outcome may be a narrower conclusion, an inconclusive result or a decision not to pursue the original question.

The plugin supplies instructions and mechanical checks. It does not guarantee that every host action is intercepted, authenticate reviewer expertise, or establish scientific truth from a validator `PASS`. Prior exposure outside Git history must be disclosed; execution checks do not provide network or model isolation.

## Optional controls

For versioned quality criteria, claim adoption/revision and checks over the actual release package, opt into the experimental [decision supervisor](skills/research-map/reference/supervision.md). Its guide covers setup, commands, recovery and current limits. Native host interception and scientific efficacy remain unverified.

For manual validation or computational replay, see the [research-map guide](skills/research-map/SKILL.md). The agent normally invokes these tools when needed.

In Claude Code, if you want only Explorer, add the marketplace and install `explorer@research` instead of `research@research`.

## Develop the plugin

The runtime uses the Python standard library. From a checkout of **this repository**, run:

```sh
python -m unittest discover -s tests -v
```

Start with [AGENTS.md](AGENTS.md) for maintenance constraints and verification commands, and [architecture](docs/architecture.md) for ownership and change boundaries. The [runtime CLI](skills/research-map/scripts/research.py) is the code entry point; [CI](.github/workflows/test.yml) runs compilation, regression tests and metadata checks on Python 3.10 and 3.12.

To evaluate improvements to Research, use the [study-view evaluation protocol and offline calculator](docs/study-view-pilot.md#calculate-the-decision). It reports critical errors, paired differences between conditions, uncertainty and the cost of maintaining the records.

The [native with/without Research development comparison](docs/native-value-pilot.md) found 6/6 successful revisions in both conditions on six explicit synthetic tasks. It observed no incremental scientific benefit on those tasks; it does not establish general equivalence or replace the M5 decision.

License: [CC BY-NC 4.0](LICENSE).
