#!/bin/sh
set -eu

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
DEST="${BACKUP_DEST:-$HOME/backups/agent-fire-physicist}"
SOURCE="${BACKUP_SOURCE:-$ROOT}"
# Camp manifest, dual-layout: event-pack location first, legacy fallback.
MANIFEST="$SOURCE/data/events/camp2018/MANIFEST.sha256"
if [ ! -f "$MANIFEST" ]; then
  MANIFEST="$SOURCE/data/MANIFEST.sha256"
fi
STAMP="$(date -u +%Y%m%dT%H%M%SZ)"
SNAPSHOT="$DEST/$STAMP"

if [ ! -f "$MANIFEST" ]; then
  echo "manifest missing: $SOURCE/data/events/camp2018/MANIFEST.sha256 (and no legacy data/MANIFEST.sha256)" >&2
  exit 1
fi

# -aL dereferences symlinks so the snapshot stores real bytes. With a bare
# `rsync -a`, a symlink farm is copied as symlinks and the verify step below then
# hashes *through* the links back to the originals -- reporting correct digests
# while the snapshot itself holds zero real bytes. Dereferencing makes the backup
# self-contained.
mkdir -p "$SNAPSHOT"
rsync -aL "$SOURCE/data/" "$SNAPSHOT/data/"

for receipt in "$SOURCE"/*receipt*.json "$SOURCE"/REPRODUCTION.md "$MANIFEST"; do
  [ -e "$receipt" ] || continue
  rel="${receipt#$SOURCE/}"
  mkdir -p "$SNAPSHOT/$(dirname "$rel")"
  rsync -aL "$receipt" "$SNAPSHOT/$rel"
done

while IFS= read -r line; do
  [ -n "$line" ] || continue
  digest="$(printf '%s\n' "$line" | awk '{print $1}')"
  rel="$(printf '%s\n' "$line" | cut -d ' ' -f 2- | sed 's/^ *//')"
  copied="$SNAPSHOT/$rel"
  # Assert the snapshot entry is a real regular file, not a surviving symlink.
  # This is the belt to the -L suspenders: hashing must run on stored bytes.
  if [ -L "$copied" ] || [ ! -f "$copied" ]; then
    echo "backup verify failed: not a regular file (symlink or missing) $rel" >&2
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
