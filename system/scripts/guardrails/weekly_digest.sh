#!/usr/bin/env bash
# weekly_digest.sh — guardrail suite weekly digest (cron, weekly, pre-Sunday-brief).
#
# Summarizes the last 7 days of guardrail activity into a single markdown file
# under system/logs/digests/. Four event classes are reported:
#   1. promotions  — auto-promoted rules that passed the gate
#   2. expiries    — rules swept out past TTL and archived by ttl_sweep
#   3. prunes      — registrar (devops.registrar, merged with former hr.curator
#                    2026-08-16) removals via WP2 archive mechanics
#   4. rejected    — protected-section edit attempts blocked by the enforcer
#
# Sources: system/logs/guardrails.log + system/logs/promotions.log (structured,
# tab-separated: <iso_ts>\t<agent>\t<tool>\t<action>\t<outcome>[\tdetail...]).
# Each digest carries a per-rule human kill-switch footer.
#
# cron-READY: installs nothing. Idempotent for a given window (re-running the
# same week overwrites that week's digest deterministically). TZ America/Edmonton.
#
# Usage:  weekly_digest.sh [--now YYYY-MM-DD] [--days N]
set -euo pipefail

OS_ROOT="${OS_ROOT:-/opt/data/agentic-os-root}"
# shellcheck source=/dev/null
source "${OS_ROOT}/system/scripts/lib/common.sh"

export TZ="America/Edmonton"

GUARD_LOG="${OS_ROOT}/system/logs/guardrails.log"
PROMO_LOG="${OS_ROOT}/system/logs/promotions.log"
DIGEST_DIR="${OS_ROOT}/system/logs/digests"
SELF_LOG="${OS_ROOT}/system/logs/guardrails.log"
AGENT_ID="engineering.platform"

NOW=""
DAYS=7
while [[ $# -gt 0 ]]; do
  case "$1" in
    --now) NOW="$2"; shift 2;;
    --days) DAYS="$2"; shift 2;;
    *) echo "unknown arg: $1" >&2; exit 1;;
  esac
done

if [[ -n "$NOW" ]]; then
  now_epoch=$(date -d "$NOW" +%s)
else
  now_epoch=$(date +%s)
fi
now_date=$(date -d "@${now_epoch}" +%Y-%m-%d)
since_epoch=$(( now_epoch - DAYS*86400 ))
since_date=$(date -d "@${since_epoch}" +%Y-%m-%d)

log_line() {
  local action="$1" outcome="$2" detail="${3:-}"
  mkdir -p "$(dirname "$SELF_LOG")"
  local ts; ts=$(date +%Y-%m-%dT%H:%M:%S)
  local line="${ts}	${AGENT_ID}	weekly_digest	${action}	${outcome}"
  [[ -n "$detail" ]] && line="${line}	${detail}"
  printf '%s\n' "$line" >> "$SELF_LOG"
}

# in_window <iso_ts> — true if the log timestamp (col 1) is within [since, now].
# Compares date portion (YYYY-MM-DD) lexicographically, which is chronological.
in_window() {
  local d="${1:0:10}"
  [[ "$d" > "$since_date" || "$d" == "$since_date" ]] && \
  [[ "$d" < "$now_date"   || "$d" == "$now_date"   ]]
}

# collect <logfile> <awk_filter> — emit windowed matching lines as markdown bullets.
# awk_filter is an awk boolean over $4 (action) / $5 (outcome).
collect() {
  local file="$1" filter="$2"
  [[ -f "$file" ]] || return 0
  awk -F'\t' -v since="$since_date" -v now="$now_date" \
    "{ d=substr(\$1,1,10); if (d>=since && d<=now && ($filter)) print }" "$file"
}

mkdir -p "$DIGEST_DIR"
OUT="${DIGEST_DIR}/${now_date}-guardrail-digest.md"

fmt() {
  # Turn tab-separated structured lines into readable bullets.
  awk -F'\t' '{
    detail="";
    for (i=6;i<=NF;i++) detail=detail (i>6?" ":"") $i;
    printf("- `%s` **%s** (%s/%s) %s\n", $1, $2, $4, $5, detail);
  }'
}

promotions=$(collect "$PROMO_LOG" '$4=="approved"')
expiries=$(collect "$GUARD_LOG" '$4=="expire"')
prunes=$(collect "$GUARD_LOG" '$4=="prune"')
rejected=$(collect "$GUARD_LOG" '$4=="check" && $5=="rejected"')

count() { [[ -z "$1" ]] && echo 0 || printf '%s\n' "$1" | grep -c . ; }

{
  echo "# Guardrail Weekly Digest"
  echo
  echo "**Window:** ${since_date} → ${now_date} (${DAYS}d) · generated $(date +%Y-%m-%dT%H:%M:%S) America/Edmonton"
  echo
  echo "| Event class | Count |"
  echo "|---|---|"
  echo "| Promotions | $(count "$promotions") |"
  echo "| Expiries | $(count "$expiries") |"
  echo "| Prunes (curator) | $(count "$prunes") |"
  echo "| Rejected protected-section attempts | $(count "$rejected") |"
  echo

  echo "## Promotions"
  echo
  if [[ -n "$promotions" ]]; then printf '%s\n' "$promotions" | fmt; else echo "_none this window_"; fi
  echo
  echo "## Expiries (TTL swept → archived)"
  echo
  if [[ -n "$expiries" ]]; then printf '%s\n' "$expiries" | fmt; else echo "_none this window_"; fi
  echo
  echo "## Prunes (curator)"
  echo
  if [[ -n "$prunes" ]]; then printf '%s\n' "$prunes" | fmt; else echo "_none this window_"; fi
  echo
  echo "## Rejected protected-section attempts"
  echo
  if [[ -n "$rejected" ]]; then printf '%s\n' "$rejected" | fmt; else echo "_none this window_"; fi
  echo
  echo "---"
  echo
  echo "## Kill switch (human control)"
  echo
  echo "Every auto-promoted rule is reversible. Review the *curated* state above, then:"
  echo
  echo "- **Reverse one promotion:** delete its stamped block"
  echo "  (\`<!-- promoted: <date> ttl: 30d slug: <slug> -->\` + body) from the agent's"
  echo "  \`workspace/<agent>/SOUL.md\`. It will not re-promote for ${DAYS} days (rate limit)."
  echo "- **Restore an expired/pruned rule:** move its file back from"
  echo "  \`memory/archive/<agent_id>/<date>-<slug>.md\` into the SOUL.md (archived, never deleted)."
  echo "- **Full stop — halt all business automation:** run"
  echo "  \`system/scripts/guardrails/killswitch.sh\` (comments out business-division"
  echo "  cron lines and memos every C-suite inbox)."
  echo
  echo "_Generated by weekly_digest.sh — do not hand-edit; regenerate with the same --now to reproduce._"
} > "$OUT"

log_line "digest" "written" "file=$(realpath --relative-to="$OS_ROOT" "$OUT") promotions=$(count "$promotions") expiries=$(count "$expiries") prunes=$(count "$prunes") rejected=$(count "$rejected")"
echo "wrote ${OUT}"
