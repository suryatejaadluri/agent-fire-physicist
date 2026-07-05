#!/bin/sh
set -eu

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
LINE="15 7 * * * cd $ROOT && scripts/daily_doctor.sh >> /tmp/agent-fire-physicist-daily-doctor-cron.log 2>&1"

case "${1:---print}" in
  --print)
    printf '%s\n' "$LINE"
    ;;
  --install)
    TMP="$(mktemp)"
    crontab -l 2>/dev/null | grep -v "agent-fire-physicist.*daily_doctor.sh" > "$TMP" || true
    printf '%s\n' "$LINE" >> "$TMP"
    crontab "$TMP"
    rm -f "$TMP"
    printf 'installed daily doctor cron\n'
    ;;
  *)
    echo "usage: scripts/install_daily_doctor_cron.sh [--print|--install]" >&2
    exit 2
    ;;
esac
