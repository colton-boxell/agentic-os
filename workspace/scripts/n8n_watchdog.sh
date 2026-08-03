#!/usr/bin/env bash
OS_ROOT="${OS_ROOT:-/opt/data/agentic-os-root}"
# n8n_watchdog.sh — ensures n8n is running; starts it if not.
# Cron: @reboot sleep 35 (initial start) + */10 * * * * (crash recovery)
set -euo pipefail

N8N_LOG="$OS_ROOT/system/logs/n8n.log"
LOG_TAG="[n8n_watchdog]"
TUNNEL_URL_FILE="$OS_ROOT/data/n8n/tunnel_url"

# Check if n8n is already responding
if curl -sf --max-time 3 http://127.0.0.1:5678/healthz > /dev/null 2>&1; then
    echo "$LOG_TAG n8n healthy on :5678" >> "$N8N_LOG"
    exit 0
fi

echo "$LOG_TAG n8n not responding — starting" >> "$N8N_LOG"

# Load only the N8N_* keys from the shared env file — NOT a full `source`,
# since other values in .env (passwords) contain unescaped `$` that bash
# would try to expand.
while IFS='=' read -r key val; do
    [ -n "$key" ] && export "$key=$val"
done < <(grep -E '^N8N_[A-Z_]+=' /opt/data/.env)
export N8N_RUNNERS_ENABLED=true

# If the tunnel (n8n_tunnel.sh) has published a public URL, n8n needs to
# know it so it prints correct webhook URLs in the editor. Optional — n8n
# still works locally without it.
if [ -f "$TUNNEL_URL_FILE" ]; then
    export WEBHOOK_URL
    WEBHOOK_URL="$(cat "$TUNNEL_URL_FILE")"
fi

HOME=/opt/data/home nohup n8n start >> "$N8N_LOG" 2>&1 &

# n8n boots slower than the bridge — wait up to 30s
for i in $(seq 1 30); do
    sleep 1
    if curl -sf --max-time 2 http://127.0.0.1:5678/healthz > /dev/null 2>&1; then
        echo "$LOG_TAG n8n started (${i}s)" >> "$N8N_LOG"
        exit 0
    fi
done

echo "$LOG_TAG ERROR: n8n failed to start within 30s" >&2
exit 1
