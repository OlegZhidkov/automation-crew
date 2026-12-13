#!/usr/bin/env python3
"""Evidence check (rules 30, 32): secret-looking text in files about to be attached to a company tool.

Usage: python3 evidence-check.py FILE...

Scans text files, and the text entries inside zips (traces), for the secret
patterns outbound-check.py uses, plus cookie and sign-in headers. Images and
videos can't be read, so they are listed as not checked. Hits are warnings
for the Owner, shown shortened, never in full: the Owner decides what to
attach. Exits 1 only when a file is missing. Reads only.
"""

import sys
import zipfile
from pathlib import Path

sys.dont_write_bytecode = True  # read-only: leave no __pycache__ behind
sys.path.insert(0, str(Path(__file__).resolve().parent))
from _common import EVIDENCE_ANYWHERE, IMAGES, finish, matches, report, secret_hits  # noqa: E402

MEDIA = IMAGES + tuple(p for p in EVIDENCE_ANYWHERE if p.endswith((".webm", ".mp4", ".mov", ".avi")))
ENTRY_LIMIT = 20 * 2**20  # bytes read from each zip entry
SNIFF = 8192


def as_text(data):
    """The data as text, or None when it looks binary."""
    head = data[:SNIFF]
    if b"\0" in head:
        return None
    try:
        head.decode("utf-8")
    except UnicodeDecodeError as e:
        if e.start < len(head) - 4:  # only a character cut at the end of the sample is allowed
            return None
    return data.decode("utf-8", errors="replace")


def scan(name, text):
    hits = 0
    for line in text.splitlines():
        for _, check, short in secret_hits(line, headers=True):
            report("WARN", f"{name}: {check}: {short}")
            hits += 1
    return hits


def check_zip(path):
    hits, read = 0, 0
    try:
        with zipfile.ZipFile(path) as zf:
            for info in zf.infolist():
                if info.is_dir():
                    continue
                with zf.open(info) as f:
                    data = f.read(ENTRY_LIMIT)
                text = as_text(data)
                if text is None:
                    continue
                read += 1
                hits += scan(f"{path}!{info.filename}", text)
    except Exception as e:  # any damaged or unreadable zip (bad headers, bad compressed data, encryption)
        report("WARN", f"{path}: couldn't be opened ({type(e).__name__}: {e})")
        return
    if not hits:
        report("PASS", f"{path}: no secret-looking text ({read} text entries read)")


def check_file(path):
    if not path.is_file():
        report("FAIL", f"{path}: no such file")
        return
    if matches(path.name.lower(), MEDIA):
        report("INFO", f"{path}: not checked: image/video")
        return
    if zipfile.is_zipfile(path) or path.suffix.lower() == ".zip":
        check_zip(path)
        return
    try:
        with path.open("rb") as f:
            data = f.read(ENTRY_LIMIT)
    except OSError as e:
        report("WARN", f"{path}: couldn't be opened ({e})")
        return
    text = as_text(data)
    if text is None:
        report("INFO", f"{path}: not checked: binary")
    elif not scan(str(path), text):
        report("PASS", f"{path}: no secret-looking text")


def main():
    if len(sys.argv) < 2 or sys.argv[1] in ("-h", "--help"):
        print(__doc__)
        sys.exit(0 if len(sys.argv) > 1 else 2)
    for arg in sys.argv[1:]:
        check_file(Path(arg))
    finish()


if __name__ == "__main__":
    main()
