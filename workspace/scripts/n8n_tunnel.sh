#!/usr/bin/env bash
OS_ROOT="${OS_ROOT:-/opt/data/agentic-os-root}"
# n8n_tunnel.sh — ensures a Cloudflare quick tunnel is running, publishing
# webhook-gate.mjs (127.0.0.1:5688) — NEVER n8n (5678) directly, since the
# gate is what restricts the public internet to /webhook/* paths only.
#
# Quick tunnels (`cloudflared tunnel --url ...`) mint a random
# *.trycloudflare.com hostname that CHANGES every restart. Fine for bring-up
# / testing; any third party registered against a URL needs re-pointing
# after a restart. Named tunnel + a Cloudflare-managed domain is the
# upgrade path (ping-pong: also lets the gate scope by hostname).
#
# Cron: @reboot sleep 50 (initial start, after the gate is up) + */10 * * * *
set -euo pipefail

LOG="$OS_ROOT/system/logs/n8n_tunnel.log"
TUNNEL_URL_FILE="$OS_ROOT/data/n8n/tunnel_url"
LOG_TAG="[n8n_tunnel]"
CLOUDFLARED_BIN="${CLOUDFLARED_BIN:-/usr/local/bin/cloudflared}"

ts() { TZ=America/Edmonton date '+%Y-%m-%dT%H:%M:%S%z'; }

if pgrep -f "cloudflared tunnel --url http://127.0.0.1:5688" > /dev/null 2>&1; then
    echo "$(ts) $LOG_TAG healthy, url: $(cat "$TUNNEL_URL_FILE" 2>/dev/null || echo unknown)" >> "$LOG"
    exit 0
fi

if ! [ -x "$CLOUDFLARED_BIN" ]; then
    echo "$(ts) $LOG_TAG ERROR: cloudflared not found at $CLOUDFLARED_BIN" >> "$LOG"
    exit 1
fi

echo "$(ts) $LOG_TAG not running — starting" >> "$LOG"
mkdir -p "$(dirname "$TUNNEL_URL_FILE")"
rm -f "$TUNNEL_URL_FILE"

CF_LOG="$OS_ROOT/system/logs/cloudflared_raw.log"
HOME=/opt/data/home nohup "$CLOUDFLARED_BIN" tunnel --url http://127.0.0.1:5688 \
    > "$CF_LOG" 2>&1 &

# cloudflared prints the assigned hostname to its log within a few seconds,
# e.g. "https://random-words-1234.trycloudflare.com"
for i in $(seq 1 20); do
    sleep 1
    URL=$(grep -oE 'https://[a-zA-Z0-9-]+\.trycloudflare\.com' "$CF_LOG" | head -1 || true)
    if [ -n "$URL" ]; then
        echo -n "$URL" > "$TUNNEL_URL_FILE"
        echo "$(ts) $LOG_TAG started (${i}s), url: $URL" >> "$LOG"
        exit 0
    fi
done

echo "$(ts) $LOG_TAG ERROR: tunnel failed to report a URL within 20s" >> "$LOG"
exit 1
