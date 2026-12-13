#!/usr/bin/env python3
"""Structure check (rules 27, 29).

Usage: python3 structure-check.py [project]

Checks the parts of test-project-principles.md that need no knowledge of the
test framework:
  - the layer folders exist (§3), and files in the layers that group by
    business area sit inside an area folder;
  - folder and file names in the layers have no numbers (§3);
  - the items every project has exist: README.md, docs/, CLAUDE.md,
    project-knowledge/ and the project rule check (§5);
  - README.md and docs/ contain no internal record ids (§4).
Files git ignores are skipped. Assertions in the wrong layer depend on the
language, so the project's own rule check covers them (§6).

The default layout is §3. project-knowledge/structure.json (optional) holds the
project's own settings:
  { "layers": [...], "area_layers": [...], "rule_check": "tools/rule-check.ts",
    "id_forms": ["(?<![\\\\w-])D-\\\\d+\\\\b"], "allow_names": ["oauth2"],
    "left_out": ["CLAUDE.md"], "approval": "D-012" }
layers that rename or leave out §3's default folders, and left_out, need the
Owner's approval (added folders don't): the decision id in approval. Reads only. Exit 0: all pass. Exit 1: something to fix.
"""

import re
import sys
from pathlib import Path, PurePosixPath

sys.dont_write_bytecode = True  # read-only: leave no __pycache__ behind
sys.path.insert(0, str(Path(__file__).resolve().parent))
import _common  # noqa: E402
from _common import DEFAULT_LAYERS, finish, git, layout, project_root, report  # noqa: E402

DEFAULT_ID_FORMS = [r"(?<![\w-])D-\d+\b"]
ITEMS = ("README.md", "docs", "CLAUDE.md", "project-knowledge")
DIGIT = re.compile(r"\d")


def files(project):
    """Tracked files and untracked files git doesn't ignore, as posix paths."""
    out = git(project, "ls-files", "-z", "--cached", "--others", "--exclude-standard", check=False, strip=False) or ""
    return sorted({f for f in out.split("\0") if f and (project / f).is_file()})


def under(path, folder):
    return path.startswith(folder.rstrip("/") + "/")


def main():
    project = project_root(sys.argv[1] if len(sys.argv) > 1 else ".")
    if not (project / "project-knowledge").is_dir():
        report("FAIL", f"{project / 'project-knowledge'} is missing: this is not an Automation Crew project yet")
        finish()
    layers, area_layers, cfg, err = layout(project)
    if err:
        report("FAIL", f"project-knowledge/structure.json {err}")
        finish()
    approval = str(cfg.get("approval") or "").strip()
    left_out = cfg.get("left_out") or []
    missing = [x for x in DEFAULT_LAYERS if x not in layers]  # added folders need no approval
    if (missing or left_out) and not approval:
        report("FAIL", "structure.json renames or leaves out default folders, or sets left_out, with no approval: "
               "that needs the Owner's approval, recorded as a decision (rules 25, 29)")
    elif approval:
        print(f"INFO: layout approved by the Owner ({approval})")

    all_files = files(project)
    allow = {str(n).lower() for n in cfg.get("allow_names") or []}

    # §3: layers exist, files sit inside an area folder.
    for layer in layers:
        if not (project / layer).is_dir():
            report("FAIL", f"layer folder {layer}/ is missing (test-project-principles.md §3)")
    loose = [f for layer in area_layers for f in all_files
             if under(f, layer) and "/" not in f[len(layer.rstrip("/")) + 1:]
             and not PurePosixPath(f).name.startswith(".")]
    for f in loose:
        report("FAIL", f"{f}: files in {f.rsplit('/', 1)[0]}/ go inside a business-area folder (§3)")

    # §3: no numbers in folder or file names inside the layers.
    named = set()
    for f in all_files:
        layer = next((x for x in sorted(layers, key=len, reverse=True) if under(f, x)), None)
        if layer is None:
            continue
        parts = PurePosixPath(f[len(layer.rstrip("/")) + 1:]).parts
        for i, part in enumerate(parts):
            stem = part.split(".")[0] if i == len(parts) - 1 else part
            path = "/".join((layer.rstrip("/"),) + parts[: i + 1])
            if DIGIT.search(stem) and stem.lower() not in allow and path not in named:
                named.add(path)
                report("FAIL", f"{path}: names use plain words, no codes or numbers (§3); a name that needs one "
                       "goes in structure.json allow_names")

    # §5: the items every project has.
    for item in ITEMS:
        if item in left_out:
            print(f"INFO: {item} left out with the Owner's approval")
        elif not (project / item).exists():
            report("FAIL", f"{item} is missing (test-project-principles.md §5)")
    if (project / "docs").is_dir() and not any(under(f, "docs") for f in all_files) and "docs" not in left_out:
        report("FAIL", "docs/ is empty: it holds how the project is built and how to add a test (§4)")
    rule_check = cfg.get("rule_check")
    if "rule check" in left_out:
        print("INFO: the project rule check left out with the Owner's approval")
    elif not rule_check:
        report("WARN", "structure.json doesn't name the project rule check (rule_check), so its presence can't be "
               "checked (§5, §6)")
    elif not (project / rule_check).is_file():
        report("FAIL", f"the project rule check {rule_check} is missing (§5)")

    # §4: no internal ids in documents people read.
    forms = []
    for form in cfg.get("id_forms") or DEFAULT_ID_FORMS:
        try:
            forms.append(re.compile(form))
        except re.error as e:
            report("FAIL", f"structure.json id_forms: {form!r} is not a valid pattern ({e})")
    docs = [f for f in all_files if f == "README.md" or (under(f, "docs") and f.endswith((".md", ".txt", ".rst", ".adoc")))]
    for f in docs:
        for n, line in enumerate((project / f).read_text(encoding="utf-8", errors="replace").splitlines(), 1):
            ids = sorted({m.group(0) for rx in forms for m in rx.finditer(line)})
            if ids:
                report("FAIL", f"{f}:{n}: internal id {', '.join(ids)} in a document people read; say it in plain words (§4)")

    if not _common.failed:
        report("PASS", f"structure: {len(layers)} layers, names, §5 items and documents")
    finish()


if __name__ == "__main__":
    main()
