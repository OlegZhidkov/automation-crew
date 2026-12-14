# Changelog

All notable changes to Automation Crew are recorded here. The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/), and versions follow [Semantic Versioning](https://semver.org/).

## [Unreleased]

## [0.1.1] - 2026-12-14

### Changed

- For a new project, the Orchestrator asks you for the technology stack part by part. Any part you leave open, such as the test runner, comes back to you as a choice with options and a recommendation. A specialist no longer fills it in.

## [0.1.0] - 2026-12-13

First release.

### Added

- The Orchestrator: the Claude Code session you talk to. It runs the project, brings you the decisions and makes sure every change is reviewed.
- Four specialist agents: Planner, Automation Engineer, Reviewer and Failure Analyzer.
- A step-by-step workflow for a new automation project, from discovery to push.
- Checks: small scripts the team runs before key steps, such as a push.
- Gates that block risky actions: a push without a security review, a commit with secrets or test-run files, or a post to a company tool you haven't approved.
- Project records in `project-knowledge/`, so the next session picks up where the last one stopped.

[Unreleased]: https://github.com/OlegZhidkov/automation-crew/compare/v0.1.1...HEAD
[0.1.1]: https://github.com/OlegZhidkov/automation-crew/compare/v0.1.0...v0.1.1
[0.1.0]: https://github.com/OlegZhidkov/automation-crew/releases/tag/v0.1.0
