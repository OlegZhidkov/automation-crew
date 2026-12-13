#!/usr/bin/env python3
"""Failure context (rule 24): what changed, and how this test ran before.

Usage: python3 failure-context.py [project] --test TITLE [--file PATH ...] [--commits N]

For one failing test, prints:
  - recent changes: the last N commits (default 10) that touched the test's
    file and the project files it imports, and those files' uncommitted changes;
  - earlier runs: this test's results in the run history run-tests.py keeps
    (.verityqa/run-history.jsonl), newest first, and whether it both passed and
    failed on the same commit with no uncommitted changes (a sign it is intermittent);
  - earlier classifications: every entry for this test in
    project-knowledge/failure-classifications.json, on any branch.
TITLE is the test's full title as run-tests.py prints it. The test file is
found in the title, or given with --file. Imports are followed for relative
JavaScript/TypeScript imports and Python modules in the project; it is a
first pass, not a full dependency graph.
Reads only. Exit 0 always, except when the project can't be read.
"""

import argparse
import re
import sys
from pathlib import Path

sys.dont_write_bytecode = True  # read-only: leave no __pycache__ behind
sys.path.insert(0, str(Path(__file__).resolve().parent))
from _common import HISTORY, git, load_history, load_json_list, project_root  # noqa: E402
from classified import title_match  # noqa: E402

SEP = " › "
JS_EXT = (".ts", ".tsx", ".js", ".jsx", ".mjs", ".cjs", ".mts", ".cts")
JS_IMPORT = re.compile(r"""(?:\bfrom\s*|\bimport\s*\(?\s*|\brequire\s*\(\s*)['"](\.{1,2}/[^'"]+)['"]""")
PY_IMPORT = re.compile(r"^\s*(?:from\s+([\w.]+)\s+import|import\s+([\w.]+))", re.M)
MAX_FILES = 60


def test_files(project, title, given):
    if given:
        return [f for f in given if (project / f).is_file()]
    found = []
    for part in title.split(SEP):
        part = re.sub(r"^\[[^\]]*\]\s*", "", part.strip())  # Playwright project name
        if part and (project / part).is_file():
            found.append(part)
        else:  # JUnit classname such as tests.profile.test_save
            for cand in (part.replace(".", "/") + ".py", part.replace(".", "/") + ".java"):
                if re.fullmatch(r"[\w.]+", part) and (project / cand).is_file():
                    found.append(cand)
    return list(dict.fromkeys(found))


def resolve_js(project, src, spec):
    base = (project / src).parent / spec
    for cand in [base] + [base.with_name(base.name + e) for e in JS_EXT] + [base / ("index" + e) for e in JS_EXT]:
        if cand.is_file():
            try:
                return cand.resolve().relative_to(project).as_posix()
            except ValueError:
                return None
    return None


def resolve_py(project, src, module):
    path = module.replace(".", "/")
    for root in (project, (project / src).parent):
        for cand in (root / (path + ".py"), root / path / "__init__.py"):
            if cand.is_file():
                try:
                    return cand.resolve().relative_to(project).as_posix()
                except ValueError:
                    return None
    return None


def related(project, start):
    """The start files and the project files they import, directly or through others."""
    seen, queue = [], list(start)
    while queue and len(seen) < MAX_FILES:
        f = queue.pop(0)
        if f in seen:
            continue
        seen.append(f)
        try:
            text = (project / f).read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue
        if f.endswith(JS_EXT):
            deps = [resolve_js(project, f, m) for m in JS_IMPORT.findall(text)]
        elif f.endswith(".py"):
            deps = [resolve_py(project, f, a or b) for a, b in PY_IMPORT.findall(text)]
        else:
            deps = []
        queue += [d for d in deps if d and d not in seen]
    return seen


def changes(project, files, n):
    print("\nRecent changes to these files:")
    log = git(project, "log", f"-n{n}", "--date=short", "--format=%x01%h %ad %s", "--name-only", "--", *files,
              check=False) or ""
    shown = 0
    for block in log.split("\x01"):
        lines = [ln for ln in block.strip().splitlines() if ln.strip()]
        if not lines:
            continue
        touched = [ln for ln in lines[1:] if ln in files]
        print(f"  {lines[0]}")
        print(f"    {', '.join(touched[:6])}{' …' if len(touched) > 6 else ''}")
        shown += 1
    if not shown:
        print("  (no commits touch these files)")
    status = git(project, "status", "--porcelain", "--", *files, check=False) or ""
    for line in status.splitlines():
        print(f"  uncommitted: {line}")


def earlier_runs(project, title):
    runs = [r for r in load_history(project) if title in r["tests"]]
    print("\nEarlier runs (newest first):")
    if not (project / HISTORY).is_file():
        print(f"  (no run history yet: {HISTORY} is written by run-tests.py runs)")
        return
    if not runs:
        print("  (this test is in no recorded run)")
        return
    for r in reversed(runs[-15:]):
        status, *sig = r["tests"][title]
        commit = (r.get("commit") or "?")[:9] + ("+changes" if r.get("uncommitted_changes") else "")
        print(f"  {r.get('run')} {r.get('name')} {r.get('branch')} {commit}: {status}"
              + (f"  signature: {sig[0][:120]}" if sig else ""))
    statuses = [r["tests"][title][0] for r in runs]
    sigs = {r["tests"][title][1] for r in runs if len(r["tests"][title]) > 1 and r["tests"][title][0] == "failed"}
    print(f"  {len(runs)} run(s): " + ", ".join(f"{statuses.count(s)} {s}" for s in ("passed", "failed", "flaky", "expected-fail", "skipped") if s in statuses)
          + (f"; {len(sigs)} different error signatures" if len(sigs) > 1 else ""))
    by_commit = {}
    for r in runs:
        if r.get("commit") and not r.get("uncommitted_changes"):
            by_commit.setdefault(r["commit"], set()).add(r["tests"][title][0])
    mixed = [c for c, s in by_commit.items() if "passed" in s and "failed" in s]
    if mixed or "flaky" in statuses:
        why = f"passed and failed on the same commit ({', '.join(c[:9] for c in mixed)})" if mixed \
            else "it failed, then passed on retry"
        print(f"WARN: possibly intermittent: {why}")


def classifications(project, title):
    entries, err = load_json_list(project / "project-knowledge" / "failure-classifications.json")
    print("\nEarlier classifications:")
    if err:
        print(f"  (project-knowledge/failure-classifications.json {err})")
        return
    history = load_history(project)
    titles = list(history[-1]["tests"]) if history and title in history[-1]["tests"] else None
    mine = [e for e in entries if isinstance(e, dict) and title_match(e.get("test", ""), title, titles)]
    if not mine:
        print("  (none for this test)")
    for e in mine:
        if e.get("test") != title:
            print(f"  entry title: {e.get('test')}")
        print(f"  {e.get('date')} {e.get('branch')}: {e.get('category')} (analyzer: {e.get('analyzer_category')}, "
              f"{e.get('confidence')}; assessment {e.get('assessment')})")
        print(f"    signature: {str(e.get('error_signature'))[:120]}")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("project", nargs="?", default=".")
    ap.add_argument("--test", required=True, help="the test's full title as run-tests.py prints it")
    ap.add_argument("--file", nargs="+", help="the test's file, when the title doesn't hold it")
    ap.add_argument("--commits", type=int, default=10, help="how many commits to show (default 10)")
    args = ap.parse_args()

    project = project_root(args.project).resolve()
    if git(project, "rev-parse", "--git-dir", check=False) is None:
        print(f"FAIL: {project} is not a git repository")
        sys.exit(1)
    print(f"TEST: {args.test}")
    start = test_files(project, args.test, args.file)
    if start:
        files = related(project, start)
        print(f"INFO: test file {', '.join(start)}; {len(files) - len(start)} project file(s) it imports")
        changes(project, files, args.commits)
    else:
        print("WARN: the test's file isn't in its title: give it with --file to see recent changes")
    earlier_runs(project, args.test)
    classifications(project, args.test)


if __name__ == "__main__":
    main()
