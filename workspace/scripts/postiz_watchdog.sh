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
# Each app's HTTP port, so we can catch the zombie case pm2 misses: pm2
# reports "online" as long as the node process is alive, even if that
# process lost the port at startup (e.g. EADDRINUSE against a since-dead
# process) and never actually bound it. Hit 2026-08-26 — chinook_publish.sh
# got ECONNREFUSED against a backend pm2 had shown "online" for a full day.
declare -A APP_PORT=([backend]=3000 [frontend]=4200 [orchestrator]=3002)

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

    port="${APP_PORT[$app]}"
    # ponytail: matching pm2's reported pid against the port's actual
    # listener isn't reliable — these apps run via a pnpm wrapper, so pm2's
    # pid is the wrapper, not the process that binds the port. "is anything
    # listening at all" is the check that actually catches the zombie case.
    port_pids=$(fuser "${port}/tcp" 2>/dev/null)

    if [[ "$status" != "online" ]]; then
        log "$app status=$status — (re)starting"
        pm2 restart "$app" >> "$LOG" 2>&1 || pm2 start "$POSTIZ_DIR/pm2-scripts/start-$app.sh" --name "$app" >> "$LOG" 2>&1
    elif [[ -z "$port_pids" ]]; then
        log "$app status=online but nothing is listening on port $port — restarting"
        pm2 restart "$app" >> "$LOG" 2>&1
    else
        log "$app healthy (port $port has a listener)"
    fi
done

exit 0
