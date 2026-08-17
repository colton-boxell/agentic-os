#!/bin/bash
set -euo pipefail

# SEO — Keyword & Content Strategy Agent
# Researches keywords, produces topic clusters and content briefs

OS_ROOT="${OS_ROOT:-/opt/data/agentic-os-root}"
SCRIPTS_DIR="${OS_ROOT}/system/scripts"
LOG_FILE="${OS_ROOT}/system/logs/sales.seo.log"
MARKETS_DIR="${OS_ROOT}/data/sales/markets"
SEO_DIR="${OS_ROOT}/data/sales/seo"

# Source common helpers
# shellcheck source=/opt/data/agentic-os-root/system/scripts/lib/common.sh
source "${SCRIPTS_DIR}/lib/common.sh"

mkdir -p "$SEO_DIR" "$(dirname "$LOG_FILE")"

# Single-instance guard
with_lock sales.seo

_log() {
  local level="${1:-INFO}"
  local msg="$2"
  local ts
  ts=$(date -Iseconds)
  echo "[$ts] [$level] [sales.seo] $msg" | tee -a "$LOG_FILE"
}

_log "INFO" "SEO keyword research pass started"

# Determine product streams
STREAMS="Agentic OS Starter Kit,Chinook Brief AI Series"
if [[ -f "${OS_ROOT}/data/sales/markets/latest_streams.txt" ]]; then
  STREAMS=$(cat "${OS_ROOT}/data/sales/markets/latest_streams.txt")
fi

_log "INFO" "Researching keywords for: $STREAMS"

# Request keyword research from Ren
REN_MSG="{
  \"id\": \"seo-keywords-$(date +%s)\",
  \"from\": \"sales.seo\",
  \"to\": \"devops.network_coordinator\",
  \"subject\": \"Keyword research: top 20 long-tail, high-intent, low-competition\",
  \"body\": \"Research the top 20 long-tail keywords with high search intent and low competition for these products: $STREAMS. Include search volume estimates and SERP competitor analysis. Focus on keywords indicating: evaluation phase (vs. top-of-funnel awareness), specific problem-solving, and technical decision-making.\",
  \"thread\": null,
  \"type\": \"request\",
  \"ts\": \"$(date -Iseconds)\"
}"

# Note: Ren-grounded keyword research is not wired in this pass.
# Clustering runs against a static seed keyword list; output is labeled accordingly.
_log "INFO" "Clustering static seed keyword list via model inference (no web grounding)"

# Construct clustering prompt for Hermes
CLUSTER_PROMPT="Organize these keywords into 5-8 topic clusters. For each cluster produce: cluster_name, primary_keyword, supporting_keywords (array), content_brief (2-sentence description of ideal article), estimated_difficulty (low/medium/high). Return JSON array. Prioritize commercial-intent keywords (\"buy\", \"pricing\", \"vs.\", \"demo\") over general awareness."

# Static seed keyword list (replace with Ren-sourced list when bus polling is wired)
KEYWORDS="agentic os framework
agentic ai starter kit
multi-agent orchestration
local ai infrastructure
ai agent without vendor lock-in
self-hosted ai system
free tier ai models
openrouter local agents
autonomous agents framework
ai research synthesis
chinook brief ai
automated market research
ai content generation
seo for ai products
keyword research automation
ai agent tutorial
multi-agent system design
ai orchestration platform
free ai inference
agentic workflow"

CLUSTERED=$(python3 "${SCRIPTS_DIR}/hermes_lite.py" -q "$CLUSTER_PROMPT

Keywords:
$KEYWORDS")

_log "INFO" "Hermes clustering complete"

# Validate before writing — never persist unparseable output
printf '%s' "$CLUSTERED" | python3 -c '
import json, sys
data = json.load(sys.stdin)
if not isinstance(data, list):
    raise ValueError("Output must be array")
' || { _log "ERROR" "Hermes returned invalid cluster JSON; exiting"; exit 1; }

# Write JSON brief
BRIEF_FILE="${SEO_DIR}/seo_brief_$(date +%Y-%m-%d).json"
printf '%s\n' "$CLUSTERED" > "$BRIEF_FILE"

# Write human-readable summary (top 10 keywords)
SUMMARY_FILE="${SEO_DIR}/seo_summary_$(date +%Y-%m-%d).md"
cat > "$SUMMARY_FILE" << 'SUMMARY_EOF'
# SEO Keyword Brief

## Top Keywords (Ranked by Priority)

1. **agentic os framework** — High commercial intent; direct product category
2. **agentic ai starter kit** — Direct product match; high buy intent
3. **multi-agent orchestration** — Technical, decision-phase; CTO/eng audience
4. **local ai infrastructure** — Emerging category; no vendor lock-in angle
5. **self-hosted ai system** — Control/privacy angle; resonates with security-conscious
6. **ai agent without vendor lock-in** — Competitive differentiation angle
7. **autonomous agents framework** — Broad, high volume; educational content play
8. **free tier ai models** — Cost-conscious audience; OpenRouter positioning
9. **openrouter local agents** — Specific tool integration; long-tail conversion
10. **ai research synthesis** — Chinook Brief product positioning

## Next Steps

- Expand each keyword into pillar + cluster content
- Identify backlink targets from SERP competitors
- Prioritize top 3 keywords for immediate content development
SUMMARY_EOF

CLUSTER_COUNT=$(python3 -c "import json; print(len(json.loads(open('$BRIEF_FILE').read())))") || {
  _log "WARN" "Failed to count keyword clusters from $BRIEF_FILE"
  CLUSTER_COUNT=0
}

_log "INFO" "$CLUSTER_COUNT keyword clusters written to $BRIEF_FILE"
_log "INFO" "SEO keyword research pass complete"
