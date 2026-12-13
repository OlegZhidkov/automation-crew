#!/usr/bin/env python3
"""Save the Orchestrator's "before" copy (rule 22).

Usage: python3 save-before-copy.py [project] [--dest DIR]

Copies every file that isn't committed (changed or new, not git-ignored) to a
new timestamped folder outside the project, with a manifest.json holding the
HEAD commit and a SHA-256 hash of each file. Git-ignored files (secret files,
run output, dependencies) are left out. Prints the folder path last.
Default parent folder: <system temp>/automation-crew-before.
Run only by the Orchestrator, before it delegates changes to those files.
"""

import argparse
import hashlib
import json
import shutil
import sys
import tempfile
from datetime import datetime
from pathlib import Path

sys.dont_write_bytecode = True  # read-only: leave no __pycache__ behind
sys.path.insert(0, str(Path(__file__).resolve().parent))
from _common import git, has_commits, project_root  # noqa: E402


def uncommitted(project):
    """(present, deleted) paths from git status, relative to the project root."""
    out = git(project, "status", "--porcelain=v1", "-z", "--untracked-files=all", strip=False)
    present, deleted = [], []
    entries = out.split("\0") if out else []
    i = 0
    while i < len(entries):
        entry = entries[i]
        i += 1
        if len(entry) < 4:
            continue
        code, path = entry[:2], entry[3:]
        if code[0] in "RC":
            i += 1  # the old name follows a rename or copy
        if "D" in code:
            deleted.append(path)
        else:
            present.append(path)
    return sorted(set(present)), sorted(set(deleted))


def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("project", nargs="?", default=".")
    ap.add_argument("--dest", help="parent folder for the copy (must be outside the project)")
    args = ap.parse_args()

    project = project_root(args.project)
    if git(project, "rev-parse", "--git-dir", check=False) is None:
        sys.exit(f"FAIL: {project} is not a git repository")

    parent = Path(args.dest).resolve() if args.dest else Path(tempfile.gettempdir()).resolve() / "automation-crew-before"
    stamp = datetime.now().strftime("%Y-%m-%dT%H-%M-%S")
    dest = parent / f"{project.name}-{stamp}"
    if dest == project or project in dest.parents:
        sys.exit(f"FAIL: the copy must be outside the project ({dest})")

    present, deleted = uncommitted(project)
    files = []
    dest.mkdir(parents=True, exist_ok=False)
    for rel in present:
        src = project / rel
        if not src.is_file() or src.is_symlink():
            continue
        target = dest / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(src, target)
        files.append({"path": rel, "sha256": sha256(src)})

    manifest = {
        "project": str(project),
        "created": datetime.now().isoformat(timespec="seconds"),
        "head": git(project, "rev-parse", "HEAD") if has_commits(project) else None,
        "branch": git(project, "branch", "--show-current", check=False),
        "files": files,
        "deleted": deleted,
    }
    (dest / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")

    print(f"PASS: copied {len(files)} uncommitted file(s); {len(deleted)} deleted file(s) listed in the manifest")
    if not files and not deleted:
        print("INFO: no uncommitted files; the Reviewer compares against the HEAD commit in the manifest")
    print(dest)


if __name__ == "__main__":
    main()
