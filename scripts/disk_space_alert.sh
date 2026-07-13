#!/usr/bin/env bash
#
# disk_space_alert.sh
#
# WHAT IT DOES:
#   Checks disk usage on all mounted filesystems (or a list you specify) and
#   prints an ALERT line for any mount at or above a usage threshold. This is
#   the kind of check a tier-1 helpdesk tech runs when a server or workstation
#   is reported as "running slow" or "can't save files" -- low disk space is
#   one of the most common root causes.
#
# HOW TO RUN:
#   ./disk_space_alert.sh                 # default 80% threshold, all mounts
#   ./disk_space_alert.sh 90              # custom threshold (90%)
#   THRESHOLD=75 ./disk_space_alert.sh    # threshold via env var
#
# EXIT CODE:
#   0 if all mounts are under the threshold
#   1 if one or more mounts are at/above the threshold (useful for cron/CI)
#
set -euo pipefail

THRESHOLD="${1:-${THRESHOLD:-80}}"

if ! [[ "$THRESHOLD" =~ ^[0-9]+$ ]]; then
    echo "ERROR: threshold must be a whole number (percent), got '$THRESHOLD'" >&2
    exit 2
fi

echo "== Disk Space Alert Check =="
echo "Threshold: ${THRESHOLD}%"
echo "Timestamp: $(date '+%Y-%m-%d %H:%M:%S')"
echo ""

alert_count=0

# df -P gives POSIX-portable output (one line per mount, no wrapping).
# Some filesystem names (e.g. "C:/Program Files/Git" under Git-Bash on
# Windows) contain spaces, so we can't rely on fixed word-splitting for the
# whole line. Instead, grab the last 5 whitespace-separated fields (size,
# used, avail, capacity%, mount) with awk and treat everything before that as
# the filesystem name -- this is robust regardless of embedded spaces.
while IFS=$'\t' read -r filesystem size used avail pct mount; do
    # Strip the trailing % sign from the "Use%"/"Capacity" column.
    pct_num="${pct%\%}"

    # Skip virtual/pseudo filesystems that don't represent real disk usage.
    case "$filesystem" in
        tmpfs|devtmpfs|overlay|squashfs|udev|none) continue ;;
    esac

    if [[ "$pct_num" =~ ^[0-9]+$ ]] && [ "$pct_num" -ge "$THRESHOLD" ]; then
        printf "ALERT: %-25s %3s%% used (%s used / %s total) - mounted at %s\n" \
            "$filesystem" "$pct_num" "$used" "$size" "$mount"
        alert_count=$((alert_count + 1))
    else
        printf "OK:    %-25s %3s%% used - mounted at %s\n" "$filesystem" "$pct_num" "$mount"
    fi
done < <(df -P | tail -n +2 | awk '{
    n = NF;
    fs = $1;
    for (i = 2; i <= n - 5; i++) fs = fs " " $i;
    printf "%s\t%s\t%s\t%s\t%s\t%s\n", fs, $(n-4), $(n-3), $(n-2), $(n-1), $n;
}')

echo ""
if [ "$alert_count" -gt 0 ]; then
    echo "RESULT: $alert_count mount(s) at or above ${THRESHOLD}% threshold."
    exit 1
else
    echo "RESULT: All mounts under ${THRESHOLD}% threshold."
    exit 0
fi
