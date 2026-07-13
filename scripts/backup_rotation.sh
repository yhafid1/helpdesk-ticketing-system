#!/usr/bin/env bash
#
# backup_rotation.sh
#
# WHAT IT DOES:
#   Rotates dated backup files in a directory: keeps the N most recent files
#   matching a pattern and deletes anything older than that. This is the kind
#   of housekeeping script that runs nightly via cron to stop a backup share
#   from filling the disk (which then triggers a disk_space_alert.sh ticket!).
#
# HOW TO RUN:
#   ./backup_rotation.sh /path/to/backups                 # keep 7 (default), pattern *.bak
#   ./backup_rotation.sh /path/to/backups 14               # keep 14
#   ./backup_rotation.sh /path/to/backups 14 "*.sql.gz"    # custom pattern
#   ./backup_rotation.sh /path/to/backups 7 "*.bak" --dry-run
#
set -euo pipefail

if [ $# -lt 1 ]; then
    echo "Usage: $0 <backup_dir> [keep_count=7] [pattern='*.bak'] [--dry-run]" >&2
    exit 2
fi

BACKUP_DIR="$1"
KEEP_COUNT="${2:-7}"
PATTERN="${3:-*.bak}"
DRY_RUN=false

for arg in "$@"; do
    [ "$arg" = "--dry-run" ] && DRY_RUN=true
done

if [ ! -d "$BACKUP_DIR" ]; then
    echo "ERROR: directory not found: $BACKUP_DIR" >&2
    exit 2
fi

if ! [[ "$KEEP_COUNT" =~ ^[0-9]+$ ]]; then
    echo "ERROR: keep_count must be a whole number, got '$KEEP_COUNT'" >&2
    exit 2
fi

echo "== Backup Rotation =="
echo "Directory: $BACKUP_DIR"
echo "Pattern:   $PATTERN"
echo "Keep:      $KEEP_COUNT most recent"
echo "Dry run:   $DRY_RUN"
echo ""

# List matching files newest-first (by modification time).
mapfile -t FILES < <(find "$BACKUP_DIR" -maxdepth 1 -type f -name "$PATTERN" -printf '%T@ %p\n' 2>/dev/null \
    | sort -rn | cut -d' ' -f2-)

total=${#FILES[@]}
echo "Found $total file(s) matching '$PATTERN'."

if [ "$total" -le "$KEEP_COUNT" ]; then
    echo "Nothing to rotate (total <= keep count)."
    exit 0
fi

echo ""
echo "-- Keeping (most recent $KEEP_COUNT) --"
for ((i = 0; i < KEEP_COUNT; i++)); do
    echo "KEEP   ${FILES[$i]}"
done

echo ""
echo "-- Removing (older than the $KEEP_COUNT most recent) --"
removed=0
for ((i = KEEP_COUNT; i < total; i++)); do
    f="${FILES[$i]}"
    if $DRY_RUN; then
        echo "WOULD DELETE  $f"
    else
        rm -f -- "$f"
        echo "DELETED       $f"
    fi
    removed=$((removed + 1))
done

echo ""
echo "RESULT: $removed file(s) $([ "$DRY_RUN" = true ] && echo 'would be removed (dry run)' || echo 'removed'), $KEEP_COUNT kept."
