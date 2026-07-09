# common.sh — shared helpers for Agentic OS automation scripts.
# Usage:  source /path/to/kit/system/scripts/lib/common.sh

OS_ROOT="${OS_ROOT:-$(cd "$(dirname "${BASH_SOURCE[0]}")/../../.." && pwd)}"
WORKSPACE="${WORKSPACE:-$OS_ROOT/workspace}"
export OS_ROOT WORKSPACE

# load_env [file] — export every var in an env file (default $OS_ROOT/.env)
load_env() {
  local file="${1:-$OS_ROOT/.env}"
  [[ -r "$file" ]] || { echo "[common] ERROR: env file unreadable: $file" >&2; return 1; }
  set -a
  # shellcheck disable=SC1090
  source "$file"
  set +a
}

# telegram_send "message" — send to configured chat; retries once; nonzero on failure.
# Requires TELEGRAM_BOT_TOKEN and TELEGRAM_CHAT_ID in env or $OS_ROOT/.env.
telegram_send() {
  local msg="${1:-}"
  [[ -n "$msg" ]] || { echo "[common] telegram_send: empty message" >&2; return 1; }

  # Load from env file if tokens not already in environment
  if [[ -z "${TELEGRAM_BOT_TOKEN:-}" || -z "${TELEGRAM_CHAT_ID:-}" ]]; then
    load_env "$OS_ROOT/.env" 2>/dev/null || true
  fi

  local token="${TELEGRAM_BOT_TOKEN:-}"
  local chat_id="${TELEGRAM_CHAT_ID:-}"
  [[ -n "$token" ]] || { echo "[common] telegram_send: TELEGRAM_BOT_TOKEN not set" >&2; return 1; }
  [[ -n "$chat_id" ]] || { echo "[common] telegram_send: TELEGRAM_CHAT_ID not set" >&2; return 1; }

  local payload
  payload=$(python3 -c 'import json,os,sys; print(json.dumps({"chat_id": os.environ["TG_CHAT"], "text": sys.stdin.read()}))' \
    <<< "$msg" TG_CHAT="$chat_id") || return 1

  local resp attempt http_code
  resp=$(umask 077 && mktemp -t telegram_send_resp.XXXXXX) || return 1
  for attempt in 1 2; do
    http_code=$(curl -s -o "$resp" -w "%{http_code}" --max-time 30 \
      -X POST "https://api.telegram.org/bot${token}/sendMessage" \
      -H "Content-Type: application/json" -d "$payload") || http_code="000"
    if [[ "$http_code" == "200" ]]; then
      rm -f "$resp"
      return 0
    fi
    echo "[common] telegram_send: HTTP $http_code (attempt $attempt/2)" >&2
    [[ $attempt -lt 2 ]] && sleep 10
  done
  cat "$resp" >&2 2>/dev/null
  rm -f "$resp"
  return 1
}

# hermes_call_with_retry <max_attempts> <timeout_s> <sleep_s> -- <cmd...>
hermes_call_with_retry() {
  local max="$1" tmo="$2" pause="$3"; shift 3
  [[ "${1:-}" == "--" ]] && shift
  local attempt=0 out rc
  while [[ $attempt -lt $max ]]; do
    attempt=$((attempt + 1))
    if out=$(timeout "$tmo" "$@"); then
      printf '%s\n' "$out"
      return 0
    else
      rc=$?
    fi
    echo "[common] attempt $attempt/$max failed (exit $rc)" >&2
    [[ $attempt -lt $max ]] && sleep "$pause"
  done
  return 1
}

# with_lock <name> — exclusive non-blocking lock; exits 0 (skip) if already held.
with_lock() {
  local name="$1"
  mkdir -p "${OS_ROOT}/system/locks"
  exec 9>"${OS_ROOT}/system/locks/${name}.lock"
  if ! flock -n 9; then
    echo "[common] ${name}: another instance is running — skipping"
    exit 0
  fi
}
