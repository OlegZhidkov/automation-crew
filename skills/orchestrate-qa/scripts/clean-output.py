#!/usr/bin/env python3
"""Run-output cleanup (rule 30).

Usage: python3 clean-output.py [project] [--delete]

Finds the folders that test runs write: run-output folders by their usual
names (test-results, playwright-report, allure-results and the like) and the
folder of each results file in project-knowledge/test-runs.json. A folder is
only ever taken when git ignores it and it holds no tracked file; anything
else is reported and left alone.
Without --delete it lists them and changes nothing. With --delete it removes
them. Run it once the task's failures are classified and their assessments
saved, since the Failure Analyzer reads that evidence. Orchestrator only.
Exit 0: nothing left alone. Exit 1: a run-output folder isn't git-ignored.
"""

import argparse
import json
import os
import shutil
import sys
from pathlib import Path

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
from _common import EVIDENCE_DIRS, finish, git, layout, project_root, report  # noqa: E402

SKIP = {".git", "node_modules", "project-knowledge", ".venv", "venv"}


def candidates(project):
    found = set()
    for root, dirs, _ in os.walk(project):
        dirs[:] = [d for d in dirs if d not in SKIP]
        for d in list(dirs):
            if d in EVIDENCE_DIRS:
                found.add(Path(root) / d)
                dirs.remove(d)
    layers, _, _, _ = layout(project)
    keep = {project.resolve()} | {(project / x).resolve() for x in layers}
    try:
        runs = json.loads((project / "project-knowledge" / "test-runs.json").read_text(encoding="utf-8"))["runs"]
    except (OSError, ValueError, KeyError, TypeError):
        runs = []
    for run in runs if isinstance(runs, list) else []:
        results = run.get("results") if isinstance(run, dict) else None
        if isinstance(results, str) and results:
            folder = (project / results).resolve().parent
            if folder not in keep and folder.is_relative_to(project.resolve()) and folder.is_dir():
                found.add(folder)
    # Drop folders inside another one already taken.
    found = sorted(found, key=lambda p: len(p.parts))
    top = []
    for f in found:
        if not any(f.is_relative_to(t) for t in top):
            top.append(f)
    return top


def size(folder):
    total, count = 0, 0
    for root, _, names in os.walk(folder):
        for n in names:
            try:
                total += (Path(root) / n).stat().st_size
                count += 1
            except OSError:
                pass
    return count, total


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("project", nargs="?", default=".")
    ap.add_argument("--delete", action="store_true", help="remove the folders; without it nothing changes")
    args = ap.parse_args()
    project = project_root(args.project).resolve()

    taken = 0
    for folder in candidates(project):
        rel = folder.relative_to(project).as_posix()
        if git(project, "ls-files", "--", rel, check=False):
            report("WARN", f"{rel}/ holds files git tracks: left alone; check why run output is committed (rule 30)")
            continue
        if git(project, "check-ignore", "-q", rel + "/", check=False) is None:
            report("FAIL", f"{rel}/ holds run output but git doesn't ignore it: left alone; git-ignore it (rule 30)")
            continue
        count, total = size(folder)
        what = f"{rel}/ ({count} files, {total / 1_000_000:.1f} MB)"
        if args.delete:
            shutil.rmtree(folder)
            print(f"DELETED: {what}")
        else:
            print(f"WOULD DELETE: {what}")
        taken += 1
    if not taken:
        print("INFO: no run output to clean up")
    elif not args.delete:
        print("INFO: nothing changed; run with --delete to remove these")
    finish()


if __name__ == "__main__":
    main()
