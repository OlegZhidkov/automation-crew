#!/usr/bin/env python3
"""Scaffold (rules 27, 29).

Usage: python3 scaffold.py [project] --areas AREA [AREA ...] [--dry-run]

Creates what is missing of the default project layout (test-project-principles.md
§3), or of the layout in project-knowledge/structure.json when the Owner
approved a different one:
  - each layer folder, and a folder for each business area in the layers that
    group by area;
  - project-knowledge/ with the records the scripts read, as empty lists, and
    the standing Owner rules list (project-knowledge.md §3.9, §3.11).
An empty new folder gets a .gitkeep so git keeps it. Nothing that exists is
changed or overwritten. It then lists what still has to be written by hand.
--dry-run prints what it would create and writes nothing.
Exit 0: done. Exit 1: a name was rejected or something couldn't be created.
"""

import argparse
import re
import sys
from pathlib import Path

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
from _common import LIST_RECORDS, finish, layout, project_root, report  # noqa: E402

PLAIN = re.compile(r"^[a-z]+(-[a-z]+)*$")
RULES_LIST = "standing-owner-rules.md"
RULES_TEXT = "# Standing Owner Rules\n\nNone yet. Each rule: the rule, its source (decision id), and how it is checked.\n"


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("project", nargs="?", default=".")
    ap.add_argument("--areas", nargs="+", required=True, metavar="AREA",
                    help="business areas in plain words, such as auth profile settings")
    ap.add_argument("--dry-run", action="store_true", help="print what would be created; write nothing")
    args = ap.parse_args()

    project = project_root(args.project)
    bad = [a for a in args.areas if not PLAIN.match(a)]
    for a in bad:
        report("FAIL", f"area {a!r}: plain lowercase words joined by hyphens, no codes or numbers (§3)")
    if bad:
        finish()
    layers, area_layers, _, err = layout(project)
    if err:
        report("FAIL", f"project-knowledge/structure.json {err}")
        finish()

    verb = "WOULD CREATE" if args.dry_run else "CREATED"
    folders = [project / x for x in layers]
    folders += [project / x / a for x in area_layers for a in args.areas]
    for folder in folders:
        if folder.is_dir():
            continue
        if folder.exists():
            report("FAIL", f"{folder.relative_to(project)} exists and is not a folder")
            continue
        print(f"{verb}: {folder.relative_to(project)}/")
        if not args.dry_run:
            folder.mkdir(parents=True)
    if not args.dry_run:
        for folder in folders:
            if folder.is_dir() and not any(folder.iterdir()):
                (folder / ".gitkeep").touch()

    pk = project / "project-knowledge"
    records = {name: "[]\n" for name in LIST_RECORDS}
    records[RULES_LIST] = RULES_TEXT
    for name, text in records.items():
        path = pk / name
        if path.exists():
            continue
        print(f"{verb}: project-knowledge/{name}")
        if not args.dry_run:
            pk.mkdir(exist_ok=True)
            path.write_text(text, encoding="utf-8")

    todo = [("README.md", "README.md (test-project-principles.md §4)"),
            ("docs", "docs/: how it is built and how to add a test (§4)"),
            ("CLAUDE.md", "CLAUDE.md (project-knowledge.md §8)"),
            ("project-knowledge/test-runs.json", "project-knowledge/test-runs.json (project-knowledge.md §3.11)"),
            ("project-knowledge/structure.json", "the project rule check, named in project-knowledge/structure.json (§5, §6)")]
    for path, what in todo:
        if not (project / path).exists():
            print(f"TO WRITE: {what}")
    finish()


if __name__ == "__main__":
    main()
