#!/usr/bin/env python3
"""Review-round and fix-attempt limits (rules 12, 14).

Usage:
  python3 limit-check.py [project] --review TOPIC [--branch NAME]
  python3 limit-check.py [project] --fix BLOCKER
  python3 limit-check.py [project] --audit

--review: before starting a review round, counts the rounds already recorded
on TOPIC in this task (the current branch) in project-knowledge/review-rounds.json.
A third round, and every round after it, needs the Owner's decision first.
--fix: before starting a fix-and-verification attempt, counts the attempts
already recorded for BLOCKER in project-knowledge/fix-attempts.json, on any
branch, so moving the blocker to another specialist or branch doesn't reset
the count. A third attempt, and every one after it, needs the Owner's direction.
--audit: checks that every recorded round or attempt past the limit names the
Owner's approval.

An entry past the limit records the Owner's approval in owner_approval: the
decision id, or the Owner's exact words for a one-time answer.
Reads only. Exit 0: the next round or attempt may start. Exit 1: it needs the
Owner first, or a record is wrong.
"""

import argparse
import sys
from pathlib import Path

sys.dont_write_bytecode = True  # read-only: leave no __pycache__ behind
sys.path.insert(0, str(Path(__file__).resolve().parent))
from _common import finish, git, load_json_list, project_root, report  # noqa: E402

LIMIT = 2
REVIEWS = "review-rounds.json"
FIXES = "fix-attempts.json"


def load(project, name, rule):
    entries, err = load_json_list(project / "project-knowledge" / name)
    if err:
        report("FAIL", f"project-knowledge/{name} {err} ({rule} can't be checked)")
        finish()
    return [e for e in entries if isinstance(e, dict)]


def approved(entry):
    return bool(str(entry.get("owner_approval") or "").strip())


def check_review(project, topic, branch):
    entries = load(project, REVIEWS, "rule 12")
    here = [e for e in entries if e.get("branch") == branch]
    rounds = [e for e in here if e.get("topic") == topic]
    n = len(rounds)
    if n == 0:
        others = sorted({str(e.get("topic")) for e in here})
        if others:
            print(f"INFO: topics already reviewed on {branch}: {', '.join(others)}. "
                  "If this round continues one of them, use the same topic text")
    if n < LIMIT:
        report("PASS", f"review round {n + 1} on {topic!r} ({branch}) may start; record it in {REVIEWS} when its report is saved")
    else:
        report("FAIL", f"{n} review rounds on {topic!r} ({branch}) already. Round {n + 1} needs the Owner's decision "
               "first: offer options that include accepting the remaining risk, with a recommendation (rule 12). "
               "If the Owner asks for another round, record their answer in that round's owner_approval")


def check_fix(project, blocker):
    attempts = [e for e in load(project, FIXES, "rule 14") if e.get("blocker") == blocker]
    passed = [i for i, e in enumerate(attempts, 1) if e.get("outcome") == "passed"]
    if passed:
        print(f"INFO: attempt {passed[-1]} for {blocker} passed verification; the blocker is resolved. "
              "If it is back, record it as a new blocker")
    n = len(attempts)
    if n < LIMIT:
        report("PASS", f"fix-and-verification attempt {n + 1} of {LIMIT} for {blocker} may start; "
               f"record it in {FIXES} after its verification")
    else:
        report("FAIL", f"{n} fix-and-verification attempts for {blocker} already. Stop, keep it Blocked and ask the "
               "Owner for direction; read-only diagnosis may continue (rule 14). If the Owner allows another "
               "attempt, record their answer in that attempt's owner_approval")


def audit(project):
    def over_limit(entries, key, label, name):
        seen = {}
        bad = 0
        for i, e in enumerate(entries, 1):
            k = key(e)
            seen[k] = seen.get(k, 0) + 1
            if seen[k] > LIMIT and not approved(e):
                bad += 1
                report("FAIL", f"{name} entry {i}: {label(e)} is number {seen[k]} with no owner_approval")
        return bad

    reviews = load(project, REVIEWS, "rule 12")
    for i, e in enumerate(reviews, 1):
        missing = [f for f in ("date", "branch", "topic", "report") if not str(e.get(f) or "").strip()]
        if missing:
            report("WARN", f"{REVIEWS} entry {i} has no {', '.join(missing)}")
    bad = over_limit(reviews, lambda e: (e.get("branch"), e.get("topic")),
                     lambda e: f"review round on {e.get('topic')!r} ({e.get('branch')})", REVIEWS)

    fixes = load(project, FIXES, "rule 14")
    for i, e in enumerate(fixes, 1):
        missing = [f for f in ("date", "blocker", "outcome", "evidence") if not str(e.get(f) or "").strip()]
        if missing:
            report("WARN", f"{FIXES} entry {i} has no {', '.join(missing)}")
        elif e.get("outcome") not in ("passed", "failed"):
            report("WARN", f"{FIXES} entry {i}: outcome must be passed or failed")
    bad += over_limit(fixes, lambda e: e.get("blocker"), lambda e: f"attempt for {e.get('blocker')}", FIXES)
    if not bad:
        report("PASS", f"every review round and fix attempt past the limit of {LIMIT} names the Owner's approval")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("project", nargs="?", default=".")
    what = ap.add_mutually_exclusive_group(required=True)
    what.add_argument("--review", metavar="TOPIC", help="the review topic, the same text each round")
    what.add_argument("--fix", metavar="BLOCKER", help="the blocker id")
    what.add_argument("--audit", action="store_true", help="check every recorded round and attempt")
    ap.add_argument("--branch", help="task branch for --review (default: current branch)")
    args = ap.parse_args()

    project = project_root(args.project)
    if args.review is not None:
        branch = args.branch or git(project, "branch", "--show-current", check=False) or ""
        check_review(project, args.review, branch)
    elif args.fix is not None:
        check_fix(project, args.fix)
    else:
        audit(project)
    finish()


if __name__ == "__main__":
    main()
