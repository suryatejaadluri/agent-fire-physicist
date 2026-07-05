#!/bin/sh
set -eu

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
CANARY_LINE="*/15 * * * * cd $ROOT && scripts/canary_probe.py >> /tmp/agent-fire-physicist-canary-cron.log 2>&1"
DOCTOR_LINE="15 7 * * * cd $ROOT && scripts/daily_doctor.sh >> /tmp/agent-fire-physicist-daily-doctor-cron.log 2>&1"

case "${1:---print}" in
  --print)
    printf '%s\n' "$CANARY_LINE"
    printf '%s\n' "$DOCTOR_LINE"
    ;;
  --install)
    TMP="$(mktemp)"
    crontab -l 2>/dev/null \
      | grep -v "agent-fire-physicist.*canary_probe.py" \
      | grep -v "agent-fire-physicist.*daily_doctor.sh" > "$TMP" || true
    printf '%s\n' "$CANARY_LINE" >> "$TMP"
    printf '%s\n' "$DOCTOR_LINE" >> "$TMP"
    crontab "$TMP"
    rm -f "$TMP"
    printf 'installed ops crons\n'
    ;;
  *)
    echo "usage: scripts/install_ops_crons.sh [--print|--install]" >&2
    exit 2
    ;;
esac
