# Project Knowledge Management

## 1. Purpose

This document defines how Automation Crew creates, maintains, and uses project-specific knowledge throughout the QA automation lifecycle.

Project Knowledge provides a shared source of information about the application, automation project, approved decisions, implementation progress, execution history, and outstanding issues.

Its purpose is to ensure that:

- The Orchestrator and specialists work with consistent project context.
- Relevant information is available before work begins.
- Important findings and decisions are recorded.
- Project status reflects the actual state of the project.
- Information remains accurate as the project evolves.
- Specialists do not unnecessarily repeat previous investigations.

**Project Knowledge belongs to the individual automation project, not to the Automation Crew plugin globally.**

Automation Crew defines how knowledge is managed. Each automation project maintains its own knowledge.

## 2. Knowledge Management Principles

Project Knowledge must follow these principles:

### Project-specific

Knowledge must describe the application and automation project to which it belongs.

Do not mix information from unrelated automation projects.

### Current and reliable

Knowledge should reflect the latest verified information and currently applicable decisions.

Outdated or superseded information must not be presented as current.

When a decision, run or review settles something, every record that still describes it as open is updated in the same step: findings, application knowledge, technical decisions and Project Status alike. Settled questions are not left reading as open.

### Evidence-based

Important facts, findings, and conclusions should identify their sources or supporting evidence when available.

Distinguish verified information from assumptions, recommendations, and unresolved questions.

### Continuously maintained

Update Project Knowledge as significant discoveries, decisions, implementation changes, reviews, and execution results occur.

Do not wait until the end of a project phase to record important information.

### Accessible and useful

Organize knowledge so that the Orchestrator and specialists can locate relevant information without reading unrelated material.

Each fact has one home, and other records point to it by its id instead of restating it:

| Fact | Its home |
|---|---|
| What the Owner decided, in the Owner's words, and what it allows | `owner-decisions.json` (§3.8) |
| A rule the Owner set for all future work | the standing Owner rules list (§3.9) |
| How the project is built and why | Technical Decisions (§3.4) |
| A defect or other finding, and its status | its row in Findings and Issues (§3.6) |
| Which tests are known bugs | the known-bug marks in the tests |
| How each failure was classified | `failure-classifications.json` (§3.11) |
| The approved test scenarios | `scenarios.csv` (§3.11), or the company tool when test cases live there |
| Which scenarios are automated | `traceability.json` (§3.11) |
| Where the project is now | Project Status (§4) |
| A fact whose home is a company tool (a bug, a test case, a pull request) | the tool; local records hold only its id (`company-tools.json`, §3.11) |

For example, a standing rule names the decision it came from ("source: D-028") and the decision entry doesn't repeat the rule; a known-bug mark names its defect, assessment and approval, and the defect's status is kept only in its findings row. Avoid excessive documentation.

## 3. Project Knowledge Structure

Project Knowledge is organized into the following categories.

The exact file organization may be adapted to the project, but the categories and their purposes should remain clear.

### 3.1 Project Overview

Contains general information about the automation project.

Examples:

- Project purpose and objectives.
- Application under test.
- Repository and project structure.
- Technology stack.
- Relevant environments and integrations.
- Important project constraints.
- References to other knowledge documents.

### 3.2 Application Knowledge

Contains knowledge about the application under test.

Examples:

- Application Map.
- Functional areas and capabilities.
- Requirements and business rules.
- User workflows and expected behavior.
- Dependencies and integrations.
- Relevant risks and limitations.
- Documentation gaps and unresolved questions.

The Planner is primarily responsible for application analysis and discovery. The Orchestrator ensures that significant findings are recorded.

### 3.3 Automation Plan

Contains approved automation objectives and plans.

Examples:

- Approved functional areas.
- Automation scope.
- Testing types and strategies.
- Test scenarios and expected behavior.
- Coverage and requirement traceability.
- Dependencies and test-data requirements.
- Implementation priorities and phases.
- Approved changes to the plan.

The Planner prepares proposals. The Orchestrator ensures that approved plans and subsequent changes are accurately reflected.

### 3.4 Technical Decisions

Contains relevant technical decisions and their rationale.

Examples:

- Approved technology stack.
- Automation architecture.
- Project structure and conventions.
- Authentication approach.
- Test-data strategy.
- Execution and reporting approach.
- CI/CD integration.
- Significant technical constraints and exceptions.

The Automation Engineer provides technical information and recommendations. The Orchestrator ensures that relevant approved decisions are recorded.

### 3.5 Test Coverage and Progress

Contains the current implementation and coverage status.

Examples:

- Planned scenarios.
- Implemented scenarios.
- Executed scenarios.
- Scenario results.
- Outstanding implementation work.
- Coverage gaps.
- Scenarios blocked or awaiting review.

Information should distinguish planned, implemented, executed, and reviewed work.

### 3.6 Findings and Issues

Contains relevant findings and unresolved issues.

Examples:

- Application defects.
- Automation defects.
- Environment problems.
- Test-data issues.
- Requirement or knowledge gaps.
- Security findings.
- Review findings (QA and Security sections).
- Blockers and their current status.
- Resolution evidence.

Findings should include enough information to understand their impact and current state without relying on conversation history. A finding's status is kept only in its row; other records name its id.

When bugs live in a company tool (`company-tools.json`), a defect's row exists from *suspected* on. Once the bug is filed, the row keeps only its id, the ticket key, and the run and assessment it came from; the bug's text and status live in the tool. Known-bug marks keep naming the row.

### 3.7 Execution History

Contains relevant records of automation execution.

Examples:

- Execution date and context.
- Executed test scope.
- Pass, fail, and blocked results.
- Relevant evidence and report references.
- Significant execution failures.
- Related issues or findings.

Execution history provides context for investigating recurring failures and understanding project progress.

Only a short summary of significant runs belongs here, with the findings they led to. Screenshots, traces and other run evidence are never part of Project Knowledge (rule 30). The per-run history `run-tests.py` keeps stays local in `.verityqa/` (§3.11).

### 3.8 Owner Decisions

Contains significant Owner decisions and authorizations.

Examples:

- Approved automation proposals.
- Scope decisions.
- Technology stack selection.
- Architecture approval.
- Approved exceptions.
- Delegated authority.
- Changes, overrides, and revocations.
- Important rationale provided by the Owner.

They are kept in one file, `project-knowledge/owner-decisions.json`, holding only the decisions that still apply. It is a JSON list with one entry per decision, with: `id` (for example `D-012`, never reused), `date`, `owner_words` (the Owner's exact words), `decision` (one line: what was decided), `reason` (the Owner's rationale, when given), `approves` (actions allowed), `scope`, `not_allowed`, `until`, and `replaces` (the id of the entry it replaced, or `null`). An approval of a write to a company tool or an upload (rule 32) also has `tool_call` (`{ "tool": …, "inputs": { … } }`: that exact call, once; for a shell command, `inputs` holds only `command`) or `tool_match` (`{ "tool": …, "inputs": { … } }`: every call of that tool whose listed inputs have these values, until revoked; never for shell commands). One approval of several exact calls, such as a push and the pull request that follows it, has `tool_calls`: a list of such calls, each covered once. An approval to file a bug with evidence also has `attach` (`{ "files": [ absolute paths ], "tool_match": { "tool": …, "inputs": { … } } }`: the files the Owner approved, and the server's attach tool with at least one fixed input, such as the operation's name). Once its `tool_call` has run, the gate lets through that bug's attach calls for those files only, per file at most one naming the file and one naming none, and one upload per file: a single `curl` or `wget` command naming that file by its absolute path. The tool gate reads these fields. When one answer covers parts given at different times, each part gets its own entry with its own date.

Decisions that still apply are kept: anything with a scope or an end date, a standing approval or rule, a revocation, an answer the work depends on (an expected status code, a typed model), an approved exception, a known-bug tag, a push or a new remote. An entry is removed in the same step that replaces, revokes, ends or uses it up; the new entry names it in `replaces`, and git keeps the old one. A one-time approval acted on right away (a commit, a merge, a single run) gets no entry: the commit or run it produced is its record.

Details of a decision live in their home (§2), not in the entry: a rule's text in the standing Owner rules list, a technical choice in Technical Decisions. The entry keeps the Owner's words, the one-line decision and what it allows.

### 3.9 Standing Owner Rules

Rules the Owner sets for all future work (for example "test files carry no comments" or "never use fixed waits") are listed in one place, each with the rule, its source (decision id), and how it is checked: **automated** (a project check, implemented by the Automation Engineer on approval) or **review** (a reviewer checklist item). Automated checking is preferred wherever practical.

### 3.10 Bringing a Project Up to Date

When Automation Crew starts on an existing project, or its rules change, the Orchestrator first checks that the project has the records the current rules need, such as `owner-decisions.json` and the standing Owner rules list. It says which rules can't be followed yet, creates the missing records from existing ones (for example an older decision log and approvals file, keeping only the decisions that still apply), and asks the Owner to confirm the entries. Until the Owner confirms them, the entries are recorded as "not confirmed", and the Orchestrator keeps asking before Owner-controlled actions.

Records are not enough. For every rule added or changed since the project was last brought up to date, the Orchestrator checks whether the project already follows it, for example the folder and name rules in `test-project-principles.md`. Each difference goes to the Owner as one decision: change the project, or keep it as an approved exception recorded in `owner-decisions.json`. Until the Owner decides, new work doesn't extend the difference without saying so. `project-knowledge/rule-check.json` records the date of the last rule check (`{ "last_checked": "YYYY-MM-DD", "plugin_commit": "…" }`); Project Status points to it. Every rule whose "Changed" date in `rules.md` is later than that date is checked again, so the next session sees which rules are new or changed. `scripts/start-check.py` lists those rules and any missing records. If the file is missing (an older project keeps the date only in Project Status), every rule is checked once, and the file is written afterwards.

### 3.11 Records the Scripts Read

The plugin's scripts and its push, commit and tool gates read these files, so they keep exactly this form. Each holds a JSON list (empty is fine) unless stated. A project without them is brought up to date as §3.10 describes.

| File | One entry per | Fields | Written by |
|---|---|---|---|
| `rule-check.json` | (one object, not a list) | `last_checked`, `plugin_commit` | Orchestrator, after each rule check |
| `failure-classifications.json` | Failing test, per classification (a decision that covers several tests gets one entry for each, all naming the same assessment) | `date`, `branch` (the task), `test` (the test's full title as `run-tests.py` prints it; the end of it, such as the test's own name, also matches when no other test in the run has that ending), `error_signature` (what `scripts/classified.py --signature` prints for that test's error; never left empty), `category`, `analyzer_category`, `confidence`, `assessment` (path of the saved assessment) | Orchestrator, when it decides a category |
| `security-deep-passes.json` | Security deep pass | `date`, `commit` (the full HEAD commit the pass covered), `report` (path of the saved report), `outcome` (`passed` or `needs changes`) | Orchestrator, when it saves the Reviewer's report |
| `test-runs.json` | (one object: `{ "runs": [ … ] }`; the first run is the default) | each run: `name`, `command` (run from the project folder), `results` (the results file, relative to the project), `format` (`junit` or `playwright-json`), `list` (a command, run from the project folder, that prints the run's tests in the run's `format` without running them, and prints nothing else; `scripts/trace-check.py` needs it on every run) | Automation Engineer, at setup and when the runs change; the Owner approves it with the setup |
| `scenarios.csv` (CSV, not JSON) | Scenario step: one row per step | Header, exactly: `ID,Area,Title,Status,Description,Preconditions,Data,Priority,Note,Step,Action,Expected result`. A row with an `ID` starts a scenario and holds its own fields plus step 1; each following row of it leaves the first nine columns empty and holds only `Step`, `Action` and `Expected result`. `ID` is unique and has no `:`. `Status` is `active`, `set-aside` or `deferred`; a set-aside scenario keeps its open question in `Note`. Steps are numbered 1, 2, 3… within each scenario, and every active scenario has a step with both an Action and an Expected result. Decisions are pointed to by id, not restated. Not kept when test cases live in a company tool | Orchestrator, saving the Planner's CSV unchanged; the Owner's approval is an entry in `owner-decisions.json` naming the commit of `scenarios.csv` it approved |
| `traceability.json` (one object) | | each automated scenario's ID (or the case ID, when test cases live in a company tool) mapped to `"automated"`; a scenario not listed isn't automated yet | Automation Engineer, in the same change that adds, removes or renames a test |
| `review-rounds.json` | Review round, recorded when its report is saved | `date`, `branch` (the task), `topic` (the same text every round on that topic), `report` (path of the saved report), `owner_approval` (from the third round on: the decision id, or the Owner's exact words) | Orchestrator |
| `fix-attempts.json` | Fix-and-verification attempt, recorded after its verification | `date`, `blocker` (the blocker id), `outcome` (`passed` or `failed`), `evidence` (path or run that showed it), `owner_approval` (from the third attempt on, as above) | Orchestrator |
| `structure.json` (optional; one object) | | `rule_check` (path of the project rule check), `id_forms` (patterns of the record ids that must not appear in README and `docs/`), `allow_names` (names that may hold a number), and, only with the Owner's approval: `layers`, `area_layers`, `left_out`, `approval` (decision id) | Automation Engineer, at setup; the Owner approves it with the setup |
| `outbound-exceptions.json` (optional) | Owner-approved exception to the outbound check | `path`, `check` (the check name the script printed), `approval` (decision id) | Orchestrator, after the Owner approves |
| `company-tools.json` (one object) | | `approval` (decision id), `base_branch` (default `main`), `kinds` (for each of `bugs`, `test_cases`, `code_review`, `reports`: `home` `tool` or `local`; with `tool`, `connection` — the MCP server's name, `shell` when it is reached through a command-line program (then `program`, that program's name), or `none` when a person files — plus `where`, the project or space in the tool, and `id_form`, the pattern of its ids), `reads` (approved read calls: `tool`, the full tool name, and optional `inputs` values to match; for a program run from the shell, `tool` is `Bash` and `prefix` the command's first words, such as the program's view-a-pull-request command; a prefix must name a command that only reads, since every command starting with it passes) | Orchestrator, at setup; the Owner approves it |

A deep pass covers one commit. Any new commit needs a new pass before it leaves the machine.

The run history is not Project Knowledge: `run-tests.py` keeps it in `.verityqa/run-history.jsonl` (each test's result and error signature for the last 50 runs, with commit and branch). It stays on the machine where the tests ran, so `.verityqa/` is git-ignored. The tool gate keeps `.verityqa/tool-calls.jsonl` there too: one line per approved write that went out (time, decision id, one-off or standing, tool, and a hash of the inputs).

## 4. Central Project Status

Project Knowledge must include a central Project Status entry point.

The Orchestrator uses it to understand the current state of the project and determine the next appropriate activity.

Project Status should provide a concise overview of:

- Current lifecycle stage.
- Current project state.
- Approved automation scope.
- Current implementation and coverage progress.
- Recent execution and review results.
- Active blockers and significant risks.
- Outstanding findings and issues.
- Pending Owner decisions or approvals.
- Relevant recent knowledge updates.
- Next appropriate activities.

Project Status should summarize the current state rather than duplicate the detailed information maintained in other knowledge categories.

It must remain accurate and be updated when significant project state changes occur.

Each update rewrites the parts that changed, so the file always describes the project as it is now. Nothing is only added at the end. Text that is no longer true, such as a question already answered, an older version or a finished step, is removed or replaced, not left beside the new state. Decisions that still apply are in `owner-decisions.json`, and older history in git; Project Status points to decisions by id. Each item is a short line, not a running story.

## 5. Knowledge Access Before Work

Before starting an assigned task, every specialist must receive the relevant Project Knowledge.

The Orchestrator is responsible for ensuring that the necessary context is available.

At minimum, specialists should understand:

- Current Project Status.
- Approved scope relevant to their task.
- Applicable plans and technical decisions.
- Relevant constraints and authorization boundaries.
- Related findings, previous work, and evidence.

Specialists should consult additional knowledge categories when relevant to their assigned task.

The Orchestrator must not assume that a specialist knows information merely because it appeared in an earlier conversation or was provided to another specialist.

When important information is missing, the specialist reports the gap to the Orchestrator.

## 6. Continuous Knowledge Updates

The Orchestrator is responsible for coordinating Project Knowledge maintenance.

Significant updates should be recorded as work progresses.

Examples include:

- New application capabilities or business rules discovered.
- Approved proposals and scope changes.
- Technical decisions and architecture approvals.
- Implemented or modified scenarios.
- Execution results and important failures.
- Review findings and Security deep passes.
- Identified and resolved blockers.
- Owner decisions and delegations.
- Changes to project risks and outstanding work.

Each significant update should include, where applicable:

- What changed.
- Why it changed.
- The source or supporting evidence.
- The date of the update.
- The related scenario, issue, activity, or decision.

Routine evidence-based knowledge updates do not require separate Owner approval.

Changes to approved scope, architecture, authorization, or other Owner-controlled decisions must follow the applicable approval requirements.

### Committing Project Knowledge

Project Knowledge is never committed on `main` (rule 28). Before a task is merged, its branch's last commit updates Project Status to record the merge, so that record reaches `main` only if the Owner approves the merge. Project Knowledge changes made between tasks stay uncommitted in the working folder, and are committed in the next task's branch.

### Saving Specialist Deliverables

The Orchestrator saves Planner, Reviewer and Failure Analyzer deliverables to Project Knowledge exactly as returned, with no edits to findings, severities, or outcomes. If a deliverable needs correcting, the Orchestrator returns it to the specialist rather than editing it. The saved file names the specialist, the task, and the date.

A saved deliverable is never edited afterwards, not even to add notes about later Owner decisions. When a later decision changes it:
- **Small change:** record the decision in `owner-decisions.json` only, and note in Project Status which deliverable it changes.
- **The plan or design itself changes:** ask the specialist for a new version, saved as a new file; the old version stays unchanged.

**When a deliverable is removed:** once nothing points to it any more, in the same step that ends its use; git keeps it. For example:
- a review, when its task is merged and each of its findings is resolved or recorded in Findings and Issues;
- a Failure Analyzer assessment, when no known-bug mark, open finding or classification entry from the current task names it;
- a proposal or discovery report, once the Owner has decided on it and what it settled is recorded in its home (§2);
- an older version, when a new version is saved.

The approved plan the work follows (for example the current scenario file) stays while work follows it.

**How:** copy the specialist's text with a tool. For example, a short script takes the hand-back text from the specialist's session recording and writes it to the file. Then compare the saved file with the source. Don't retype it: retyping a long report takes time and usage, can change it by mistake, and can be stopped partway. If the deliverable is in the specialist's recording, take it from there. If the recording can't be found, don't retype the deliverable: tell the Owner it isn't saved and why. Never ask the specialist to send it again: a resent report is rewritten, not the original.

## 7. Knowledge Consistency and Inconsistencies

The Orchestrator is responsible for maintaining consistency across Project Knowledge.

Inconsistencies may include:

- Conflicting information between knowledge documents.
- Documentation that conflicts with the current implementation.
- Missing or incomplete information.
- Information that is no longer applicable.
- Conflicting records of decisions or approvals.

When an inconsistency is identified, the Orchestrator must investigate it.

It should use reliable evidence, current implementation, applicable decisions, and available project records to establish the correct information.

**When an inconsistency can be resolved confidently using clear, reliable evidence, the Orchestrator resolves it and updates Project Knowledge without notifying the Owner.**

The Orchestrator records the inconsistency and its resolution.

If the issue cannot be resolved confidently, or clarification or authorization is required, the Orchestrator asks the Owner.

The Orchestrator must never silently change an approved scope, decision, or authorization to resolve an inconsistency.

## 8. Relationship with Project Documentation

Project Knowledge should complement, not unnecessarily duplicate, existing project documentation.

The Orchestrator should distinguish between:

**Project Knowledge**

Maintains the application and automation knowledge needed to coordinate and operate the project.

**README.md**

Provides human-facing project information, such as purpose, setup instructions, usage, and contribution guidance.

Update it when relevant human-facing project information changes.

**CLAUDE.md**

Provides instructions and operational guidance for Claude Code working in the project. Every automation project has one (`test-project-principles.md` §5). It is short and points to other files instead of copying them. It holds:

- one line on what the project is, and that it is run with the Automation Crew Orchestrator;
- an instruction for the start of every session, before doing anything else: ask the Owner whether to continue with the Automation Crew Orchestrator. If yes, load the `automation-crew:orchestrate-qa` skill (if it isn't available, say so). If no, go on without it;
- an instruction to read the standing Owner rules list before any change and follow every rule in it;
- where to find setup and running (README), how the project is built and how to add a test (`docs/`), and the current state and decisions (Project Status, `owner-decisions.json`);
- an instruction for when `project-knowledge/` is missing, for example in a fresh copy of the project: make no changes and ask the Owner first.

It never copies Automation Crew rules, the standing Owner rules or the README.

The Orchestrator creates it together with `project-knowledge/`, when a new project starts, not at setup: a later session (after `/clear`, or a new day) knows it is an Automation Crew project only from this file. Until setup it points only to files that exist; the README and `docs/` lines are added when setup creates them.

Update it when agent instructions, project conventions, or operational guidance change.

Do not copy the same detailed information into multiple documents without a clear reason.

Use references to relevant documents where possible.

## 9. Knowledge Quality

Project Knowledge must be:

- Accurate and supported by available evidence.
- Clear and understandable.
- Organized by topic and purpose.
- Consistent with currently applicable decisions.
- Updated when significant information changes.
- Free from unnecessary duplication.
- Useful for future work and independent specialist tasks.

The Orchestrator should prefer concise, structured information over lengthy narrative descriptions.

Do not record speculative conclusions as established facts.

Do not preserve obsolete information as if it were current.

When information is uncertain or incomplete, make that limitation explicit.

## 10. Knowledge and Project Continuity

Project Knowledge must allow work to continue without depending on the complete history of previous conversations.

A specialist or a new Orchestrator session should be able to understand:

- What the project is.
- What has been approved.
- What has been implemented.
- What has been tested and reviewed.
- What remains outstanding.
- What decisions are pending.
- What constraints and authorization boundaries apply.
- What should happen next.

The central Project Status and relevant knowledge categories should provide the information necessary to resume work safely and consistently.

The Orchestrator must update Project Knowledge before considering significant work complete, so that the recorded project state does not fall behind the actual state.