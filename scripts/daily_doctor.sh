#!/bin/sh
set -eu

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
LOG="${DOCTOR_LOG:-/tmp/agent-fire-physicist-doctor.log}"

set +e
OUTPUT="$(cd "$ROOT" && make doctor 2>&1)"
STATUS="$?"
set -e

printf '%s\n' "$OUTPUT" > "$LOG"

if [ "$STATUS" -eq 0 ]; then
  exit 0
fi

MESSAGE="agent-fire-physicist doctor failed on $(hostname). Log: $LOG"
if [ -n "${AGENT_RUNS_WEBHOOK_URL:-}" ]; then
  python - "$AGENT_RUNS_WEBHOOK_URL" "$MESSAGE" <<'PY'
import json
import sys
import urllib.request

url = sys.argv[1]
message = sys.argv[2]
data = json.dumps({"content": message}).encode()
request = urllib.request.Request(url, method="POST", headers={"Content-Type": "application/json"}, data=data)
with urllib.request.urlopen(request, timeout=10):
    pass
PY
elif [ -n "${AGENT_RUNS_CHANNEL_ID:-}" ] && command -v openclaw >/dev/null 2>&1; then
  openclaw message send --channel discord --target "$AGENT_RUNS_CHANNEL_ID" --message "$MESSAGE" >/dev/null 2>&1 || true
else
  printf '%s\n' "$MESSAGE" >&2
fi

exit "$STATUS"
