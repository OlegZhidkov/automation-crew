#!/usr/bin/env python3
"""Commit gate (rules 19, 30): a PreToolUse hook on Bash.

In an Automation Crew project (a git repo with a project-knowledge/ folder) it blocks:
- `git commit` and `gh pr create` / `gh pr edit` whose message or body carries
  AI attribution: a Co-Authored-By trailer for an AI tool, a "Generated with"
  footer, and the like (rule 19). Human co-authors and plain file names such as
  CLAUDE.md pass.
- `git commit` that would commit run evidence or a secret file (rule 30, the
  same path rules as outbound-check.py). It checks the staged files; when the
  command also runs `git add` or commits with -a / --all / paths, it checks every
  changed file that isn't git-ignored, since those may be committed too.
  Owner-approved entries in project-knowledge/outbound-exceptions.json count.
Both are found wherever they run in the command: later lines, nested shells, $( ), backticks and
behind wrappers, whatever the case of the program name.
Commands anywhere else are let through untouched.
Exit 0 lets the command run; exit 2 blocks it and tells the agent why.
"""

import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.dont_write_bytecode = True  # read-only: leave no __pycache__ behind
sys.path.insert(0, str(ROOT / "skills" / "orchestrate-qa" / "scripts"))
from _common import (TooDeep, git, git_args, load_json_list, name_of, path_findings, runs,  # noqa: E402
                     automation_crew_project, words)

MENTIONS = re.compile(r"(?i)git|gh")  # a quick first look: every command the gate reads names git or gh
COMMIT_WORD = re.compile(r"(?i)\bcommit\b")
PR_WORD = re.compile(r"(?i)\bpr\b")
AI = (r"(?:claude|anthropic|copilot|chatgpt|openai|gpt-?\d|gemini|codex|devin|aider|codeium|windsurf"
      r"|tabnine|amazon\s+q|ai\s+(?:agent|assistant|tool))")
ATTRIBUTION = [
    # "cursor" only in a trailer: in a sentence it is usually the database or pagination word
    re.compile(r"(?im)^\W*co-authored-by:[^\n]*(?:" + AI + r"|cursor)"),
    re.compile(r"(?i)\b(?:generated|created|written|authored|made|built|produced)\s+(?:with|by|using)\s+"
               r"\[?\s*" + AI),
    re.compile(r"(?i)noreply@anthropic\.com"),
    re.compile("\U0001F916"),  # the robot emoji used in AI footers
]


def block(rules, message):
    print(f"Automation Crew commit gate ({rules}): {message}", file=sys.stderr)
    sys.exit(2)


def attribution(text):
    for rx in ATTRIBUTION:
        m = rx.search(text)
        if m:
            return m.group(0).strip()[:80]
    return None


def file_args(text, cwd, flags):
    """Contents of message files named after any of flags (-F, --file, --body-file)."""
    found = []
    tokens = words(text)
    for i, t in enumerate(tokens):
        name = None
        if t in flags and i + 1 < len(tokens):
            name = tokens[i + 1]
        else:
            for f in flags:
                if f.startswith("--") and t.startswith(f + "="):
                    name = t[len(f) + 1:]
        if name and name != "-":
            try:
                found.append((Path(cwd) / name).expanduser().read_text(encoding="utf-8", errors="replace"))
            except OSError:
                pass
    return found


def message_text(command, word, prog):
    """The text a message may be in: the command from the first word (commit, pr) to its end, so a heredoc
    message is included and file names before the call (git add CLAUDE.md) are not, plus the call's own
    words, which matter when it runs inside a nested shell."""
    m = word.search(command)
    return (command[m.start():] if m else command) + "\n" + " ".join(prog)


def check_message(text, cwd, flags, what):
    """Rule 19."""
    for part in [text, *file_args(text, cwd, flags)]:
        found = attribution(part)
        if found:
            block("rule 19", f"the {what} carries AI attribution ({found!r}). Commit messages and pull "
                  "request descriptions never attribute or mention AI agents or tools; remove it and "
                  "credit only human co-authors.")


def changed_files(project, broad):
    staged = git(project, "diff", "--cached", "--name-only", "--diff-filter=d", check=False) or ""
    files = set(staged.splitlines())
    if broad:
        others = git(project, "ls-files", "--modified", "--others", "--exclude-standard", check=False) or ""
        files |= set(others.splitlines())
    return sorted(f for f in files if f)


def check_files(project, broad):
    """Rule 30, and secret files: nothing that may never leave the machine gets into history."""
    exceptions, _ = load_json_list(project / "project-knowledge" / "outbound-exceptions.json")
    exceptions = exceptions or []
    problems = []
    for f in changed_files(project, broad):
        found = path_findings(f)
        if not found or found[0] != "FAIL":
            continue
        if any(isinstance(e, dict) and e.get("path") == f and e.get("check") == found[1] and e.get("approval")
               for e in exceptions):
            continue
        problems.append(f"  {f}: {found[2]}")
    if problems:
        where = "staged or not git-ignored" if broad else "staged"
        block("rule 30", f"these files are {where} and would go into the project's history:\n"
              + "\n".join(problems)
              + "\nUnstage them and add them to .gitignore. Run evidence stays out of git; a different "
              "place for it needs Owner approval.")


def commits_unstaged(opts):
    """True when git commit also takes changes that aren't staged: -a / --all, or paths."""
    takes_value = {"-m", "--message", "-F", "--file", "-C", "--reuse-message", "-c", "--reedit-message",
                   "--author", "--date", "--fixup", "--squash", "-t", "--template", "--cleanup"}
    skip = False
    for o in opts:
        if skip:
            skip = False
        elif o in ("-a", "--all", "--"):
            return True
        elif o in takes_value:
            skip = True
        elif o.startswith("-") and not o.startswith("--"):
            for ch in o[1:]:  # a cluster such as -am: -a counts unless it comes after a letter that takes a value
                if ch == "a":
                    return True
                if ch in "mFCct":
                    break
        elif not o.startswith(("-", "<", "$(", "`", ")")):
            return True  # a path
    return False


def main():
    try:
        data = json.load(sys.stdin)
    except ValueError:
        sys.exit(0)
    command = (data.get("tool_input") or {}).get("command") or ""
    cwd = data.get("cwd") or "."
    if not MENTIONS.search(command):
        sys.exit(0)
    try:
        found = list(runs(command, cwd))
    except TooDeep:
        if automation_crew_project(Path(cwd).resolve()):
            block("rules 19, 30", "this command nests shells or substitutions too deeply to check. "
                  "Run the commit or pull request command on its own.")
        sys.exit(0)
    adds = False
    for where, _, prog, _ in found:
        name = name_of(prog[0])
        if name == "git":
            folder, sub = git_args(prog, where)
            if sub[:1] == ["add"]:
                adds = True
            if sub[:1] != ["commit"]:
                continue
            project = automation_crew_project(folder)
            if project:
                check_message(message_text(command, COMMIT_WORD, prog), folder, ("-F", "--file"), "commit message")
                check_files(project, adds or commits_unstaged(sub[1:]))
        elif name == "gh" and prog[1:3] in (["pr", "create"], ["pr", "edit"]) and automation_crew_project(where):
            check_message(message_text(command, PR_WORD, prog), where, ("--body-file", "-F"), "pull request text")
    sys.exit(0)


if __name__ == "__main__":
    main()
