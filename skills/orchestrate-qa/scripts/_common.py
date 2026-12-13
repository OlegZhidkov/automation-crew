"""Shared helpers for the Automation Crew check scripts. Python 3.9+, standard library only."""

import fnmatch
import json
import re
import shlex
import subprocess
import sys
import xml.etree.ElementTree as ET
from pathlib import Path, PurePosixPath

if sys.version_info < (3, 9):
    sys.exit("Automation Crew scripts need Python 3.9 or newer.")

failed = False


def report(status, message):
    """Print one PASS / FAIL / WARN / INFO line. FAIL makes the script exit 1."""
    global failed
    if status == "FAIL":
        failed = True
    print(f"{status}: {message}")


def finish():
    sys.exit(1 if failed else 0)


def git(project, *args, check=True, strip=True):
    """Run a read-only git command in the project and return its stdout (stripped unless strip=False)."""
    result = subprocess.run(
        ["git", "-C", str(project), *args],
        capture_output=True,
        text=True,
        errors="replace",
    )
    if check and result.returncode != 0:
        raise RuntimeError(f"git {' '.join(args)} failed: {result.stderr.strip()}")
    if result.returncode != 0:
        return None
    return result.stdout.strip() if strip else result.stdout


def project_root(path):
    """The git top level of path, or path itself when it is not in a git repo."""
    p = Path(path).resolve()
    top = git(p, "rev-parse", "--show-toplevel", check=False)
    return Path(top) if top else p


def has_commits(project):
    return git(project, "rev-parse", "--verify", "-q", "HEAD", check=False) is not None


def load_json_list(path):
    """Load a JSON file that must hold a list. Returns (list, error_text)."""
    try:
        data = json.loads(Path(path).read_text(encoding="utf-8"))
    except FileNotFoundError:
        return None, "missing"
    except (OSError, ValueError) as e:
        return None, f"not valid JSON ({e})"
    if not isinstance(data, list):
        return None, "must hold a JSON list"
    return data, None


# Records in project-knowledge/ that hold a JSON list (empty is fine), and the rules that need them.
LIST_RECORDS = {
    "owner-decisions.json": "rule 3",
    "failure-classifications.json": "rule 24",
    "security-deep-passes.json": "rule 23",
    "review-rounds.json": "rule 12",
    "fix-attempts.json": "rule 14",
}


def load_json_object(path):
    """Load a JSON file that must hold an object. Returns (dict, error_text)."""
    try:
        data = json.loads(Path(path).read_text(encoding="utf-8"))
    except FileNotFoundError:
        return None, "missing"
    except (OSError, ValueError) as e:
        return None, f"not valid JSON ({e})"
    if not isinstance(data, dict):
        return None, "must hold a JSON object"
    return data, None


# Kinds of fact whose home may be a company tool (rule 32).
FORMATS = ("junit", "playwright-json")
SEP = " › "

# Test result readers (run-tests.py, trace-check.py). Each takes the text of a
# results file or of a list command's output.
# Each returns a list of {"title", "status", "error", "evidence"}; status is
# passed, failed, flaky, skipped or expected-fail (marked to fail, and failed:
# Playwright test.fail(), pytest xfail). Whether an expected failure still fails
# the recorded way is the project's own check; this script only never calls it passed.

def read_junit(text):
    tests = []
    root = ET.fromstring(text)
    for case in root.iter("testcase"):
        cls, name = case.get("classname") or "", case.get("name") or ""
        title = SEP.join(p for p in (cls, name) if p)
        problem = case.find("failure")
        if problem is None:
            problem = case.find("error")
        if problem is not None:
            status = "failed"
            error = "\n".join(p for p in (problem.get("message"), problem.text) if p)
        elif case.find("skipped") is not None:
            skipped = case.find("skipped")
            if "xfail" in (skipped.get("type") or ""):  # pytest: an expected failure, reason only
                status, error = "expected-fail", skipped.get("message") or ""
            else:
                status, error = "skipped", ""
        else:
            status, error = "passed", ""
        evidence = []
        out = case.find("system-out")
        if out is not None and out.text:
            for line in out.text.splitlines():  # Playwright and others: [[ATTACHMENT|path]]
                line = line.strip()
                if line.startswith("[[ATTACHMENT|") and line.endswith("]]"):
                    evidence.append(line[len("[[ATTACHMENT|"):-2])
        tests.append({"title": title, "status": status, "error": error, "evidence": evidence})
    return tests


def read_playwright_json(text):
    data = json.loads(text)
    tests = []

    def walk(suite, names):
        file = suite.get("file")
        here = names if (not suite.get("title") or suite.get("title") == file) else names + [suite["title"]]
        for spec in suite.get("specs", []):
            for t in spec.get("tests", []):
                project = t.get("projectName") or ""
                parts = ([f"[{project}]"] if project else []) + [spec.get("file") or file or ""] + here + [spec.get("title", "")]
                status = {"expected": "passed", "unexpected": "failed", "flaky": "flaky",
                          "skipped": "skipped"}.get(t.get("status"), "failed")
                if status == "passed" and t.get("expectedStatus") == "failed":
                    status = "expected-fail"
                results = t.get("results") or [{}]
                last = results[-1]
                errors = last.get("errors") or ([last["error"]] if last.get("error") else [])
                error = "\n".join(e.get("message") or e.get("value") or "" for e in errors)
                evidence = [a["path"] for a in last.get("attachments", []) if a.get("path")]
                tests.append({"title": SEP.join(p for p in parts if p), "status": status,
                              "error": error, "evidence": evidence})
        for child in suite.get("suites", []):
            walk(child, here)

    for suite in data.get("suites", []):
        walk(suite, [])
    for e in data.get("errors", []):  # errors outside any test, e.g. a broken config
        tests.append({"title": "(outside any test)", "status": "failed",
                      "error": e.get("message") or e.get("value") or "", "evidence": []})
    return tests


READERS = {"junit": read_junit, "playwright-json": read_playwright_json}


KINDS = ("bugs", "test_cases", "code_review", "reports")


def load_company_tools(project):
    """Read project-knowledge/company-tools.json. Returns (record or None, problems).

    problems is ["missing"] when the file doesn't exist, and empty when the record is valid.
    """
    data, err = load_json_object(Path(project) / "project-knowledge" / "company-tools.json")
    if err:
        return None, [err]
    problems = []
    kinds = data.get("kinds")
    if not isinstance(kinds, dict):
        problems.append("kinds must be an object")
        kinds = {}
    for kind, spec in kinds.items():
        if kind not in KINDS:
            problems.append(f"kinds: {kind!r} is not one of {', '.join(KINDS)}")
            continue
        if not isinstance(spec, dict) or spec.get("home") not in ("tool", "local"):
            problems.append(f"kinds.{kind}: home must be \"tool\" or \"local\"")
            continue
        conn = spec.get("connection")
        if spec["home"] == "tool" and not (isinstance(conn, str) and conn.strip()):
            problems.append(f"kinds.{kind}: a tool home needs a connection (an MCP server name, \"shell\", or \"none\")")
        elif conn == "shell" and not (isinstance(spec.get("program"), str) and PROGRAM.fullmatch(spec["program"])):
            problems.append(f"kinds.{kind}: a shell connection needs a program: one command name, no spaces or slashes")
    if "base_branch" in data and not (isinstance(data["base_branch"], str) and data["base_branch"].strip()):
        problems.append("base_branch must be a branch name")
    reads = data.get("reads", [])
    if not isinstance(reads, list):
        problems.append("reads must be a list")
        reads = []
    programs = company_programs(data)
    for i, entry in enumerate(reads, 1):
        if not isinstance(entry, dict) or not isinstance(entry.get("tool"), str) \
                or not isinstance(entry.get("inputs", {}), dict):
            problems.append(f"reads entry {i} needs a tool name and, optionally, an inputs object")
        elif entry["tool"] == "Bash":
            prefix = entry.get("prefix")
            if not (isinstance(prefix, str) and prefix.split() and prefix.split()[0] in programs):
                problems.append(f"reads entry {i}: a Bash read needs a prefix that starts with a company program "
                                f"({', '.join(sorted(programs)) or 'none recorded'})")
    return data, problems


PROGRAM = re.compile(r"[A-Za-z0-9._-]+")


def company_programs(record):
    """The command-line programs the record names for kinds reached from the shell."""
    kinds = record.get("kinds") if isinstance(record, dict) else None
    return {spec["program"] for spec in (kinds or {}).values()
            if isinstance(spec, dict) and spec.get("connection") == "shell"
            and isinstance(spec.get("program"), str) and PROGRAM.fullmatch(spec["program"])}


def call_matches(entry, tool, inputs):
    """True when entry names this tool and every input it lists has the same value in inputs."""
    if not isinstance(entry, dict) or entry.get("tool") != tool:
        return False
    wanted = entry.get("inputs", {})
    if not isinstance(wanted, dict) or not isinstance(inputs, dict):
        return False
    return all(k in inputs and inputs[k] == v for k, v in wanted.items())


# The default project layout (test-project-principles.md §3). A project with an
# Owner-approved different layout lists it in project-knowledge/structure.json.
DEFAULT_LAYERS = ["tests", "workflows", "ui/pages", "actions", "assertors", "data", "config", "reporting"]
DEFAULT_AREA_LAYERS = ["tests", "workflows", "ui/pages", "actions", "assertors"]


def layout(project):
    """(layers, area layers, structure.json data, error) for the project."""
    data, err = load_json_object(Path(project) / "project-knowledge" / "structure.json")
    if err == "missing":
        return DEFAULT_LAYERS, DEFAULT_AREA_LAYERS, {}, None
    if err:
        return DEFAULT_LAYERS, DEFAULT_AREA_LAYERS, {}, err
    layers = data.get("layers", DEFAULT_LAYERS)
    areas = data.get("area_layers", [x for x in DEFAULT_AREA_LAYERS if x in layers])
    if not (isinstance(layers, list) and isinstance(areas, list) and all(isinstance(x, str) for x in layers + areas)):
        return DEFAULT_LAYERS, DEFAULT_AREA_LAYERS, data, "layers and area_layers must be lists of folder paths"
    return layers, areas, data, None


# Run history (rule 24): one JSON line per run written by run-tests.py, kept on
# the machine where the tests ran. It must be git-ignored.
HISTORY = ".verityqa/run-history.jsonl"
HISTORY_RUNS = 50  # runs kept


def load_history(project):
    """The recorded runs, oldest first. Lines that can't be read are skipped."""
    runs = []
    try:
        lines = (Path(project) / HISTORY).read_text(encoding="utf-8").splitlines()
    except OSError:
        return runs
    for line in lines:
        try:
            run = json.loads(line)
        except ValueError:
            continue
        if isinstance(run, dict) and isinstance(run.get("tests"), dict):
            runs.append(run)
    return runs


# Paths that never leave the machine (rules 23, 30): read by outbound-check.py and the commit gate.
EVIDENCE_DIRS = {
    "test-results", "playwright-report", "blob-report", "allure-results", "allure-report",
    "screenshots", "videos", "traces", "reports",
}
EVIDENCE_ANYWHERE = ("*.webm", "*.mp4", "*.mov", "*.avi", "*.har", "trace.zip", "*.trace.zip", "*-trace.zip",
                     "run-history.jsonl")
IMAGES = ("*.png", "*.jpg", "*.jpeg", "*.gif", "*.webp", "*.bmp")
SECRET_FILES = (
    ".env", ".env.*", "*.pem", "*.key", "*.p12", "*.pfx", "*.keystore", "*.jks",
    "id_rsa*", "id_dsa*", "id_ecdsa*", "id_ed25519*", "credentials.json", "*.kdbx",
)
SAFE_ENV = (".env.example", ".env.sample", ".env.template", ".env.dist")
SIGNIN_DIRS = {".auth", "auth-state", "storage-state"}


def matches(name, patterns):
    return any(fnmatch.fnmatch(name, p) for p in patterns)


def path_findings(path):
    p = PurePosixPath(path)
    name = p.name
    dirs = set(p.parts[:-1])
    if matches(name, EVIDENCE_ANYWHERE):
        return "FAIL", "run-evidence", "run evidence (video, trace, network log or run history) never leaves the machine"
    if dirs & EVIDENCE_DIRS and (matches(name, IMAGES) or name.endswith((".zip", ".html", ".json", ".xml", ".txt"))):
        return "FAIL", "run-evidence", "file in a run-output folder; run evidence never leaves the machine"
    if matches(name, SECRET_FILES) and name not in SAFE_ENV:
        return "FAIL", "secret-file", "secret file"
    if dirs & SIGNIN_DIRS:
        return "FAIL", "secret-file", "saved sign-in state (cookies and tokens)"
    if matches(name, IMAGES):
        return "WARN", "image", "image outside a run-output folder: confirm it isn't a screenshot from a run"
    return None



# Secret-looking text: read by outbound-check.py (commits) and evidence-check.py (files to attach).
SECRET_TEXT = [
    ("private-key", re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----")),
    ("aws-key", re.compile(r"\b(?:AKIA|ASIA)[0-9A-Z]{16}\b")),
    ("github-token", re.compile(r"\b(?:gh[pousr]_[A-Za-z0-9]{36,}|github_pat_[A-Za-z0-9_]{22,})")),
    ("slack-token", re.compile(r"\bxox[abprs]-[A-Za-z0-9-]{10,}")),
    ("google-key", re.compile(r"\bAIza[0-9A-Za-z_\-]{35}\b")),
    ("api-key", re.compile(r"\bsk-(?:ant-|proj-)?[A-Za-z0-9_\-]{20,}")),
    ("jwt", re.compile(r"\beyJ[A-Za-z0-9_-]{10,}\.eyJ[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}")),
    ("assigned-secret", re.compile(
        r"(?i)\b[\w-]*(?:password|passwd|pwd|secret|token|api[_-]?key|apikey|client[_-]?secret)[\w-]*"
        r"[\"']?\s*[:=]\s*[\"']([^\"'\s$<>{}]{6,})[\"']")),
]
# Request headers that carry sign-in: as plain text, and as a recorded request ({"name": …, "value": …}).
HEADER_TEXT = [
    ("cookie-header", re.compile(r"(?i)(?<![\w-])(?:set-)?cookie\s*:\s*(\S[^\r\n]{5,})")),
    ("cookie-header", re.compile(r'(?i)"name"\s*:\s*"(?:set-)?cookie"\s*,\s*"value"\s*:\s*"([^"]{6,})"')),
    ("auth-header", re.compile(r"(?i)(?<![\w-])authorization\s*:\s*(\S[^\r\n]{5,})")),
    ("auth-header", re.compile(r'(?i)"name"\s*:\s*"authorization"\s*,\s*"value"\s*:\s*"([^"]{6,})"')),
]
PLACEHOLDER = re.compile(r"(?i)^(x+|\*+|changeme|change-me|example|placeholder|dummy|redacted|your[_-].*|string|number|boolean|any|unknown|null|undefined|(non-empty-)?string|password|passwd|secret|token)$")
ENV_NAME = re.compile(r"[A-Z][A-Z0-9]*(?:_[A-Z0-9]+)+")  # the name of an environment variable, not its value
WORDS_ONLY = re.compile(r"[a-z]+(?:[-_][a-z]+)*")  # e.g. not-a-real-token: likely a fake value, still worth a look


def shorten(text):
    text = text.strip()
    return f"{text[:4]}… ({len(text)} chars)"


def secret_hits(line, headers=False):
    """(level, check, shortened value) for each secret-looking value in a line. headers: also sign-in headers."""
    hits = []
    seen = set()
    for check, rx in SECRET_TEXT + (HEADER_TEXT if headers else []):
        m = rx.search(line)
        if not m or check in seen:
            continue
        value = m.group(1) if m.groups() else m.group(0)
        if check == "assigned-secret" and (PLACEHOLDER.match(value) or ENV_NAME.fullmatch(value)):
            continue
        seen.add(check)
        level = "WARN" if check == "assigned-secret" and WORDS_ONLY.fullmatch(value) else "FAIL"
        hits.append((level, check, shorten(value)))
    return hits

# Reading Bash commands: used by the plugin's hooks.
def words(segment):
    try:
        return shlex.split(segment)
    except ValueError:
        return segment.split()


# Shell commands that send a local file to another machine (rule 32).
SHELLS = ("sh", "bash", "zsh", "dash", "ksh")
KEYWORDS = ("{", "}", "!", "if", "then", "else", "elif", "do", "while", "until")
# Wrappers that run the command after them, and their options that take a value.
WRAPPERS = {"sudo": ("-u", "-g", "-C", "-h", "-p", "-U", "-r", "-t"), "env": ("-u", "-C", "-S"),
            "timeout": ("-s", "-k", "--signal", "--kill-after"), "xargs": ("-I", "-n", "-P", "-L", "-s", "-E", "-d", "-a"),
            "nice": ("-n",), "nohup": (), "command": (), "exec": ("-a",), "time": ("-f", "-o"),
            "stdbuf": ("-i", "-o", "-e"), "builtin": ()}
CURL_UPLOAD = ("--form", "--form-string", "--upload-file")
CURL_DATA = ("--data", "--data-binary", "--data-raw", "--data-ascii", "--json")
CURL_VALUE_SHORT = "AbcCDeEHKmoPQrtuUwxXyYz"  # short options whose value follows (stop reading a bundle there)
WGET_UPLOAD = ("--post-file", "--body-file")
REMOTE_PATH = re.compile(r"^[^/.][^/]*:")
PUNCT = set("();<>|&\n")


def _tokens(text):
    text = text.replace("\\\n", "")  # a line continuation joins the lines, as the shell does
    lex = shlex.shlex(text, posix=True, punctuation_chars="();<>|&\n")
    lex.whitespace = " \t\r"  # a newline separates commands, so it is punctuation, not space
    lex.whitespace_split = True
    lex.commenters = ""
    try:
        return list(lex)
    except ValueError:  # unbalanced quotes: fall back to plain words
        return text.split()


def _simple_commands(text):
    """The simple commands in a shell text, split at ; && || | ( ) and the like outside quotes."""
    current = []
    for tok in _tokens(text):
        if tok and set(tok) <= PUNCT:
            if current:
                yield current
            current = []
        else:
            current.append(tok)
    if current:
        yield current


def name_of(word):
    """A command word's program name, lower-cased: the file system may not tell GIT from git."""
    return Path(word).name.lower()


def shell_text(tokens):
    """The text a nested shell (sh -c, bash -lc …) or eval runs, or None."""
    if not tokens:
        return None
    name, args = name_of(tokens[0]), tokens[1:]
    if name == "eval":
        return " ".join(args)
    if name in SHELLS:
        for i, a in enumerate(args):
            if a.startswith("-") and not a.startswith("--") and "c" in a[1:]:
                return args[i + 1] if i + 1 < len(args) else ""
    return None


def substitutions(word):
    """The commands inside $( … ) and backticks in a word."""
    found = re.findall(r"`([^`]*)`", word)
    start = word.find("$(")
    while start != -1:
        depth, i = 0, start + 1
        while i < len(word):
            depth += {"(": 1, ")": -1}.get(word[i], 0)
            if depth == 0:
                break
            i += 1
        found.append(word[start + 2:i])
        start = word.find("$(", i)
    return found


def _program(tokens):
    """Skip keywords, VAR=value words and wrappers such as sudo, env, timeout or xargs; return the rest."""
    i = 0
    while i < len(tokens):
        t = tokens[i]
        if t in KEYWORDS or re.match(r"^[A-Za-z_][A-Za-z0-9_]*=", t):
            i += 1
        elif name_of(t) in WRAPPERS:
            takes_value = WRAPPERS[name_of(t)]
            i += 1
            while i < len(tokens) and tokens[i].startswith("-"):
                i += 2 if tokens[i] in takes_value else 1
            if name_of(t) == "timeout" and i < len(tokens):
                i += 1  # the duration
        else:
            break
    return tokens[i:]


def _risky_data(value):
    return value.startswith("@") or "$(" in value or "`" in value


def _curl_sends(args):
    for i, a in enumerate(args):
        nxt = args[i + 1] if i + 1 < len(args) else ""
        if a.startswith("--"):
            flag, eq, inline = a.partition("=")
            value = inline if eq else nxt
            if flag in CURL_UPLOAD:
                return True
            if flag in CURL_DATA and _risky_data(value):
                return True
            if flag == "--data-urlencode" and ("@" in value or "$(" in value or "`" in value):
                return True
        elif a.startswith("-") and len(a) > 1:
            for j, ch in enumerate(a[1:], 1):
                if ch in "FT":
                    return True
                if ch == "d":
                    if _risky_data(a[j + 1:] or nxt):
                        return True
                    break
                if ch in CURL_VALUE_SHORT or not ch.isalpha():
                    break
    return False


def _sends_file(tokens):
    tokens = _program(tokens)
    if not tokens:
        return False
    name, args = name_of(tokens[0]), tokens[1:]
    inner = shell_text(tokens)
    if inner is not None:
        return bool(uploads(inner))
    if name in ("scp", "sftp"):
        return True
    if name == "rsync":
        return any(not a.startswith("-") and REMOTE_PATH.match(a) for a in args)
    if name == "curl":
        return _curl_sends(args)
    if name == "wget":
        return any(a.partition("=")[0] in WGET_UPLOAD for a in args)
    return False


def uploads(command):
    """The simple commands in a shell command that send a local file to another machine."""
    found = []
    for inner in re.findall(r"`([^`]*)`", command):  # backticks may span several words
        found += uploads(inner)
    for cmd in _simple_commands(command):
        if _sends_file(cmd):
            found.append(" ".join(shlex.quote(t) for t in cmd))
        for word in cmd:
            for inner in substitutions(word):
                found += uploads(inner)
    return found


class _Unclear(Exception):
    """The files a command sends can't be read for sure."""


FORM_PARTS = ("type=", "filename=")  # parts after ';' in a form field that read no file


def _form_file(value):
    name, eq, rest = value.partition("=")
    if not (eq and rest[:1] in ("@", "<")):
        return None
    path, *parts = rest[1:].split(";")
    if any(not part.strip().startswith(FORM_PARTS) for part in parts):  # e.g. headers=@file reads another file
        raise _Unclear
    return path


def _value(args, i, inline, eq):
    if eq:
        return inline
    if i + 1 >= len(args):  # an option missing its value: something (xargs, a pipe) may add one
        raise _Unclear
    return args[i + 1]


def _curl_files(args):
    files = []
    for i, a in enumerate(args):
        if a.startswith("--"):
            flag, eq, inline = a.partition("=")
            if flag in ("--form", "--form-string", "--upload-file") or flag in CURL_DATA or flag == "--data-urlencode":
                value = _value(args, i, inline, eq)
            else:
                continue
            if flag == "--form":
                f = _form_file(value)
                files += [f] if f else []
            elif flag == "--upload-file":
                files.append(value)
            elif flag in CURL_DATA and value.startswith("@"):
                files.append(value[1:])
            elif flag == "--data-urlencode" and "@" in value:
                files.append(value.split("@", 1)[1])
        elif a.startswith("-") and len(a) > 1:
            for j, ch in enumerate(a[1:], 1):
                if ch in "FTd":
                    rest = a[j + 1:]
                    value = _value(args, i, rest, bool(rest))
                    if ch == "F":
                        f = _form_file(value)
                        files += [f] if f else []
                    elif ch == "T":
                        files.append(value)
                    elif value.startswith("@"):
                        files.append(value[1:])
                    break
                if ch in CURL_VALUE_SHORT or not ch.isalpha():
                    break
    return files


def _wget_files(args):
    files = []
    for i, a in enumerate(args):
        flag, eq, inline = a.partition("=")
        if flag in WGET_UPLOAD:
            files.append(_value(args, i, inline, eq))
    return files


def _sent_paths(tokens):
    """The file paths, as written, that one simple command uploads. Raises _Unclear when they can't be read for sure."""
    tokens = _program(tokens)
    name, args = name_of(tokens[0]), tokens[1:]
    if name == "curl":
        files = _curl_files(args)
    elif name == "wget":
        files = _wget_files(args)
    else:  # scp, sftp, rsync, nested shells
        raise _Unclear
    if not files or any(not f or f == "-" or "$" in f or "`" in f for f in files):
        raise _Unclear
    return files


def chain_upload(command):
    """The one file a plain upload command sends, for an approved bug's attach chain; None when it isn't that.

    Plain means: a single curl or wget command (no ; && | or cd before it, no wrapper such as xargs or sudo,
    no VAR=value), sending exactly one file, named by an absolute path without ~.
    """
    cmds = list(_simple_commands(command))
    if len(cmds) != 1 or _program(cmds[0]) != cmds[0] or not _sends_file(cmds[0]):
        return None
    if name_of(cmds[0][0]) not in ("curl", "wget"):
        return None
    try:
        files = _sent_paths(cmds[0])
    except _Unclear:
        return None
    if len(files) != 1 or not files[0].startswith("/") or "~" in files[0]:
        return None
    return str(Path(files[0]).resolve())


GIT_VALUE_OPTIONS = ("-C", "-c", "--git-dir", "--work-tree", "--namespace", "--config-env", "--attr-source",
                     "--super-prefix", "--exec-path")
PUSH_NAMES = ("git-push", "git-send-pack")
DEPTH = 5  # nested shells and substitutions read before giving up


class TooDeep(Exception):
    """A command nests shells or substitutions deeper than the gates read."""


def segments_with_ends(text):
    """(simple command tokens, the punctuation that ends it) for each simple command in a shell text."""
    current = []
    for tok in _tokens(text):
        if tok and set(tok) <= PUNCT:
            yield current, tok
            current = []
        else:
            current.append(tok)
    yield current, ""


def runs(command, cwd, depth=0):
    """Every simple command a Bash command runs, nested shells, eval, $( ) and backticks included, as
    (folder it runs in, words before the program, program and its words, punctuation that ends it).
    Follows cd. Raises TooDeep past DEPTH levels of nesting."""
    if depth > DEPTH:
        raise TooDeep(command)
    cwd = Path(cwd)
    for inner in re.findall(r"`([^`]*)`", command):  # backticks may span several words
        yield from runs(inner, cwd, depth + 1)
    for tokens, end in segments_with_ends(command):
        for word in tokens:
            for inner in substitutions(word):
                yield from runs(inner, cwd, depth + 1)
        prog = _program(tokens)
        if not prog:
            continue
        inner = shell_text(prog)
        if inner is not None:
            yield from runs(inner, cwd, depth + 1)
            continue
        if name_of(prog[0]) == "cd" and len(prog) > 1:
            cwd = (cwd / Path(prog[1]).expanduser()).resolve()
        yield cwd, tokens[:len(tokens) - len(prog)], prog, end


def git_args(prog, where):
    """For a git run: (folder it works in, subcommand and its words). git-push and git-send-pack count as
    git push and git send-pack."""
    name = name_of(prog[0])
    if name in PUSH_NAMES:
        return where, [name[4:], *prog[1:]]
    i, args = 0, prog[1:]
    while i < len(args) and args[i].startswith("-"):
        if args[i] == "-C" and i + 1 < len(args):
            where = (Path(where) / Path(args[i + 1]).expanduser()).resolve()
        i += 2 if args[i] in GIT_VALUE_OPTIONS and "=" not in args[i] else 1
    return where, args[i:]


def is_push(before, prog, cwd):
    """Whether a git command (prog, with the words before it in before) can push."""
    if name_of(prog[0]) in PUSH_NAMES:
        return True
    if any(w.startswith("GIT_CONFIG") for w in before):  # config set from the environment may define an alias
        return True
    i, args = 0, prog[1:]
    while i < len(args) and args[i].startswith("-"):
        opt = args[i].split("=", 1)[0]
        value = args[i].split("=", 1)[1] if "=" in args[i] else (args[i + 1] if i + 1 < len(args) else "")
        if opt == "--config-env" or (opt == "-c" and "alias." in value.lower()) or args[i].lower().startswith("-calias."):
            return True
        i += 2 if opt in GIT_VALUE_OPTIONS and "=" not in args[i] else 1
    sub = args[i] if i < len(args) else ""
    if sub in ("push", "send-pack"):
        return True
    if sub and re.fullmatch(r"[\w.-]+", sub):
        alias = git(Path(cwd), "config", "--get", f"alias.{sub}", check=False) or ""
        return bool(alias) and (alias.startswith("!") or "push" in alias or "send-pack" in alias)
    return False


def automation_crew_project(folder):
    """The git top level of folder if it is an Automation Crew project (has project-knowledge/), else None."""
    top = git(folder, "rev-parse", "--show-toplevel", check=False)
    return Path(top) if top and (Path(top) / "project-knowledge").is_dir() else None
