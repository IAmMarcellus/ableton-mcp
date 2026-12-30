#!/usr/bin/env bash
# Diagnostics only. Installation and restarts are separate manual steps.
set -euo pipefail
cd "$(dirname "$0")"

if [[ "${ABLETON_MCP_LIVE:-}" != "1" ]]; then
    echo "Live diagnostics are disabled. Some scripts edit the current set." >&2
    echo "Use ABLETON_MCP_LIVE=1 only with a disposable set." >&2
    exit 2
fi
name=${1:-remote_script}
name=${name#tests/}
name=${name%.py}
name=${name%_test}
if [[ "$name" = "test_remote_script" ]]; then
    name=remote_script
fi
if [[ ! "$name" =~ ^[a-z][a-z0-9_]*$ || ! -f "scripts/live/$name.py" ]]; then
    echo "Unknown Live diagnostic" >&2
    exit 2
fi
export UV_PROJECT_ENVIRONMENT="${UV_PROJECT_ENVIRONMENT:-.venv-dev}"
exec uv run --locked --group dev python "scripts/live/$name.py"
