#!/bin/sh
# Runs the push gate with Python. Without Python, a git push or new remote in a
# Automation Crew project is blocked with a clear message; every other command runs.
here="$(cd "$(dirname "$0")" && pwd)"
if command -v python3 >/dev/null 2>&1; then
  exec python3 "$here/push-gate.py"
fi
input="$(cat | tr '[:upper:]' '[:lower:]')"  # GIT and git run the same program
case "$input" in
  *"git"*"push"*|*"send-pack"*|*"git"*"remote"*"add"*|*"git"*"remote"*"set-url"*)
    if [ -d "./project-knowledge" ] || [ -d "$(git rev-parse --show-toplevel 2>/dev/null)/project-knowledge" ]; then
      echo "Automation Crew push gate (rule 23): python3 is not installed, so the Security deep pass can't be checked. Install Python 3.9 or newer." >&2
      exit 2
    fi ;;
esac
exit 0
