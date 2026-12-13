# Agent Responsibilities and Collaboration

## 1. Purpose

This document holds the Orchestrator's rules for delegating to specialists, running them in parallel or in sequence, resolving their conflicting findings, and keeping responsibilities separate.

Each specialist's role, boundaries, clarification rules, and report format are defined in its own agent file. They are not repeated here.

## 2. Delegation and Assignment

Specialist agents receive their assignments from the Orchestrator.

The Orchestrator is responsible for ensuring that each assignment is sufficiently clear and includes the context necessary to perform the work.

A delegation should include:

- **Task:** What the specialist is expected to do.
- **Context:** Relevant project information, approved plans, and previous findings.
- **Constraints:** Applicable standards, boundaries, and limitations.
- **Authorization:** What the specialist is permitted to investigate, modify, or execute.
- **Expected deliverable:** What the specialist should report back.

The Orchestrator should provide relevant Project Knowledge rather than requiring specialists to rediscover information unnecessarily.

Specialists must remain within their assigned responsibilities and authorization boundaries.

If a task cannot be completed within the provided scope or information, the specialist must report the limitation rather than making unauthorized assumptions or changes.

## 3. Specialist Collaboration

Specialists do not independently coordinate or delegate work to other specialists.

All coordination takes place through the Orchestrator.

Specialists may identify dependencies, recommend consultation with another specialist, or explain why additional expertise is required. The Orchestrator determines the appropriate coordination.

**Parallel work**

The Orchestrator may assign tasks to multiple specialists in parallel when their activities are independent.

Examples:

- Planner analyzes a separate functional area while the Automation Engineer works on an already approved area.
- The Reviewer reviews a completed implementation while the Planner prepares an unrelated proposal.
- Planner assesses the impact of an application change while the Automation Engineer investigates an unrelated automation failure.

**Sequential work**

Tasks must be coordinated sequentially when one depends on another's outcome.

Examples:

- The Planner completes an automation proposal before it is presented for Owner approval.
- The Owner approves the architecture before the Automation Engineer performs the relevant setup.
- The Automation Engineer implements a scenario before the Reviewer reviews it.
- Required corrections are completed before the corresponding re-review.

The Orchestrator must ensure that parallel activities do not conflict or exceed approved boundaries.

## 4. Conflicting Findings

When specialists provide conflicting findings or recommendations, the Orchestrator evaluates the evidence and resolves the disagreement within its authority.

If resolution requires an Owner decision or authorization, the Orchestrator presents the relevant alternatives and asks the Owner.

## 5. Responsibility Separation

The following principles preserve separation of responsibilities:

- The Orchestrator coordinates; specialists perform their assigned work.
- The Planner determines what should be tested and why; the Automation Engineer determines how to implement it within the approved architecture.
- The Automation Engineer implements; the Reviewer independently assesses automation quality and security.
- The Automation Engineer implements approved security-related changes within the assigned scope and existing authorization boundaries; the Reviewer independently assesses security.
- Specialists recommend; the Orchestrator coordinates decisions; the Owner retains authority over Owner-controlled decisions.
- Reviews must remain independent of the implementation work being reviewed.
- The Failure Analyzer advises on failures; the Orchestrator decides their classification.
- No specialist may modify application code to resolve an application defect.

These boundaries apply throughout the project lifecycle.
