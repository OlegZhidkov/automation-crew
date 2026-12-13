#!/bin/sh
# Runs the commit gate with Python. Without Python, a git commit or pull request in a
# Automation Crew project is blocked with a clear message; every other command runs.
here="$(cd "$(dirname "$0")" && pwd)"
if command -v python3 >/dev/null 2>&1; then
  exec python3 "$here/commit-gate.py"
fi
input="$(cat | tr '[:upper:]' '[:lower:]')"  # GIT and git run the same program
case "$input" in
  *"git"*"commit"*|*"gh"*"pr"*"create"*|*"gh"*"pr"*"edit"*)
    if [ -d "./project-knowledge" ] || [ -d "$(git rev-parse --show-toplevel 2>/dev/null)/project-knowledge" ]; then
      echo "Automation Crew commit gate (rules 19, 30): python3 is not installed, so the commit can't be checked. Install Python 3.9 or newer." >&2
      exit 2
    fi ;;
esac
exit 0
