#!/usr/bin/env bash
# killswitch.sh — incident-response organ: halt all business-division automation.
#
# One command that:
#   1. Reads the manifest, collects every automation script belonging to a
#      category:business agent.
#   2. Takes a snapshot of the current crontab, comments out (does not delete)
#      every line invoking one of those scripts, and reinstalls the crontab.
#      A timestamped backup of the pre-kill crontab is written to
#      system/logs/killswitch/ so the change is fully reversible.
#   3. Writes a `memo` bus message (ground-rule-3 schema) into every C-suite
#      inbox (finance.cfo, sales.cmo, engineering.lead) announcing the kill.
#
# Does NOT import any WP3 code — it writes the JSON memo files directly with
# mkdir -p. Deterministic, structured logging, TZ America/Edmonton, idempotent
# (re-running when everything is already commented is a no-op that still memos).
#
# Usage:
#   killswitch.sh [--dry-run] [--crontab-file FILE] [--manifest FILE]
#                 [--bus-dir DIR] [--no-memo]
#
#   --crontab-file  operate on FILE instead of the live `crontab -l` snapshot
#                   (does not reinstall when set — writes the modified file in place)
#   --dry-run       show what would change; touch nothing
set -euo pipefail

OS_ROOT="${OS_ROOT:-/opt/data/agentic-os-root}"
# shellcheck source=/dev/null
source "${OS_ROOT}/system/scripts/lib/common.sh"

export TZ="America/Edmonton"

MANIFEST="${OS_ROOT}/system/manifest.json"
BUS_DIR="${OS_ROOT}/system/bus"
LOG="${OS_ROOT}/system/logs/guardrails.log"
BACKUP_DIR="${OS_ROOT}/system/logs/killswitch"
AGENT_ID="engineering.platform"
CSUITE=("finance.cfo" "sales.cmo" "engineering.lead")

DRY_RUN=0
CRONTAB_FILE=""
NO_MEMO=0
while [[ $# -gt 0 ]]; do
  case "$1" in
    --dry-run) DRY_RUN=1; shift;;
    --crontab-file) CRONTAB_FILE="$2"; shift 2;;
    --manifest) MANIFEST="$2"; shift 2;;
    --bus-dir) BUS_DIR="$2"; shift 2;;
    --no-memo) NO_MEMO=1; shift;;
    *) echo "unknown arg: $1" >&2; exit 1;;
  esac
done

now_ts() { date +%Y-%m-%dT%H:%M:%S; }

log_line() {
  local action="$1" outcome="$2" detail="${3:-}"
  mkdir -p "$(dirname "$LOG")"
  local line; line="$(now_ts)	${AGENT_ID}	killswitch	${action}	${outcome}"
  [[ -n "$detail" ]] && line="${line}	${detail}"
  printf '%s\n' "$line" >> "$LOG"
}

# Collect business-division automation scripts from the manifest (one per line).
business_scripts() {
  MANIFEST="$MANIFEST" python3 - <<'PY'
import json, os
mf = os.environ["MANIFEST"]
try:
    m = json.load(open(mf))
except Exception:
    raise SystemExit(0)
agents = m.get("agents", m)
items = agents.items() if isinstance(agents, dict) else [(a.get("id"), a) for a in agents]
seen = set()
for _id, v in items:
    if not isinstance(v, dict):
        continue
    if v.get("category") != "business":
        continue
    autom = v.get("automation") or {}
    script = autom.get("script")
    if script and script not in seen:
        seen.add(script)
        print(script)
PY
}

mapfile -t SCRIPTS < <(business_scripts)

if [[ ${#SCRIPTS[@]} -eq 0 ]]; then
  log_line "collect" "empty" "no category:business automation scripts in manifest"
  echo "No business-division automation scripts found in manifest — nothing to disable."
fi

# --- Read the crontab snapshot ------------------------------------------------
CRON_SNAPSHOT="$(umask 077 && mktemp -t killswitch_cron.XXXXXX)"
trap 'rm -f "$CRON_SNAPSHOT"' EXIT

if [[ -n "$CRONTAB_FILE" ]]; then
  [[ -r "$CRONTAB_FILE" ]] || { echo "crontab file unreadable: $CRONTAB_FILE" >&2; exit 1; }
  cp "$CRONTAB_FILE" "$CRON_SNAPSHOT"
else
  crontab -l > "$CRON_SNAPSHOT" 2>/dev/null || true
fi

# --- Build the modified crontab: comment out lines invoking a business script -
MODIFIED="$(umask 077 && mktemp -t killswitch_new.XXXXXX)"
trap 'rm -f "$CRON_SNAPSHOT" "$MODIFIED"' EXIT

commented=0
while IFS= read -r line || [[ -n "$line" ]]; do
  match=0
  # Skip lines already commented out.
  if [[ "$line" != \#* ]]; then
    for s in "${SCRIPTS[@]}"; do
      if [[ "$line" == *"$s"* ]]; then match=1; break; fi
    done
  fi
  if [[ $match -eq 1 ]]; then
    printf '# KILLSWITCH %s disabled: %s\n' "$(date +%Y-%m-%d)" "$line" >> "$MODIFIED"
    commented=$((commented + 1))
  else
    printf '%s\n' "$line" >> "$MODIFIED"
  fi
done < "$CRON_SNAPSHOT"

echo "Business-division cron lines matched for disabling: ${commented}"

if [[ $DRY_RUN -eq 1 ]]; then
  echo "--- DRY RUN: proposed crontab ---"
  diff -u "$CRON_SNAPSHOT" "$MODIFIED" || true
  log_line "kill" "dry-run" "would_comment=${commented}"
else
  mkdir -p "$BACKUP_DIR"
  backup="${BACKUP_DIR}/crontab-$(date +%Y%m%dT%H%M%S).bak"
  cp "$CRON_SNAPSHOT" "$backup"
  if [[ -n "$CRONTAB_FILE" ]]; then
    cp "$MODIFIED" "$CRONTAB_FILE"
    echo "Wrote modified crontab file: $CRONTAB_FILE (backup: $backup)"
  else
    crontab "$MODIFIED"
    echo "Reinstalled live crontab (backup: $backup)"
  fi
  log_line "kill" "applied" "commented=${commented} backup=$(realpath --relative-to="$OS_ROOT" "$backup")"
fi

# --- Write a memo to every C-suite inbox (ground-rule-3 schema) ---------------
write_memo() {
  local recipient="$1" body="$2"
  local inbox="${BUS_DIR}/${recipient}/inbox"
  mkdir -p "$inbox"
  local ts; ts="$(now_ts)"
  local id="killswitch-$(date +%Y%m%dT%H%M%S)-${recipient//./_}-$$"
  local path="${inbox}/${ts//:/-}-${id}.json"
  MEMO_ID="$id" MEMO_TO="$recipient" MEMO_BODY="$body" MEMO_TS="$ts" \
    python3 - "$path" <<'PY'
import json, os, sys
msg = {
    "id": os.environ["MEMO_ID"],
    "from": "engineering.platform",
    "to": os.environ["MEMO_TO"],
    "subject": "KILL SWITCH ACTIVATED — business automation halted",
    "body": os.environ["MEMO_BODY"],
    "thread": None,
    "type": "memo",
    "ts": os.environ["MEMO_TS"],
}
tmp = sys.argv[1] + ".tmp"
with open(tmp, "w") as fh:
    json.dump(msg, fh, indent=2)
os.replace(tmp, sys.argv[1])
print(sys.argv[1])
PY
}

if [[ $NO_MEMO -eq 0 && $DRY_RUN -eq 0 ]]; then
  body="Kill switch fired at $(now_ts). ${commented} business-division cron line(s) commented out (backup retained under system/logs/killswitch/). Investigate before re-enabling. Restore by removing the '# KILLSWITCH ... disabled:' prefix or reinstalling the backup crontab."
  for r in "${CSUITE[@]}"; do
    p="$(write_memo "$r" "$body")"
    log_line "memo" "sent" "to=${r} file=$(realpath --relative-to="$OS_ROOT" "$p")"
  done
  echo "Memos delivered to C-suite inboxes: ${CSUITE[*]}"
elif [[ $DRY_RUN -eq 1 ]]; then
  echo "(dry-run: no memos written)"
fi

echo "Kill switch complete."
