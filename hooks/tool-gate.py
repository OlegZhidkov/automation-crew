#!/usr/bin/env python3
"""Tool gate (rule 32): a PreToolUse hook on MCP tools and Bash.

In an Automation Crew project (a git repo with a project-knowledge/ folder):
- an MCP call passes only if it is an approved read in
  project-knowledge/company-tools.json, or matches an Owner approval in
  owner-decisions.json: a one-off "tool_call" (that exact call, once) or a
  standing "tool_match" (the listed inputs);
- a Bash command that uploads a local file (curl -F, scp, rsync to a host…)
  passes only with a one-off "tool_call" approval for that exact command.
Each allowed write is logged in .verityqa/tool-calls.jsonl, which is also how
a one-off approval is known to be used. A one-off approval with an "attach"
block (files and the server's attach call) also lets through, once its
create is logged, that bug's attach calls for those files (at most one
naming a file and one naming none, per file) and one plain upload per file
(a single curl or wget naming it by absolute path). Everything else outside an Automation Crew
project is let through untouched.
Exit 0 lets the call run; exit 2 blocks it and tells the agent why.
"""

import hashlib
import json
import re
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.dont_write_bytecode = True  # leave no __pycache__ behind
sys.path.insert(0, str(ROOT / "skills" / "orchestrate-qa" / "scripts"))
from _common import (PUSH_NAMES, TooDeep, call_matches, chain_upload, company_programs,  # noqa: E402
                     is_push, load_company_tools, load_json_list, name_of, runs, uploads, automation_crew_project)

LOG = Path(".verityqa") / "tool-calls.jsonl"


def block(message):
    print(f"Automation Crew tool gate (rule 32): {message}", file=sys.stderr)
    sys.exit(2)


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False)


def log_entries(project):
    """The log's lines that are objects."""
    path = project / LOG
    if not path.exists():
        return []
    entries = []
    for line in path.read_text(encoding="utf-8").splitlines():  # unreadable: the caller blocks
        try:
            entry = json.loads(line)
        except ValueError:
            continue
        if isinstance(entry, dict):
            entries.append(entry)
    return entries


def used_one_offs(project):
    """(decision id, call index) of one-off approvals the log shows as used. Lines without a call index are call 0."""
    return {(e.get("decision"), e.get("call", 0)) for e in log_entries(project) if e.get("kind") == "one-off"}


def one_off_calls(entry):
    """The entry's one-off calls with their index: tool_call is call 0; tool_calls lists them in order."""
    if "tool_call" in entry and "tool_calls" in entry:  # ambiguous: covers nothing
        return []
    calls = entry.get("tool_calls") if isinstance(entry.get("tool_calls"), list) else [entry.get("tool_call")]
    return [(i, c) for i, c in enumerate(calls) if isinstance(c, dict)]


def log(project, decision_id, kind, tool, inputs, extra=None):
    path = project / LOG
    path.parent.mkdir(parents=True, exist_ok=True)
    entry = {"time": datetime.now(timezone.utc).isoformat(timespec="seconds"), "decision": decision_id,
             "kind": kind, "tool": tool, "inputs_sha256": hashlib.sha256(canonical(inputs).encode()).hexdigest(),
             **(extra or {})}
    with path.open("a", encoding="utf-8") as f:
        f.write(json.dumps(entry) + "\n")


def find_approval(project, tool, inputs):
    """(decision id, kind, ids of matching one-offs already used, extra log fields).
    id is None when nothing unused covers the call."""
    entries, _ = load_json_list(project / "project-knowledge" / "owner-decisions.json")
    entries = [e for e in entries or [] if isinstance(e, dict) and e.get("id")]
    used = used_one_offs(project)
    spent = []
    for e in entries:
        for i, call in one_off_calls(e):
            if call.get("tool") != tool:
                continue
            wanted = call.get("inputs")
            if tool == "Bash":
                same = isinstance(wanted, dict) and wanted.get("command") == inputs.get("command")
            else:
                same = canonical(wanted) == canonical(inputs)
            if same:
                if (e["id"], i) in used:
                    spent.append(e["id"])
                else:
                    return e["id"], "one-off", spent, ({"call": i} if isinstance(e.get("tool_calls"), list) else None)
    if tool != "Bash":
        for e in entries:
            if call_matches(e.get("tool_match"), tool, inputs):
                return e["id"], "standing", spent, None
    return None, None, spent, None


def attach_used(project):
    """{decision id: {"path": n, "no_path": n, "files": set of uploaded files}}: attach-chain calls already let through."""
    used = {}
    for e in log_entries(project):
        if e.get("kind") == "attach":
            u = used.setdefault(e.get("decision"), {"path": 0, "no_path": 0, "files": set()})
            if e.get("tool") == "Bash":
                u["files"].add(e.get("file"))
            else:
                u["path" if e.get("with_path") else "no_path"] += 1
    return used


FILE_LIKE = re.compile(r"^(?:[/\\~.]|file:)|[/\\]|^[^\s/\\]+\.[A-Za-z0-9]{1,8}$")
URL = re.compile(r"^https?://", re.IGNORECASE)
BLOB = re.compile(r"^[A-Za-z0-9+/=_-]{100,}$")


def strings(value, skip=()):
    """Every string in a JSON value, at any depth, except the values of top-level keys in skip."""
    if isinstance(value, dict):
        return [s for k, v in value.items() if k not in skip for s in strings(v)]
    if isinstance(value, list):
        return [s for v in value for s in strings(v)]
    return [value] if isinstance(value, str) else []


def attach_block(entry):
    """The entry's attach block when it is well formed (files listed, a server tool with fixed inputs,
    a tool_call beside it), else None."""
    att = entry.get("attach")
    if not isinstance(att, dict) or not isinstance(entry.get("tool_call"), dict) or "tool_calls" in entry:
        return None
    files, match = att.get("files"), att.get("tool_match")
    if not isinstance(files, list) or not files or not all(isinstance(f, str) and f.startswith("/") for f in files):
        return None
    if not isinstance(match, dict) or not isinstance(match.get("tool"), str) or not match["tool"].startswith("mcp__"):
        return None
    if not isinstance(match.get("inputs"), dict) or not match["inputs"]:
        return None
    return att


def server_attach(att, inputs, allowed):
    """(fits, with_path) for a server attach call: every string that may name a file is a listed file;
    with_path tells whether it named one."""
    named = False
    for text in strings(inputs, skip=att["tool_match"]["inputs"].keys()):
        if URL.match(text):
            continue
        if BLOB.match(text):
            return False, False
        if FILE_LIKE.search(text):
            if not text.startswith("/") or "~" in text or str(Path(text).resolve()) not in allowed:
                return False, False
            named = True
    return True, named


def find_attach(project, tool, inputs):
    """(decision id, extra log fields, "") when an open attach chain covers the call, else (None, None, reason)."""
    entries, _ = load_json_list(project / "project-knowledge" / "owner-decisions.json")
    opened, used = used_one_offs(project), attach_used(project)
    reason = ""
    for e in entries or []:
        att = attach_block(e) if isinstance(e, dict) and e.get("id") else None
        if not att:
            continue
        allowed = {str(Path(f).resolve()) for f in att["files"]}
        u = used.get(e["id"], {"path": 0, "no_path": 0, "files": set()})
        if tool == "Bash":
            sent = chain_upload(inputs.get("command") or "")
            if not sent:  # not a plain one-file upload: never part of a chain
                continue
            fits, left, extra = sent in allowed, sent not in u["files"], {"file": sent}
        elif call_matches(att["tool_match"], tool, inputs):
            fits, named = server_attach(att, inputs, allowed)
            left = u["path" if named else "no_path"] < len(allowed)
            extra = {"with_path": named}
        else:
            continue
        if (e["id"], 0) not in opened:
            reason = reason or f"approval {e['id']}'s attach chain: not opened (the bug isn't created yet)"
        elif not fits:
            reason = f"approval {e['id']}'s attach chain: file not approved"
        elif not left:
            reason = f"approval {e['id']}'s attach chain: used up"
        else:
            return e["id"], extra, ""
    return None, None, reason


def find_project(cwd):
    try:
        return automation_crew_project(cwd)
    except Exception:  # git can't run: judge by the folder itself
        return Path(cwd) if (Path(cwd) / "project-knowledge").is_dir() else None


def main():
    try:
        data = json.load(sys.stdin)
    except ValueError:
        sys.exit(0)
    if not isinstance(data, dict):
        sys.exit(0)
    project = find_project(data.get("cwd") or ".")
    if not project:
        sys.exit(0)
    try:
        gate(project, data)
    except SystemExit:
        raise
    except Exception as e:  # a crash must never let a call through
        block(f"the gate couldn't check this call ({type(e).__name__}: {e}), so it is blocked. Fix the cause "
              "(for example .verityqa/tool-calls.jsonl or owner-decisions.json) and try again.")


FILE_OPTION = re.compile(r"^(?:-F.*|--[\w-]*-file(?:=.*)?)$")
PROGRAM_IN_RECORD = re.compile(r'"program"\s*:\s*"([^"]*)"')


def reads_text(prog, cwd):
    """The word in a program run that makes it read text the approval can't show, or None."""
    for word in prog[1:]:
        if FILE_OPTION.match(word):
            return word.split("=")[0]
        if "$(" in word or "`" in word:
            return word
        value = word.split("=", 1)[1] if word.startswith("--") and "=" in word else word
        if not value.startswith("-") and value and (Path(cwd) / value).is_file():
            return word
    return None


def company_runs(project, command, cwd):
    """The simple commands that need an Owner approval as company-tool writes: runs of a program the record
    names (other than approved reads) and, when code review lives in a tool, pushes. A program run that reads
    text from a file is blocked outright, since an approval of the command can't cover that file. A record
    with problems still gates the programs it names, and all pushes."""
    record, problems = load_company_tools(project)
    if problems == ["missing"]:
        return []
    record = record if isinstance(record, dict) else {}
    programs = {p.lower() for p in company_programs(record)}
    try:
        raw = (Path(project) / "project-knowledge" / "company-tools.json").read_text(encoding="utf-8", errors="replace")
    except OSError:
        raw = ""
    programs |= {name_of(w.split()[0]) for w in PROGRAM_IN_RECORD.findall(raw) if w.split()}
    kinds = record.get("kinds") if isinstance(record.get("kinds"), dict) else {}
    review = kinds.get("code_review")
    review_in_tool = bool(problems) or (isinstance(review, dict) and review.get("home") == "tool")
    if not programs and not review_in_tool:
        return []
    reads = record.get("reads") if isinstance(record.get("reads"), list) else []
    prefixes = [r["prefix"].split() for r in reads if not problems and isinstance(r, dict)
                and r.get("tool") == "Bash" and isinstance(r.get("prefix"), str)]
    found = []
    try:
        for where, before, prog, end in runs(command, cwd):
            tokens = before + prog
            shown = " ".join(tokens)
            name = name_of(prog[0])
            if name in programs:
                word = reads_text(prog, where) or ("<" if "<" in end else None)
                if word:
                    block(f"{shown}: {word} makes it read text from a file or another command, which an approval "
                          "of the command can't show. Write the text into the command itself.")
                if not before and any(tokens[:len(pw)] == pw for pw in prefixes if pw):
                    continue
                found.append(shown)
            elif review_in_tool and (name == "git" or name in PUSH_NAMES) and is_push(before, prog, where):
                found.append(shown)
    except TooDeep as e:
        found.append(str(e))
    return found


def gate(project, data):
    tool = data.get("tool_name") or ""
    inputs = data.get("tool_input")
    if inputs is None:
        inputs = {}
    if not isinstance(inputs, dict):
        block(f"the input of {tool or 'this call'} isn't an object, so it can't be checked.")

    if tool == "Bash":
        command = inputs.get("command") or ""
        sent = uploads(command)
        tool_runs = company_runs(project, command, data.get("cwd") or str(project))
        if not sent and not tool_runs:
            sys.exit(0)
        what = "; ".join(filter(None, [
            f"this command sends a local file out ({'; '.join(sent)})" if sent else "",
            f"this command writes to a company tool ({'; '.join(tool_runs)})" if tool_runs else ""]))
    elif tool.startswith("mcp__"):
        record, problems = load_company_tools(project)
        if problems == ["missing"]:
            block("project-knowledge/company-tools.json is missing: set up company tools with the Owner "
                  "before any MCP call.")
        if problems:
            block("project-knowledge/company-tools.json has problems: " + "; ".join(problems))
        if any(call_matches(r, tool, inputs) for r in record.get("reads", [])):
            sys.exit(0)
        what = f"this call ({tool}) is not an approved read"
    else:
        sys.exit(0)

    decision, kind, spent, extra = find_approval(project, tool, inputs)
    chain_reason = ""
    if not decision:
        decision, extra, chain_reason = find_attach(project, tool, inputs)
        kind = "attach" if decision else None
    if not decision and chain_reason:
        block(f"{what}; {chain_reason}. Ask the Owner again.")
    if not decision and spent:
        block(f"approval {', '.join(spent)} was already used for this call. Ask the Owner again.")
    if not decision:
        how = ("tool_call for this exact command" if tool == "Bash"
               else "tool_call for this one call, tool_match for a standing one")
        block(f"{what}, and no Owner approval covers it. Show the Owner the exact call and record their "
              f"approval in owner-decisions.json ({how}).")
    log(project, decision, kind, tool, inputs, extra)
    sys.exit(0)


if __name__ == "__main__":
    main()
