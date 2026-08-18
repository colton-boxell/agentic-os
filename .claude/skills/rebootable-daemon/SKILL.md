---
name: rebootable-daemon
description: Use when standing up any long-running daemon/service in this container (a Flask/HTTP listener, a socket server, a poller loop) that needs to survive crashes and reboots — and whenever a daemon "isn't running after a reboot" or "died and didn't come back" is reported, or a PROJECT.yaml declares `automation: {type: daemon}`. This container has no systemd (`systemctl` fails outright) and cron's `@reboot` is a one-shot trap — installing or editing an `@reboot` line while cron is already running silently never fires it until the next real reboot, with zero error output. Trigger this even if the user just says "start this as a service" or "make sure X stays running" — a bare `@reboot` line alone is not a safe answer here.
---

# Rebootable Daemon

## Why this exists

`payhip_webhook.py` had a single `@reboot` cron line and a `*.service`
systemd unit file that looked complete but wasn't wired to anything real.
On 2026-08-16 the crontab was re-edited (the `@reboot` line re-added) while
cron had already been running since the last actual boot on 2026-08-12.
`@reboot` fires once, at the moment cron's own daemon starts — not when the
crontab file changes. The line silently never ran. There was no error, no
log entry, no alert. The receiver had been dead for roughly six weeks
before anyone noticed, because nothing was checking.

Two things about this container make the naive approach fail:

1. **No systemd.** `systemctl status <anything>` returns "System has not
   been booted with systemd as init system (PID 1). Can't operate." Any
   `.service` unit file you find under `/etc/systemd/system/` is vestigial
   — it does nothing here. Cron (`/usr/sbin/cron`, PID varies) is the only
   real process supervisor available.
2. **`@reboot` is a one-shot trap, not a supervisor.** It runs exactly once
   per real boot. It does not re-run if you edit the crontab mid-uptime, it
   does not restart the process if it crashes later, and a missed or failed
   fire produces no signal at all.

## The rule

Never ship a daemon in this OS with only a bare `@reboot` line. Every
daemon gets a paired **watchdog script**, installed on cron twice:

```cron
@reboot sleep <N> && /path/to/xyz_watchdog.sh >> system/logs/xyz_watchdog.log 2>&1
*/10 * * * * /path/to/xyz_watchdog.sh >> system/logs/xyz_watchdog.log 2>&1
```

- The `@reboot` line gives a fast start right after a real boot.
- The `*/10 * * * *` line is what actually makes it self-healing: it
  catches a crash, a missed/failed `@reboot` fire (exactly what happened to
  payhip_webhook), or a process that was manually killed and forgotten.
  10 minutes is the house default (matches `bridge_watchdog.sh`); tighten
  it if the daemon is latency-sensitive, but don't go below ~2 minutes or
  the watchdog itself becomes cron-scheduling noise.

This is the standard answer to ARCHITECTURE.md tenet 2 (self-healing) for
long-running daemons — where a one-shot script states `recovery_behavior:
retry_safe`, a daemon states "a recurring watchdog restarts it," and the
PROJECT.yaml's `automation` block should say so explicitly.

## How to build one

### 1. The daemon itself

No special requirements beyond exposing a cheap way to check it's alive.
For an HTTP service, add a `/health` route that returns fast (no DB calls,
no external requests) — see `payhip_webhook.py`'s `/health` endpoint. For a
non-HTTP daemon (a poller, a socket listener with no HTTP surface), the
watchdog will need a `pgrep -f` check instead — see the gotcha below.

### 2. The watchdog script — copy this template

This is `bridge_watchdog.sh` verbatim, the canonical example (also see
`workspace/scripts/payhip_webhook_watchdog.sh` for a second real instance).
Copy it, then change the four marked lines:

```bash
#!/usr/bin/env bash
OS_ROOT="${OS_ROOT:-/opt/data/agentic-os-root}"
WORKSPACE="${WORKSPACE:-$OS_ROOT/workspace}"
# <name>_watchdog.sh — ensures <daemon> is running; starts it if not.
# Cron: @reboot (initial start) + */10 * * * * (crash/missed-boot recovery)
set -euo pipefail
source "$OS_ROOT/system/scripts/lib/common.sh"

DAEMON_ENTRY="${WORKSPACE}/<project>/<entrypoint>"   # 1: what to run
DAEMON_LOG="$OS_ROOT/system/logs/<name>.log"          # 2: where its stdout/stderr goes
LOG_TAG="[<name>_watchdog]"

# 3: health check — swap for a pgrep check if there's no HTTP endpoint
if curl -sf --max-time 3 http://127.0.0.1:<PORT>/health > /dev/null 2>&1; then
    echo "$LOG_TAG healthy on :<PORT>"
    emit_event fetch ok "port=<PORT> status=healthy"
    exit 0
fi

echo "$LOG_TAG not responding — starting"
emit_event fetch ok "port=<PORT> status=down_restarting"
nohup python3 "$DAEMON_ENTRY" >> "$DAEMON_LOG" 2>&1 &   # 4: start command

for i in $(seq 1 10); do
    sleep 1
    if curl -sf --max-time 2 http://127.0.0.1:<PORT>/health > /dev/null 2>&1; then
        echo "$LOG_TAG started (${i}s)"
        emit_event write ok "port=<PORT> status=started elapsed=${i}s"
        exit 0
    fi
done

echo "$LOG_TAG ERROR: failed to start within 10s" >&2
emit_event write error "port=<PORT> status=start_failed"
exit 1
```

Notes on the template:

- `source lib/common.sh` gets you `emit_event()` for the OS's structured
  event log (`system/logs/events.jsonl`) and `$OS_ROOT`/`$WORKSPACE` for
  free — every automation script in this repo does this, not just
  watchdogs.
- The poll-with-timeout loop after starting matters: `nohup ... &` returns
  immediately, before the process has actually bound its port. Don't report
  success until the health check actually passes.
- `nohup ... & ; disown` (or just `&` inside a script cron already detaches)
  is enough — you don't need `setsid` or a second-level daemonizer here.

**No HTTP endpoint?** Replace the `curl` health check with a process check:

```bash
if pgrep -f "python3 .*<entrypoint>" > /dev/null; then
    echo "$LOG_TAG process alive"; emit_event fetch ok "status=healthy"; exit 0
fi
```
Be careful here — `pgrep -f` matching too loosely can match the watchdog's
own invocation or an unrelated process with a similar path; anchor the
pattern on something distinctive (a unique script path or argument), and
prefer the HTTP `/health` route whenever the daemon can reasonably have one.

### 3. Install both cron lines

```bash
crontab -l > /tmp/crontab.bak
# edit: replace/add the @reboot line, add the */10 line right after it
crontab /tmp/crontab.new
crontab -l   # verify both lines landed
```

Then **run the watchdog once by hand** immediately after installing it —
don't wait for the next cron tick or reboot to find out whether it works:

```bash
bash workspace/scripts/<name>_watchdog.sh
curl -sf http://127.0.0.1:<PORT>/health   # confirm it actually answers
```

### 4. Wire it into PROJECT.yaml / manifest.json

If the daemon is a registered agent, its `automation` block should name the
watchdog as the recovery mechanism, not the bare entrypoint:

```yaml
automation:
  type: daemon
  command: workspace/scripts/<name>_watchdog.sh
  schedule: "@reboot + */10 * * * *"
  log: system/logs/<name>.log
recovery_behavior: "recurring watchdog (*/10 * * * *) health-checks and restarts on failure or missed boot-fire"
```

Delete any stale `*.service` systemd unit file you find for the same
daemon, or leave a one-line comment noting it's dead — a `.service` file
sitting next to a working cron watchdog reads as "this is managed by
systemd," which is false in this container and will mislead the next
person who checks `systemctl status` and gets a confusing error instead of
an answer.

## Checklist

- [ ] Daemon exposes a fast, dependency-free health check (`/health` route
      or a distinctive process pattern for `pgrep -f`).
- [ ] Watchdog script written from the template above, health-checks first,
      starts via `nohup` only if unhealthy, confirms success before exiting.
- [ ] Watchdog installed on **both** `@reboot` and a recurring interval
      (`*/10 * * * *` default) — never `@reboot` alone.
- [ ] Ran the watchdog by hand once after installing, confirmed the health
      check actually passes.
- [ ] Any stale `.service` systemd file for the same daemon deleted or
      flagged as dead (systemd doesn't run in this container).
- [ ] PROJECT.yaml's `automation`/`recovery_behavior` names the watchdog as
      the crash-recovery path (tenet 2, self-healing).
