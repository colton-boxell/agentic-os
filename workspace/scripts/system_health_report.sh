#!/usr/bin/env bash
# System Health Report — Nightly → Telegram for HITL approval
# Schedule: 30 22 * * * (10:30 PM daily)
#
# Usage:    ./system_health_report.sh
# Testing:  DATE_OVERRIDE=2026-06-27 ./system_health_report.sh

set -euo pipefail

# ── Config ─────────────────────────────────────────────────────────────────
export HERMES_HOME="/opt/data"
OS_ROOT="${OS_ROOT:-${HERMES_HOME}/agentic-os-root}"
WORKSPACE="${WORKSPACE:-$OS_ROOT/workspace}"
HERMES_BIN="${HERMES_BIN:-/opt/hermes/.venv/bin/hermes}"
ENV_FILE="/opt/data/home/.claude/channels/telegram/.env"
TELEGRAM_BOT_TOKEN="$(grep -m1 TELEGRAM_BOT_TOKEN "$ENV_FILE" | cut -d= -f2 | tr -d '[:space:]')"
TELEGRAM_CHAT_ID="6642482228"
LOG_TAG="[health_report]"
TARGET_DATE="${DATE_OVERRIDE:-$(TZ=America/Edmonton date +%Y-%m-%d)}"
OUT_FILE="${OS_ROOT}/data/system/health_report/nightly_${TARGET_DATE}.md"

# Temp dir for JSON data exchange
TMPDIR=$(mktemp -d)
trap 'rm -rf "$TMPDIR"' EXIT

# ── Pre-flight ─────────────────────────────────────────────────────────────
"${OS_ROOT}/system/scripts/preflight.sh" system_health_report || exit 1

echo "$LOG_TAG Running health check for $TARGET_DATE"

# ── Health Checks (5 infrastructure/connectivity checks only) ──────────────

# 1. Disk Space
DISK_INFO=$(df /opt/data --output=avail,pcent -BM | tail -1)
DISK_FREE_MB=$(echo "$DISK_INFO" | awk '{print $1}' | tr -d 'M')
DISK_USE_PCT=$(echo "$DISK_INFO" | awk '{print $2}' | tr -d '%')

# 2. Vector Index Age
VECTOR_AGE_DAYS=0
if [[ -f "$OS_ROOT/memory/vectors/index.db" ]]; then
    VECTOR_AGE_DAYS=$(( ( $(date +%s) - $(date -r "$OS_ROOT/memory/vectors/index.db" +%s) ) / 86400 ))
fi

# 3. API Key Presence Check
python3 - <<'PYEOF' > "$TMPDIR/api_keys.json"
import os, json

def check_keys(env_path, keys):
    results = {}
    if os.path.exists(env_path):
        with open(env_path) as f:
            content = f.read()
        lines_list = [l for l in content.splitlines() if not l.strip().startswith('#')]
        clean_content = '\n'.join(lines_list)
        for k in keys:
            val = clean_content.split(k+'=')[1].split('\n')[0].strip() if k in clean_content else ''
            results[k] = "SET" if len(val) > 10 else "MISSING"
    else:
        for k in keys:
            results[k] = "NO_ENV_FILE"
    return results

results = {}
results.update(check_keys("/opt/data/.env", ["OPENROUTER_API_KEY", "TELEGRAM_BOT_TOKEN", "FIRECRAWL_API_KEY"]))
# APCA keys intentionally not checked here — the live Alpaca call below proves them.
print(json.dumps(results))
PYEOF
API_KEYS=$(cat "$TMPDIR/api_keys.json")

# 4. Trading System Health (Alpaca paper API)
TRADING_HEALTH=""
if [[ -f "${WORKSPACE}/trading/.env" ]]; then
    source "${WORKSPACE}/trading/.env"
    python3 - <<'PYEOF' > "$TMPDIR/trading_health.txt"
import os, requests, json, time
key = os.environ.get('APCA_API_KEY_ID', '')
secret = os.environ.get('APCA_API_SECRET_KEY', '')
base = 'https://paper-api.alpaca.markets'
hdr = {'APCA-API-KEY-ID': key, 'APCA-API-SECRET-KEY': secret}
start = time.time()
try:
    acct = requests.get(f"{base}/v2/account", headers=hdr, timeout=10).json()
    elapsed = time.time() - start
    equity = float(acct.get('equity', 0))
    status = acct.get('status', 'UNKNOWN')
    if elapsed < 5 and equity > 0 and status == 'ACTIVE':
        print(f"OK: equity=${equity:,.2f}, status={status}, latency={elapsed:.1f}s")
    elif elapsed < 15:
        print(f"DEGRADED: equity=${equity:,.2f}, status={status}, latency={elapsed:.1f}s")
    else:
        print(f"CRITICAL: latency={elapsed:.1f}s")
except Exception as e:
    print(f"CRITICAL: {e}")
PYEOF
    TRADING_HEALTH=$(cat "$TMPDIR/trading_health.txt")
else
    TRADING_HEALTH="SKIP: no trading .env"
fi

# 5. Telegram Daemon Process (Hermes poller)
if ps -eo pid,cmd | grep 'telegram_daemon.py' | grep 'hermes/venv/bin/python' | grep -qv grep; then
    TG_DAEMON="OK: daemon running"
else
    TG_DAEMON="CRITICAL: daemon not running"
fi

# 6. OmniRoute Proxy Health
OMNIROUTE_RESP=$(curl -s --max-time 5 http://127.0.0.1:20128/api/monitoring/health 2>/dev/null || true)
if echo "$OMNIROUTE_RESP" | grep -q '"status":"healthy"'; then
    OMNIROUTE_ACTIVE=$(echo "$OMNIROUTE_RESP" | python3 -c "import sys,json; d=json.load(sys.stdin); print(d.get('providerSummary',{}).get('activeCount','?'))" 2>/dev/null || echo '?')
    OMNIROUTE_HEALTH="OK: healthy, ${OMNIROUTE_ACTIVE} active providers"
else
    OMNIROUTE_HEALTH="CRITICAL: proxy unreachable or unhealthy"
fi

# 7. Telegram Delivery Test (send a silent test, or just verify token format)
TG_DELIVERY="OK: token format valid"
if [[ -z "$TELEGRAM_BOT_TOKEN" || ${#TELEGRAM_BOT_TOKEN} -lt 30 ]]; then
    TG_DELIVERY="CRITICAL: bot token missing/invalid"
elif ! echo "$TELEGRAM_BOT_TOKEN" | grep -qE '^[0-9]+:[A-Za-z0-9_-]{30,}$'; then
    TG_DELIVERY="CRITICAL: bot token format invalid"
fi

# Export all variables for Python scripts
export API_KEYS DISK_FREE_MB DISK_USE_PCT VECTOR_AGE_DAYS TRADING_HEALTH TG_DELIVERY TARGET_DATE OS_ROOT TG_DAEMON OMNIROUTE_HEALTH

# ── Build Report ───────────────────────────────────────────────────────────
python3 - <<'PYEOF' > "$TMPDIR/report_body.txt"
import json, os, sys, time, subprocess as _sp
from datetime import datetime

api_keys = json.loads(os.environ.get('API_KEYS', '{}'))
os_root = os.environ.get('OS_ROOT', '/opt/data/agentic-os-root')
disk_free_mb = int(os.environ.get('DISK_FREE_MB', '0'))
disk_use_pct = int(os.environ.get('DISK_USE_PCT', '0'))
vector_age_days = int(os.environ.get('VECTOR_AGE_DAYS', '0'))
trading_health = os.environ.get('TRADING_HEALTH', '')
tg_delivery = os.environ.get('TG_DELIVERY', '')
tg_daemon = os.environ.get('TG_DAEMON', '')
omniroute_health = os.environ.get('OMNIROUTE_HEALTH', '')
target_date = os.environ.get('TARGET_DATE', '')

# Classify each check
def classify_disk(free_mb):
    if free_mb > 5000: return "🟢 HEALTHY"
    elif free_mb > 1000: return "🟡 DEGRADED"
    return "🔴 CRITICAL"

def classify_vector(age_days):
    if age_days <= 7: return "🟢 HEALTHY"
    elif age_days <= 14: return "🟡 DEGRADED"
    return "🔴 CRITICAL"

def classify_keys(keys):
    missing = [k for k,v in keys.items() if v != "SET"]
    if not missing: return "🟢 HEALTHY"
    elif len(missing) == 1: return "🟡 DEGRADED"
    return "🔴 CRITICAL"

def classify_tg(delivery):
    return "🟢 HEALTHY" if delivery.startswith("OK") else "🔴 CRITICAL"

# ── Orchestration checks: Vera pass age, Ren heartbeat age, vera.log errors ──
vera_age_min = None
try:
    lp = json.load(open(f"{os_root}/system/vera/state.json")).get("last_pass")
    if lp:
        vera_age_min = (time.time() - lp) / 60
except Exception:
    pass

ren_age_min = None
try:
    ren_log = f"{os_root}/system/logs/network_coordinator.log"
    with open(ren_log, "rb") as f:
        f.seek(max(0, os.path.getsize(ren_log) - 65536))
        for line in f.read().decode(errors="replace").splitlines():
            if "Heartbeat:" in line and line.startswith("["):
                try:
                    ts = datetime.strptime(
                        line[1:line.index("]")].replace("T", " "), "%Y-%m-%d %H:%M:%S")
                    ren_age_min = (datetime.now() - ts).total_seconds() / 60
                except ValueError:
                    continue
except Exception:
    pass

vera_errors = []
try:
    for line in open(f"{os_root}/system/logs/vera.log", errors="replace"):
        if line.startswith(f"[{target_date}") and "[ERROR]" in line:
            vera_errors.append(line.strip())
except Exception:
    pass

def classify_age(age_min, ok, degraded):
    if age_min is None: return "🔴 CRITICAL"
    if age_min <= ok: return "🟢 HEALTHY"
    if age_min <= degraded: return "🟡 DEGRADED"
    return "🔴 CRITICAL"

vera_status = classify_age(vera_age_min, 90, 360)      # hourly overnight cadence
ren_status = classify_age(ren_age_min, 10, 60)         # 1-min heartbeat
errors_status = ("🟢 HEALTHY" if not vera_errors
                 else "🟡 DEGRADED" if len(vera_errors) <= 5 else "🔴 CRITICAL")

disk_status = classify_disk(disk_free_mb)
vector_status = classify_vector(vector_age_days)
keys_status = classify_keys(api_keys)
tg_status = classify_tg(tg_delivery)
tg_daemon_status = classify_tg(tg_daemon)
omniroute_status = classify_tg(omniroute_health)

# Overall status — trading is mothballed, excluded from health scoring
statuses = [disk_status, vector_status, keys_status, tg_status,
            tg_daemon_status, omniroute_status, vera_status, ren_status, errors_status]
if "🔴 CRITICAL" in statuses:
    overall = "🔴 CRITICAL"
elif "🟡 DEGRADED" in statuses:
    overall = "🟡 DEGRADED"
else:
    overall = "🟢 HEALTHY"

lines = []
lines.append(f"System Health Report — {target_date}")
lines.append(f"Generated: {_sp.run(['date'], env={**os.environ, 'TZ': 'America/Edmonton'}, capture_output=True, text=True).stdout.strip()}")
lines.append(f"Period: Last 24 hours")
lines.append("")
lines.append(f"📊 Overall Status: {overall}")
lines.append("")
lines.append("💾 System Resources")
lines.append(f"  Disk Free: {disk_free_mb} MB — {disk_status}")
lines.append(f"  Disk Usage: {disk_use_pct}% used")
lines.append(f"  Vector Index Age: {vector_age_days} days — {vector_status}")
lines.append("")
lines.append("🔑 API Key Status")
for k, v in api_keys.items():
    emoji = "✅" if v == "SET" else "❌"
    lines.append(f"  {emoji} {k}: {v}")
lines.append(f"  {keys_status}")
lines.append("")
lines.append(f"📈 Trading: mothballed 2026-07-22, not counted in health ({trading_health})")
lines.append("")
lines.append("📱 Telegram")
lines.append(f"  Delivery: {tg_delivery} — {tg_status}")
lines.append(f"  Daemon: {tg_daemon} — {tg_daemon_status}")
lines.append("")
lines.append("🔀 OmniRoute Proxy")
lines.append(f"  {omniroute_health} — {omniroute_status}")
lines.append("")
lines.append("🤖 Orchestration")
fmt_age = lambda m: "never" if m is None else f"{m:.0f} min ago"
lines.append(f"  Vera last pass: {fmt_age(vera_age_min)} — {vera_status}")
lines.append(f"  Ren heartbeat: {fmt_age(ren_age_min)} — {ren_status}")
lines.append(f"  Vera errors today: {len(vera_errors)} — {errors_status}")
lines.append("")
lines.append("🚨 Action Items (Auto-detected)")

actions = []
if disk_free_mb < 5000:
    actions.append(f"- Disk space: {disk_free_mb} MB free — {'cleanup needed' if disk_free_mb < 1000 else 'monitor'}")
if vector_age_days > 7:
    actions.append(f"- Vector index: {vector_age_days} days old — run ingest_vectors.py")
missing_keys = [k for k,v in api_keys.items() if v != "SET"]
if missing_keys:
    actions.append(f"- API keys missing: {', '.join(missing_keys)}")
if tg_delivery.startswith("CRITICAL"):
    actions.append(f"- Telegram delivery: {tg_delivery}")
if tg_daemon.startswith("CRITICAL"):
    actions.append(f"- Telegram daemon: {tg_daemon} — check telegram-daemon-ops skill")
if omniroute_health.startswith("CRITICAL"):
    actions.append(f"- OmniRoute proxy: {omniroute_health} — check omniroute_health.sh")
if "HEALTHY" not in vera_status:
    actions.append(f"- Vera last pass {fmt_age(vera_age_min)} — check cron / orchestrator.sh")
if "HEALTHY" not in ren_status:
    actions.append(f"- Ren heartbeat {fmt_age(ren_age_min)} — check network_coordinator daemon")
if vera_errors:
    actions.append(f"- vera.log errors today ({len(vera_errors)}), first: {vera_errors[0][:120]}")

if actions:
    lines.extend(actions)
else:
    lines.append("  ✅ No critical action items detected")

print('\n'.join(lines))
PYEOF

REPORT_BODY=$(cat "$TMPDIR/report_body.txt")
MESSAGE="$REPORT_BODY"

if [[ "${DRY_RUN:-0}" == "1" ]]; then
    echo "$LOG_TAG DRY_RUN=1 — skipping archive write and Telegram send"
    echo "$MESSAGE"
    exit 0
fi

echo "$REPORT_BODY" > "${OUT_FILE}.tmp" && mv "${OUT_FILE}.tmp" "$OUT_FILE"

# ── Send to Telegram ───────────────────────────────────────────────────────
JSON_PAYLOAD=$(python3 -c "
import json, sys
msg = sys.stdin.read()
print(json.dumps({'chat_id': '$TELEGRAM_CHAT_ID', 'text': msg}))
" <<< "$MESSAGE")

HTTP_STATUS=$(curl -s -o /tmp/health_report_tg.json -w "%{http_code}" \
  -X POST "https://api.telegram.org/bot${TELEGRAM_BOT_TOKEN}/sendMessage" \
  -H "Content-Type: application/json" \
  -d "$JSON_PAYLOAD")

if [[ "$HTTP_STATUS" == "200" ]]; then
    echo "$LOG_TAG Health report sent to Telegram OK"
else
    echo "$LOG_TAG ERROR: Telegram API returned HTTP $HTTP_STATUS" >&2
    cat /tmp/health_report_tg.json >&2
    exit 1
fi

# ── Log Completion ─────────────────────────────────────────────────────────
echo "$LOG_TAG Nightly health report complete for $TARGET_DATE"
