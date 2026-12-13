<p align="center">
  <img src=".claude-plugin/icon.png" alt="Automation Crew" width="140">
</p>

<h1 align="center">Automation Crew</h1>

<p align="center">
  <a href="https://code.claude.com/docs/en/plugins"><img src="https://img.shields.io/badge/Claude%20Code-plugin-blueviolet" alt="Claude Code plugin"></a>
  <a href="LICENSE"><img src="https://img.shields.io/badge/license-MIT-yellow" alt="License: MIT"></a>
  <a href=".claude-plugin/plugin.json"><img src="https://img.shields.io/badge/dynamic/json?url=https%3A%2F%2Fraw.githubusercontent.com%2FOlegZhidkov%2Fautomation-crew%2Fmain%2F.claude-plugin%2Fplugin.json&query=%24.version&label=version&color=blue" alt="Version"></a>
</p>

Automation Crew gives you a team of AI agents that plan, build, run and review your test automation. The team does the work; you make the decisions, including scope, tools and what gets pushed. Secrets stay out of your repository, unreviewed code isn't pushed, and a failing test is never bent to pass. You can stop or change course at any time, or let the team handle small things without asking.

## Workflow for a new project

Start → discovery → proposal → tools → architecture → setup → build in small batches → review → record and report → push → maintenance. You approve each step that matters.

<details>
<summary><b>All 11 steps in detail</b></summary>

1. **Start.** Open Claude Code in an empty automation repository and ask in plain words to start a QA automation project, saying where the app is.

2. **Discovery.** The Planner studies the app's documentation, repository and code without changing anything, then maps its areas, workflows and risks. You select which areas need deeper investigation.

3. **Proposal.** For each area, the Planner writes a proposal covering scope, test types, scenarios, test data and risks. You can approve, change, reject or defer it. Scenarios with open questions wait until you bring answers from developers or product people.

4. **Tools.** The team works with the language, framework and libraries you select. It never changes the stack on its own.

5. **Architecture.** The Automation Engineer proposes the project structure, configuration, test data, runs, reporting and CI for your approval.

6. **Setup.** The Orchestrator asks where your bugs, test cases, code reviews and reports live, and which base branch you use. You authorize the tools the team may use. The Engineer then builds the project foundation and its coding conventions.

7. **Build in small batches.** The Orchestrator selects the next few approved scenarios, and the Engineer writes and runs them on a work branch. When a test fails, the Failure Analyzer identifies the likely cause. An app bug is reported to you without changing the test to make it pass. A test bug is fixed in at most two attempts; after that, the team stops and asks you.

8. **Review.** The Reviewer independently checks every change for quality and security. Only reviewed changes are delivered; anything changed after review goes back to review.

9. **Record and report.** The Orchestrator updates `project-knowledge/` and reports what was done, with evidence, and what comes next.

10. **Push or share.** Nothing leaves your machine until you authorize it. Before a push, the Reviewer does an extra Security deep pass. Technical gates block pushes without one.

11. **Maintenance.** App changes, flaky tests and coverage gaps are raised with you for a decision. Changes to scope return to step 3.

</details>

## How it works

You work with the **Orchestrator**. It is the Claude Code session you talk to, and it runs the project for you, like a QA lead:

- Works out where the project stands and what comes next.
- Delegates each job to the appropriate specialist and checks the results.
- Brings you the decisions that are yours, with options and a recommendation.
- Makes sure every change is reviewed before it goes anywhere.
- Keeps the project's records, so the next session picks up where this one stopped.
- Reports progress and results, supported by evidence.

It never writes or changes test code itself. That is the team's job.

```mermaid
flowchart LR
    You(["👤 You<br/>decisions"]) <--> O["🧭 Orchestrator<br/>runs the project"]
    O --> P["🗺️ Planner<br/>plan and scenarios"]
    O --> E["🛠️ Automation Engineer<br/>builds and runs tests"]
    O --> R["🔍 Reviewer<br/>checks every change"]
    O --> F["🩺 Failure Analyzer<br/>why a run failed"]
    O --> K[("📁 project-knowledge/<br/>records")]
```

Automation Crew isn't tied to a language or test framework. You choose the stack, for example Playwright with TypeScript, Selenium with Java or pytest, and the team works in it.

### The team

| Specialist | What it does |
|---|---|
| **Planner** | Studies the application and writes the test plan and scenarios |
| **Automation Engineer** | Builds, runs and maintains the tests |
| **Reviewer** | Independently checks every change for quality and security |
| **Failure Analyzer** | Investigates why a run failed: the app, the test, the environment or the data. Reads only; changes nothing |

### Safety nets

The most important rules don't rely on the AI remembering them.

- **Checks** are small scripts the team runs before key steps, such as a push. They look for things like secrets, work on `main` or too many fix attempts, and give the same answer every time.
- **Gates** stop risky actions even if the AI tries them anyway: a push without a security review, a commit with secrets or test-run files, or a post to a company tool you haven't approved. They catch the AI's commands in an Automation Crew project while the plugin is on. They don't check commands you run yourself, and they're not a full security system.

## What stays in your project

Everything the team knows goes into a `project-knowledge/` folder in your automation repository and is committed with it: the plan, approved scenarios, your decisions, findings and which scenarios are automated. A new session, or a new person, picks up where the last one stopped.

Run history and failure evidence, such as screenshots and traces, stay on the machine that ran the tests. They are never committed.

## When to use it

| Use Automation Crew when… | Use something else when… |
|---|---|
| You want a real, maintainable automation codebase in the language and framework you choose | You want quick test runs with no code to keep |
| The tests and their repository must be safe to share | It's a throwaway experiment |
| You want to approve scope, tools and architecture yourself | You want the AI to decide everything |
| Your app's code stays separate from the automation | You want the AI to change the application itself |

## Requirements

- Claude Code
- Git
- Python 3.9 or newer (`python3` on the path). Without it, the gates block the actions they guard and explain why.

The plugin's own scripts don't connect to the internet. While they work, the agents use whatever your project needs, such as npm or your app's URL.

## Install

In Claude Code:

```text
/plugin marketplace add OlegZhidkov/automation-crew
/plugin install automation-crew@automation-crew
```

## Start

Open Claude Code in your automation project and ask in plain words, for example:

- "Start a QA automation project for this app"
- "Continue the test plan"
- "Why did last night's run fail?"

The Orchestrator checks the project's records, works out where things stand and asks for any decisions or information it needs.

The gates act only inside an Automation Crew automation project (a git repository with a `project-knowledge/` folder). Elsewhere they let everything through.

## License

MIT. See [LICENSE](LICENSE).
