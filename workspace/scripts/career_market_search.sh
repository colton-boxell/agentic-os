#!/usr/bin/env bash
# career_market_search.sh — Priya Sharma daily market intelligence run
# Searches AB job boards and writes top_roles_YYYY-MM-DD.md + top_roles_today.md
# Cron: 0 10 * * * $WORKSPACE/scripts/career_market_search.sh >> $WORKSPACE/career/market/search.log 2>&1
# Context: static files pre-compiled by career/scripts/compile_context.sh (run nightly)
set -euo pipefail

export HERMES_HOME="/opt/data"
OS_ROOT="${OS_ROOT:-${HERMES_HOME}/agentic-os-root}"
source "${OS_ROOT}/system/scripts/lib/common.sh"
HERMES_BIN="${HERMES_BIN:-/opt/hermes/.venv/bin/hermes}"
TODAY=$(TZ=America/Edmonton date +%Y-%m-%d)
MARKET_DIR="$WORKSPACE/career/market"
CAREER_DIR="$WORKSPACE/career"
PRIYA_MEMORY="${OS_ROOT}/memory/agents/career.priya.md"
DATA_DIR="${OS_ROOT}/data/career"
DATED_OUTPUT="$DATA_DIR/top_roles_${TODAY}.md"
TODAY_OUTPUT="$DATA_DIR/top_roles_today.md"
LOG_TAG="[career_market_search]"

# ── Pre-flight ───────────────────────────────────────────────────────────────
"${OS_ROOT}/system/scripts/preflight.sh" career_market_search || exit 1

echo "$LOG_TAG Starting search for $TODAY"

# ── Build prompt (via python to avoid bash expansion of file contents) ────────
PROMPT=$(TODAY="$TODAY" MARKET_DIR="$MARKET_DIR" PRIYA_MEMORY="$PRIYA_MEMORY" \
  python3 - <<'PYEOF'
import os

today         = os.environ["TODAY"]
market_dir    = os.environ["MARKET_DIR"]
priya_memory_p = os.environ["PRIYA_MEMORY"]

def read_file(path):
    try:
        with open(path) as f:
            return f.read()
    except OSError:
        return f"(file not found: {path})"

priya_compiled = read_file(f"{market_dir}/priya_compiled_context.md")
priya_memory   = read_file(priya_memory_p)

print(f"""You are Priya Sharma, Market Intelligence agent for Colton Boxell's career advisory board.
Today is {today}. Your job is to run a daily job search session and produce a ranked brief
for Jordan Walsh (Career Strategist) to review.

--- STATIC CONTEXT (soul + career goals, compiled nightly) ---
{priya_compiled}

--- YOUR CURRENT MEMORY (keyword library, employer intelligence, active search context) ---
{priya_memory}

---
## TODAY'S TASK

Search the following job boards for new postings in Alberta matching Colton's target profile.
Use your web_search tool to conduct live searches now.

### Colton's Profile (for matching)
- 3rd/4th-year electrical apprentice, Alberta (NAIT June 2026)
- Differentiators: 23 kV medium voltage, solar PV (PTW Energy), communications/security background
- Target sectors: instrumentation/controls, oil & gas E&I, industrial automation, renewables
- Target locations: Alberta (Edmonton corridor, Lethbridge, Red Deer, camps/FIFO acceptable)
- Must accumulate apprenticeship hours toward journeyman ticket — prefer employers open to apprentices
- Wage floor: $28/hr minimum; ideal $33–48/hr

### Search queries to run (use web_search):
1. site:jobs.gc.ca "instrumentation" OR "electrical apprentice" Alberta 2026
2. indeed.ca "electrical apprentice" OR "instrumentation technician" Alberta -"red seal required"
3. indeed.ca "electrician" "4th year" OR "third year" Alberta camp OR FIFO
4. linkedin jobs "electrical" "apprentice" Alberta controls OR automation OR instrumentation

### Scoring rubric (Jordan's system — apply to each role you find):
- Wage (0-5): <$28=0, $28-32=2, $33-37=3, $38-42=4, $43+=5; FIFO/camp adds +1 if applicable
- Stack (0-5): How well does this role advance the credential stack? (instrumentation=5, controls/automation=4, general industrial=3, commercial=2, residential=1)
- Skills (0-5): Match to Colton's existing skills and differentiators (23kV/solar/comms recognized=5, strong overlap=4, moderate=3, generic=2, poor=1)
- Total: /15 — Only roles scoring 10 or above appear in the brief; roles below 10 go to "Filtered out"

### IMPORTANT rules (from your SOUL and LEARNINGS):
- Do not present Indeed salary estimates wider than 2x the low end as real compensation data — flag them
- Flag LMIA postings (indicates scarcity/urgency, can be a positive signal)
- Note if a role requires Red Seal (Colton does not have it yet — target Jan 2027)
- Employer research is not optional — include at least one sentence of employer context per role
- Do not list roles that are clearly residential or purely commercial with no controls/instrumentation scope

### URL INTEGRITY RULES (non-negotiable):
- ONLY include a URL you actually retrieved and confirmed exists during your web_search calls
- If you did not retrieve a direct posting URL, use the job board search page URL instead (e.g. https://www.jobbank.gc.ca/jobsearch/jobsearch?searchstring=instrumentation+technician&locationid=9219)
- NEVER construct, guess, or hallucinate a URL — a search page URL is always better than a fake direct link
- If you are uncertain whether a URL is real, use the job board homepage for that search term

---
## OUTPUT FORMAT

Produce ONLY the following — no preamble, no explanation, no commentary outside the format:

TOP 3 CAREER OPPORTUNITIES — {today}

CRITICAL: The header must be exactly "TOP 3 CAREER OPPORTUNITIES" with a space between TOP and 3.

1. [Job Title] | [Employer] | [Location, AB]
   Jordan's take: [One sentence from Jordan's strategic perspective on why this role matters for the path]
   Score: X/15  (Wage: X | Stack: X | Skills: X)
   Apply: [direct URL or job board URL]

2. [same]

3. [same]

---
Filtered out: [list any roles found but scored below 10, with one-line reason each]
Flagged for later: [list any strong roles Colton isn't ready for yet, e.g. requires Red Seal, with revisit date]
Search conducted: {today} | Sources: [list which job boards returned results]""")
PYEOF
)

# ── Run search (retry up to 3 times) ─────────────────────────────────────────
ALERT_SCRIPT="${OS_ROOT}/system/scripts/send_telegram.sh"
MAX_ATTEMPTS=3
OUTPUT=""
ATTEMPT=0
while [[ $ATTEMPT -lt $MAX_ATTEMPTS ]]; do
  ATTEMPT=$(( ATTEMPT + 1 ))
  echo "$LOG_TAG Calling hermes (attempt $ATTEMPT/$MAX_ATTEMPTS)..."
  INFER_START=$(date +%s)
  if OUTPUT=$(timeout 600 "$HERMES_BIN" chat -Q -q "$PROMPT" -t web -m openrouter/google/gemini-2.5-flash \
    2>/tmp/career_search_hermes_err.log); then
    emit_event infer ok "attempt=$ATTEMPT duration_s=$(( $(date +%s) - INFER_START )) chars=${#OUTPUT}"
    break
  else
    EXIT_CODE=$?
  fi
  emit_event infer error "attempt=$ATTEMPT duration_s=$(( $(date +%s) - INFER_START )) exit_code=$EXIT_CODE"
  echo "$LOG_TAG WARN: hermes exited with code $EXIT_CODE on attempt $ATTEMPT" >&2
  cat /tmp/career_search_hermes_err.log >&2
  [[ $ATTEMPT -lt $MAX_ATTEMPTS ]] && sleep 30
done

# ── Output validation helper ──────────────────────────────────────────────────
# Write a "search unavailable" stub to TODAY_OUTPUT so Vera's staleness check
# never fires — the file's mtime is always updated regardless of hermes outcome.
fail_gracefully() {
  local reason="$1" alert_msg="$2"
  echo "$LOG_TAG ERROR: $reason" >&2
  printf "SEARCH UNAVAILABLE — %s\n\nReason: %s\nNext attempt: daily cron 10:00 MDT\n" \
    "$TODAY" "$reason" > "$TODAY_OUTPUT"
  bash "$ALERT_SCRIPT" "$alert_msg" 2>/dev/null || true
  exit 1
}

if [[ -z "${OUTPUT// /}" ]]; then
  fail_gracefully \
    "all $MAX_ATTEMPTS attempts failed (empty output)" \
    "⚠️ Vera alert: Priya (career_market_search) failed all $MAX_ATTEMPTS attempts on $TODAY. Career section will be stale in today's brief."
fi

echo "$LOG_TAG Search complete (${#OUTPUT} chars)"

# ── Write output files ────────────────────────────────────────────────────────
# Validate: must be long enough AND contain the expected output header.
# A bare hermes error string (429, connection refused) will not contain the header.
if [[ ${#OUTPUT} -lt 200 ]] || ! echo "$OUTPUT" | grep -qF "TOP 3 CAREER OPPORTUNITIES"; then
  fail_gracefully \
    "output invalid (${#OUTPUT} chars, missing expected header) — likely API error or rate limit" \
    "⚠️ Vera alert: Priya (career_market_search) produced invalid output on $TODAY (${#OUTPUT} chars). Possible API error on google/gemini-2.5-flash. Check /tmp/career_search_hermes_err.log."
fi

# Write to temp file first
if ! echo "$OUTPUT" > "${DATED_OUTPUT}.tmp"; then
  echo "$LOG_TAG ERROR: failed to write temp file ${DATED_OUTPUT}.tmp" >&2
  bash "$ALERT_SCRIPT" "⚠️ Vera alert: Priya (career_market_search) failed to write output on $TODAY (disk error)." 2>/dev/null || true
  exit 1
fi

# Move temp to dated output, then copy to today output
if ! mv "${DATED_OUTPUT}.tmp" "$DATED_OUTPUT"; then
  echo "$LOG_TAG ERROR: failed to move ${DATED_OUTPUT}.tmp to $DATED_OUTPUT" >&2
  bash "$ALERT_SCRIPT" "⚠️ Vera alert: Priya (career_market_search) failed to finalize output on $TODAY (rename error)." 2>/dev/null || true
  exit 1
fi

if ! cp "$DATED_OUTPUT" "$TODAY_OUTPUT"; then
  echo "$LOG_TAG ERROR: failed to copy $DATED_OUTPUT to $TODAY_OUTPUT" >&2
  bash "$ALERT_SCRIPT" "⚠️ Vera alert: Priya (career_market_search) failed to update today's brief on $TODAY (copy error)." 2>/dev/null || true
  exit 1
fi

echo "$LOG_TAG Written: $DATED_OUTPUT"
echo "$LOG_TAG Updated: $TODAY_OUTPUT"

# ── Update MEMORY.md search timestamp ────────────────────────────────────────
MEMORY_FILE="$PRIYA_MEMORY"
if grep -q "Last search session:" "$MEMORY_FILE"; then
  sed -i "s|Last search session:.*|Last search session: $TODAY \| Source: Indeed CA, Alberta Job Bank, LinkedIn|" "$MEMORY_FILE"
  echo "$LOG_TAG Updated MEMORY.md search timestamp"
fi

echo "$LOG_TAG Done"
