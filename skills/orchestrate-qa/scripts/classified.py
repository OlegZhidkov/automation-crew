#!/usr/bin/env python3
"""Already-classified check (rule 24).

Usage:
  python3 classified.py [project] --test ID (--error TEXT | --error-file FILE)
  python3 classified.py --signature (--error TEXT | --error-file FILE)

Builds the failure's error signature and looks for the same test with the same
signature on the current branch (the branch is the task) in
project-knowledge/failure-classifications.json.
Exit 0: already classified in this task, no new Failure Analyzer assessment needed.
Exit 1: not classified in this task: ask the Failure Analyzer.
With --signature it only prints the signature, for recording a new entry.

The signature is the error text without the stack trace, colour codes,
absolute paths, line:column numbers, ids, timestamps and durations, so the
same failure in two runs gets the same signature. Values such as 24.99 vs 25
stay, so a different result is a different failure.
"""

import argparse
import re
import sys
from pathlib import Path

sys.dont_write_bytecode = True  # read-only: leave no __pycache__ behind
sys.path.insert(0, str(Path(__file__).resolve().parent))
from _common import git, load_json_list, project_root  # noqa: E402

SUBS = [
    (re.compile(r"\x1b\[[0-9;]*[A-Za-z]"), ""),
    (re.compile(r"\b[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}\b", re.I), "<id>"),
    (re.compile(r"\d{4}-\d{2}-\d{2}[T ]\d{2}:\d{2}(:\d{2}(\.\d+)?)?(Z|[+-]\d{2}:?\d{2})?"), "<time>"),
    (re.compile(r"(?:[A-Za-z]:)?(?:[\\/][\w.@+-]+){2,}[\\/]?"), "<path>"),
    (re.compile(r":\d+:\d+\b"), ":<line>"),
    (re.compile(r"\b\d+(\.\d+)?\s?(ms|s)\b"), "<duration>"),
    (re.compile(r"\b[0-9a-f]{12,}\b", re.I), "<id>"),
    (re.compile(r"\b\d{6,}\b"), "<id>"),
    (re.compile(r"\b\d{8}t\w+\b", re.I), "<id>"),
]
STACK_LINE = re.compile(r"^\s*(at\s|File\s\"|\s*\^|\d+\s*\|)")


def signature(error):
    lines = []
    for line in error.splitlines():
        if STACK_LINE.match(line):
            continue
        for rx, rep in SUBS:
            line = rx.sub(rep, line)
        line = " ".join(line.split())
        if line:
            lines.append(line)
    return " | ".join(lines)


SEP = " › "
LINE_COL = re.compile(r":\d+:\d+$")  # Playwright's console adds file:line:column


def title_parts(title):
    parts = [" ".join(p.split()) for p in str(title).split(SEP.strip())]
    return [LINE_COL.sub("", p) for p in parts if p]


def title_match(entry_title, title, titles=None):
    """How an entry's test title fits a failing test's full title: "exact", "short" or None.

    "short": the entry holds the end of the full title, such as the test's own name.
    With titles (every test in the results), a short title counts only when exactly
    one of them ends with it; without, the failing title may be the short one too.
    """
    a, b = title_parts(entry_title), title_parts(title)
    if not a or not b:
        return None
    if a == b:
        return "exact"
    if len(a) < len(b) and b[-len(a):] == a:
        short = a
    elif titles is None and len(b) < len(a) and a[-len(b):] == b:
        short = b
    else:
        return None
    if titles is not None and sum(title_parts(t)[-len(short):] == short for t in titles) != 1:
        return None
    return "short"


def ambiguous(entry_title, title, titles):
    """Tests in the results that a short entry title fits, when it fits more than one and this is one."""
    a = title_parts(entry_title)
    if not a or title_parts(title)[-len(a):] != a:
        return 0
    n = sum(title_parts(t)[-len(a):] == a for t in titles)
    return n if n > 1 else 0


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("project", nargs="?", default=".")
    ap.add_argument("--test", help="the failing test's full title as the test runner reports it; the same text goes in the entry's test field")
    ap.add_argument("--error", help="the error text")
    ap.add_argument("--error-file", help="file holding the error text")
    ap.add_argument("--branch", help="task branch (default: current branch)")
    ap.add_argument("--signature", action="store_true", help="only print the signature")
    args = ap.parse_args()

    if args.error_file:
        error = Path(args.error_file).read_text(encoding="utf-8", errors="replace")
    elif args.error is not None:
        error = args.error
    else:
        ap.error("give --error or --error-file")
    sig = signature(error)
    if args.signature:
        print(sig)
        return
    if not args.test:
        ap.error("give --test")

    project = project_root(args.project)
    branch = args.branch or git(project, "branch", "--show-current", check=False) or ""
    entries, err = load_json_list(project / "project-knowledge" / "failure-classifications.json")
    if err:
        print(f"FAIL: project-knowledge/failure-classifications.json {err}")
        sys.exit(1)

    same = [e for e in entries if title_match(e.get("test", ""), args.test) and e.get("error_signature") == sig]
    here = [e for e in same if e.get("branch") == branch]
    if here:
        e = here[-1]
        how = "" if title_match(e.get("test", ""), args.test) == "exact" else f" (entry title {e.get('test')!r})"
        print(f"CLASSIFIED: {args.test} on {branch}: {e.get('category')} ({e.get('date')}; assessment {e.get('assessment')}){how}")
        sys.exit(0)
    for e in entries:
        if title_match(e.get("test", ""), args.test) and e.get("branch") == branch and not str(e.get("error_signature", "")).strip():
            print(f"INFO: an entry for this test on {branch} ({e.get('date')}) has no error_signature, so it can't match")
    for e in same:
        print(f"INFO: same failure classified on branch {e.get('branch')} ({e.get('date')}): {e.get('category')}")
    print(f"NOT CLASSIFIED in this task ({branch or 'no branch'}): ask the Failure Analyzer")
    print(f"signature: {sig}")
    sys.exit(1)


if __name__ == "__main__":
    main()
