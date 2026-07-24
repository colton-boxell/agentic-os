#!/usr/bin/env bash
# jordan_market_review.sh — Jordan Walsh strategic review of Priya's daily market search.
# Runs 30 min after career_market_search.sh; reads top_roles_today.md, applies strategic
# scoring, and writes jordan_brief_YYYY-MM-DD.md for the daily brief to consume.
# Cron: 30 10 * * * $WORKSPACE/scripts/jordan_market_review.sh >> /opt/data/agentic-os-root/system/logs/jordan_market_review.log 2>&1
# Context: static files pre-compiled by career/scripts/compile_context.sh (run nightly)
set -euo pipefail

export HERMES_HOME="/opt/data"
OS_ROOT="${OS_ROOT:-${HERMES_HOME}/agentic-os-root}"
source "${OS_ROOT}/system/scripts/lib/common.sh"
HERMES_BIN="${HERMES_BIN:-/opt/hermes/.venv/bin/hermes}"
TODAY=$(TZ=America/Edmonton date +%Y-%m-%d)
CAREER_DIR="$WORKSPACE/career"
DATA_DIR="${OS_ROOT}/data/career"
STRATEGY_DIR="$CAREER_DIR/strategy"
JORDAN_MEMORY="${OS_ROOT}/memory/agents/career.jordan.md"
DANA_MEMORY="${OS_ROOT}/memory/agents/career.dana.md"
LOG_TAG="[jordan_market_review]"

echo "$LOG_TAG Starting strategic review for $TODAY"

# ── Pre-flight: Priya must have run first ────────────────────────────────────
PRIYA_OUTPUT="$DATA_DIR/top_roles_today.md"
if [[ ! -f "$PRIYA_OUTPUT" ]]; then
  echo "$LOG_TAG ABORT: top_roles_today.md not found — Priya has not run yet" >&2
  exit 1
fi

PRIYA_AGE=$(( $(date +%s) - $(date -r "$PRIYA_OUTPUT" +%s) ))
if [[ $PRIYA_AGE -gt 86400 ]]; then
  echo "$LOG_TAG WARN: top_roles_today.md is ${PRIYA_AGE}s old — Priya may not have run recently; proceeding with best available data"
elif [[ $PRIYA_AGE -gt 7200 ]]; then
  echo "$LOG_TAG WARN: top_roles_today.md is ${PRIYA_AGE}s old — may not be today's run"
fi

echo "$LOG_TAG Priya output confirmed (${PRIYA_AGE}s old, $(wc -l < "$PRIYA_OUTPUT") lines)"

# ── Build prompt via Python (avoids bash expansion of file contents) ─────────
PROMPT=$(TODAY="$TODAY" \
  STRATEGY_DIR="$STRATEGY_DIR" \
  JORDAN_MEMORY="$JORDAN_MEMORY" \
  DANA_MEMORY="$DANA_MEMORY" \
  PRIYA_OUTPUT="$PRIYA_OUTPUT" \
  python3 - <<'PYEOF'
import os

today            = os.environ["TODAY"]
strategy_dir     = os.environ["STRATEGY_DIR"]
jordan_memory_p  = os.environ["JORDAN_MEMORY"]
dana_memory_p    = os.environ["DANA_MEMORY"]
priya_output     = os.environ["PRIYA_OUTPUT"]

def read(path):
    try:
        return open(path).read()
    except OSError:
        return f"(not found: {path})"

jordan_compiled = read(f"{strategy_dir}/jordan_compiled_context.md")
jordan_memory   = read(jordan_memory_p)
dana_memory     = read(dana_memory_p)
priya_brief     = read(priya_output)

print(f"""You are Jordan Walsh, Career Strategist for Colton Boxell's advisory board.
Today is {today}. Priya Sharma has completed her daily market search and passed the results to you.
Your job is to apply strategic analysis on top of Priya's raw findings.

--- STATIC CONTEXT (soul + career goals, compiled nightly) ---
{jordan_compiled}

--- YOUR CURRENT MEMORY (strategic context, employer tiers, open questions) ---
{jordan_memory}

--- DANA'S CREDENTIAL STATUS (what Colton can and cannot qualify for right now) ---
{dana_memory}

--- PRIYA'S MARKET SEARCH RESULTS (today's raw findings) ---
{priya_brief}

---
## YOUR TASK — Strategic Review

Priya has done the search. You do the thinking. Apply Jordan's strategic lens to her findings.

### What to produce:

**1. Strategic Top Pick (1 role only)**
The single role that best advances the credential stack RIGHT NOW.
- Why this role over the others (stack fit, employer quality, hour accumulation potential)
- What Jordan sees that Priya's score doesn't capture (employer tier, controls exposure, strategic positioning)
- One concrete action for Colton today (e.g., "call the hiring manager before 5 PM, reference the medium voltage experience")

**2. Strategic Assessment of the Full List**
For each role Priya surfaced, add one Jordan-layer sentence:
- Is this role advancing the stack or lateral drift?
- Any employer intelligence Jordan holds from memory?
- Flag if Red Seal requirement is a near-term blocker (Jan 2027 is the target)

**3. Strategic Flags (brief)**
- Any risk to the plan visible in today's postings?
- Any market signal worth noting (e.g., sector heating up, specific employer pattern)?
- Any action Colton should take this week beyond applying?

**4. Handoff Note for Daily Brief**
One paragraph (3–5 sentences) Jordan would say directly to Colton in the morning.
Tone: direct, no cheerleading, strategic. Like a trusted advisor who doesn't waste words.

---
## OUTPUT FORMAT

Produce ONLY the following — no preamble, no meta-commentary:

JORDAN'S STRATEGIC BRIEF — {today}

🎯 TOP PICK: [Job Title] | [Employer] | [Location]
Why: [2–3 sentences — stack fit, employer quality, strategic reasoning]
Action today: [One specific, time-bound action]
Apply: [URL from Priya's brief]

📋 FULL LIST REVIEW:
[Role 1 title | Employer] — [Jordan's one-sentence strategic layer]
[Role 2 title | Employer] — [Jordan's one-sentence strategic layer]
[Role 3 title | Employer] — [Jordan's one-sentence strategic layer]
(filtered roles if any — one line each)

⚑ FLAGS:
[Bullet list of strategic flags, risks, or market signals — omit if none]

📬 FOR YOUR MORNING BRIEF:
[The 3–5 sentence handoff paragraph for Colton]""")
PYEOF
)

# ── Run Jordan's review (retry up to 2 times) ────────────────────────────────
ALERT_SCRIPT="${OS_ROOT}/system/scripts/send_telegram.sh"
MAX_ATTEMPTS=2
OUTPUT=""
ATTEMPT=0
while [[ $ATTEMPT -lt $MAX_ATTEMPTS ]]; do
  ATTEMPT=$(( ATTEMPT + 1 ))
  echo "$LOG_TAG Calling hermes (attempt $ATTEMPT/$MAX_ATTEMPTS)..."
  OUTPUT=$(timeout 300 "$HERMES_BIN" chat -Q -q "$PROMPT" -m openrouter/google/gemini-2.5-flash \
    2>/tmp/jordan_review_hermes_err.log) && break
  EXIT_CODE=$?
  echo "$LOG_TAG WARN: hermes exited with code $EXIT_CODE on attempt $ATTEMPT" >&2
  cat /tmp/jordan_review_hermes_err.log >&2
  [[ $ATTEMPT -lt $MAX_ATTEMPTS ]] && sleep 20
done

if [[ -z "${OUTPUT// /}" ]]; then
  echo "$LOG_TAG ERROR: all $MAX_ATTEMPTS attempts failed — sending Vera alert" >&2
  bash "$ALERT_SCRIPT" "⚠️ Vera alert: Jordan (jordan_market_review) failed all $MAX_ATTEMPTS attempts on $TODAY. Daily brief will use yesterday's strategic brief." 2>/dev/null || true
  exit 1
fi

echo "$LOG_TAG Review complete (${#OUTPUT} chars)"

# ── Write output ─────────────────────────────────────────────────────────────
DATED_OUTPUT="$DATA_DIR/jordan_brief_${TODAY}.md"
TODAY_OUTPUT="$DATA_DIR/jordan_brief_today.md"

echo "$OUTPUT" > "$DATED_OUTPUT"
cp "$DATED_OUTPUT" "$TODAY_OUTPUT"
echo "$LOG_TAG Written: $DATED_OUTPUT"
echo "$LOG_TAG Updated: $TODAY_OUTPUT"

# ── Log handoff to session buffer ─────────────────────────────────────────────
SESSION_LOG="${OS_ROOT}/memory/short-term/priya_jordan_handoff_${TODAY}.md"
mkdir -p "$(dirname "$SESSION_LOG")"
{
  echo "# Priya → Jordan Handoff — $TODAY"
  echo ""
  echo "**Priya output:** $PRIYA_OUTPUT ($(wc -l < "$PRIYA_OUTPUT") lines)"
  echo "**Jordan brief:** $DATED_OUTPUT"
  echo "**Completed:** $(TZ=America/Edmonton date)"
  echo ""
  echo "---"
  echo ""
  echo "$OUTPUT"
} > "$SESSION_LOG"
echo "$LOG_TAG Handoff logged: $SESSION_LOG"

echo "$LOG_TAG Done"
