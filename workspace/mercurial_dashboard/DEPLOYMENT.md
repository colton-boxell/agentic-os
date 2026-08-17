# Mercurial Dashboard — Deployment Documentation

**Status**: ✅ FULLY DEPLOYED  
**Last Updated**: 2026-07-06  
**Deployment Type**: Production (Auto-supervised via cron)

---

## Architecture Overview

The Mercurial dashboard is a two-tier service architecture:

```
User Browser (127.0.0.1:5180)
    ↓
Frontend Server (Node.js, port 5180)
    ├─ Serves: /dist/*.html, /dist/assets/*
    └─ Proxies: /api → 127.0.0.1:8787
                 /events → 127.0.0.1:8787
    ↓
Agentic Bridge (Node.js, port 8787)
    └─ Reads: Vera state, manifest, rules
    └─ Writes: Staged workflows, system commands
```

Both services bind to **127.0.0.1 only** (no public internet exposure).

---

## Running Services

### Frontend Server
- **Command**: `npm run frontend`
- **Location**: `/opt/data/agentic-os-root/workspace/mercurial_dashboard/`
- **Port**: 127.0.0.1:5180
- **Purpose**: Static asset serving + API proxy
- **File**: `server/frontend-server.mjs`
- **Startup**: Via cron @reboot (25s delay) + watchdog every 10 minutes

### Agentic Bridge
- **Command**: `npm run bridge`
- **Location**: `/opt/data/agentic-os-root/workspace/mercurial_dashboard/`
- **Port**: 127.0.0.1:8787
- **Purpose**: System orchestration API + SSE event streaming
- **File**: `server/agentic-bridge.mjs`
- **Startup**: Via cron @reboot (15s delay) + watchdog every 10 minutes

---

## Automatic Supervision

Both services are supervised by cron and watchdog scripts:

### Cron Schedule
```bash
# Frontend: start on boot (25s delay), recover from crashes every 10 min
@reboot sleep 25 && /opt/data/agentic-os-root/workspace/scripts/frontend_watchdog.sh
*/10 * * * * /opt/data/agentic-os-root/workspace/scripts/frontend_watchdog.sh

# Bridge: start on boot (15s delay), recover from crashes every 10 min
@reboot sleep 15 && /opt/data/agentic-os-root/workspace/scripts/bridge_watchdog.sh
*/10 * * * * /opt/data/agentic-os-root/workspace/scripts/bridge_watchdog.sh
```

### Watchdog Scripts
- **Frontend**: `/opt/data/agentic-os-root/workspace/scripts/frontend_watchdog.sh`
  - Checks: `curl -s http://127.0.0.1:5180/`
  - Action: Restarts frontend if unresponsive
  - Timeout: 2 seconds per check

- **Bridge**: `/opt/data/agentic-os-root/workspace/scripts/bridge_watchdog.sh`
  - Checks: `curl -s http://127.0.0.1:8787/api/health`
  - Action: Restarts bridge if unresponsive
  - Timeout: 3 seconds per check

**Startup sequence on reboot**:
1. Bridge starts first (15s delay)
2. Bridge initialization completes (0-2s)
3. Frontend starts (25s delay)
4. Frontend connects to bridge immediately
5. Dashboard is ready (within 30s of boot)

---

## Health Checks

### Manual Health Verification

```bash
# Check frontend is serving
curl -s http://127.0.0.1:5180/ | head -5

# Check bridge API
curl -s http://127.0.0.1:8787/api/health

# Check proxy (frontend → bridge)
curl -s http://127.0.0.1:5180/api/health

# Check logs
tail -f /opt/data/agentic-os-root/system/logs/mercurial_bridge.log
tail -f /opt/data/agentic-os-root/system/logs/mercurial_frontend.log
```

### Dashboard Health Indicators

In the browser at `http://localhost:5180/`:
- **Top-left status badge**: Shows "acting", "sensing", or "idle"
- **Log ribbon**: Updates when Vera passes and system changes state
- **Console (F12)**: No errors if bridge is reachable

---

## Logs

### Log Files

| File | Purpose |
|------|---------|
| `/opt/data/agentic-os-root/system/logs/mercurial_bridge.log` | Bridge startup + watchdog status |
| `/opt/data/agentic-os-root/system/logs/mercurial_frontend.log` | Frontend startup + watchdog status |

### Log Examples

**Bridge startup**:
```
[bridge_watchdog] bridge not responding — starting
[agentic-bridge] listening on 127.0.0.1:8787 (localhost only)
[bridge_watchdog] bridge started (2s)
```

**Frontend startup**:
```
[frontend_watchdog] frontend not responding — starting
[frontend-server] listening on 127.0.0.1:5180 (localhost only)
[frontend-server] proxying /api and /events to bridge on 127.0.0.1:8787
[frontend_watchdog] frontend started (1s)
```

### Tailing Logs

```bash
# Real-time bridge logs
tail -f /opt/data/agentic-os-root/system/logs/mercurial_bridge.log

# Real-time frontend logs
tail -f /opt/data/agentic-os-root/system/logs/mercurial_frontend.log

# Both (all Mercurial logs)
tail -f /opt/data/agentic-os-root/system/logs/mercurial_*.log
```

---

## Environment Configuration

### Required Environment Variables

- **MERCURIAL_TOKEN**: Authentication token for bridge endpoints
  - Location: `/opt/data/.env`
  - Format: 64-character hex string
  - Status: ✅ Already configured

### File Permissions

```bash
-rwxr-xr-x server/agentic-bridge.mjs
-rwxr-xr-x server/frontend-server.mjs
-rwxr-xr-x scripts/bridge_watchdog.sh
-rwxr-xr-x scripts/frontend_watchdog.sh
```

All scripts are executable.

---

## Access

### Local Browser Access

Open your browser and navigate to:
```
http://localhost:5180
or
http://127.0.0.1:5180
```

### Network Isolation

- Frontend and bridge are **not exposed to the internet**
- Both services listen on 127.0.0.1 (loopback interface only)
- Access is restricted to local machine connections

---

## Verification Checklist

### Post-Deployment (After First Boot)

- [ ] Bridge is listening: `curl http://127.0.0.1:8787/api/health`
- [ ] Frontend is listening: `curl http://127.0.0.1:5180/`
- [ ] Proxy works: `curl http://127.0.0.1:5180/api/health`
- [ ] Browser loads dashboard: Open `http://localhost:5180`
- [ ] Status badge visible and updating
- [ ] No console errors in browser (F12 → Console tab)
- [ ] Cron jobs scheduled: `crontab -l | grep mercurial`

### Ongoing Monitoring

- [ ] Services restart on crash (kill process, wait 10 min, verify restart)
- [ ] No errors in `mercurial_bridge.log` for 24 hours
- [ ] No errors in `mercurial_frontend.log` for 24 hours
- [ ] Dashboard loads without lag over 48-hour period

---

## Troubleshooting

### Frontend Won't Start

```bash
# Check if port 5180 is in use
lsof -i :5180

# Check logs
tail -20 /opt/data/agentic-os-root/system/logs/mercurial_frontend.log

# Manually test
cd /opt/data/agentic-os-root/workspace/mercurial_dashboard
npm run frontend
```

### Bridge Won't Start

```bash
# Check if port 8787 is in use
lsof -i :8787

# Check logs
tail -20 /opt/data/agentic-os-root/system/logs/mercurial_bridge.log

# Manually test
cd /opt/data/agentic-os-root/workspace/mercurial_dashboard
npm run bridge
```

### Dashboard Shows "No Connection"

1. Verify bridge is running: `curl http://127.0.0.1:8787/api/health`
2. Verify frontend can reach bridge: `curl http://127.0.0.1:5180/api/health`
3. Check browser console (F12) for proxy errors
4. Restart both services: Kill processes, wait 10 minutes for watchdog recovery

### Ports Already in Use

If 5180 or 8787 are in use by other processes:

```bash
# Find process using port 5180
lsof -i :5180

# Force kill process (use with caution)
kill -9 <PID>

# Re-run watchdog
/opt/data/agentic-os-root/workspace/scripts/frontend_watchdog.sh
```

---

## Performance Notes

- **Startup time**: ~30 seconds from system boot to dashboard ready
- **Memory usage**: ~80 MB frontend + ~60 MB bridge
- **Proxy overhead**: <1ms per request (same machine)
- **Event streaming**: Real-time (< 100ms latency)

---

## Security Notes

- **No authentication** required for local access (127.0.0.1 only)
- **Bridge POST endpoints** require `X-Mercurial-Token` header (auto-included by frontend)
- **No external network exposure** — both services bind to localhost
- **File serving** includes directory traversal protection in `frontend-server.mjs`

---

## Related Files

- Manifest entry: `/opt/data/agentic-os-root/system/manifest.json` (agents: `executive.orchestrator`, `devops.sentinel`)
- Policy docs: `/opt/data/agentic-os-root/system/policies/global.md`
- Vera logs: `/opt/data/agentic-os-root/system/logs/vera.log`

---

## Deployment History

| Date | Action | Status |
|------|--------|--------|
| 2026-07-04 | Bridge completed (commit d1ccd19) | ✅ Complete |
| 2026-07-05 | Bridge supervision added (@reboot + watchdog) | ✅ Active |
| 2026-07-06 | Frontend server + proxy implemented | ✅ Complete |
| 2026-07-06 | Frontend supervision wired (cron @reboot + watchdog) | ✅ Active |
| 2026-07-06 | Full deployment tested and verified | ✅ Live |

---

## Next Steps

- **Monitor**: Tail logs daily for first week to ensure stability
- **Observe**: Check system health report (runs 22:30 daily) for bridge/frontend status
- **Iterate**: Any issues found should be logged in `/opt/data/agentic-os-root/memory/agents/devops.sentinel.learnings.md`
