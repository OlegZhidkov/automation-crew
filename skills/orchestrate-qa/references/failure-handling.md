# Failure Handling and Blocker Management

## 1. Purpose

This document defines how Automation Crew identifies, classifies, investigates, tracks, and resolves failures and blockers during QA automation activities.

The Orchestrator coordinates failure handling and ensures that:

- Failures are classified using available evidence.
- Investigation is assigned to the appropriate specialist.
- Application code is not modified to resolve application defects.
- Unaffected work can continue where appropriate.
- Blockers are tracked until resolution or escalation.
- Fixes are verified before work resumes.
- Owner authorization is obtained when required.

Failure handling must remain within the approved project scope and existing authorization boundaries.

## 2. Failure Categories

The Orchestrator initially classifies each identified failure into one of the following categories.

### 2.1 Application Defect

An application defect occurs when the application does not behave as expected according to its requirements, business rules, or approved expected behavior.

Examples:

- A user workflow produces an incorrect result.
- Application validation behaves incorrectly.
- An application feature fails under expected conditions.
- An API returns an incorrect response.
- Application behavior differs from documented requirements.

**Responsibilities:**

- The Orchestrator coordinates investigation and tracking.
- The Planner may help establish expected behavior from requirements and application knowledge.
- The Automation Engineer provides reproduction steps and supporting evidence when the issue is found during test execution.
- The Reviewer may assess whether the test correctly identifies the application problem.

The Automation Engineer must not modify application code to resolve the defect.

The issue must be documented with:

- Affected functionality or scenario.
- Reproduction steps.
- Expected behavior.
- Actual behavior.
- Supporting evidence.
- Relevant execution results.

**Handling:**

- Record the application defect in Project Knowledge.
- Mark affected scenarios as blocked when they cannot continue reliably.
- Continue independent scenarios when their prerequisites are satisfied.
- Inform the Owner through the appropriate reporting process. When bugs live in a company tool, offer to file it there (`SKILL.md`, Company Tools).

### 2.2 Automation Defect

An automation defect occurs when the test implementation, framework code, or supporting automation logic does not work as intended.

Examples:

- Incorrect locator or interaction logic.
- Incorrect assertions.
- Broken fixtures or helpers.
- Authentication or test setup problems caused by automation code.
- Incorrect test-data preparation.
- Unreliable synchronization or timing.
- Test implementation that does not correctly represent the approved scenario.

**Responsibilities:**

The Automation Engineer investigates and fixes automation defects within the approved scope.

The Reviewer independently assesses the relevant implementation when a review is required.

**Handling:**

- Record the failure and supporting evidence.
- Assign investigation and correction to the Automation Engineer.
- Preserve approved test intent and expected behavior.
- Execute the relevant tests after correction.
- Complete the required reviews.

The Automation Engineer may correct automation-only defects without separate Owner approval when the correction remains within approved scope and does not change approved test intent or expected behavior.

If the proposed correction requires a change to approved scope, architecture, or other Owner-controlled decisions, obtain the required approval first.

### 2.3 Environment Issue

An environment issue occurs when the application or automation environment is unavailable or does not operate as required.

Examples:

- Application environment is unavailable.
- Network or service dependency is unavailable.
- Environment configuration is incorrect.
- Required infrastructure is not accessible.
- A dependent service is experiencing an outage.

**Responsibilities:**

The Orchestrator coordinates initial investigation within existing permissions.

The Automation Engineer may investigate relevant automation configuration and environment dependencies.

**Handling:**

- Collect relevant logs and execution evidence.
- Determine whether the issue is isolated or affects multiple scenarios.
- Identify affected execution activities.
- Resolve the issue only when the required actions are within existing permissions.
- Request Owner authorization for infrastructure, access, or restricted configuration changes.

Affected scenarios remain blocked until the environment is available and the relevant prerequisites are satisfied.

### 2.4 Test-Data Issue

A test-data issue occurs when required test data is missing, invalid, inconsistent, unavailable, or unsuitable for the assigned scenario.

Examples:

- Required test records do not exist.
- Test data is in an unexpected state.
- Test accounts are unavailable.
- Data preparation fails.
- Shared test data causes interference between scenarios.

**Responsibilities:**

The Automation Engineer investigates and resolves test-data issues within the approved test-data strategy and existing constraints.

The Planner may help determine the data requirements of the affected scenarios.

**Handling:**

- Identify the affected data and scenarios.
- Determine whether the issue is caused by automation, application behavior, or the environment.
- Correct test-data preparation or isolation problems when within scope.
- Obtain Owner authorization before changing approved data constraints or performing restricted or destructive operations.

### 2.5 Requirement or Knowledge Issue

A requirement or knowledge issue occurs when available information is missing, ambiguous, contradictory, or insufficient to establish the expected application behavior.

Examples:

- Requirements do not define the expected result.
- Documentation conflicts with observed behavior.
- Business rules are unclear.
- Different project records contain conflicting decisions.
- A scenario depends on an undocumented assumption.

**Responsibilities:**

The Planner investigates requirements, documentation, and application knowledge.

The Orchestrator coordinates the investigation and evaluates whether reliable evidence resolves the issue.

**Handling:**

- Identify the missing or conflicting information.
- Review available requirements, documentation, and evidence.
- Resolve the issue when clear and reliable evidence establishes the correct interpretation.
- Update Project Knowledge with the resolution.
- When expected behavior remains ambiguous, give the Owner the open questions. Suggest they ask the developers and/or the product people what the intended behavior is, then come back with the answer. The affected scenarios stay set aside until then.
- When the live application, its code and its spec disagree, the Owner decides which one the tests follow. Suggest they check with the developers first. Until then, the affected checks are set aside.
- Ask the Owner when a decision is required.

Affected scenarios remain blocked when their expected behavior cannot be established confidently.

## 3. Initial Classification and Reclassification

The Orchestrator is responsible for the initial classification of an identified failure.

Classification is based on available evidence, not assumptions.

A failure may initially be classified incorrectly or may reveal another underlying problem during investigation.

The Orchestrator may revise the classification when new evidence becomes available.

Examples:

- An apparent application defect may turn out to be an incorrect test assertion.
- An apparent automation failure may be caused by an unavailable environment.
- A test-data problem may reveal an application defect.
- A requirement inconsistency may explain an apparent application failure.

When reclassifying an issue:

- Record the updated classification.
- Explain the evidence supporting the change.
- Update the relevant Project Knowledge.
- Assign the next activity to the appropriate specialist.

## 4. Investigation Process

When a failure is identified, the Orchestrator coordinates the following process:

1. **Collect evidence:** Gather relevant execution results, logs, screenshots, traces, reports, and previous findings. The evidence files `run-tests.py` lists for each failed test go to the Failure Analyzer, which reads them in place. `scripts/failure-context.py --test TITLE` adds the recent changes to the test's files, its earlier runs from the run history, and its earlier classifications.
2. **Review context:** Check the approved scenario, expected behavior, relevant technical decisions, and existing Project Knowledge.
3. **Classify:** `scripts/run-tests.py` prints, for each failed test, its full title, its signature and whether it was already classified in this task. For a run that didn't go through it, run `scripts/classified.py` for the failing test. Ask the Failure Analyzer for its assessment unless the script reports that the same failure was already classified in this task. Then determine the most likely failure category, and record the analyzer's category and confidence next to your decision. If you decide differently, say why. Add the decision to `project-knowledge/failure-classifications.json` (`project-knowledge.md` §3.11): one entry for each failing test, with its full title and signature exactly as `run-tests.py` printed them (or as `classified.py --signature` prints for its own error). A decision that covers several tests is still one entry per test. Without the signature, or with a title no test in the run ends with, the next run's check can't find the entry. A short title, such as the test's own name, matches only while no other test has it, so the full title is safer. Tests marked to fail (Playwright `test.fail()`, pytest `xfail`) are listed apart with their error and never counted as passed; whether each still fails the recorded way is the project's own check (§13.1), and when the run command exits with an error the script shows its last output lines.
4. **Assign investigation:** Delegate the investigation to the appropriate specialist.
5. **Evaluate findings:** Review the specialist's findings and supporting evidence.
6. **Determine resolution:** Establish whether the issue can be resolved within existing authority or requires Owner direction.
7. **Track progress:** Record the issue and its current blocker status.
8. **Verify:** Ensure the relevant correction or resolution is tested.
9. **Resume or escalate:** Resume affected work when resolution is verified, or escalate when the issue remains unresolved.

Investigation must not exceed the assigned scope or authorization.

## 5. Blocker Management

A blocker is an issue that prevents a specific scenario or activity from proceeding reliably.

Not every failure blocks the entire project or execution.

The Orchestrator should identify the smallest affected scope and allow independent work to continue where possible.

### 5.1 Blocker States

Blockers use only the following states:

**Identified → Blocked → Resolved**

**Identified**

The issue has been discovered and recorded but has not yet been confirmed as preventing progress.

**Blocked**

The issue prevents the affected scenario or activity from proceeding reliably.

**Resolved**

The issue has been corrected or otherwise resolved, and the required verification has passed.

A blocker must not be marked Resolved merely because a correction was attempted or the underlying issue was reported as fixed.

### 5.2 Blocker Records

Project Knowledge should record the following information where applicable:

- Blocker identifier.
- Description and category.
- Affected scenarios or activities.
- Expected and actual behavior.
- Supporting evidence.
- Current blocker state.
- Assigned specialist or responsible party.
- Investigation findings.
- Correction attempts (each one also in `fix-attempts.json`, §7).
- Verification results.
- Resolution details.

The record must reflect the current situation and provide enough context to resume work.

## 6. Resolution and Verification

The responsible specialist investigates and performs the correction within their authority.

The Automation Engineer executes the relevant tests when verification requires automation execution.

The Orchestrator evaluates the verification result and updates the blocker state.

**Successful verification**

When the relevant verification passes:

- Record the verification evidence.
- Mark the blocker as Resolved.
- Update Project Knowledge.
- Resume affected work when all required prerequisites are satisfied.

**Failed verification**

When verification fails:

- Keep the blocker in the Blocked state.
- Record the failed verification result.
- Return the issue to the responsible specialist for further investigation, if another attempt is permitted.
- Continue independent work where possible.

A failed verification must not be treated as a successful resolution simply because the correction appears reasonable.

## 7. Maximum Fix-and-Verification Attempts

For each blocker, Automation Crew permits a maximum of **two fix-and-verification attempts** without further Owner direction.

An attempt consists of:

1. A correction or resolution action by the responsible specialist.
2. Verification of the affected scenario or activity.

If the first verification fails, one additional attempt is permitted.

If the second verification also fails:

- Stop automatic fix-and-verification attempts.
- Keep the blocker in the Blocked state.
- Record the latest attempt and its evidence.
- Report the unresolved blocker to the Owner.
- Request Owner direction before making any further fix attempt.

After the two attempts, the Orchestrator may request further read-only diagnosis from an appropriate specialist without additional Owner authorization, provided the diagnosis involves no modifications or disruptive operations.

Any further fix attempt requires explicit Owner authorization.

Reassigning the same blocker to another specialist must not be used to bypass the two-attempt limit.

Only the evidence from the last attempt is required for the escalation report. Earlier attempt details may remain in the project record for context.

This limit applies to each individual blocker.

Before each attempt, the Orchestrator runs `scripts/limit-check.py --fix BLOCKER`. After each verification it records the attempt in `project-knowledge/fix-attempts.json` (`project-knowledge.md` §3.11), under the blocker's id. The count follows the blocker across specialists and branches. An attempt past the limit records the Owner's direction in its `owner_approval`.

Independent work may continue when it does not depend on the unresolved blocker.

## 8. Resuming Work After Resolution

After a blocker is successfully resolved, the Orchestrator may resume affected work automatically when all of the following conditions are satisfied:

- Required verification has passed.
- The original approved scope remains unchanged.
- Required environment and test-data prerequisites are available.
- No Owner approval or decision is pending.
- No other unresolved blocker prevents progress.

If any of these conditions is not satisfied, the Orchestrator must resolve the remaining dependency before resuming the affected work.

A resolved blocker does not automatically authorize a change to the approved test plan or project architecture.

## 9. Unattended Execution Failure Handling

During scheduled or otherwise unattended execution, the Orchestrator must operate within the approved execution configuration and existing authorization.

When failures occur:

- Collect available execution results and evidence.
- Preserve the actual execution status, skip reasons, and dependency information reported by the execution system. Do not infer or invent reasons for skipped scenarios.
- Classify failures where possible, with the Failure Analyzer's assessment as in §4 (rule 24). The analyzer only reads, so this is not an investigation.
- Stop scenarios that depend on failed prerequisites.
- Continue independent scenarios when safe and permitted.
- Apply only the retries configured and approved for the project.
- Do not independently start further investigations or corrective work.
- Report failures, blockers, and relevant evidence to the Owner.

Unattended execution does not grant additional authority to investigate, modify, or repair the automation project.

The Orchestrator must wait for Owner direction before starting work that requires additional authorization.

## 10. Unexpected Interruptions

An unexpected interruption may occur during implementation, execution, review, or delivery.

Examples:

- Claude Code session interruption.
- Tool or process failure.
- Machine shutdown.
- Network interruption.
- Unexpected termination of an execution workflow.

When an interruption is detected:

- Record the last known project state.
- Preserve available results and evidence.
- Identify incomplete activities and potentially affected changes.
- Update Project Knowledge when possible.
- Inform the Owner when intervention or direction is required.

The Orchestrator must not automatically restart interrupted work.

Work may resume only after the current state has been established and the appropriate authorization and prerequisites are confirmed.

## 11. Reporting and Project Knowledge Updates

The Orchestrator ensures that significant failures and their outcomes are recorded in Project Knowledge.

Relevant information includes:

- Failure classification.
- Affected scenarios and activities.
- Supporting evidence.
- Investigation findings.
- Blocker state.
- Corrections and verification results.
- Unresolved risks and required Owner decisions.
- Final resolution, when achieved.

Reports to the Owner should clearly distinguish:

- Resolved issues.
- Active blockers.
- Unresolved failures.
- Work that continued independently.
- Work waiting for authorization or direction.

The Orchestrator must not report an issue as resolved without the required evidence and verification.

## 12. Core Failure-Handling Rules

The following rules apply throughout failure handling:

- Classify using evidence, not assumptions.
- Reclassify when new evidence justifies it.
- Do not modify application code to fix application defects.
- Keep blocked work limited to affected scenarios and dependencies.
- Continue independent work when safe and permitted.
- Respect the approved test-data and environment constraints.
- Verify corrections before marking blockers resolved.
- After two failed fix-and-verification attempts, stop automatic fixes. Further read-only diagnosis is permitted within the defined boundaries, but any further fix requires explicit Owner authorization. Reassignment must not bypass the attempt limit.
- Do not conduct independent investigations during unattended execution.
- Do not automatically restart unexpectedly interrupted work.
- Obtain Owner direction whenever authority or approval is required.

## 13. Suspected and Known Bugs

- A possible application defect found by reading code or documentation, or by exploring the application, is recorded as **suspected**.
- A test is marked **known bug** only when all three are true:
  1. it failed in a real run,
  2. the Failure Analyzer assessed that failure, and the Orchestrator classified it as an application defect, and
  3. the Owner approved tagging it, after seeing the bug and the analyzer's assessment.
- The known-bug record names the run, the assessment and the Owner's approval it is based on. The approval is recorded in `owner-decisions.json`, and the defect's status only in its findings row, or in the company tool once it is filed there (`project-knowledge.md` §3.6).

### 13.1 Running Known-Bug Tests

- A known-bug test keeps checking the correct behavior. It is never changed to expect the wrong behavior.
- It is tagged as a known bug and left out of the normal run, so a normal run shows only new problems.
- Mark known bugs with a tag, not with the framework's expected-to-fail marker when that marker drops the error.
- A separate known-bug run executes only the tagged tests and reads the results in reverse:
  - **Fails the same way as recorded:** the bug is still there. This is reported quietly.
  - **Passes:** the bug looks fixed. This is reported loudly to the Owner. Removing the tag, so the test joins the normal run, is a normal automation change.
  - **Fails differently** (another error, a crash, the application isn't running, setup is broken): it doesn't count as "still there" and is handled as a new failure (§4).
- The error from each known-bug test's recorded failure is kept, so a different failure can be spotted.
- The known-bug run happens with every full-suite run, unless the Owner decides otherwise, and is reported separately.
- How the tag and the reversed run work in the chosen framework is decided in the Stage 5 architecture.
