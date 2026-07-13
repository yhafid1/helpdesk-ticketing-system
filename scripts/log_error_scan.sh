#!/usr/bin/env bash
#
# log_error_scan.sh
#
# WHAT IT DOES:
#   Scans a log file for common error/warning patterns (ERROR, WARN, FAILED,
#   Exception, timeout, connection refused, denied, etc.) and prints a summary
#   count for each pattern found. This is a quick triage tool a helpdesk tech
#   can point at an application log, a Windows Event Log export, or a service
#   log when a user reports "the app isn't working" -- instead of scrolling
#   through thousands of lines manually.
#
# HOW TO RUN:
#   ./log_error_scan.sh /path/to/app.log
#   ./log_error_scan.sh /var/log/syslog --top 20
#
# ARGUMENTS:
#   $1              path to the log file to scan (required)
#   --top N         show the N most recent matching lines per pattern (default 3)
#
set -euo pipefail

if [ $# -lt 1 ]; then
    echo "Usage: $0 <logfile> [--top N]" >&2
    exit 2
fi

LOGFILE="$1"
shift || true

TOP_N=3
while [ $# -gt 0 ]; do
    case "$1" in
        --top)
            TOP_N="${2:-3}"
            shift 2
            ;;
        *)
            shift
            ;;
    esac
done

if [ ! -f "$LOGFILE" ]; then
    echo "ERROR: log file not found: $LOGFILE" >&2
    exit 2
fi

# Pattern label => regex (case-insensitive)
declare -A PATTERNS=(
    ["ERROR"]="error"
    ["WARNING"]="warn(ing)?"
    ["FAILED"]="fail(ed|ure)?"
    ["EXCEPTION"]="exception|traceback"
    ["TIMEOUT"]="time(d)?[ _-]?out"
    ["CONNECTION_REFUSED"]="connection refused"
    ["ACCESS_DENIED"]="denied|unauthorized|forbidden"
    ["OUT_OF_MEMORY"]="out of memory|oom"
)

echo "== Log Error Scan =="
echo "File:      $LOGFILE"
echo "Lines:     $(wc -l < "$LOGFILE")"
echo "Timestamp: $(date '+%Y-%m-%d %H:%M:%S')"
echo ""

total_hits=0
declare -A COUNTS=()

for label in "${!PATTERNS[@]}"; do
    pattern="${PATTERNS[$label]}"
    count=$(grep -Eic "$pattern" "$LOGFILE" || true)
    if [ "$count" -gt 0 ]; then
        COUNTS["$label"]=$count
        total_hits=$((total_hits + count))
    fi
done

# Print summary sorted by count descending (avoids the subshell-scope bug
# you'd get from piping the loop above straight into `sort`).
for label in "${!COUNTS[@]}"; do
    printf "%-20s %5d occurrence(s)\n" "$label" "${COUNTS[$label]}"
done | sort -k2 -nr

echo ""
if [ "$total_hits" -eq 0 ]; then
    echo "No known error patterns found. Log looks clean."
    exit 0
fi

echo "== Most recent matches (up to $TOP_N per pattern) =="
for label in "${!PATTERNS[@]}"; do
    pattern="${PATTERNS[$label]}"
    matches=$(grep -Ein "$pattern" "$LOGFILE" || true)
    if [ -n "$matches" ]; then
        echo ""
        echo "--- $label ---"
        echo "$matches" | tail -n "$TOP_N"
    fi
done

exit 1
