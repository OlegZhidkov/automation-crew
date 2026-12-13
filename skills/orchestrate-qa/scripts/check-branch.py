#!/usr/bin/env python3
"""Branch check (rule 28).

Usage: python3 check-branch.py [project] [--main NAME]

Fails when the work is on main (or master), except in a repository with no
commits yet (the first commit of a new project). Fails when the task branch
wasn't created from the current main. Warns when local main is behind its
remote copy (as last fetched; this script doesn't fetch). Reads only.
"""

import argparse
import sys
from pathlib import Path

sys.dont_write_bytecode = True  # read-only: leave no __pycache__ behind
sys.path.insert(0, str(Path(__file__).resolve().parent))
from _common import finish, git, has_commits, load_company_tools, project_root, report  # noqa: E402


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("project", nargs="?", default=".")
    ap.add_argument("--main", help="name of the base branch (default: base_branch in project-knowledge/company-tools.json, else main, else master)")
    args = ap.parse_args()

    project = project_root(args.project)
    if git(project, "rev-parse", "--git-dir", check=False) is None:
        report("FAIL", f"{project} is not a git repository")
        finish()

    branch = git(project, "branch", "--show-current", check=False) or ""
    if not has_commits(project):
        report("PASS", f"no commits yet: the first commit may be made on {branch or 'main'}")
        finish()

    main_name = args.main
    if not main_name:
        tools, problems = load_company_tools(project)
        if tools and not problems and tools.get("base_branch"):
            main_name = tools["base_branch"]
            if not git(project, "rev-parse", "--verify", "-q", f"refs/heads/{main_name}", check=False):
                report("FAIL", f"no local branch '{main_name}', the base branch in project-knowledge/company-tools.json: "
                       "fetch it or correct the record")
                finish()
    if not main_name:
        for name in ("main", "master"):
            if git(project, "rev-parse", "--verify", "-q", f"refs/heads/{name}", check=False):
                main_name = name
                break
    if not main_name:
        report("FAIL", "no local main or master branch found; pass --main NAME")
        finish()

    if not branch:
        report("FAIL", "HEAD is detached: work must be on its own task branch")
        finish()
    if branch == main_name:
        report("FAIL", f"work is on {main_name}: each task needs its own branch")
        finish()
    report("PASS", f"on task branch {branch}")

    main_head = git(project, "rev-parse", main_name)
    base = git(project, "merge-base", "HEAD", main_name, check=False)
    if base == main_head:
        report("PASS", f"{branch} contains the current {main_name}")
    else:
        report("FAIL", f"{branch} wasn't created from the current {main_name} ({main_name} has commits the branch lacks)")

    upstream = git(project, "rev-parse", "--abbrev-ref", f"{main_name}@{{upstream}}", check=False)
    if upstream:
        behind = git(project, "rev-list", "--count", f"{main_name}..{upstream}", check=False)
        if behind and behind != "0":
            report("WARN", f"local {main_name} is {behind} commit(s) behind {upstream} as last fetched")
    finish()


if __name__ == "__main__":
    main()
