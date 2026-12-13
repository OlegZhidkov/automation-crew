#!/usr/bin/env python3
"""Start check (rules 3, 12, 14, 15, 21, 23, 24).

Usage: python3 start-check.py [project]

Checks that the project has the records the rules need, and lists every rule in
rules.md whose Changed date is later than the last rule check in
project-knowledge/rule-check.json. Reads only; changes nothing.
Exit 0: nothing to do. Exit 1: something needs the Orchestrator's attention.
"""

import json
import re
import subprocess
import sys
from datetime import date
from pathlib import Path

sys.dont_write_bytecode = True  # read-only: leave no __pycache__ behind
sys.path.insert(0, str(Path(__file__).resolve().parent))
from _common import LIST_RECORDS, finish, load_company_tools, load_json_list, project_root, report  # noqa: E402

RULES_MD = Path(__file__).resolve().parent.parent / "references" / "rules.md"
ROW = re.compile(r"^\|\s*(\d+)\s*\|(.*)\|\s*([^|]+?)\s*\|\s*(\d{4}-\d{2}-\d{2})\s*\|\s*$")

# Older decision records that owner-decisions.json replaces (rule 3).
OLD_DECISION_FILES = ("decision-log.md", "owner-approvals.json")

# classified.py came in on this date; entries from then on must be matchable by it.
SIGNATURES_FROM = "2026-12-08"


def read_rules(text=None):
    rules = []
    for line in (RULES_MD.read_text(encoding="utf-8") if text is None else text).splitlines():
        m = ROW.match(line)
        if m:
            text = m.group(2).strip()
            rules.append((int(m.group(1)), text, m.group(4)))
    return sorted(rules)


def rules_at(commit):
    """The rules as they were at a plugin commit, or None when git can't tell (no git, unknown commit)."""
    # Commits from before the plugin moved into plugin/ keep the rules at the old repo path.
    for spec in (f"{commit}:./{RULES_MD.name}", f"{commit}:skills/orchestrate-qa/references/{RULES_MD.name}"):
        try:
            out = subprocess.run(["git", "show", spec], cwd=RULES_MD.parent,
                                 capture_output=True, text=True, timeout=10)
        except (OSError, subprocess.SubprocessError):
            return None
        if out.returncode == 0:
            return read_rules(out.stdout)
    return None


def check_classifications(entries):
    """Warn about entries classified.py can never match (rule 24)."""
    for i, e in enumerate(entries, 1):
        if not isinstance(e, dict) or str(e.get("date", "")) < SIGNATURES_FROM:
            continue
        if not str(e.get("error_signature", "")).strip() or not str(e.get("test", "")).strip():
            report("WARN", f"failure-classifications.json entry {i} ({e.get('date')}, test {e.get('test')!r}) has no "
                   "test or no error_signature, so classified.py can't match it: one entry per test, with the "
                   "signature classified.py --signature prints")


def short(text, n=110):
    return text if len(text) <= n else text[: n - 1] + "…"


def main():
    project = project_root(sys.argv[1] if len(sys.argv) > 1 else ".")
    pk = project / "project-knowledge"
    if not pk.is_dir():
        report("FAIL", f"{pk} is missing: this is not an Automation Crew project yet")
        finish()

    for name, rule in LIST_RECORDS.items():
        entries, err = load_json_list(pk / name)
        if err:
            report("FAIL", f"project-knowledge/{name} {err} ({rule} can't be followed)")
        else:
            report("PASS", f"project-knowledge/{name}")
            if name == "failure-classifications.json":
                check_classifications(entries)
    try:
        runs = json.loads((pk / "test-runs.json").read_text(encoding="utf-8"))["runs"]
        assert isinstance(runs, list) and runs
        report("PASS", f"project-knowledge/test-runs.json ({len(runs)} run(s))")
        for run in runs:
            if not isinstance(run, dict) or not run.get("list"):
                name = run.get("name") if isinstance(run, dict) else None
                report("WARN", f"run {name!r} in test-runs.json has no list command: trace-check.py needs one "
                               f"on every run (rule 33)")
    except FileNotFoundError:
        report("WARN", "project-knowledge/test-runs.json missing: run-tests.py can't run or read the tests (rule 24)")
    except (ValueError, KeyError, TypeError, AssertionError):
        report("WARN", "project-knowledge/test-runs.json has no readable runs list: run-tests.py can't use it (rule 24)")
    tools, problems = load_company_tools(project)
    if problems == ["missing"]:
        report("WARN", "project-knowledge/company-tools.json missing: set up company tools before any MCP call (rule 32)")
    elif problems:
        for problem in problems:
            report("FAIL", f"project-knowledge/company-tools.json: {problem} (rule 32)")
    else:
        report("PASS", "project-knowledge/company-tools.json")
    cases_in_tool = not problems and (tools.get("kinds", {}).get("test_cases") or {}).get("home") == "tool"
    deliverables = pk / "deliverables"
    has_scenarios = deliverables.is_dir() and any("scenario" in f.name for f in deliverables.rglob("*") if f.is_file())
    if has_scenarios and not cases_in_tool and not (pk / "scenarios.csv").is_file():
        report("WARN", "the project has scenario files but no project-knowledge/scenarios.csv: move the approved "
                       "scenarios there and list the automated ones in traceability.json (rule 33)")
    for old in OLD_DECISION_FILES:
        if (pk / old).exists():
            report("WARN", f"project-knowledge/{old} is an older decision record: move the decisions that still apply "
                   "into owner-decisions.json, have the Owner confirm them, then remove it (rule 3)")
    if (pk / "standing-owner-rules.md").is_file():
        report("PASS", "project-knowledge/standing-owner-rules.md")
    else:
        report("FAIL", "project-knowledge/standing-owner-rules.md missing (rule 15 can't be followed)")

    rules = read_rules()
    if not rules:
        report("FAIL", f"no rules found in {RULES_MD}")
        finish()

    last, then = None, None
    try:
        record = json.loads((pk / "rule-check.json").read_text(encoding="utf-8"))
        last = date.fromisoformat(record["last_checked"]).isoformat()
        if record.get("plugin_commit"):
            then = rules_at(str(record["plugin_commit"]))
    except FileNotFoundError:
        report("FAIL", "project-knowledge/rule-check.json missing: every rule must be checked once (rule 21)")
    except (ValueError, KeyError, TypeError) as e:
        report("FAIL", f"project-knowledge/rule-check.json unreadable ({e}): every rule must be checked once (rule 21)")

    # A rule changed after the check: a later Changed date, or (same day) a row that differs
    # from the rules at the plugin commit the check recorded, when git can tell.
    before = set(then or [])
    changed = [r for r in rules if last is None or r[2] > last or (then is not None and r not in before)]
    if last is not None and not changed:
        report("PASS", f"no rule changed since the last rule check ({last})")
    elif last is not None:
        report("FAIL", f"{len(changed)} rule(s) changed since the last rule check ({last}); check each (rule 21):")
    for num, text, changed_on in changed:
        print(f"  rule {num} (changed {changed_on}): {short(text)}")
    finish()


if __name__ == "__main__":
    main()
