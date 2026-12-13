#!/usr/bin/env python3
"""Outbound check (rules 23, 30): what a push would send, and whether it is safe.

Usage: python3 outbound-check.py [project] [--remote NAME] [--list-only]

Lists every commit and file that a push of HEAD to the remote would send: the
commits the remote doesn't have yet (all of them for a new or empty remote).
Fails on run evidence (traces, videos, screenshots in report folders), secret
files (.env, keys, saved sign-in state) and secret-looking text in any added
line of those commits, history included. Matches are shown shortened, never
in full. Reads only.

Owner-approved exceptions live in project-knowledge/outbound-exceptions.json:
  [{"path": "data/users.ts", "check": "assigned-secret", "approval": "D-012"}]
"""

import argparse
import sys
from pathlib import Path

sys.dont_write_bytecode = True  # read-only: leave no __pycache__ behind
sys.path.insert(0, str(Path(__file__).resolve().parent))
from _common import (finish, git, has_commits, load_json_list, path_findings, project_root, report,  # noqa: E402
                     secret_hits)

def outgoing_range(project, remote):
    """Arguments that select the commits the remote lacks, and a description."""
    remotes = (git(project, "remote", check=False) or "").split()
    if remote not in remotes:
        return ["HEAD"], f"remote '{remote}' is not set up: everything is new to it"
    refs = git(project, "for-each-ref", "--format=%(refname)", f"refs/remotes/{remote}/", check=False)
    if not refs:
        return ["HEAD"], f"remote '{remote}' has no branches yet (as last fetched): everything would be sent"
    return ["HEAD", "--not", f"--remotes={remote}"], f"commits that '{remote}' doesn't have (as last fetched)"


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("project", nargs="?", default=".")
    ap.add_argument("--remote", default="origin")
    ap.add_argument("--list-only", action="store_true", help="only list what would be sent")
    args = ap.parse_args()

    project = project_root(args.project)
    if not has_commits(project):
        report("PASS", "no commits: nothing would be sent")
        finish()

    exceptions, err = load_json_list(project / "project-knowledge" / "outbound-exceptions.json")
    if err and err != "missing":
        report("FAIL", f"project-knowledge/outbound-exceptions.json {err}")
    exceptions = exceptions or []

    def excepted(path, check):
        return any(e.get("path") == path and e.get("check") == check and e.get("approval") for e in exceptions)

    sel, why = outgoing_range(project, args.remote)
    commits = (git(project, "rev-list", *sel) or "").split()
    print(f"INFO: {why}: {len(commits)} commit(s)")
    if not commits:
        report("PASS", "nothing new to send")
        finish()

    files = sorted(set(filter(None, (git(
        project, "log", "--name-only", "--format=", "--diff-filter=d", "--diff-merges=first-parent", *sel) or "").splitlines())))
    print(f"INFO: {len(files)} file(s) would be sent:")
    for f in files:
        print(f"  {f}")
    if args.list_only:
        finish()

    for f in files:
        found = path_findings(f)
        if found and not excepted(f, found[1]):
            report(found[0], f"{f}: {found[2]}")

    log = git(project, "log", "-p", "-U0", "--no-color", "--no-ext-diff", "--diff-merges=first-parent",
              "--format=%x00%h", *sel) or ""
    commit, path, hits = "?", "?", 0
    for line in log.splitlines():
        if line.startswith("\0"):
            commit = line[1:]
        elif line.startswith("+++ "):
            path = line[6:] if line.startswith("+++ b/") else line[4:]
        elif line.startswith("+") and not line.startswith("+++"):
            for level, check, short in secret_hits(line):
                if excepted(path, check):
                    continue
                report(level, f"{path} (commit {commit}): {check}: {short}")
                hits += 1
    if hits == 0:
        report("PASS", "no secret-looking text in the commits that would be sent")
    finish()


if __name__ == "__main__":
    main()
