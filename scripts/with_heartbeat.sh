#!/bin/sh
set -eu

if [ "$#" -lt 3 ] || [ "$2" != "--" ]; then
  echo "usage: scripts/with_heartbeat.sh <job> -- <command...>" >&2
  exit 2
fi

JOB="$1"
shift 2
INTERVAL="${HEARTBEAT_INTERVAL_SECONDS:-180}"
DIR="${HEARTBEAT_DIR:-/tmp}"

heartbeat_loop() {
  while :; do
    python "$(dirname "$0")/heartbeat.py" "$JOB" "running" --dir "$DIR" >/dev/null 2>&1 || true
    sleep "$INTERVAL"
  done
}

python "$(dirname "$0")/heartbeat.py" "$JOB" "starting" --dir "$DIR" >/dev/null 2>&1 || true
heartbeat_loop &
HEARTBEAT_PID="$!"
trap 'kill "$HEARTBEAT_PID" >/dev/null 2>&1 || true' EXIT INT TERM

set +e
"$@"
STATUS="$?"
set -e

if [ "$STATUS" -eq 0 ]; then
  python "$(dirname "$0")/heartbeat.py" "$JOB" "finished" --dir "$DIR" >/dev/null 2>&1 || true
else
  python "$(dirname "$0")/heartbeat.py" "$JOB" "failed:$STATUS" --dir "$DIR" >/dev/null 2>&1 || true
fi
exit "$STATUS"
