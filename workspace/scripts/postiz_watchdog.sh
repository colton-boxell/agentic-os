#!/usr/bin/env bash
# postiz_watchdog.sh — ensures the self-hosted Postiz stack is running:
# Postgres, Redis, Temporal (dev server, persisted sqlite), and the three
# pm2-managed apps (backend/frontend/orchestrator). Starts/restarts whatever
# isn't healthy. Cron: @reboot (initial start) + */10 * * * * (crash recovery).
set -uo pipefail

TAG="[postiz_watchdog]"
POSTIZ_DIR="/opt/postiz"
TEMPORAL_BIN="/opt/data/home/.temporalio/bin/temporal"
LOG="/opt/data/agentic-os-root/system/logs/postiz_watchdog.log"

# Pin the pm2 daemon this script talks to. Without this, `pm2` resolves
# ~/.pm2 from whatever $HOME the caller happens to have (root's crontab vs.
# an interactive shell with HOME=/opt/data/home), which spawns a SECOND
# daemon running its own copy of backend/frontend/orchestrator — both fight
# over the same ports/Temporal workers and crash-loop each other forever.
export PM2_HOME="/root/.pm2"

log() { echo "$(date -Is) $TAG $*" | tee -a "$LOG"; }

# --- Postgres ---
if ! pg_lsclusters 2>/dev/null | grep -q "5432 online"; then
    log "postgres not running — starting"
    pg_ctlcluster 17 main start 2>&1 | tee -a "$LOG"
else
    log "postgres healthy"
fi

# --- Redis ---
if ! redis-cli ping >/dev/null 2>&1; then
    log "redis not running — starting"
    redis-server --daemonize yes --bind 127.0.0.1 --port 6379 2>&1 | tee -a "$LOG"
else
    log "redis healthy"
fi

# --- Temporal dev server ---
if ! (echo > /dev/tcp/127.0.0.1/7233) 2>/dev/null; then
    log "temporal not running — starting"
    export PATH="$PATH:/opt/data/home/.temporalio/bin"
    nohup "$TEMPORAL_BIN" server start-dev --ip 127.0.0.1 --port 7233 --ui-port 8233 \
        --db-filename "$POSTIZ_DIR/temporal-data/temporal.db" \
        >> "$POSTIZ_DIR/temporal-data/temporal.log" 2>&1 &
    disown
else
    log "temporal healthy"
fi

# --- pm2 apps (backend, frontend, orchestrator) ---
for app in backend frontend orchestrator; do
    status=$(pm2 jlist 2>/dev/null | python3 -c "
import json, sys
try:
    procs = json.load(sys.stdin)
    for p in procs:
        if p.get('name') == '$app':
            print(p.get('pm2_env', {}).get('status', 'missing'))
            sys.exit(0)
    print('missing')
except Exception:
    print('missing')
")
    if [[ "$status" != "online" ]]; then
        log "$app status=$status — (re)starting"
        pm2 restart "$app" >> "$LOG" 2>&1 || pm2 start "$POSTIZ_DIR/pm2-scripts/start-$app.sh" --name "$app" >> "$LOG" 2>&1
    else
        log "$app healthy"
    fi
done

exit 0
