#!/usr/bin/env python3
"""Reviewer diff source (rule 22).

Usage:
  python3 review-diff.py [project] --before DIR [--stat]
  python3 review-diff.py [project] [--base REF] [--stat]

Shows what changed, built only from git and the Orchestrator's saved copy,
never from anything the implementer made.
--before DIR: the folder save-before-copy.py printed. "Before" is the commit in
its manifest.json with the saved files laid over it. The saved copy is checked
against the manifest's hashes first; a changed or missing file fails.
Without --before: "before" is where the task branch left main (or --base REF).
"After" is the files on disk now, committed or not. Files git ignores are
left out. --stat lists the changed files without the diff.
Reads only. Exit 0: the diff is shown. Exit 1: no trustworthy "before".
"""

import argparse
import difflib
import hashlib
import json
import subprocess
import sys
from pathlib import Path

sys.dont_write_bytecode = True  # read-only: leave no __pycache__ behind
sys.path.insert(0, str(Path(__file__).resolve().parent))
from _common import finish, git, has_commits, project_root, report  # noqa: E402

MAX_LINES = 4000  # per file; longer diffs are cut with a note


def sha256(data):
    return hashlib.sha256(data).hexdigest()


def show(project, ref, path):
    """A file's bytes at a commit, or None when it isn't there."""
    r = subprocess.run(["git", "-C", str(project), "show", f"{ref}:{path}"], capture_output=True)
    return r.stdout if r.returncode == 0 else None


def read(path):
    try:
        return path.read_bytes() if path.is_file() and not path.is_symlink() else None
    except OSError:
        return None


def names(project, base):
    """Paths that may differ from base: changed since base, plus untracked files git doesn't ignore."""
    paths = set()
    if base:
        out = git(project, "diff", "--name-only", "-z", "--no-renames", base, check=False, strip=False) or ""
        paths |= {p for p in out.split("\0") if p}
    else:
        out = git(project, "ls-files", "-z", "--cached", check=False, strip=False) or ""
        paths |= {p for p in out.split("\0") if p}
    out = git(project, "ls-files", "-z", "--others", "--exclude-standard", check=False, strip=False) or ""
    return paths | {p for p in out.split("\0") if p}


def load_before(project, folder):
    """(base commit, {path: bytes or None}) from a saved copy, after checking it against its manifest."""
    folder = Path(folder).resolve()
    try:
        manifest = json.loads((folder / "manifest.json").read_text(encoding="utf-8"))
    except (OSError, ValueError) as e:
        report("FAIL", f"{folder}/manifest.json can't be read ({e}): no trustworthy before copy")
        finish()
    if folder == project or project in folder.parents:
        report("FAIL", f"the before copy {folder} is inside the project: only the copy save-before-copy.py "
               "made outside the project counts")
        finish()
    if Path(str(manifest.get("project", ""))).resolve() != project:
        report("FAIL", f"the before copy was made for {manifest.get('project')}, not {project}")
        finish()
    saved, bad = {}, 0
    for entry in manifest.get("files", []):
        rel = entry.get("path", "")
        data = read(folder / rel)
        if data is None:
            report("FAIL", f"before copy: {rel} is missing from {folder}")
            bad += 1
        elif sha256(data) != entry.get("sha256"):
            report("FAIL", f"before copy: {rel} changed after the copy was made")
            bad += 1
        else:
            saved[rel] = data
    for rel in manifest.get("deleted", []):
        saved[rel] = None
    if bad:
        finish()
    head = manifest.get("head")
    if head and git(project, "cat-file", "-e", f"{head}^{{commit}}", check=False) is None:
        report("FAIL", f"the before copy's commit {head[:12]} isn't in this repository")
        finish()
    if head and git(project, "merge-base", "--is-ancestor", head, "HEAD", check=False) is None:
        report("WARN", f"HEAD no longer contains the before copy's commit {head[:12]}: history was rewritten since")
    print(f"INFO: before = commit {head[:12] if head else '(none)'} with {len(saved)} saved file(s) from {folder} "
          f"(made {manifest.get('created')}, hashes match)")
    return head, saved


def default_base(project, ref):
    if ref:
        base = git(project, "rev-parse", "--verify", "-q", f"{ref}^{{commit}}", check=False)
        if not base:
            report("FAIL", f"{ref} is not a commit")
            finish()
        print(f"INFO: before = {ref} ({base[:12]})")
        return base
    for name in ("main", "master"):
        if git(project, "rev-parse", "--verify", "-q", f"refs/heads/{name}", check=False):
            base = git(project, "merge-base", "HEAD", name, check=False)
            if base:
                print(f"INFO: before = where this branch left {name} ({base[:12]})")
                return base
    base = git(project, "rev-parse", "HEAD")
    print(f"INFO: before = HEAD ({base[:12]}); no main branch found")
    return base


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("project", nargs="?", default=".")
    ap.add_argument("--before", metavar="DIR", help="the folder save-before-copy.py printed")
    ap.add_argument("--base", metavar="REF", help="compare against this commit instead of where the branch left main")
    ap.add_argument("--stat", action="store_true", help="list changed files only")
    args = ap.parse_args()

    project = project_root(args.project).resolve()
    if git(project, "rev-parse", "--git-dir", check=False) is None:
        report("FAIL", f"{project} is not a git repository")
        finish()
    if args.before and args.base:
        ap.error("give --before or --base, not both")

    saved = {}
    if args.before:
        base, saved = load_before(project, args.before)
    elif has_commits(project):
        base = default_base(project, args.base)
    else:
        base = None
        print("INFO: before = empty (no commits yet)")

    changed = []
    for rel in sorted(names(project, base) | set(saved)):
        before = saved[rel] if rel in saved else (show(project, base, rel) if base else None)
        after = read(project / rel)
        if before != after:
            changed.append((rel, before, after))

    if not changed:
        report("PASS", "no changes against the before version")
        finish()
    for rel, before, after in changed:
        mark = "A" if before is None else "D" if after is None else "M"
        print(f"{mark} {rel}")
    print(f"INFO: {len(changed)} file(s) changed")
    if args.stat:
        finish()
    for rel, before, after in changed:
        print()
        if b"\0" in (before or b"") or b"\0" in (after or b""):
            print(f"Binary file {rel} differs")
            continue
        a = (before or b"").decode("utf-8", errors="replace").splitlines(keepends=True)
        b = (after or b"").decode("utf-8", errors="replace").splitlines(keepends=True)
        lines = list(difflib.unified_diff(a, b, "/dev/null" if before is None else f"before/{rel}",
                                          "/dev/null" if after is None else f"after/{rel}"))
        for line in lines[:MAX_LINES]:
            sys.stdout.write(line if line.endswith("\n") else line + "\n\\ No newline at end of file\n")
        if len(lines) > MAX_LINES:
            print(f"... {len(lines) - MAX_LINES} more diff lines in {rel} not shown")
    finish()


if __name__ == "__main__":
    main()
