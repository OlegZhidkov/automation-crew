#!/usr/bin/env python3
"""Push gate (rule 23): a PreToolUse hook on Bash.

Blocks `git push` (and git-push, git send-pack, aliases that push) and `git remote add` /
`git remote set-url`, wherever they run in the command (later lines, nested shells, $( ),
backticks, behind wrappers), in an Automation Crew
project (a git repo with a project-knowledge/ folder) unless
project-knowledge/security-deep-passes.json has an entry for the current HEAD
commit with outcome "passed". A push must also pass outbound-check.py.
Commands anywhere else are let through untouched.
Exit 0 lets the command run; exit 2 blocks it and tells the agent why.
"""

import json
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.dont_write_bytecode = True  # read-only: leave no __pycache__ behind
sys.path.insert(0, str(ROOT / "skills" / "orchestrate-qa" / "scripts"))
from _common import (TooDeep, PUSH_NAMES, git, git_args, has_commits, is_push, load_json_list,  # noqa: E402
                     name_of, runs, automation_crew_project)

OUTBOUND = ROOT / "skills" / "orchestrate-qa" / "scripts" / "outbound-check.py"
MENTIONS_GIT = re.compile(r"(?i)git")  # a quick first look: every command the gate reads names git


def block(message):
    print(f"Automation Crew push gate (rule 23): {message}", file=sys.stderr)
    sys.exit(2)


def push_remote(project, sub):
    rest = [t for t in sub[1:] if not t.startswith("-")]
    if rest:
        return rest[0]
    branch = git(project, "branch", "--show-current", check=False)
    if branch:
        upstream = git(project, "config", f"branch.{branch}.remote", check=False)
        if upstream:
            return upstream
    return "origin"


def check(project, sub):
    if not has_commits(project):
        block("there are no commits yet, so there is nothing a Security deep pass could cover.")
    head = git(project, "rev-parse", "HEAD")
    passes, err = load_json_list(project / "project-knowledge" / "security-deep-passes.json")
    if err:
        block(f"project-knowledge/security-deep-passes.json {err}. Ask the Reviewer for a Security deep pass "
              "and record it before anything leaves the machine.")
    ok = [p for p in passes
          if isinstance(p, dict) and p.get("outcome") == "passed"
          and len(str(p.get("commit", ""))) >= 7 and head.startswith(str(p["commit"]))]
    if not ok:
        block(f"no passed Security deep pass is recorded for the current commit {head[:12]} in "
              "project-knowledge/security-deep-passes.json. Ask the Reviewer for one before anything leaves the machine.")
    if sub[0] == "push":
        remote = push_remote(project, sub)
        result = subprocess.run([sys.executable, str(OUTBOUND), str(project), "--remote", remote],
                                capture_output=True, text=True)
        if result.returncode != 0:
            fails = "\n".join(l for l in result.stdout.splitlines() if l.startswith("FAIL"))
            block(f"outbound-check.py found problems in what would be sent to '{remote}':\n{fails}")


def main():
    try:
        data = json.load(sys.stdin)
    except ValueError:
        sys.exit(0)
    command = (data.get("tool_input") or {}).get("command") or ""
    if not MENTIONS_GIT.search(command):
        sys.exit(0)
    try:
        found = list(runs(command, data.get("cwd") or "."))
    except TooDeep:
        project = automation_crew_project(Path(data.get("cwd") or ".").resolve())
        if project:
            block("this command nests shells or substitutions too deeply to check. Run the push on its own.")
        sys.exit(0)
    for where, before, prog, _ in found:
        if name_of(prog[0]) not in ("git", *PUSH_NAMES):
            continue
        folder, sub = git_args(prog, where)
        if is_push(before, prog, folder):
            send = ["push", *sub[1:]]
        elif sub[:1] == ["remote"] and len(sub) > 1 and sub[1] in ("add", "set-url"):
            send = ["remote"]
        else:
            continue
        project = automation_crew_project(folder)
        if project:
            check(project, send)
    sys.exit(0)


if __name__ == "__main__":
    main()
