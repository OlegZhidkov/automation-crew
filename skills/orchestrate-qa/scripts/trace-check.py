#!/usr/bin/env python3
"""Traceability check (rule 33).

Usage: python3 trace-check.py [project] [--cases FILE]

Checks the approved scenarios against traceability.json, the list of the
automated ones, and against the tests that exist.

Where the scenarios come from:
  - project-knowledge/scenarios.csv, when test cases live in the project.
    Header: ID,Area,Title,Status,Description,Preconditions,Data,Priority,Note,Step,Action,Expected result
    One row per step. A row with an ID starts a scenario and holds step 1;
    each following row of it leaves the first nine columns empty.
  - --cases FILE, when company-tools.json puts test cases in a company tool:
    a JSON list of {"id", "title", "status"} that the Orchestrator read from
    the tool into a temporary file outside the project.
Status is active, set-aside or deferred. traceability.json maps each
automated ID to "automated".

The tests come from each run's "list" command in test-runs.json, which prints
the run's tests in the run's format without running them, e.g.
  "list": "npx playwright test --list --reporter=json"
A test belongs to scenario X when its own title is "X: <X's title>".

Reads only and writes nothing itself; the list commands are the project's own. Exit 0: all pass. Exit 1: something to fix.
"""

import argparse
import csv
import json
import re
import subprocess
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

sys.dont_write_bytecode = True  # read-only: leave no __pycache__ behind
sys.path.insert(0, str(Path(__file__).resolve().parent))
from _common import FORMATS, READERS, SEP, finish, load_company_tools, project_root, report  # noqa: E402

HEADER = ["ID", "Area", "Title", "Status", "Description", "Preconditions", "Data", "Priority", "Note",
          "Step", "Action", "Expected result"]
OWN = 9  # the scenario's own columns, before Step
STATUSES = ("active", "set-aside", "deferred")
LIST_TIMEOUT = 300  # seconds for one run's list command
PROJECT_PART = re.compile(r"^\[[^\]]*\]" + re.escape(SEP))  # Playwright's "[chromium] › " in front of a title


def check_id(scenario_id, seen):
    if ":" in scenario_id:
        return f"ID {scenario_id!r} has a ':'"
    if scenario_id in seen:
        return f"ID {scenario_id!r} is used twice"
    return None


def read_scenarios(path):
    """Scenarios by ID ({"title", "status"}) from scenarios.csv, and problems."""
    try:
        with open(path, encoding="utf-8-sig", newline="") as f:
            rows = list(csv.reader(f))
    except FileNotFoundError:
        return {}, [f"scenarios.csv is missing: save the approved scenarios there"]
    except (UnicodeDecodeError, csv.Error) as e:
        return {}, [f"scenarios.csv can't be read ({e})"]
    if not rows or [c.strip() for c in rows[0]] != HEADER:
        return {}, [f"scenarios.csv row 1: the header must be exactly {','.join(HEADER)}"]
    scenarios, problems, full_step = {}, [], {}
    current, last_step = None, 0
    for n, row in enumerate(rows[1:], start=2):
        if not any(c.strip() for c in row):
            continue
        where = f"scenarios.csv row {n}"
        if len(row) != len(HEADER):
            problems.append(f"{where}: has {len(row)} cells, not {len(HEADER)}")
            continue
        cells = [c.strip() for c in row]
        step, action, expected = cells[OWN:]
        if cells[0]:
            current, last_step = cells[0], 0
            problem = check_id(current, scenarios)
            if problem:
                problems.append(f"{where}: {problem}")
            if not cells[2]:
                problems.append(f"{where}: {current} has no Title")
            if cells[3] not in STATUSES:
                problems.append(f"{where}: status {cells[3]!r} is not one of {', '.join(STATUSES)}")
            scenarios.setdefault(current, {"title": cells[2], "status": cells[3], "row": n})
            full_step.setdefault(current, False)
            if not (step or action or expected):
                continue
        elif current is None:
            problems.append(f"{where}: the first scenario row needs an ID")
            continue
        elif any(cells[1:OWN]):
            problems.append(f"{where}: a step row of {current} leaves the first nine columns empty")
        if step != str(last_step + 1):
            problems.append(f"{where}: {current} step {step or '(empty)'} should be {last_step + 1}")
        last_step = int(step) if step.isdigit() else last_step + 1
        if action and expected:
            full_step[current] = True
    for sid, s in scenarios.items():
        if s["status"] == "active" and not full_step.get(sid):
            problems.append(f"scenarios.csv row {s['row']}: active scenario {sid} has no step with both an Action and an Expected result")
    return scenarios, problems


def read_cases(path, project):
    """Scenarios by ID from the cases file read from a company tool, and problems."""
    path = Path(path).resolve()
    if path == project or project in path.parents:
        return {}, [f"the cases file {path} is inside the project: keep it outside the project, since it is a one-time read and not a record"]
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        assert isinstance(data, list)
    except FileNotFoundError:
        return {}, [f"the cases file {path} is missing"]
    except (ValueError, AssertionError):
        return {}, [f"the cases file {path} must be a JSON list of {{\"id\", \"title\", \"status\"}}"]
    scenarios, problems = {}, []
    for i, case in enumerate(data):
        where = f"cases file item {i + 1}"
        if not isinstance(case, dict) or not isinstance(case.get("id"), str) or not case["id"].strip():
            problems.append(f"{where}: needs an id")
            continue
        cid = case["id"].strip()
        problem = check_id(cid, scenarios)
        title, status = case.get("title"), case.get("status")
        if problem:
            problems.append(f"{where}: {problem}")
        if not isinstance(title, str) or not title.strip():
            problems.append(f"{where}: {cid} has no title")
        if status not in STATUSES:
            problems.append(f"{where}: {cid} status {status!r} is not one of {', '.join(STATUSES)}")
        scenarios.setdefault(cid, {"title": title.strip() if isinstance(title, str) else "", "status": status})
    return scenarios, problems


def read_traceability(path, ids):
    """The automated IDs from traceability.json, and problems."""
    try:
        data = json.loads(Path(path).read_text(encoding="utf-8"))
        assert isinstance(data, dict)
    except FileNotFoundError:
        return set(), ["traceability.json is missing: list the automated scenarios there ({} when none are)"]
    except (ValueError, AssertionError):
        return set(), ['traceability.json must be one JSON object: {"<ID>": "automated"}']
    problems = []
    for key, value in data.items():
        if key not in ids:
            problems.append(f"traceability.json: {key!r} is not a scenario ID")
        if value != "automated":
            problems.append(f'traceability.json: {key!r} has {value!r}; the only value is "automated"')
    return {k for k, v in data.items() if k in ids and v == "automated"}, problems


def last_lines(text, n=8):
    lines = [ln for ln in (text or "").strip().splitlines() if ln.strip()]
    return " | ".join(lines[-n:]) or "(no output)"


def list_tests(project):
    """The full titles of the tests that every run's list command prints, each once, and problems."""
    path = project / "project-knowledge" / "test-runs.json"
    try:
        runs = json.loads(path.read_text(encoding="utf-8"))["runs"]
        assert isinstance(runs, list)
    except FileNotFoundError:
        report("WARN", "project-knowledge/test-runs.json is missing: checking with zero tests")
        return [], []
    except (ValueError, KeyError, TypeError, AssertionError):
        return [], ["project-knowledge/test-runs.json has no readable runs list"]
    titles, problems = {}, []
    for run in runs:
        name = run.get("name") if isinstance(run, dict) else None
        if not isinstance(run, dict) or not isinstance(run.get("list"), str) or not run["list"].strip():
            problems.append(f"run {name!r} in test-runs.json has no list command: add one that prints its tests "
                            f"without running them, in the run's format")
            continue
        if run.get("format") not in FORMATS:
            problems.append(f"run {name!r}: format must be one of {', '.join(FORMATS)}")
            continue
        try:
            done = subprocess.run(run["list"], shell=True, cwd=project, capture_output=True, text=True,
                                  timeout=LIST_TIMEOUT)
        except subprocess.TimeoutExpired:
            problems.append(f"run {name!r}: its list command took over {LIST_TIMEOUT} s")
            continue
        try:
            tests = READERS[run["format"]](done.stdout)
        except (ET.ParseError, ValueError, KeyError, TypeError, AttributeError) as e:
            if done.returncode != 0:
                problems.append(f"run {name!r}: its list command failed (exit {done.returncode}): "
                                f"{last_lines(done.stdout + chr(10) + done.stderr)}")
            else:
                problems.append(f"run {name!r}: its list command's output can't be read as {run['format']} ({e}); "
                                f"the command must print only the list (for example npx instead of npm, or npm --silent)")
            continue
        errors = [t["error"] for t in tests if t["title"] == "(outside any test)"]  # e.g. a spec file that doesn't load
        if errors or done.returncode != 0:
            detail = " | ".join(e.strip() for e in errors) or last_lines(done.stderr or done.stdout)
            problems.append(f"run {name!r}: its list command failed (exit {done.returncode}): {detail}")
            continue
        for t in tests:
            titles.setdefault(PROJECT_PART.sub("", t["title"]), None)
    return list(titles), problems


def own_title(title):
    """The test's own title: the last part, without the file and describe parts."""
    return title.split(SEP)[-1]


def match(scenarios, automated, titles):
    """Report each automated scenario's test, and every test that belongs to none."""
    found = {sid: [] for sid in automated}
    for title in titles:
        sid, colon, rest = own_title(title).partition(":")
        sid = sid.strip()
        if colon and sid in found:
            found[sid].append((title, rest.strip()))
        else:
            report("FAIL", f"test {title!r} matches no automated scenario: its title must start with an automated "
                           f"scenario's ID and a ':'")
    good = 0
    for sid, tests in found.items():
        s = scenarios[sid]
        problem = False
        if s["status"] != "active":
            report("FAIL", f"{sid}: marked automated, but its status is {s['status']}")
            problem = True
        if not tests:
            report("FAIL", f"{sid}: marked automated, but has no test")
            continue
        if len(tests) > 1:
            report("FAIL", f"{sid}: has {len(tests)} tests, and must have one: {'; '.join(t for t, _ in tests)}")
            continue
        title, rest = tests[0]
        if rest != s["title"]:
            report("FAIL", f"{sid}: the test title {rest!r} differs from the scenario title {s['title']!r}")
            problem = True
        good += not problem
    return good


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("project", nargs="?", default=".")
    ap.add_argument("--cases", help="cases file read from the company tool (tool home only)")
    args = ap.parse_args()
    project = project_root(args.project)
    pk = project / "project-knowledge"

    record, problems = load_company_tools(project)
    tool_home = bool(record) and not problems and \
        (record.get("kinds", {}).get("test_cases") or {}).get("home") == "tool"
    if tool_home and not args.cases:
        report("FAIL", "test cases live in a company tool (company-tools.json): read the case list into a temporary "
                       "file outside the project and pass it with --cases")
        finish()
    if not tool_home and args.cases:
        report("FAIL", "--cases is only for test cases that live in a company tool; this project keeps them in scenarios.csv")
        finish()
    scenarios, problems = read_cases(args.cases, project) if tool_home else read_scenarios(pk / "scenarios.csv")
    automated, more = read_traceability(pk / "traceability.json", set(scenarios))
    for p in problems + more:
        report("FAIL", p)
    if not problems:
        report("PASS", f"{'cases file' if tool_home else 'scenarios.csv'}: {len(scenarios)} scenario(s)")
    if not scenarios and problems:
        finish()

    titles, problems = list_tests(project)
    for p in problems:
        report("FAIL", p)
    if problems:
        report("INFO", "tests not matched to scenarios: fix the list command(s) above first")
        good = None
    else:
        good = match(scenarios, automated, titles)
    if good == len(automated):
        report("PASS", f"{len(automated)} automated scenario(s), each with one matching test ({len(titles)} test(s) listed)")

    waiting = [sid for sid, s in scenarios.items() if s["status"] == "active" and sid not in automated]
    if waiting:
        report("INFO", f"{len(waiting)} active scenario(s) not automated yet: {', '.join(waiting)}")
    finish()


if __name__ == "__main__":
    main()
