#!/usr/bin/env bash
OS_ROOT="${OS_ROOT:-/opt/data/agentic-os-root}"
WORKSPACE="${WORKSPACE:-$OS_ROOT/workspace}"
# product_watchdog.sh — Watches /product/ for new *_APPROVED* files
# When triggered: archives current draft pool, generates 5 new drafts via Alex
# Cron: 0 */2 * * * ${WORKSPACE}/scripts/product_watchdog.sh >> /opt/data/agentic-os-root/system/logs/product_watchdog.log 2>&1
set -euo pipefail

PROMPT_FILE=$(mktemp)
OUTPUT_FILE=$(mktemp)
chmod 600 "$PROMPT_FILE" "$OUTPUT_FILE"
trap 'rm -f "$PROMPT_FILE" "$OUTPUT_FILE"' EXIT

export HERMES_HOME="/opt/data"
HERMES_BIN="${HERMES_BIN:-/opt/hermes/.venv/bin/hermes}"
HERMES_LITE="$OS_ROOT/system/scripts/hermes_lite.py"
TODAY=$(TZ=America/Edmonton date +%Y-%m-%d)
RS_ROOT="${WORKSPACE}/research_synthesis"
PRODUCT_DIR="$RS_ROOT/product"
DRAFTS_DIR="$RS_ROOT/marketing/social_media/drafts"
ARCHIVE_BASE="$DRAFTS_DIR/archive"
STAMP_FILE="$RS_ROOT/marketing/social_media/.last_processed_approval"
LOG_TAG="[product_watchdog]"

mkdir -p "$ARCHIVE_BASE"

# ── Resolve last processed filename ──────────────────────────────────────────
LAST_PROCESSED=""
[[ -f "$STAMP_FILE" ]] && LAST_PROCESSED=$(cat "$STAMP_FILE" | tr -d '[:space:]')

# ── Find all *_APPROVED* files in product dir ─────────────────────────────────
mapfile -t ALL_APPROVED < <(find "$PRODUCT_DIR" -maxdepth 1 -name "*_APPROVED*" | sort)

if [[ ${#ALL_APPROVED[@]} -eq 0 ]]; then
  echo "$LOG_TAG No APPROVED files in product/ — nothing to do"
  exit 0
fi

# Most recent approved file
NEWEST_APPROVED="${ALL_APPROVED[-1]}"
NEWEST_NAME=$(basename "$NEWEST_APPROVED")

POOL_COUNT=$(find "$DRAFTS_DIR" -maxdepth 1 -name "*.md" ! -name "linkedin_about_me.md" | wc -l)

if [[ "$NEWEST_NAME" == "$LAST_PROCESSED" ]]; then
  if [[ "$POOL_COUNT" -gt 0 ]]; then
    echo "$LOG_TAG Already processed: $NEWEST_NAME — pool has $POOL_COUNT draft(s) — nothing to do"
    exit 0
  fi
  echo "$LOG_TAG Already processed: $NEWEST_NAME — but draft pool is empty, regenerating from same approved product"
else
  echo "$LOG_TAG New approved file detected: $NEWEST_NAME"
fi

# ── Archive current draft pool ────────────────────────────────────────────────
MONTH_ARCHIVE="$ARCHIVE_BASE/$(TZ=America/Edmonton date +%Y-%m)"
mkdir -p "$MONTH_ARCHIVE"

ARCHIVED=0
while IFS= read -r -d '' f; do
  mv "$f" "$MONTH_ARCHIVE/"
  ((ARCHIVED++)) || true
done < <(find "$DRAFTS_DIR" -maxdepth 1 -name "*.md" ! -name "linkedin_about_me.md" -print0 2>/dev/null)

echo "$LOG_TAG Archived $ARCHIVED draft(s) to $MONTH_ARCHIVE"

# ── Build Alex context (approved listing + any research .md in product dir) ──
TODAY="$TODAY" \
  NEWEST_APPROVED="$NEWEST_APPROVED" \
  PRODUCT_DIR="$PRODUCT_DIR" \
  SOUL_PATH="$RS_ROOT/marketing/social_media/SOUL.md" \
  python3 - "$PROMPT_FILE" <<'PYEOF'
import os, glob, sys

prompt_file    = sys.argv[1]
today          = os.environ["TODAY"]
approved_path  = os.environ["NEWEST_APPROVED"]
product_dir    = os.environ["PRODUCT_DIR"]
soul_path      = os.environ["SOUL_PATH"]

def read(p):
    try: return open(p).read()
    except OSError: return f"(not found: {p})"

soul     = read(soul_path)
approved = read(approved_path)

research_context = ""
SKIP_NAMES = {"SOUL.md", "MEMORY.md", "LEARNINGS.md", "FUTURE_TOPICS.md"}
SKIP_PATTERNS = ("_draft_", "_draft.", "_DRAFT", "_synthesis", "_howto")
for f in sorted(glob.glob(os.path.join(product_dir, "*.md"))):
    name = os.path.basename(f)
    if name in SKIP_NAMES:
        continue
    if os.path.basename(approved_path) in f:
        continue
    if any(p in name for p in SKIP_PATTERNS):
        continue
    content = read(f)
    if len(content) > 20000:
        continue
    research_context += f"=== {name} ===\n{content}\n\n"

prompt = f"""You are Alex Reyes, Social Media Strategist for research_synthesis. Today is {today}.
A new research product has been approved. Generate a fresh pool of 5 LinkedIn post drafts.

--- YOUR SOUL ---
{soul}

--- APPROVED PRODUCT LISTING (commercial context) ---
{approved}

--- RESEARCH CONTENT (source material) ---
{research_context if research_context else "(no additional research documents found)"}

---
STYLE MANDATE: Earn attention through specific insight.
- Human voice — reads like a person with a considered opinion, not a headline writer
- One clear idea per post; specific over general
- A finding, a named tension, a number — not "AI is changing everything"
- No manufactured urgency, no consultant-speak, no slop
- LinkedIn format: short paragraphs, no walls of text
- Do not include URLs in the post body (link goes in first comment)

Generate exactly 5 draft posts, each taking a different angle:
1. A surprising or counterintuitive finding from the research
2. A common misconception the research corrects
3. A practical implication for a professional making decisions today
4. A tension or contradiction in the literature worth sitting with
5. The binding constraint angle — what is the one thing blocking progress here

Output each draft in this exact format:

=== DRAFT_01 ===
[post text]

=== DRAFT_02 ===
[post text]

(continue through DRAFT_05)"""

with open(prompt_file, 'w') as fh:
    fh.write(prompt)
PYEOF

echo "$LOG_TAG Calling Alex to generate new draft pool..."
# --stdin, not -q "$(cat ...)" — a prompt this size (soul + approved product
# listing + research context) plus this process's inherited environment can
# exceed the OS argv+environ limit ("Argument list too long" from
# /usr/bin/timeout's own exec), which is exactly what crashed this call
# repeatedly (see internal-service-integration skill; same fix already used
# by chinook_daily.py). hermes_lite.py handles its own 300s timeout/process-
# group cleanup via proc_isolation.py, so no outer `timeout` wrapper needed.
python3 "$HERMES_LITE" --stdin --model openrouter/google/gemini-2.5-flash \
  < "$PROMPT_FILE" > "$OUTPUT_FILE" 2>/tmp/watchdog_alex.log || {
  echo "$LOG_TAG ERROR: Alex draft generation failed" >&2
  cat /tmp/watchdog_alex.log >&2
  exit 1
}

if [[ ! -s "$OUTPUT_FILE" ]]; then
  echo "$LOG_TAG ERROR: Alex returned empty output" >&2
  exit 1
fi

# ── Parse and write drafts ────────────────────────────────────────────────────
PRODUCT_SLUG=$(basename "$NEWEST_APPROVED" | sed 's/_APPROVED.*//' | tr '[:upper:]' '[:lower:]' | tr ' ' '_' | tr -cs '[:alnum:]_' '_' | sed 's/_*$//')

DRAFTS_WRITTEN=$(OUTPUT_FILE="$OUTPUT_FILE" PRODUCT_SLUG="$PRODUCT_SLUG" \
  DRAFTS_DIR="$DRAFTS_DIR" python3 - <<'PYEOF'
import re, os

output_file = os.environ["OUTPUT_FILE"]
slug        = os.environ["PRODUCT_SLUG"]
drafts_dir  = os.environ["DRAFTS_DIR"]
output      = open(output_file).read()

blocks = re.split(r'=== DRAFT_(\d+) ===', output)
count = 0
for i in range(1, len(blocks), 2):
    num  = blocks[i].zfill(2)
    text = blocks[i + 1].strip() if i + 1 < len(blocks) else ""
    if not text:
        continue
    fname = os.path.join(drafts_dir, f"{slug}_post_{num}.md")
    with open(fname, 'w') as f:
        f.write(text)
    print(f"[product_watchdog] Written: {os.path.basename(fname)}")
    count += 1

print(f"[product_watchdog] {count} new draft(s) ready in pool")
PYEOF
)

echo "$DRAFTS_WRITTEN"

# ── Update stamp ──────────────────────────────────────────────────────────────
echo "$NEWEST_NAME" > "$STAMP_FILE"
echo "$LOG_TAG Stamp updated to: $NEWEST_NAME"
echo "$LOG_TAG Done"
