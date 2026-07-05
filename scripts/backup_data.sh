#!/bin/sh
set -eu

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
DEST="${BACKUP_DEST:-$HOME/backups/agent-fire-physicist}"
SOURCE="${BACKUP_SOURCE:-$ROOT}"
MANIFEST="$SOURCE/data/MANIFEST.sha256"
STAMP="$(date -u +%Y%m%dT%H%M%SZ)"
SNAPSHOT="$DEST/$STAMP"

if [ ! -f "$MANIFEST" ]; then
  echo "manifest missing: $MANIFEST" >&2
  exit 1
fi

mkdir -p "$SNAPSHOT"
rsync -a "$SOURCE/data/" "$SNAPSHOT/data/"

for receipt in "$SOURCE"/*receipt*.json "$SOURCE"/REPRODUCTION.md "$SOURCE"/data/MANIFEST.sha256; do
  [ -e "$receipt" ] || continue
  rel="${receipt#$SOURCE/}"
  mkdir -p "$SNAPSHOT/$(dirname "$rel")"
  rsync -a "$receipt" "$SNAPSHOT/$rel"
done

while IFS= read -r line; do
  [ -n "$line" ] || continue
  digest="$(printf '%s\n' "$line" | awk '{print $1}')"
  rel="$(printf '%s\n' "$line" | cut -d ' ' -f 2- | sed 's/^ *//')"
  copied="$SNAPSHOT/$rel"
  if [ ! -f "$copied" ]; then
    echo "backup verify failed: missing $rel" >&2
    exit 1
  fi
  actual="$(shasum -a 256 "$copied" | awk '{print $1}')"
  if [ "$actual" != "$digest" ]; then
    echo "backup verify failed: hash mismatch $rel" >&2
    exit 1
  fi
done < "$MANIFEST"

find "$DEST" -mindepth 1 -maxdepth 1 -type d | sort -r | awk 'NR>3' | while IFS= read -r old; do
  rm -rf "$old"
done

echo "backup complete: $SNAPSHOT"
