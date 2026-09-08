#!/usr/bin/env bash
# social_post_pipeline.sh — Every-other-day LinkedIn post consensus pipeline
# Alex Reyes selects draft → 5 agents review → synthesis → latest_queued_post.md
# Cron: 30 5 */2 * * ${WORKSPACE}/scripts/social_post_pipeline.sh >> /opt/data/agentic-os-root/system/logs/social_post_pipeline.log 2>&1
set -euo pipefail

export HERMES_HOME="/opt/data"
OS_ROOT="${OS_ROOT:-${HERMES_HOME}/agentic-os-root}"
WORKSPACE="${WORKSPACE:-$OS_ROOT/workspace}"
HERMES_BIN="${HERMES_BIN:-/opt/hermes/.venv/bin/hermes}"
TODAY=$(TZ=America/Edmonton date +%Y-%m-%d)
RS_ROOT="${WORKSPACE}/research_synthesis"
DRAFTS_DIR="$RS_ROOT/marketing/social_media/drafts"
USED_DIR="$DRAFTS_DIR/used"
OUTPUT_FILE="$RS_ROOT/marketing/social_media/latest_queued_post.md"
PIPELINE_STATE="$RS_ROOT/marketing/social_media/pipeline_state.md"
LOG_TAG="[social_post_pipeline]"
DEBUG_DIR="/tmp/spp_debug_$$"

mkdir -p "$USED_DIR" "$DEBUG_DIR"

# Export vars consumed by Python subprocesses (avoids inline VAR=value in ps aux)
export TODAY DRAFTS_DIR RS_ROOT

# Single temp file for prompt content; protected and cleaned up on exit
PROMPT_FILE=$(mktemp)
chmod 600 "${PROMPT_FILE}"
trap 'rm -f "${PROMPT_FILE}"; rm -rf "${DEBUG_DIR}"' EXIT

echo "$LOG_TAG Starting for $TODAY"

# ── Retry wrapper ─────────────────────────────────────────────────────────────
# Invokes Hermes with max output filtering. Use -Q -q to pass PROMPT as an
# argument and suppress banner/spinner/tool-preview noise.
# Max 3 attempts with 5s / 15s backoff.
call_hermes_with_retry() {
  local prompt_file="$1" prompt attempt=0 out
  prompt=$(cat "$prompt_file")

  while [[ $attempt -lt 3 ]]; do
    # -Q: quiet mode (no banner/spinner/tool previews); -q: single query as argument
    # -m os-standard: free-tier combo via the OmniRoute loopback proxy — "claude-opus"
    # resolves to a direct paid Anthropic call and bypasses OmniRoute entirely.
    # Redirect all stderr to /dev/null, only capture stdout
    out=$(timeout 120 "$HERMES_BIN" chat -m os-standard -Q -q "$prompt" 2>/dev/null) || {
      attempt=$((attempt + 1))
      sleep $((attempt * 5))
      continue
    }
    # Strip any remaining UI noise using Python. Write $out to a temp file
    # first and have Python read it from disk (same pattern as the
    # SYNTH_FILE step below) instead of splicing raw LLM text into the
    # heredoc source — confirmed 2026-09-07 that reviewer/synthesis text
    # containing a quote right before end-of-output (e.g. `..."displaced.`)
    # collided with the script's own closing `"""`, producing an
    # unterminated-string SyntaxError and aborting the whole run.
    RAW_OUT_FILE=$(mktemp); chmod 600 "$RAW_OUT_FILE"
    printf '%s' "$out" > "$RAW_OUT_FILE"
    out=$(RAW_OUT_FILE="$RAW_OUT_FILE" python3 - <<'PYEOF'
import os
with open(os.environ["RAW_OUT_FILE"]) as f:
    content = f.read()
# Keep only content lines - remove Hermes metadata/UI
keep = []
for line in content.split('\n'):
    # Skip Hermes UI patterns
    if any(x in line for x in ['Welcome', 'Goodbye', 'Session:', 'Available', 'tools ·', 'commit behind', 'Input is not a terminal', 'Tip:', '╭', '╰']):
        continue
    keep.append(line)
result = '\n'.join(keep).strip()
print(result)
PYEOF
    )
    rm -f "$RAW_OUT_FILE"
    [[ -n "$out" ]] && echo "$out" && return 0
    attempt=$((attempt + 1))
    sleep $((attempt * 5))
  done
  return 1
}

# ── Pre-flight: find available drafts (top-level .md only) ────────────────────
AVAILABLE=()
while IFS= read -r f; do
  AVAILABLE+=("$f")
done < <(find "$DRAFTS_DIR" -maxdepth 1 -name "*.md" ! -name "linkedin_about_me.md" | sort)

if [[ ${#AVAILABLE[@]} -eq 0 ]]; then
  echo "$LOG_TAG ABORT: No drafts in pool — run product_watchdog or add drafts manually" >&2
  exit 1
fi

echo "$LOG_TAG Pool: ${#AVAILABLE[@]} draft(s) available"

# ── Step 1: Alex selects the best draft ──────────────────────────────────────
export SOUL_PATH="$RS_ROOT/marketing/social_media/SOUL.md"

python3 - "$PROMPT_FILE" <<'PYEOF'
import os, glob, sys

prompt_file = sys.argv[1]
today       = os.environ["TODAY"]
drafts_dir  = os.environ["DRAFTS_DIR"]
soul_path   = os.environ["SOUL_PATH"]

def read(p):
    try: return open(p).read()
    except OSError: return f"(not found: {p})"

soul = read(soul_path)

files = sorted(glob.glob(os.path.join(drafts_dir, "*.md")))
draft_listing = ""
for f in files:
    name = os.path.basename(f)
    if name == "linkedin_about_me.md":
        continue
    draft_listing += f"=== {name} ===\n{read(f)}\n\n"

prompt = f"""You are Alex Reyes, Social Media Strategist for research_synthesis. Today is {today}.

--- YOUR SOUL ---
{soul}

--- DRAFT POOL ---
{draft_listing}---
Select the single best draft to queue today. Prioritise earned attention over provocation.
Avoid angles too similar to recent posts (post_03_data_quality, post_04_binding_constraint).

Output ONLY the exact filename (e.g. post_02_jcurve.md). Nothing else."""

with open(prompt_file, 'w') as fh:
    fh.write(prompt)
PYEOF

echo "$LOG_TAG Calling Alex (draft selection)..."
SELECTED=$(call_hermes_with_retry "$PROMPT_FILE" | tr -d '[:space:]') || {
  echo "$LOG_TAG ERROR: Alex selection failed" >&2; exit 1
}

# Validate selection against pool
SELECTED_PATH=""
for f in "${AVAILABLE[@]}"; do
  [[ "$(basename "$f")" == "$SELECTED" ]] && SELECTED_PATH="$f" && break
done

if [[ -z "$SELECTED_PATH" ]]; then
  echo "$LOG_TAG WARN: Alex returned '$SELECTED' not in pool — using first available" >&2
  SELECTED_PATH="${AVAILABLE[0]}"
  SELECTED=$(basename "$SELECTED_PATH")
fi

echo "$LOG_TAG Selected: $SELECTED"
export DRAFT_PATH="$SELECTED_PATH"

# ── Step 2: 5 individual reviewer calls ──────────────────────────────────────
# Soul paths exported for use by the Python prompt-builders
export SOUL_VICTORIA="$RS_ROOT/strategy/SOUL.md"
export SOUL_MARCUS="$RS_ROOT/finance/SOUL.md"
export SOUL_SOPHIA="$RS_ROOT/marketing/SOUL.md"
export SOUL_JAMES="$RS_ROOT/product/SOUL.md"
export SOUL_DANA="$RS_ROOT/operations/SOUL.md"

# Common preamble shared by every reviewer prompt
REVIEWER_PREAMBLE=$(python3 - <<'PYEOF'
import os

def read(p):
    try: return open(p).read()
    except OSError: return f"(not found: {p})"

draft = read(os.environ["DRAFT_PATH"])

print(f"""--- DRAFT LINKEDIN POST FOR REVIEW ---
{draft}
---

STYLE MANDATE (applies to all reviewers):
The post must earn attention through insight, not aggression.
Prioritise: clarity, a specific idea the reader hasn't heard, human voice.
Reject: manufactured urgency, rhetorical punching, consultant-speak.

CITATION RULE: Any named study, experiment, or statistic must include an inline citation
(Author et al., Year) or equivalent. Flag missing citations as a required REVISE item.

ACRONYM RULE: Any acronym must be expanded on first use (e.g. "Boston Consulting Group (BCG)").
Flag unexpanded acronyms as a required REVISE item.

Each reviewer produces exactly:
VERDICT: APPROVE or REVISE
EDITS: (if REVISE — numbered list; quote original phrase then write replacement. If APPROVE, write "None.")
RATIONALE: One sentence.""")
PYEOF
)
export REVIEWER_PREAMBLE

# build_reviewer_prompt <NAME_ENV_VAR> <NAME> <ROLE>
build_reviewer_prompt() {
  local soul_env="$1" name="$2" role="$3" out_file="$4"
  SOUL_FILE="${!soul_env}" REVIEWER_NAME="$name" REVIEWER_ROLE="$role" \
    python3 - "$out_file" <<'PYEOF'
import os, sys

def read(p):
    try: return open(p).read()
    except OSError: return f"(not found: {p})"

out_file      = sys.argv[1]
today         = os.environ["TODAY"]
soul          = read(os.environ["SOUL_FILE"])
name          = os.environ["REVIEWER_NAME"]
role          = os.environ["REVIEWER_ROLE"]
preamble      = os.environ["REVIEWER_PREAMBLE"]

prompt = f"""Today is {today}.

You are {name}, {role}, reviewing a LinkedIn post draft for the research_synthesis project.
Apply only your own soul and professional lens.

--- YOUR SOUL ---
{soul}
--- END SOUL ---

{preamble}

Output ONLY the three fields in this exact format:
VERDICT: APPROVE or REVISE
EDITS: ...
RATIONALE: ..."""

with open(out_file, 'w') as fh:
    fh.write(prompt)
PYEOF
}

# validate_reviewer_output <output_text> <name>
# Returns 0 if valid, 1 if invalid (and logs debug file)
validate_reviewer_output() {
  local output="$1" name="$2"
  if echo "$output" | grep -q "^VERDICT:" \
     && echo "$output" | grep -q "^EDITS:" \
     && echo "$output" | grep -q "^RATIONALE:"; then
    return 0
  fi
  local debug_file="${DEBUG_DIR}/reviewer_$(echo "$name" | tr ' ' '_')_raw.txt"
  echo "$output" > "$debug_file"
  echo "$LOG_TAG WARN: $name output failed format validation — raw saved to $debug_file" >&2
  return 1
}

# Default fallback review when a call fails or produces bad output
FALLBACK_REVIEW="VERDICT: REVISE
EDITS: (reviewer unavailable — skipped)
RATIONALE: This reviewer's call failed or returned an invalid format; treated as abstention."

echo "$LOG_TAG Calling reviewers (5 sequential calls)..."

# Victoria Chen
REVIEWER_PF_V=$(mktemp); chmod 600 "$REVIEWER_PF_V"
trap 'rm -f "${REVIEWER_PF_V}"' EXIT
build_reviewer_prompt SOUL_VICTORIA "Victoria Chen" "Business Strategist" "$REVIEWER_PF_V"
RAW_V=$(call_hermes_with_retry "$REVIEWER_PF_V" 2>/tmp/spp_victoria.log) || RAW_V=""
if validate_reviewer_output "$RAW_V" "Victoria Chen"; then
  REVIEW_VICTORIA="$RAW_V"
else
  REVIEW_VICTORIA="$FALLBACK_REVIEW"
fi
echo "$LOG_TAG Victoria Chen: done"

# Marcus Reid
REVIEWER_PF_M=$(mktemp); chmod 600 "$REVIEWER_PF_M"
trap 'rm -f "${REVIEWER_PF_M}"' EXIT
build_reviewer_prompt SOUL_MARCUS "Marcus Reid" "Financial Advisor" "$REVIEWER_PF_M"
RAW_M=$(call_hermes_with_retry "$REVIEWER_PF_M" 2>/tmp/spp_marcus.log) || RAW_M=""
if validate_reviewer_output "$RAW_M" "Marcus Reid"; then
  REVIEW_MARCUS="$RAW_M"
else
  REVIEW_MARCUS="$FALLBACK_REVIEW"
fi
echo "$LOG_TAG Marcus Reid: done"

# Sophia Alvarez
REVIEWER_PF_S=$(mktemp); chmod 600 "$REVIEWER_PF_S"
trap 'rm -f "${REVIEWER_PF_S}"' EXIT
build_reviewer_prompt SOUL_SOPHIA "Sophia Alvarez" "Marketing & Distribution Specialist" "$REVIEWER_PF_S"
RAW_S=$(call_hermes_with_retry "$REVIEWER_PF_S" 2>/tmp/spp_sophia.log) || RAW_S=""
if validate_reviewer_output "$RAW_S" "Sophia Alvarez"; then
  REVIEW_SOPHIA="$RAW_S"
else
  REVIEW_SOPHIA="$FALLBACK_REVIEW"
fi
echo "$LOG_TAG Sophia Alvarez: done"

# James Okafor
REVIEWER_PF_J=$(mktemp); chmod 600 "$REVIEWER_PF_J"
trap 'rm -f "${REVIEWER_PF_J}"' EXIT
build_reviewer_prompt SOUL_JAMES "James Okafor" "Product & Content Advisor" "$REVIEWER_PF_J"
RAW_J=$(call_hermes_with_retry "$REVIEWER_PF_J" 2>/tmp/spp_james.log) || RAW_J=""
if validate_reviewer_output "$RAW_J" "James Okafor"; then
  REVIEW_JAMES="$RAW_J"
else
  REVIEW_JAMES="$FALLBACK_REVIEW"
fi
echo "$LOG_TAG James Okafor: done"

# Dana Kowalski
REVIEWER_PF_D=$(mktemp); chmod 600 "$REVIEWER_PF_D"
trap 'rm -f "${REVIEWER_PF_D}"' EXIT
build_reviewer_prompt SOUL_DANA "Dana Kowalski" "Operations & Automation Engineer" "$REVIEWER_PF_D"
RAW_D=$(call_hermes_with_retry "$REVIEWER_PF_D" 2>/tmp/spp_dana.log) || RAW_D=""
if validate_reviewer_output "$RAW_D" "Dana Kowalski"; then
  REVIEW_DANA="$RAW_D"
else
  REVIEW_DANA="$FALLBACK_REVIEW"
fi
echo "$LOG_TAG Dana Kowalski: done"

echo "$LOG_TAG All 5 reviews complete"

# ── Step 3: Synthesis ─────────────────────────────────────────────────────────
export REVIEW_V="$REVIEW_VICTORIA"
export REVIEW_M="$REVIEW_MARCUS"
export REVIEW_S="$REVIEW_SOPHIA"
export REVIEW_J="$REVIEW_JAMES"
export REVIEW_D="$REVIEW_DANA"

python3 - "$PROMPT_FILE" <<'PYEOF'
import os, sys

def read(p):
    try: return open(p).read()
    except OSError: return f"(not found: {p})"

out_file = sys.argv[1]
today    = os.environ["TODAY"]
draft    = read(os.environ["DRAFT_PATH"])
rv       = os.environ["REVIEW_V"]
rm       = os.environ["REVIEW_M"]
rs       = os.environ["REVIEW_S"]
rj       = os.environ["REVIEW_J"]
rd       = os.environ["REVIEW_D"]

prompt = f"""You are the synthesis agent for research_synthesis. Today is {today}.
Five agents reviewed a LinkedIn post draft. Produce the final approved version.

--- ORIGINAL DRAFT ---
{draft}

--- VICTORIA CHEN (Business Strategist) ---
{rv}

--- MARCUS REID (Financial Advisor) ---
{rm}

--- SOPHIA ALVAREZ (Marketing Specialist) ---
{rs}

--- JAMES OKAFOR (Product & Content Advisor) ---
{rj}

--- DANA KOWALSKI (Operations Engineer) ---
{rd}

---
SYNTHESIS RULES:
1. Count agents who voted APPROVE vs REVISE.
2. Apply an edit only if 3 or more agents independently proposed the same change (in substance).
3. Discard edits proposed by fewer than 3 agents.
4. Do not invent new content — only apply consensus edits to the original draft.
5. Final post: readable, specific, insight-driven. No slop, no rhetorical aggression, no urgency manufactured from nothing.
6. LinkedIn format: short paragraphs, no walls of text. Do not include URLs in post body (link goes in first comment).

Output ONLY:

CONSENSUS_SUMMARY: [X/5 approved outright. N consensus edits applied.]

FINAL_POST:
[The complete final post text — ready to copy-paste to LinkedIn]"""

with open(out_file, 'w') as fh:
    fh.write(prompt)
PYEOF

echo "$LOG_TAG Running synthesis..."
SYNTHESIS=$(call_hermes_with_retry "$PROMPT_FILE" 2>/tmp/spp_synthesis.log) || {
  echo "$LOG_TAG ERROR: Synthesis failed" >&2; cat /tmp/spp_synthesis.log >&2; exit 1
}

# ── Extract fields ─────────────────────────────────────────────────────────────
CONSENSUS_LINE=$(echo "$SYNTHESIS" | grep -m1 "^CONSENSUS_SUMMARY:" || echo "CONSENSUS_SUMMARY: ?/5")
APPROVALS=$(echo "$CONSENSUS_LINE" | grep -oP '\d+(?=/)' || echo "?")

# Write synthesis to a temp file so Python reads it securely (no shell expansion of content)
SYNTH_FILE=$(mktemp); chmod 600 "$SYNTH_FILE"
trap 'rm -f "${SYNTH_FILE}"' EXIT
printf '%s' "$SYNTHESIS" > "$SYNTH_FILE"

FINAL_POST=$(SYNTH_FILE="$SYNTH_FILE" python3 - <<'PYEOF'
import os, re
with open(os.environ["SYNTH_FILE"]) as f:
    content = f.read()

# Extract content after FINAL_POST: marker
marker = "FINAL_POST:"
idx = content.find(marker)
if idx >= 0:
    final = content[idx + len(marker):].strip()
else:
    # Fallback: use entire content but filter UI noise
    final = content.strip()

# Remove Hermes UI artifacts (box drawing, tool menus, session info)
lines = []
skip_section = False
for line in final.split('\n'):
    # Skip box-drawing characters and UI elements
    if any(c in line for c in ['│', '╭', '╰', '┌', '─', '┐']):
        continue
    # Skip Hermes metadata lines
    if line.startswith(('Session:', 'Welcome to Hermes', 'Goodbye', 'Available', 'tools ·', '✦', '⚠')):
        continue
    # Skip empty lines at start
    if not lines and not line.strip():
        continue
    lines.append(line)

# Clean up trailing empty lines
while lines and not lines[-1].strip():
    lines.pop()

result = '\n'.join(lines).strip()
print(result if result else "(No content extracted)")
PYEOF
)

if [[ -z "${FINAL_POST// /}" ]] || [[ "$FINAL_POST" == "(No content extracted)" ]]; then
  echo "$LOG_TAG ERROR: Could not extract valid FINAL_POST from synthesis output" >&2
  exit 1
fi

# ── Write output ──────────────────────────────────────────────────────────────
{
  echo "SCHEDULED_DATE: $TODAY"
  echo "SOURCE_DRAFT: $SELECTED"
  echo "$CONSENSUS_LINE"
  echo ""
  echo "---"
  echo ""
  echo "$FINAL_POST"
} > "$OUTPUT_FILE"

echo "$LOG_TAG Written: $OUTPUT_FILE"

# ── Archive selected draft ────────────────────────────────────────────────────
if [[ -f "$SELECTED_PATH" ]]; then
  mv "$SELECTED_PATH" "$USED_DIR/"
  echo "$LOG_TAG Moved to used/: $SELECTED"
else
  echo "$LOG_TAG NOTE: $SELECTED no longer at original path (watchdog may have archived during run) — skipping mv"
fi

# ── Update pipeline state ─────────────────────────────────────────────────────
POOL_REMAINING=$(find "$DRAFTS_DIR" -maxdepth 1 -name "*.md" ! -name "linkedin_about_me.md" | wc -l)
{
  echo "# Social Post Pipeline State"
  echo "LAST_RUN: $TODAY"
  echo "SELECTED_DRAFT: $SELECTED"
  echo "$CONSENSUS_LINE"
  echo "POOL_REMAINING: $POOL_REMAINING"
} > "$PIPELINE_STATE"

echo "$LOG_TAG Done — $CONSENSUS_LINE — pool remaining: $POOL_REMAINING"

# ── Telegram notification ─────────────────────────────────────────────────────
TG_ENV_FILE="/opt/data/home/.claude/channels/telegram/.env"
TELEGRAM_BOT_TOKEN="$(grep -m1 TELEGRAM_BOT_TOKEN "$TG_ENV_FILE" | cut -d= -f2 | tr -d '[:space:]')"
TELEGRAM_CHAT_ID="6642482228"

if [[ -n "$TELEGRAM_BOT_TOKEN" ]]; then
  TG_PAYLOAD_FILE=$(mktemp); chmod 600 "$TG_PAYLOAD_FILE"
  trap 'rm -f "${TG_PAYLOAD_FILE}"' EXIT

  POOL_REMAINING="$POOL_REMAINING" CONSENSUS_LINE="$CONSENSUS_LINE" \
  OUTPUT_FILE="$OUTPUT_FILE" TELEGRAM_CHAT_ID="$TELEGRAM_CHAT_ID" \
  python3 - "$TG_PAYLOAD_FILE" <<'PYEOF'
import json, os, sys
post    = open(os.environ["OUTPUT_FILE"]).read().strip()
summary = os.environ["CONSENSUS_LINE"]
pool    = os.environ["POOL_REMAINING"]
chat_id = os.environ["TELEGRAM_CHAT_ID"]
sep = post.find("\n---\n")
body = post[sep + 5:].strip() if sep >= 0 else post
msg  = f"LinkedIn post ready ({summary})\n\n{body}\n\n[{pool} draft(s) remaining in pool]"
with open(sys.argv[1], 'w') as f:
    json.dump({"chat_id": chat_id, "text": msg}, f)
PYEOF

  curl -sf -X POST \
    "https://api.telegram.org/bot${TELEGRAM_BOT_TOKEN}/sendMessage" \
    -H "Content-Type: application/json" \
    -d "@${TG_PAYLOAD_FILE}" > /dev/null 2>&1 \
    && echo "$LOG_TAG Telegram notification sent" \
    || echo "$LOG_TAG WARN: Telegram notification failed" >&2
else
  echo "$LOG_TAG WARN: TELEGRAM_BOT_TOKEN not found — skipping notification" >&2
fi
