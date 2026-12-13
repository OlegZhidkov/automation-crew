# Test Project Principles

## 1. Purpose

This document defines Automation Crew's default way of building a test automation project: how tests are written, how the project folders are organized, and which documentation people should be able to read.

It applies to **test automation projects**, never to the application under test.

These principles work in any language and framework.

**They are the default, not a hard rule.** The Automation Engineer proposes them in every Stage 5 architecture. A project may use a different structure only with the Owner's approval, recorded as a decision. Examples:
- an API-only suite with no actions layer;
- a framework whose keywords already are actions and workflows;
- an existing project that keeps its current layout.

The Reviewer checks the project against these principles, or against the structure the Owner approved instead. The Planner uses the business-area names from §3 in plans.

## 2. How Tests Are Written

Tests are built from three layers:

| Layer | What it is | Examples |
|---|---|---|
| **Actions** | One user or API step. UI steps are methods of page objects in `ui/pages/`; API steps are functions in `actions/` | `enterEmail`, `clickSubmitButton`, `openSettingsPage` |
| **Workflows** | A named sequence of actions | `logIn` = `enterEmail`, `enterPassword`, `clickSubmitButton` |
| **Assertors** | A check with a readable name | `assertProfileSaved`, `assertLoginRejected` |

Rules:

- **A test is a short, readable list** of workflow, action and assertor calls. A reader should understand what it does without opening the layers.
- **UI steps live in page objects.** A page object is a class for one page that holds that page's locators and its actions. It never checks results.
- **Assertions are made only through assertors called from the test.** A test never calls the framework's assertion functions directly (`expect`, `assert`, `assertThat`…). Page objects, actions and workflows never check results.
- **UI tests may check between steps.** A UI test may call an assertor between steps when it checks an important intermediate result, or when it makes a failure easier to diagnose. Use a hard assertor when the next steps make no sense after a failure. Keep these checks few: each one checks a result the scenario depends on, not every screen along the way. The final result is still checked by one assertor call, as before.
- **Assertors are hard or soft, and the name says which.** A hard assertor (`assert…`) stops the test; use it when the next steps make no sense after a failure, such as a status code before the body is read. A soft assertor (`assertSoftly…`) records the failure and lets the test continue; use it for independent checks, so one run shows every wrong value. If the framework has no soft assertions, the assertor collects failures and reports them at the end of the test. This hard-or-soft naming applies only to the smaller assertors inside. The one the test calls always starts with `assert` followed by the result it checks, whatever mix of hard and soft checks it runs inside.
- **A test makes one assertor call per result it checks.** That assertor checks the whole result by calling smaller hard and soft assertors inside it: hard checks first, which stop the test on failure, then soft checks, so one run shows every wrong value. Its name says which result it checks, for example `assertUserListReturnedAsExpected(users)`, and the expected values come from the test or its data.
- **An API response is checked as a whole.** The assertor the test calls checks the status, then compares the whole response with an expected object of the same shape (deep equality). Where the language has types, both are the same typed model. Fields the system generates (ids, tokens, timestamps) are left out of the comparison and checked separately: present, not null, right type.
- **Status codes are exact.** A test expects one specific status code, never a range such as "any 4xx". When the spec doesn't list the status, the check is set aside: what the application returns now is not taken as correct. The Orchestrator puts the observed codes in one question to the Owner, suggesting they check with the developers, and the tests expect the codes the Owner confirms (`failure-handling.md` §2.5).
- **UI tests may use the API around the UI step.** A UI test may call the API to set up data or to read a result. The UI action is always the thing being tested and is checked on screen. An API call never replaces it.
- **Names say what happens** in everyday words.
- **Comments explain why, not what.** A comment explains a workaround or a choice the code can't show. Obvious code gets no comment.
- **No Gherkin or Given/When/Then is required.**

## 3. Project Folders and Names

The project is organized **by layer first, then by business area**. Each layer from §2 (tests, workflows, page objects, actions, assertors) has its own folder, and inside it one folder per business area. Test data, settings and reports have folders of their own.

**The default folder tree is a minimum, and the Owner may change it.** The Automation Engineer starts from the default, which `scripts/scaffold.py` creates: `tests/`, `workflows/`, `ui/pages/`, `actions/` and `assertors/`, each with area folders inside, plus `data/`, `config/` and `reporting/`. The Owner may rename these folders, leave one out, or add others, such as shared helpers or test data factories. A folder added next to the default ones needs no approval. Renaming or leaving out a default folder is an Owner decision, recorded in `project-knowledge/structure.json` so the checks follow it (§6).

Rules:

- **Business areas use plain words**, such as `auth`, `profile` and `settings`.
- **No codes, numbers or abbreviations** in folder or file names (not `t1`, `ath`, `p1`).
- **Files group related functions by what they act on**, such as a page, a screen or an API resource. Every layer groups its files the same way. Don't make one file per function, and don't put a whole area in one file.
- **How a test must run** (in parallel, changes shared data, needs database preparation) **is set by tags or configuration, not by folders.**
- Folder names may follow the language's conventions (for example `src/test/java/...` in Java). The order of layer, then area, stays the same.
- **Existing automation projects** move to this layout only with Owner approval.

## 4. Documentation People Read

This applies to the automation project's `README.md` and `docs/`: documents a person is expected to read. It doesn't apply to test names, code comments or Project Knowledge.

**Style:**
- Short sentences and everyday words, one idea per sentence.
- Active voice: say who does what.
- No filler: no intro lines, apologies or repeated summaries.
- Each term explained the first time it is used.
- Examples before theory.
- No internal IDs, such as decision-row numbers or finding codes.

**Minimum set:**
- **README:** what the project is, how to set it up, how to run it, how to read the results.
- **How it is built:** the layers and the folder tree.
- **How to add a test.**

**Kept current:** before every commit, the README and `docs/` are checked against the change and updated if they describe something that changed. The Automation Engineer does this in the same change as the code, so the review covers it.

## 5. What Every Automation Project Has

Every automation project has these, unless the Owner approved leaving one out:

| Item | What it is for | Described in |
|---|---|---|
| The folders in §3 | The tests, the layers they use, their data and settings | §2, §3 |
| `README.md` and the `docs/` minimum set | Documents people read | §4 |
| `CLAUDE.md` | Short instructions that every Claude Code session in the project loads. It points to other files instead of copying them | `project-knowledge.md` §8 |
| `project-knowledge/`, including `owner-decisions.json`, the standing Owner rules list and the records in §3.11 | The project's memory for the agents | `project-knowledge.md` |
| The project rule check | A script that runs the automated checks in §6 | §6 |

A new project gets `CLAUDE.md` and `project-knowledge/` when it starts, and every other item in its setup. `scripts/scaffold.py` creates the §3 folders, one folder per business area, and the records the scripts read; it never changes what exists. An existing project is brought up to date as `project-knowledge.md` §3.10 describes.

## 6. How These Principles Are Checked

`scripts/structure-check.py` checks the parts that don't depend on the language: layer folders, files inside area folders, names without numbers, the §5 items, and no internal IDs in `README.md` and `docs/`. It reads the project's own settings, and any approved different layout, from `project-knowledge/structure.json`. The project rule check covers the rest, such as assertion words.

| Principle | Check |
|---|---|
| Assertions only from tests | Automated where possible: no assertion calls inside page objects, actions or workflows. The project configuration lists the assertion words for its stack (for example `expect`, `assert`, `assertThat`, `Assert.`) |
| Folders and names | Automated: the layer folders exist; names have no codes or numbers |
| What every project has | Automated: each item in §5 exists, unless the Owner approved leaving it out |
| Documentation minimum set and timing | Automated: the files exist and change with what they describe |
| No internal IDs in documentation | Automated: `README.md` and `docs/` contain none of the ID forms the project uses in its records (decisions, findings, defects, standing rules). The project configuration lists those forms, for example `D-` followed by a number |
| Files grouped by what they act on, the same way in every layer | Review |
| Readable tests, meaningful names, comments that explain why, plain-language docs (short sentences, active voice, no filler, terms explained, examples first) | Review |
