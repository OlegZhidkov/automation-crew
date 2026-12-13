#!/usr/bin/env python3
"""Run and collect (rules 24, 5).

Usage:
  python3 run-tests.py [project] [--run NAME] [--collect-only] [--json] [--timeout MIN]

Runs one test run named in project-knowledge/test-runs.json, then reads its
results file. For each failed test it prints the full title, the error, the
evidence files and the error signature, and says whether the same failure was
already classified in this task (the same check as classified.py).

test-runs.json:
  { "runs": [ { "name": "normal", "command": "npm test",
                "results": "reports/junit.xml", "format": "junit" } ] }
format is "junit" (JUnit XML, written by most test runners) or
"playwright-json" (Playwright's JSON reporter). The first run is the default.

--collect-only reads the last results without running anything; it writes
nothing and is safe for read-only roles. A run writes what the project's own
command writes, and adds one line to the run history (.verityqa/run-history.jsonl:
each test's result and error signature, the commit and branch), which
failure-context.py reads. The history must be git-ignored; the last 50 runs are kept.
Exit 0: every test passed. Exit 1: failures, flaky tests or a problem.
"""

import argparse
import json
import os
import signal
import subprocess
import sys
import time
import xml.etree.ElementTree as ET
from pathlib import Path

sys.dont_write_bytecode = True  # read-only roles use --collect-only: leave no __pycache__ behind
sys.path.insert(0, str(Path(__file__).resolve().parent))
from _common import (FORMATS, HISTORY, HISTORY_RUNS, READERS, git, load_history, load_json_list,  # noqa: E402
                     project_root)
from classified import ambiguous, signature, title_match  # noqa: E402



def load_config(project, name):
    path = project / "project-knowledge" / "test-runs.json"
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        runs = data["runs"]
        assert isinstance(runs, list) and runs
    except FileNotFoundError:
        return None, f"{path.relative_to(project)} is missing: list the project's test runs there (see the script's help)"
    except (ValueError, KeyError, TypeError, AssertionError) as e:
        return None, f"{path.relative_to(project)} unreadable ({e or 'no runs'})"
    run = runs[0] if name is None else next((r for r in runs if r.get("name") == name), None)
    if run is None:
        return None, f"no run named {name!r} in test-runs.json (have: {', '.join(str(r.get('name')) for r in runs)})"
    for key in ("name", "command", "results", "format"):
        if not isinstance(run.get(key), str) or not run[key]:
            return None, f"run {run.get('name')!r} in test-runs.json has no {key}"
    if run["format"] not in FORMATS:
        return None, f"run {run['name']!r}: format must be one of {', '.join(FORMATS)}"
    return run, None




# ---------------------------------------------------------------- main

def classify(project, failures, titles):
    entries, err = load_json_list(project / "project-knowledge" / "failure-classifications.json")
    branch = git(project, "branch", "--show-current", check=False) or ""
    entries = [e for e in (entries or []) if isinstance(e, dict)]
    for f in failures:
        f["signature"] = signature(f["error"])
        if err:
            f["classified"] = None
            continue
        sig_same = [e for e in entries if e.get("error_signature") == f["signature"]]
        same = [e for e in sig_same if title_match(e.get("test", ""), f["title"], titles)]
        f["ambiguous"] = [(e.get("test"), n) for e in sig_same if e.get("branch") == branch
                          for n in [ambiguous(e.get("test", ""), f["title"], titles)] if n]
        here = [e for e in same if e.get("branch") == branch]
        f["classified"] = here[-1] if here else None
        f["classified_elsewhere"] = [e.get("branch") for e in same if e.get("branch") != branch]
    return branch, err


def record_history(project, name, branch, tests):
    """Add this run to the run history. Returns a warning text, or None."""
    if git(project, "check-ignore", "-q", HISTORY, check=False) is None:
        return (f"{HISTORY} is not git-ignored, so this run wasn't added to the run history: "
                "add .verityqa/ to .gitignore (rule 30)")
    dirty = bool(git(project, "status", "--porcelain", "--untracked-files=no", check=False))
    entry = {
        "run": time.strftime("%Y-%m-%dT%H:%M:%S"), "name": name, "branch": branch,
        "commit": git(project, "rev-parse", "HEAD", check=False), "uncommitted_changes": dirty,
        "tests": {t["title"]: ([t["status"], signature(t["error"])] if t["status"] in ("failed", "expected-fail")
                               else [t["status"]]) for t in tests},
    }
    runs = load_history(project)[-(HISTORY_RUNS - 1):] + [entry]
    path = project / HISTORY
    try:
        path.parent.mkdir(exist_ok=True)
        tmp = path.with_suffix(".tmp")
        tmp.write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in runs), encoding="utf-8")
        tmp.replace(path)
    except OSError as e:
        return f"couldn't write {HISTORY} ({e})"
    return None


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("project", nargs="?", default=".")
    ap.add_argument("--run", help="run name from test-runs.json (default: the first)")
    ap.add_argument("--collect-only", action="store_true", help="read the last results only; run nothing")
    ap.add_argument("--json", action="store_true", help="print one JSON object instead of lines")
    ap.add_argument("--timeout", type=float, help="stop the run after this many minutes")
    args = ap.parse_args()

    project = project_root(args.project)
    out = {"project": str(project), "problems": []}
    run, err = load_config(project, args.run)
    if err:
        out["problems"].append(err)
        return emit(out, args.json)
    out["run"] = run["name"]
    results = (project / run["results"]).resolve()

    if not args.collect_only:
        started = time.time()
        # Own process group, so a timeout stops the test runner too, not only the shell.
        proc = subprocess.Popen(run["command"], shell=True, cwd=project, stdout=subprocess.PIPE,
                                stderr=subprocess.STDOUT, text=True, errors="replace", start_new_session=True)
        try:
            output, _ = proc.communicate(timeout=args.timeout * 60 if args.timeout else None)
            out["exit_code"] = proc.returncode
        except subprocess.TimeoutExpired:
            os.killpg(proc.pid, signal.SIGTERM)
            try:
                output, _ = proc.communicate(timeout=10)
            except subprocess.TimeoutExpired:
                os.killpg(proc.pid, signal.SIGKILL)
                output, _ = proc.communicate()
            out["exit_code"] = None
            out["problems"].append(f"the run took longer than {args.timeout:g} minutes and was stopped")
        out["seconds"] = round(time.time() - started)
        if not results.is_file() or results.stat().st_mtime < started - 1:
            out["problems"].append(f"{run['results']} was not written by this run, so its results can't be read")
            out["output_tail"] = output.splitlines()[-30:]
            return emit(out, args.json)

    if not results.is_file():
        out["problems"].append(f"{run['results']} is missing: nothing to collect")
        return emit(out, args.json)
    out["results"] = run["results"]
    out["results_written"] = time.strftime("%Y-%m-%d %H:%M", time.localtime(results.stat().st_mtime))
    try:
        tests = READERS[run["format"]](results.read_text(encoding="utf-8"))
    except (ET.ParseError, ValueError, KeyError, TypeError, AttributeError, UnicodeDecodeError) as e:
        out["problems"].append(f"{run['results']} can't be read as {run['format']} ({e})")
        return emit(out, args.json)

    counts = {s: sum(t["status"] == s for t in tests) for s in ("passed", "failed", "flaky", "skipped", "expected-fail")}
    out["counts"] = {"total": len(tests), **counts}
    out["failures"] = [t for t in tests if t["status"] == "failed"]
    out["expected_failures"] = [{k: t[k] for k in ("title", "error", "evidence")}
                                for t in tests if t["status"] == "expected-fail"]
    out["flaky"] = [t["title"] for t in tests if t["status"] == "flaky"]
    out["branch"], cls_err = classify(project, out["failures"], [t["title"] for t in tests])
    if not args.collect_only and tests:
        note = record_history(project, run["name"], out["branch"], tests)
        if note:
            out["notes"] = [note]
    if cls_err:
        out["problems"].append(f"project-knowledge/failure-classifications.json {cls_err}: classifications not checked")
    if not tests:
        out["problems"].append("the results hold no tests")
    if out.get("exit_code") not in (None, 0) and not out["failures"] and not out["flaky"]:
        out["problems"].append(f"the command exited {out['exit_code']} though no test failed; "
                               "its last output lines may say why")
        out["output_tail"] = output.splitlines()[-30:]
    return emit(out, args.json)


def emit(out, as_json):
    bad = bool(out["problems"] or out.get("failures") or out.get("flaky"))
    if as_json:
        print(json.dumps(out, indent=2, default=str))
        sys.exit(1 if bad else 0)
    if "exit_code" in out:
        print(f"RUN: {out['run']}: exit {out['exit_code']} after {out.get('seconds')}s")
    if "counts" in out:
        c = out["counts"]
        print(f"INFO: {out['results']} ({out['results_written']}): {c['total']} tests: {c['passed']} passed, "
              f"{c['failed']} failed, {c['flaky']} flaky, {c['skipped']} skipped"
              + (f", {c['expected-fail']} expected to fail" if c["expected-fail"] else ""))
    for p in out["problems"]:
        print(f"FAIL: {p}")
    for n in out.get("notes", []):
        print(f"WARN: {n}")
    for line in out.get("output_tail", []):
        print(f"  | {line}")
    for t in out.get("expected_failures", []):
        print(f"INFO: marked to fail, and failed: {t['title']}")
        first = next((ln.strip() for ln in t["error"].splitlines() if ln.strip()), "(no error text in the results)")
        print(f"  error: {first[:200]}")
        for ev in t["evidence"]:
            print(f"  evidence: {ev}")
    if out.get("expected_failures"):
        print("INFO: whether each failed the recorded way is not checked here: see the project's own check")
    for t in out.get("flaky", []):
        print(f"WARN: flaky (failed, then passed on retry): {t}")
    for f in out.get("failures", []):
        print(f"FAIL: {f['title']}")
        first = next((ln.strip() for ln in f["error"].splitlines() if ln.strip()), "(no error text)")
        print(f"  error: {first[:200]}")
        for ev in f["evidence"]:
            print(f"  evidence: {ev}")
        print(f"  signature: {json.dumps(f['signature'], ensure_ascii=False)}")
        c = f.get("classified")
        if c:
            print(f"  CLASSIFIED in this task ({out['branch']}): {c.get('category')} ({c.get('date')}; "
                  f"assessment {c.get('assessment')})")
        else:
            elsewhere = f.get("classified_elsewhere") or []
            note = f" (same failure classified on {', '.join(map(str, elsewhere))})" if elsewhere else ""
            print(f"  NOT CLASSIFIED in this task{note}: ask the Failure Analyzer")
            for t, n in f.get("ambiguous") or []:
                print(f"  INFO: entry {t!r} has this error, but {n} tests have that name: record the full title above")
    if not bad:
        n = len(out.get("expected_failures", []))
        print(f"PASS: every other test passed ({n} marked to fail, listed above)" if n else "PASS: every test passed")
    sys.exit(1 if bad else 0)


if __name__ == "__main__":
    main()
