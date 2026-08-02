#!/usr/bin/env bash
# Daily brief: synthesizes meal prep + workout of the day → Telegram
# Uses Hermes (OpenRouter/free) for inference; Telegram via Bot API curl.
# Usage:    ./daily_brief.sh
# Testing:  DATE_OVERRIDE=2026-06-15 ./daily_brief.sh
set -euo pipefail

# ── Config ─────────────────────────────────────────────────────────────────
export HERMES_HOME="/opt/data"                        # cron doesn't inherit this
OS_ROOT="${OS_ROOT:-${HERMES_HOME}/agentic-os-root}"
WORKSPACE="${WORKSPACE:-$OS_ROOT/workspace}"
RS_ROOT="${WORKSPACE}/research_synthesis"
HERMES_BIN="${HERMES_BIN:-/opt/hermes/.venv/bin/hermes}"
ENV_FILE="/opt/data/home/.claude/channels/telegram/.env"
TELEGRAM_BOT_TOKEN="$(grep -m1 TELEGRAM_BOT_TOKEN "$ENV_FILE" | cut -d= -f2 | tr -d '[:space:]')"
TELEGRAM_CHAT_ID="6642482228"
GROCERY_DIR="${WORKSPACE}/grocery_planning/weekly"
TRAINING_SCRIPT="${WORKSPACE}/scripts/training_today.py"
CAREER_MARKET_DIR="${OS_ROOT}/data/career"
LOG_TAG="[daily_brief]"

# ── Date resolution ─────────────────────────────────────────────────────────
TARGET_DATE="${DATE_OVERRIDE:-$(TZ=America/Edmonton date +%Y-%m-%d)}"
YEAR=$(date -d "$TARGET_DATE" +%Y)
WEEK=$(date -d "$TARGET_DATE" +%V)
DOW_LONG=$(date -d "$TARGET_DATE" +%A)
DOW_SHORT=$(date -d "$TARGET_DATE" +%a)

if [[ -n "${DATE_OVERRIDE:-}" ]]; then
  YESTERDAY=$(date -d "$DATE_OVERRIDE - 1 day" +%Y-%m-%d)
else
  YESTERDAY=$(TZ=America/Edmonton date -d "yesterday" +%Y-%m-%d)
fi

# ── Pre-flight ───────────────────────────────────────────────────────────────
"${OS_ROOT}/system/scripts/preflight.sh" daily_brief || exit 1

echo "$LOG_TAG Running for $TARGET_DATE ($DOW_LONG), career data from $YESTERDAY"

# ── Meal plan file ──────────────────────────────────────────────────────────
WEEK_FILE="$GROCERY_DIR/week_${YEAR}_W${WEEK}.md"
if [[ -f "$WEEK_FILE" ]]; then
  MEAL_CONTENT=$(cat "$WEEK_FILE")
else
  MEAL_CONTENT="No meal plan file found for week $YEAR-W$WEEK."
  echo "$LOG_TAG WARNING: $WEEK_FILE not found" >&2
fi

# ── Martial arts schedule ───────────────────────────────────────────────────
MA_CONTENT=$(python3 "$TRAINING_SCRIPT" "$TARGET_DATE")
echo "$LOG_TAG Training resolved: $(echo "$MA_CONTENT" | head -1)"

# ── Cross-agent context (vector index query) ─────────────────────────────────
VECTOR_CONTEXT=""
INGEST_SCRIPT="${OS_ROOT}/system/scripts/ingest_vectors.py"
if [[ -f "${OS_ROOT}/memory/vectors/index.db" ]]; then
  VECTOR_CONTEXT=$(/usr/bin/python3 "$INGEST_SCRIPT" \
    --query "Jordan priority role credential stack" \
    --collection agent_memory --results 2 2>/dev/null | head -20) || true
  echo "$LOG_TAG Cross-agent context: $(echo "$VECTOR_CONTEXT" | wc -l) lines from vector index"
fi

# ── Career opportunities: prefer Jordan's strategic brief, fall back to Priya's raw output ──
# Jordan runs at 10:30 AM (after Priya at 10 AM) and writes the strategic layer.
JORDAN_DATED="$CAREER_MARKET_DIR/jordan_brief_${YESTERDAY}.md"
JORDAN_TODAY="$CAREER_MARKET_DIR/jordan_brief_today.md"
PRIYA_DATED="$CAREER_MARKET_DIR/top_roles_${YESTERDAY}.md"
PRIYA_TODAY="$CAREER_MARKET_DIR/top_roles_today.md"

if [[ -f "$JORDAN_DATED" ]]; then
  CAREER_CONTENT=$(cat "$JORDAN_DATED")
  echo "$LOG_TAG Career: Jordan brief for $YESTERDAY ($(wc -l < "$JORDAN_DATED") lines)"
elif [[ -f "$JORDAN_TODAY" ]]; then
  CAREER_CONTENT=$(cat "$JORDAN_TODAY")
  echo "$LOG_TAG Career: Jordan brief (today fallback, $(wc -l < "$JORDAN_TODAY") lines)"
elif [[ -f "$PRIYA_DATED" ]]; then
  CAREER_CONTENT=$(cat "$PRIYA_DATED")
  echo "$LOG_TAG Career: Priya raw output for $YESTERDAY — Jordan brief not found"
elif [[ -f "$PRIYA_TODAY" ]]; then
  CAREER_CONTENT=$(cat "$PRIYA_TODAY")
  echo "$LOG_TAG Career: Priya raw fallback — no Jordan brief available"
else
  CAREER_CONTENT=""
  echo "$LOG_TAG No career content found — skipping career section"
fi

# ── Trading opening snapshot ────────────────────────────────────────────────
TRADING_ENV="${WORKSPACE}/trading/.env"
TRADING_CONTENT=""
if [[ -f "$TRADING_ENV" ]]; then
  source "$TRADING_ENV"
  TRADING_CONTENT=$(python3 - <<'PYEOF'
import os, requests, json

key    = os.environ.get('APCA_API_KEY_ID', '')
secret = os.environ.get('APCA_API_SECRET_KEY', '')
base   = 'https://paper-api.alpaca.markets'
hdr    = {'APCA-API-KEY-ID': key, 'APCA-API-SECRET-KEY': secret}

try:
    acct = requests.get(f"{base}/v2/account", headers=hdr, timeout=10).json()
    equity     = float(acct.get('equity', 0))
    last_eq    = float(acct.get('last_equity', equity))
    day_pnl    = equity - last_eq
    day_pct    = (day_pnl / last_eq * 100) if last_eq else 0
    buying_pwr = float(acct.get('buying_power', 0))

    positions = requests.get(f"{base}/v2/positions", headers=hdr, timeout=10).json()
    if isinstance(positions, list) and positions:
        pos_lines = []
        for p in positions:
            sym    = p.get('symbol', '?')
            qty    = p.get('qty', '0')
            side   = p.get('side', '')
            unreal = float(p.get('unrealized_pl', 0))
            sign   = '+' if unreal >= 0 else ''
            pos_lines.append(f"  {sym} {qty} {side}  ({sign}${unreal:.2f} unreal.)")
        pos_text = '\n'.join(pos_lines)
    else:
        pos_text = '  No open positions'

    sign = '+' if day_pnl >= 0 else ''
    print(f"Equity: ${equity:,.2f}  ({sign}${day_pnl:.2f} / {sign}{day_pct:.2f}% today)")
    print(f"Buying power: ${buying_pwr:,.2f}")
    print(f"Open positions:\n{pos_text}")
except Exception as e:
    print(f"(Trading data unavailable: {e})")
PYEOF
  )
  echo "$LOG_TAG Trading snapshot fetched"
else
  TRADING_CONTENT="(Trading .env not found — skipping)"
  echo "$LOG_TAG No trading .env found — skipping trading section"
fi

# ── Amazon Storefront opportunity ───────────────────────────────────────────
AUDIT_FLAG=""
AUDIT_FLAG_FILE="${OS_ROOT}/data/audit/.last_run"
if [[ -f "$AUDIT_FLAG_FILE" ]]; then
  AUDIT_RUN_DATE=$(cat "$AUDIT_FLAG_FILE" | tr -d '[:space:]')
  AUDIT_AGE=$(( $(date +%s) - $(date -d "$AUDIT_RUN_DATE" +%s) ))
  if [[ $AUDIT_AGE -lt 86400 ]]; then
    AUDIT_FLAG="Code audit ran today — review: ${OS_ROOT}/data/audit/SUGGESTIONS.md"
    echo "$LOG_TAG Code audit flag detected (ran $AUDIT_RUN_DATE)"
  fi
fi

# ── Vera system flags ────────────────────────────────────────────────────────
VERA_FLAGS=""
VERA_FLAGS_FILE="${OS_ROOT}/system/vera/brief_flags.json"
if [[ -f "$VERA_FLAGS_FILE" ]]; then
  VERA_FLAGS=$(python3 - <<'PYEOF'
import json, sys
from datetime import datetime, timezone
try:
    data = json.loads(open("/opt/data/agentic-os-root/system/vera/brief_flags.json").read())
    generated = data.get("generated_at", "")
    if generated:
        from datetime import datetime
        import dateutil.parser
        dt = dateutil.parser.parse(generated)
        age_hours = (datetime.now(dt.tzinfo) - dt).total_seconds() / 3600
        if age_hours > 24:
            sys.exit(0)
    flags = data.get("flags", [])
    for f in flags:
        print(f"- {f}")
except Exception:
    pass
PYEOF
  )
  if [[ -n "$VERA_FLAGS" ]]; then
    echo "$LOG_TAG Vera flags loaded: $(echo "$VERA_FLAGS" | wc -l) item(s)"
  fi
fi

STOREFRONT_CONTENT=""
OPPORTUNITY_FILE="${OS_ROOT}/data/amazon_storefront/latest_opportunity.md"
if [[ -f "$OPPORTUNITY_FILE" ]]; then
  FILE_AGE=$(( $(date +%s) - $(date -r "$OPPORTUNITY_FILE" +%s) ))
  if [[ $FILE_AGE -lt 604800 ]]; then  # 7 days in seconds
    STOREFRONT_CONTENT=$(cat "$OPPORTUNITY_FILE")
    echo "$LOG_TAG Storefront opportunity loaded (age: ${FILE_AGE}s)"
  else
    echo "$LOG_TAG Storefront opportunity stale (age: ${FILE_AGE}s) — omitting"
  fi
else
  echo "$LOG_TAG No storefront opportunity file yet — omitting section"
fi

# ── website-leads validation call counter (deterministic — no inference) ────
WEBSITE_LEADS_CONTENT=""
CALL_LIST_FILE="${WORKSPACE}/website-leads/leads/call_list_2026-07-23.md"
if [[ -f "$CALL_LIST_FILE" ]]; then
  WEBSITE_LEADS_CONTENT=$(CALL_LIST_FILE="$CALL_LIST_FILE" python3 - <<'PYEOF'
import os
path = os.environ["CALL_LIST_FILE"]
lines = open(path).read().splitlines()
try:
    start = next(i for i, l in enumerate(lines) if l.strip() == "| Business | Called | Outcome |")
except StopIteration:
    start = None
called = 0
yes = 0
if start is not None:
    for l in lines[start + 2:]:
        if not l.strip().startswith("|"):
            break
        cells = [c.strip() for c in l.strip().strip("|").split("|")]
        if len(cells) >= 2 and cells[1]:
            called += 1
            if len(cells) >= 3 and "yes" in cells[2].lower():
                yes += 1
if yes >= 1:
    print("Validation PASSED — automation build unblocked, see GOALS.md.")
elif called >= 5:
    print(f"{called}/5 calls made, 0 yes — validation failed, revisit the list.")
else:
    print(f"{called}/5 validation calls made. Lunch call block on calendar — auto shops only.")
PYEOF
  )
fi

# ── Social media post (every-other-day pipeline output) ─────────────────────
SOCIAL_POST_CONTENT=""
SOCIAL_POST_FILE="${RS_ROOT}/marketing/social_media/latest_queued_post.md"
if [[ -f "$SOCIAL_POST_FILE" ]]; then
  SOCIAL_POST_CONTENT=$(TARGET_DATE="$TARGET_DATE" SOCIAL_POST_FILE="$SOCIAL_POST_FILE" \
    python3 - <<'PYEOF'
import os
target = os.environ["TARGET_DATE"]
path   = os.environ["SOCIAL_POST_FILE"]
try:
    lines = open(path).read().split('\n')
    date_line = next((l for l in lines if l.startswith('SCHEDULED_DATE:')), '')
    post_date = date_line.replace('SCHEDULED_DATE:', '').strip()
    if post_date == target:
        sep = next((i for i, l in enumerate(lines) if l.strip() == '---'), None)
        if sep is not None:
            print('\n'.join(lines[sep + 1:]).strip())
except Exception:
    pass
PYEOF
  )
  if [[ -n "$SOCIAL_POST_CONTENT" ]]; then
    echo "$LOG_TAG Social post loaded for $TARGET_DATE"
  else
    echo "$LOG_TAG No social post scheduled for $TARGET_DATE"
  fi
fi

# ── Stubs for missing content ────────────────────────────────────────────────
[[ -z "${MEAL_CONTENT// /}" ]] && MEAL_CONTENT="No meal plan on file for this week."
[[ -z "${CAREER_CONTENT// /}" ]] && CAREER_CONTENT="No career brief available — agents may be running late."
[[ -z "${TRADING_CONTENT// /}" ]] && TRADING_CONTENT="Trading data unavailable."
[[ -z "${STOREFRONT_CONTENT// /}" ]] && STOREFRONT_CONTENT="No new product opportunity this week."
[[ -z "${SOCIAL_POST_CONTENT// /}" ]] && SOCIAL_POST_CONTENT="No post scheduled for today."
[[ -z "${WEBSITE_LEADS_CONTENT// /}" ]] && WEBSITE_LEADS_CONTENT="0/5 validation calls made."
SYSTEM_FLAGS="${AUDIT_FLAG}${VERA_FLAGS}"
[[ -z "${SYSTEM_FLAGS// /}" ]] && SYSTEM_FLAGS="All systems nominal."

# ── Credential roadmap (deterministic — no inference) ───────────────────────
ROADMAP_SCRIPT="${WORKSPACE}/career/scripts/roadmap_status.py"
if ! CRED_CONTENT=$(python3 "$ROADMAP_SCRIPT" --date "$TARGET_DATE" --format text --mark-nudged 2>&1); then
  echo "$LOG_TAG roadmap_status failed: ${CRED_CONTENT}"
  CRED_CONTENT="Credential roadmap unavailable."
else
  echo "$LOG_TAG Credential roadmap section generated"
fi

# ── Build prompt ────────────────────────────────────────────────────────────
read -r -d '' PROMPT << ENDPROMPT || true
Today is $TARGET_DATE ($DOW_LONG). Write a short daily brief for Telegram.

--- MEAL PLAN (this week) ---
$MEAL_CONTENT

--- TRAINING (today's sessions — already resolved for $TARGET_DATE) ---
$MA_CONTENT

--- CAREER BRIEF (Jordan Walsh's strategic review of yesterday's market search, $YESTERDAY) ---
$CAREER_CONTENT

--- CREDENTIALS (roadmap status — deterministic, show as-is) ---
$CRED_CONTENT

--- STRATEGIC CONTEXT (from agent memory) ---
$VECTOR_CONTEXT

--- TRADING SNAPSHOT ---
$TRADING_CONTENT

--- AMAZON STOREFRONT (new product opportunity — pending your review) ---
$STOREFRONT_CONTENT

--- SOCIAL MEDIA (LinkedIn post ready for today — copy-paste when you're ready to post) ---
$SOCIAL_POST_CONTENT

--- WEBSITE LEADS (validation call progress) ---
$WEBSITE_LEADS_CONTENT

--- SYSTEM FLAGS ---
$SYSTEM_FLAGS

---
Instructions:
- ALL sections must appear — never omit any section. Use stub text when content is missing.
- The TRAINING section is already resolved — list each session exactly as given (time · venue · intent). Do not invent or omit sessions.
- Career: if content starts with "JORDAN'S STRATEGIC BRIEF" or "TOP 3 CAREER OPPORTUNITIES", show top pick + action. Otherwise show the stub.
- Credentials: reproduce the CREDENTIALS block exactly as given (it is pre-formatted). Do not summarize or reword it.
- Trading: show equity, day P&L, and open positions exactly as given. If unavailable, say so.
- Storefront: show the opportunity summary or stub.
- Social Media: if a post is provided, show full text ready to copy-paste. If stub, say so.
- Website Leads: show the call progress line exactly as given.
- System: always show — list flags as bullets, or stub if none.
- Output ONLY the final message — no preamble, no explanation.

Format (plain text, Telegram-friendly):
📅 [Full date, e.g. Sunday Jun 14]

🍽 Meals
[Today's meals from the schedule + brief note on carb strategy if present]
Daily staples: 3 eggs, 200g yogurt, oats

🏋 Training
[List each session: time · venue · intent]
[If rest day, say so]

💼 Career
Top Pick: [Job Title] — [Employer]
[Jordan's strategic reasoning — 1–2 sentences]
Action: [Today's action item]
Apply: [URL]
(or stub text if no career brief)

🎓 Credentials
[CREDENTIALS block verbatim]

💰 Trading
[Equity + day P&L + open positions, or "Trading data unavailable."]

🛒 Storefront
[Product opportunity summary, or stub]

📱 Social Media
[Full post text ready to copy-paste, or stub]

📞 Website Leads
[Call progress line exactly as given]

⚙️ System
[Bullet flags, or "All systems nominal."]

[One short motivating line]

Keep it under 450 words. No markdown headers. Emoji only as shown above.
ENDPROMPT

# ── Generate message via Hermes (primary free model, fallback on failure) ────
ALERT_SCRIPT="${OS_ROOT}/system/scripts/send_telegram.sh"
PRIMARY_MODEL="openrouter/google/gemini-2.5-flash"
FALLBACK_MODEL="openrouter/openai/gpt-4o-mini"
MAX_ATTEMPTS=2
MESSAGE=""
for MODEL in "$PRIMARY_MODEL" "$FALLBACK_MODEL"; do
  echo "$LOG_TAG Calling hermes with $MODEL..."
  MESSAGE=$(timeout 240 "$HERMES_BIN" -m "$MODEL" -z "$PROMPT" \
    2>/tmp/daily_brief_hermes_err.log) || true
  if [[ -n "${MESSAGE// /}" && ${#MESSAGE} -ge 200 ]] && \
     ! echo "$MESSAGE" | grep -q "API call failed"; then
    echo "$LOG_TAG Model $MODEL succeeded"
    break
  fi
  echo "$LOG_TAG WARN: $MODEL failed (${#MESSAGE} chars) — trying fallback" >&2
  cat /tmp/daily_brief_hermes_err.log >&2
  MESSAGE=""
  sleep 10
done

if [[ -z "${MESSAGE// /}" || ${#MESSAGE} -lt 200 ]]; then
  echo "$LOG_TAG ERROR: all $MAX_ATTEMPTS hermes attempts failed or returned short response (${#MESSAGE} chars) — sending alert" >&2
  bash "$ALERT_SCRIPT" "⚠️ Vera alert: daily_brief failed to generate on $TARGET_DATE after $MAX_ATTEMPTS attempts. Check /tmp/daily_brief_hermes_err.log." 2>/dev/null || true
  exit 1
fi

echo "$LOG_TAG Message generated (${#MESSAGE} chars)"

# ── Send to Telegram ────────────────────────────────────────────────────────
JSON_PAYLOAD=$(python3 -c "
import json, sys
msg = sys.stdin.read()
print(json.dumps({'chat_id': '$TELEGRAM_CHAT_ID', 'text': msg}))
" <<< "$MESSAGE")

HTTP_STATUS=$(curl -s -o /tmp/daily_brief_tg.json -w "%{http_code}" \
  -X POST "https://api.telegram.org/bot${TELEGRAM_BOT_TOKEN}/sendMessage" \
  -H "Content-Type: application/json" \
  -d "$JSON_PAYLOAD")

if [[ "$HTTP_STATUS" == "200" ]]; then
  mkdir -p /opt/data/agentic-os-root/data/system/daily_brief
  TZ=America/Edmonton date +%Y-%m-%dT%H:%M:%S > /opt/data/agentic-os-root/data/system/daily_brief/.last_success
  mkdir -p "$(dirname ${OS_ROOT}/memory/agents/system.daily_brief.learnings.md)"
  echo "$(TZ=America/Edmonton date +%Y-%m-%d) — run completed successfully" >> ${OS_ROOT}/memory/agents/system.daily_brief.learnings.md
  echo "$LOG_TAG Sent to Telegram OK"
else
  echo "$LOG_TAG ERROR: Telegram API returned HTTP $HTTP_STATUS" >&2
  cat /tmp/daily_brief_tg.json >&2
  exit 1
fi
