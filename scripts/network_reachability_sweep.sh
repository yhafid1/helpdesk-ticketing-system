#!/usr/bin/env bash
#
# network_reachability_sweep.sh
#
# WHAT IT DOES:
#   Pings/checks a list of hosts (default gateway, DNS servers, and a couple
#   of common internal services) and reports UP/DOWN status for each. This is
#   the standard first step in any "the network is down" or "I can't reach
#   the internet" ticket -- confirms whether it's a local, gateway, DNS, or
#   internet-wide issue.
#
# HOW TO RUN:
#   ./network_reachability_sweep.sh
#   ./network_reachability_sweep.sh hosts.txt      # one host per line
#   ./network_reachability_sweep.sh --hosts "8.8.8.8,1.1.1.1,internal-app.local"
#
set -uo pipefail
# Note: no `-e` here -- ping failures are expected/handled, not fatal errors.

DEFAULT_HOSTS=("127.0.0.1" "8.8.8.8" "1.1.1.1")

HOSTS=()

if [ $# -eq 0 ]; then
    HOSTS=("${DEFAULT_HOSTS[@]}")
elif [ "$1" = "--hosts" ] && [ -n "${2:-}" ]; then
    IFS=',' read -ra HOSTS <<< "$2"
elif [ -f "$1" ]; then
    while IFS= read -r line; do
        [ -n "$line" ] && HOSTS+=("$line")
    done < "$1"
else
    HOSTS=("$@")
fi

PING_COUNT=2
PING_TIMEOUT=2

# This script targets both real Linux boxes and Git-Bash on Windows.
# GNU/iputils ping uses `-c <count> -W <timeout_seconds>`; Windows' native
# ping.exe (which Git-Bash falls through to on Windows, since there's no
# native Win32 ping equivalent) uses `-n <count> -w <timeout_ms>`. Detect
# which one we've got via `uname` so the same script works in either
# environment without requiring admin privileges (Windows ping's -c flag
# collides with iputils' count flag but means "compartment" and needs admin).
case "$(uname -s 2>/dev/null)" in
    MINGW*|MSYS*|CYGWIN*) PING_STYLE="windows" ;;
    *) PING_STYLE="gnu" ;;
esac

do_ping() {
    local host="$1"
    if [ "$PING_STYLE" = "gnu" ]; then
        ping -c "$PING_COUNT" -W "$PING_TIMEOUT" "$host" > /dev/null 2>&1
    else
        ping -n "$PING_COUNT" -w $((PING_TIMEOUT * 1000)) "$host" > /dev/null 2>&1
    fi
}

echo "== Network Reachability Sweep =="
echo "Timestamp: $(date '+%Y-%m-%d %H:%M:%S')"
echo "Hosts to check: ${#HOSTS[@]}"
echo ""

up_count=0
down_count=0

for host in "${HOSTS[@]}"; do
    host="$(echo "$host" | xargs)"  # trim whitespace
    [ -z "$host" ] && continue

    start_ms=$(date +%s%3N 2>/dev/null || date +%s000)

    if do_ping "$host"; then
        end_ms=$(date +%s%3N 2>/dev/null || date +%s000)
        elapsed=$((end_ms - start_ms))
        printf "UP    %-30s (responded in ~%sms)\n" "$host" "$elapsed"
        up_count=$((up_count + 1))
    else
        printf "DOWN  %-30s (no response after %s pings)\n" "$host" "$PING_COUNT"
        down_count=$((down_count + 1))
    fi
done

echo ""
echo "== Summary =="
echo "UP:   $up_count"
echo "DOWN: $down_count"

if [ "$down_count" -gt 0 ]; then
    echo ""
    echo "Suggested triage order: check the FIRST unreachable host in the list"
    echo "(usually the gateway) before assuming DNS or internet-wide outage."
    exit 1
fi

exit 0
