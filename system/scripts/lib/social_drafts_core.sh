# social_drafts_core.sh — shared draft-pool generation for Alex (research_synthesis).
# Sourced by generate_social_drafts.sh (manual/ARS-triggered) and product_watchdog.sh
# (2-hourly cron). Requires lib/common.sh to be sourced first (hermes_call_with_retry).
#
# generate_draft_pool <approved_file> <log_tag>
#   1. Archives the current draft pool to drafts/archive/YYYY-MM/
#   2. Builds the Alex prompt from the approved listing + research context
#   3. Calls hermes (3 attempts, partial output discarded on failure)
#   4. Parses "=== DRAFT_NN ===" blocks into drafts/<slug>_post_NN.md

SDC_RS_ROOT="/opt/data/projects/research_synthesis"
SDC_PRODUCT_DIR="$SDC_RS_ROOT/product"
SDC_DRAFTS_DIR="$SDC_RS_ROOT/marketing/social_media/drafts"
SDC_ARCHIVE_BASE="$SDC_DRAFTS_DIR/archive"
SDC_SOUL_PATH="$SDC_RS_ROOT/marketing/social_media/SOUL.md"
SDC_MODEL="nvidia/nemotron-3-super-120b-a12b:free"

generate_draft_pool() {
  local approved_file="$1" log_tag="$2"
  local hermes_bin="${HERMES_BIN:-/opt/hermes/.venv/bin/hermes}"
  local today; today=$(TZ=America/Edmonton date +%Y-%m-%d)

  local prompt_file output_file
  prompt_file=$(mktemp) && output_file=$(mktemp)
  chmod 600 "$prompt_file" "$output_file"
  # shellcheck disable=SC2064
  trap "rm -f '$prompt_file' '$output_file'" RETURN

  mkdir -p "$SDC_ARCHIVE_BASE"

  # ── Archive current pool ──
  local month_archive archived=0 f
  month_archive="$SDC_ARCHIVE_BASE/$(TZ=America/Edmonton date +%Y-%m)"
  mkdir -p "$month_archive"
  while IFS= read -r -d '' f; do
    mv "$f" "$month_archive/"
    archived=$((archived + 1))
  done < <(find "$SDC_DRAFTS_DIR" -maxdepth 1 -name "*.md" ! -name "linkedin_about_me.md" -print0 2>/dev/null)
  echo "$log_tag Archived $archived draft(s) to $month_archive"

  # ── Build Alex prompt ──
  TODAY="$today" APPROVED_FILE="$approved_file" PRODUCT_DIR="$SDC_PRODUCT_DIR" \
  SOUL_PATH="$SDC_SOUL_PATH" python3 - "$prompt_file" <<'PYEOF'
import os, glob, sys

prompt_file   = sys.argv[1]
today         = os.environ["TODAY"]
approved_path = os.environ["APPROVED_FILE"]
product_dir   = os.environ["PRODUCT_DIR"]
soul_path     = os.environ["SOUL_PATH"]

def read(p):
    try: return open(p).read()
    except OSError: return f"(not found: {p})"

soul     = read(soul_path)
approved = read(approved_path)

research_context = ""
SKIP_NAMES    = {"SOUL.md", "MEMORY.md", "LEARNINGS.md", "FUTURE_TOPICS.md"}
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

  local prompt_size
  prompt_size=$(wc -c < "$prompt_file")
  [[ $prompt_size -gt 500000 ]] && echo "$log_tag WARN: prompt is ${prompt_size} bytes — approaching ARG_MAX" >&2

  # ── Call Alex ──
  echo "$log_tag Calling Alex to generate draft pool..."
  if ! hermes_call_with_retry 3 300 20 -- \
      "$hermes_bin" chat -Q -q "$(cat "$prompt_file")" -m "$SDC_MODEL" > "$output_file"; then
    echo "$log_tag ERROR: Alex draft generation failed after 3 attempts" >&2
    return 1
  fi
  if ! grep -q "=== DRAFT_01 ===" "$output_file"; then
    echo "$log_tag ERROR: Alex output missing DRAFT blocks — not writing" >&2
    return 1
  fi

  # ── Parse and write drafts ──
  local product_slug
  product_slug=$(basename "$approved_file" \
    | sed 's/_APPROVED.*//' \
    | tr '[:upper:]' '[:lower:]' \
    | tr ' ' '_' \
    | tr -cs '[:alnum:]_' '_' \
    | sed 's/_*$//')

  OUTPUT_FILE="$output_file" PRODUCT_SLUG="$product_slug" \
  DRAFTS_DIR="$SDC_DRAFTS_DIR" LOG_TAG="$log_tag" python3 - <<'PYEOF'
import re, os

output_file = os.environ["OUTPUT_FILE"]
slug        = os.environ["PRODUCT_SLUG"]
drafts_dir  = os.environ["DRAFTS_DIR"]
log_tag     = os.environ["LOG_TAG"]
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
    print(f"{log_tag} Written: {os.path.basename(fname)}")
    count += 1

print(f"{log_tag} {count} new draft(s) ready in pool")
PYEOF
}
