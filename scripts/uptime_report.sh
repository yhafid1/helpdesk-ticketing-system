#!/usr/bin/env bash
#
# uptime_report.sh
#
# WHAT IT DOES:
#   Queries a Prometheus HTTP API endpoint for the `up` metric (and optionally
#   request-rate metrics) and prints a simple human-readable uptime report for
#   monitored services. This is the kind of script a helpdesk/NOC tech would
#   run at the start of a shift to get a quick health snapshot of the stack
#   before tickets start coming in, without opening the Grafana dashboard.
#
# HOW TO RUN:
#   ./uptime_report.sh                                  # defaults to http://localhost:9090
#   ./uptime_report.sh http://prometheus:9090
#   PROM_URL=http://localhost:9090 ./uptime_report.sh
#
# REQUIREMENTS:
#   curl, and a Prometheus server reachable at the given URL. In this
#   project's docker-compose stack, Prometheus is exposed on host port 9090
#   and scrapes the helpdesk backend's /metrics endpoint (see
#   monitoring/prometheus.yml).
#
set -uo pipefail

PROM_URL="${1:-${PROM_URL:-http://localhost:9090}}"

echo "== Service Uptime Report =="
echo "Prometheus: $PROM_URL"
echo "Timestamp:  $(date '+%Y-%m-%d %H:%M:%S')"
echo ""

if ! command -v curl > /dev/null 2>&1; then
    echo "ERROR: curl is required but not installed." >&2
    exit 2
fi

query_prometheus() {
    local promql="$1"
    curl -s --max-time 5 -G "${PROM_URL}/api/v1/query" --data-urlencode "query=${promql}"
}

# --- Simple JSON field extraction without requiring jq to be installed ---
# Falls back to jq if available (nicer/more robust), otherwise uses grep/sed.
extract_results() {
    if command -v jq > /dev/null 2>&1; then
        jq -r '.data.result[] | "\(.metric.instance // .metric.job // "unknown")=\(.value[1])"'
    else
        grep -o '"instance":"[^"]*"\|"job":"[^"]*"\|"value":\[[^]]*\]' \
            | paste -d' ' - - - 2>/dev/null || cat
    fi
}

echo "-- Target up/down status (Prometheus 'up' metric) --"
UP_RESPONSE=$(query_prometheus "up")

if [ -z "$UP_RESPONSE" ]; then
    echo "Could not reach Prometheus at $PROM_URL (no response)."
    echo "Is the monitoring stack running? Try: docker compose up -d prometheus"
    exit 1
fi

if command -v jq > /dev/null 2>&1; then
    echo "$UP_RESPONSE" | jq -r '
        .data.result[]?
        | "\(.metric.job // "unknown"): " + (if .value[1] == "1" then "UP" else "DOWN" end)
    '
    target_count=$(echo "$UP_RESPONSE" | jq '.data.result | length')
else
    echo "(jq not found - showing raw response; install jq for a formatted report)"
    echo "$UP_RESPONSE"
    target_count="unknown"
fi

echo ""
echo "-- HTTP request rate, last 5m (helpdesk backend) --"
RATE_RESPONSE=$(query_prometheus 'sum(rate(http_requests_total[5m]))')
if command -v jq > /dev/null 2>&1; then
    rate_val=$(echo "$RATE_RESPONSE" | jq -r '.data.result[0].value[1] // "no data"')
    echo "Requests/sec (5m avg): $rate_val"
else
    echo "$RATE_RESPONSE"
fi

echo ""
echo "RESULT: queried $target_count target(s) from $PROM_URL"
