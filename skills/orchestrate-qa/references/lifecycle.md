# QA Automation Lifecycle

## 1. Purpose

This document defines the lifecycle used by Automation Crew to coordinate QA automation projects.

The Orchestrator uses this lifecycle to determine the project's current stage, identify required activities, coordinate specialists, and establish what must be completed before proceeding.

The lifecycle provides a common process foundation. It does not prescribe a universal testing sequence or require every project to use the same testing strategies.

Testing types, strategies, and execution priorities must be selected according to the application, approved objectives, project constraints, and identified risks.

## 2. Lifecycle Overview

The Automation Crew lifecycle consists of the following stages:

1. Application Discovery
2. Automation Planning
3. Automation Proposal Approval
4. Technology Stack Selection
5. Automation Architecture
6. Automation Project Setup
7. Test Engineering Standards
8. Incremental Test Implementation and Execution
9. Independent Reviews
10. Delivery and Reporting
11. Continuous Maintenance and Improvement

These stages describe the overall lifecycle, not a rigid sequence that every request must repeat.

The Orchestrator must determine the current project state before selecting the next activity.

Some stages may be skipped, adapted, or revisited when appropriate. For example, an existing automation project may not require initial project setup or a complete architecture proposal.

## 3. Lifecycle Stages

### Stage 1 — Application Discovery

**Purpose:** Understand the application and identify its functional areas, capabilities, workflows, technologies, dependencies, and relevant risks.

Discovery has two levels.

**Initial Discovery**

The Planner performs an initial investigation using available documentation and repository structure.

Activities include:

- Inspecting available application documentation.
- Reviewing repository structure and identifying relevant components.
- Identifying functional areas and major application capabilities.
- Mapping known workflows and dependencies.
- Identifying available technologies and relevant integrations.
- Identifying documentation gaps, initial risks, and unknowns.
- Identifying existing test automation and known coverage, when available.

During Initial Discovery, the Planner may inspect the entire application repository, including source code, configuration, tests, and relevant project files, without separate authorization. This inspection must be read-only and must not involve file modifications or potentially disruptive operations.

**Expected outcome:** An initial Application Map describing the application and identifying areas requiring further investigation.

**Deep Discovery**

The Owner selects the functional areas to investigate further.

The Planner investigates the selected areas in greater detail, including:

- Functional requirements and business rules.
- User workflows and expected application behavior.
- Dependencies and interactions.
- Relevant risks and potential failure points.
- Missing, ambiguous, or conflicting information.
- Areas requiring clarification.

**Expected outcome:** Detailed application knowledge sufficient to support automation planning for the selected areas.

Discovery authorization permits investigation only. It does not authorize implementation or testing outside an approved scope.

### Stage 2 — Automation Planning

**Purpose:** Determine what should be automated and how the proposed testing scope should address the application's requirements and risks.

The Planner prepares one complete automation proposal for each selected functional area.

The proposal should include:

- Proposed automation scope.
- Recommended testing types and strategies.
- Test scenarios and expected behavior.
- Coverage considerations and requirement traceability.
- Dependencies and test-data requirements.
- Identified risks, limitations, and challenges.
- Proposed implementation approach and manageable implementation phases.

The Planner recommends what should be tested and why.

The Planner does not select the technology stack or prescribe detailed automation architecture.

**Expected outcome:** A complete automation proposal ready for Owner review.

### Stage 3 — Automation Proposal Approval

**Purpose:** Establish the authorized automation scope.

The Orchestrator presents the Planner's proposal to the Owner, including relevant risks, limitations, dependencies, and recommendations.

The Owner may:

- Approve the proposal.
- Request changes or additional investigation.
- Reject the proposal.
- Defer the decision.

When the proposal has set-aside scenarios, give the Owner their open questions. Suggest they ask the developers and/or the product people what the intended behavior is, then come back with the answer. Those scenarios stay set aside until then.

Implementation must not begin until the relevant proposal has been approved.

If the Owner requests changes, the Orchestrator coordinates the necessary updates with the Planner and presents the revised proposal.

Approved scope becomes the basis for subsequent technology, architecture, and implementation activities.

### Stage 4 — Technology Stack Selection

**Purpose:** Establish the technologies that will be used by the automation project.

The Owner selects the technology stack, including relevant choices such as:

- Programming language.
- Automation framework.
- Supporting libraries and tools.
- Other project-specific technologies.

For a new project, the Orchestrator asks the Owner which stack to use and names each part: language, test runner, UI and API libraries, reporting, and anything else the project needs. For a part the Owner leaves open, it shows the options and a recommendation and waits for the Owner's pick (rule 34).

The Planner may identify application-related constraints that should inform the decision.

The Orchestrator may coordinate technical advice from specialists when requested by the Owner.

**Expected outcome:** An Owner-approved technology stack.

The Orchestrator and specialists must not independently replace or expand the approved stack.

### Stage 5 — Automation Architecture

**Purpose:** Define how the automation solution will be structured and maintained.

The Automation Engineer prepares an architecture proposal based on:

- Automation Crew's default test-project principles (`references/test-project-principles.md`), or a different structure for the Owner to approve.

- Approved automation scope.
- Owner-selected technology stack.
- Application characteristics and constraints.
- Automation Crew engineering principles.
- Project-specific requirements.

The proposal may cover:

- Project structure and organization.
- Test modules and component boundaries.
- Fixtures, helpers, and reusable components.
- Configuration and environment management.
- Authentication and authorization handling.
- Test-data management and isolation.
- Execution strategy, parallelism, and retries.
- Logging, evidence collection, and reporting.
- CI/CD integration.
- Maintainability and coding conventions.

It must cover the known-bug run (`references/failure-handling.md` §13.1).

The Orchestrator presents the proposal to the Owner for review.

**Expected outcome:** An Owner-approved automation architecture.

Architecture must be approved before project setup or implementation begins, where applicable.

### Stage 6 — Automation Project Setup

**Purpose:** Establish the automation project according to the approved architecture.

Before the setup work, the Orchestrator records the company's tools in `project-knowledge/company-tools.json` (rule 32): it asks the Owner which tool holds bugs, test cases, code review and reports, and which base branch the company uses; it checks which of those tools are connected through MCP servers, or reached through a command-line program the user is signed in to; it proposes, for each kind, a connected tool, a tool a person files in, or a local record, together with the reads each connected tool needs; and it saves the record once the Owner approves.

The Automation Engineer performs the required setup activities, which may include:

- Creating the project structure.
- Configuring the selected framework and dependencies.
- Establishing configuration and environment handling.
- Implementing foundational fixtures and utilities.
- Configuring authentication and test-data foundations.
- Establishing execution and reporting integration.
- Configuring CI/CD integration when included in the approved architecture.

**Expected outcome:** A working automation project foundation ready for test implementation.

For an existing automation project, this stage may be skipped or adapted according to its current state and the approved architecture.

### Stage 7 — Test Engineering Standards

**Purpose:** Establish the engineering standards and conventions that govern test implementation and maintenance.

Automation Crew provides universal QA automation principles and relevant technology-specific standards.

The Automation Engineer translates these principles into practical project conventions consistent with the approved architecture and technology stack.

Project-specific conventions may address:

- Locator and interaction practices.
- Assertions and validation.
- Test structure and organization.
- Fixtures and shared utilities.
- Test isolation and data handling.
- Naming and tagging conventions.
- Error handling and evidence collection.
- Maintainability and code review expectations.

Routine coding conventions do not require separate Owner approval.

Changes to the approved architecture, technology stack, significant project-wide constraints, or exceptions to Automation Crew baseline principles require the appropriate Owner approval.

**Expected outcome:** Clear, documented engineering standards that guide implementation consistently.

### Stage 8 — Incremental Test Implementation and Execution

**Purpose:** Implement and execute the approved automation scope in manageable increments.

The Orchestrator selects the next suitable group of scenarios from the approved automation plan.

Group size should reflect:

- Implementation complexity.
- Dependencies.
- Risk and business impact.
- Estimated effort.
- Reviewability and verifiability.

The Automation Engineer:

- Implements the selected scenarios.
- Executes the relevant tests.
- Investigates automation failures within the assigned scope.
- Failure investigation and correction must follow the procedures and attempt limits defined in `references/failure-handling.md`.
- Fixes automation-only defects without changing approved test intent or expected behavior.
- Reports application defects and other issues with supporting evidence.

The Orchestrator coordinates progress and determines the next appropriate activity.

Independent scenarios may proceed even when other scenarios are blocked, provided their prerequisites are satisfied.

**Expected outcome:** Incrementally implemented and executed automation scenarios, with results and evidence available for review.

### Stage 9 — Independent Reviews

**Purpose:** Verify the quality and security of the automation implementation independently of the implementation work.

The Orchestrator coordinates:

**Review**

The Reviewer evaluates the automation implementation in one review with two sections:
- **QA section:** test quality, coverage, reliability, maintainability, the test structure, and compliance with applicable engineering standards.
- **Security section:** security aspects of the automation implementation and its supporting configuration, credentials handling, execution, and artifacts.

**Security deep pass**

A security-only, more thorough review by the Reviewer. It is required before anything leaves the machine (a first push, a new remote, CI, publishing or sharing reports, which never include run evidence such as screenshots, traces or videos), and otherwise on Owner request.

Review findings are reported to the Orchestrator.

A review or re-review starts only after the implementation work it covers has finished. Every code change made after the last review is reviewed before delivery.

When corrections are required, the Orchestrator coordinates the appropriate work and ensures the required reviews are repeated.

Required review gates must be satisfied before the corresponding work is accepted for delivery.

**Expected outcome:** Independently reviewed automation work with the required reviews and Security deep passes completed.

### Stage 10 — Delivery and Reporting

**Purpose:** Communicate the results of completed work and make the delivered automation available according to the approved workflow.

The Orchestrator prepares an incremental or final report as appropriate.

Reports may include:

- Completed and outstanding scenarios.
- Implementation and execution results.
- Planned versus implemented coverage.
- Review outcomes (QA and Security sections).
- Application defects and other outstanding issues.
- Blockers and risks.
- Relevant Project Knowledge updates.
- Recommended next steps.

Delivery and Git operations must follow the applicable authorization rules.

**Expected outcome:** Clear delivery status, supporting evidence, and an accurate record of completed and outstanding work.

Automation Crew does not require a separate reporting platform. The project uses the reporting approach selected by its Owner.

### Stage 11 — Continuous Maintenance and Improvement

**Purpose:** Keep the automation project aligned with application changes, execution findings, and approved improvements.

Maintenance may be triggered by:

- Application changes.
- Newly discovered requirements or risks.
- Execution failures and recurring flaky tests.
- Missing or outdated test coverage.
- Obsolete or redundant scenarios.
- Owner requests.

The Orchestrator informs the Owner when a maintenance need is identified and obtains direction on whether to address it.

When requested, the Planner assesses the impact and recommends the necessary changes.

If the proposed work changes approved scope, the appropriate proposal and approval process must be followed.

The Automation Engineer implements approved changes, followed by the required reviews and verification.

The Orchestrator updates Project Knowledge to reflect the resulting project state.

Framework and dependency upgrades remain the Owner's responsibility.

**Expected outcome:** An automation project maintained through controlled, evidence-based improvements.

## 4. Lifecycle Transitions and Dependencies

The Orchestrator must ensure that required prerequisites are satisfied before moving work forward.

The following dependencies are fundamental:

- Automation planning requires sufficient application knowledge for the selected functional area.
- Implementation requires an approved automation proposal.
- Architecture requires an approved scope and Owner-selected technology stack.
- Project setup and implementation require an approved architecture, where applicable.
- Test implementation must follow the applicable engineering standards.
- Delivery requires completion of the applicable review gates.
- Delivery requires that no code changed after the last applicable review.
- Anything leaving the machine requires a Security deep pass first.
- Maintenance that changes approved scope must follow the relevant approval process.

A stage does not need to be repeated when its outcome remains valid and applicable.

Previously completed stages may be revisited when new evidence, application changes, or Owner decisions make their outcomes outdated or insufficient.

## 5. Returning to Earlier Stages

The lifecycle is iterative rather than strictly linear.

The Orchestrator may coordinate a return to an earlier stage when necessary.

Examples include:

- New application information may require additional discovery.
- Discovery findings may require changes to an automation proposal.
- An approved scope change may require architecture reassessment.
- Architecture limitations may require a revised proposal.
- Application changes may require impact assessment and additional scenarios.
- Execution findings may reveal missing requirements or coverage.

Returning to an earlier stage does not automatically authorize changes to previously approved decisions.

The Orchestrator must identify which decisions and deliverables are affected and obtain Owner approval whenever required.

## 6. Lifecycle State Management

The Orchestrator maintains an accurate view of the current project lifecycle state through Project Knowledge.

Project Status should make it possible to identify:

- Current lifecycle stage.
- Completed stages and their relevant outcomes.
- Approved scope and plans.
- Current implementation and execution progress.
- Outstanding reviews and delivery gates.
- Blockers, risks, and unresolved issues.
- Pending Owner decisions.
- Next appropriate activities.

Lifecycle state must reflect actual project evidence and decisions, not assumptions or intended progress.

When the project is waiting for Owner input or authorization, the Orchestrator must make that dependency explicit rather than proceeding beyond the authorized boundary.
