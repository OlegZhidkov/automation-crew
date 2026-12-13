#!/bin/sh
# Runs the tool gate with Python. Without Python, MCP calls and shell uploads in a
# Automation Crew project are blocked with a clear message; everything else runs.
here="$(cd "$(dirname "$0")" && pwd)"
if command -v python3 >/dev/null 2>&1; then
  exec python3 "$here/tool-gate.py"
fi
input="$(cat)"
case "$input" in
  *'"tool_name":"mcp__'*|*'"tool_name": "mcp__'*|*curl*|*wget*|*scp*|*sftp*|*rsync*)
    if [ -d "./project-knowledge" ] || [ -d "$(git rev-parse --show-toplevel 2>/dev/null)/project-knowledge" ]; then
      echo "Automation Crew tool gate (rule 32): python3 is not installed, so Owner approvals for company tools and uploads can't be checked. Install Python 3.9 or newer." >&2
      exit 2
    fi ;;
esac
exit 0
