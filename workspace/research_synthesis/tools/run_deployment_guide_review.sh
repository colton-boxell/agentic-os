#!/usr/bin/env bash
# run_deployment_guide_review.sh
# Convenes James (Product/Content), Dana (Operations), and Sophia (Marketing)
# for a pre-publication review of the Algorithmic Deployment Guide + bundle
# listing copy. Routes through Hermes/OmniRoute (free-tier), never direct API.
# Writes one verdict file per agent to product/reviews/. Advisory only —
# does not publish, does not touch Payhip, does not promote DRAFT to FINAL.
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
OS_ROOT="${OS_ROOT:-$(cd "$SCRIPT_DIR/../../.." && pwd)}"
WS="${OS_ROOT}/workspace/research_synthesis"
HERMES_BIN="${HERMES_BIN:-/opt/hermes/.venv/bin/hermes}"
OUT_DIR="${WS}/product/reviews"
mkdir -p "$OUT_DIR"

DRAFT="${WS}/product/deployment_guide_draft_v1.md"
LISTING="${WS}/product/payhip_listing_bundle_draft.md"

declare -A SOUL_PATH=(
  [james]="${WS}/product/SOUL.md"
  [dana]="${WS}/operations/SOUL.md"
  [sophia]="${WS}/marketing/SOUL.md"
)
declare -A FOCUS=(
  [james]="You review for research integrity and content quality: citation accuracy, whether claims are traceable to sources, whether weak-evidence sections are honestly labeled rather than smoothed into confident prose, AI disclosure completeness, and whether the piece is genuinely ready to ship. Flag anything that looks fabricated, overstated, or missing a required disclosure."
  [dana]="You review for operations risk: Payhip/Gumroad ToS compliance, pricing framing (no manipulative anchoring or false scarcity per SOUL.md), whether the bundle listing copy makes any claim that could create a legal or consumer-protection problem, and whether anything here needs your sign-off before it goes near a storefront."
  [sophia]="You review the Payhip bundle listing copy for marketing voice and distribution readiness: does it match this project's established voice (first-person, opinionated-but-sourced, no corporate jargon — see content_strategy.md), is it consistent with how Paper 2 was already marketed, and is it going to convert on the LinkedIn funnel this project runs."
)

for agent in james dana sophia; do
  soul="${SOUL_PATH[$agent]}"
  focus="${FOCUS[$agent]}"
  echo "== Reviewing as $agent =="

  PROMPT="$(cat "$soul")

---

You are attending a pre-publication review of a new product: The Algorithmic Deployment Guide, shipping bundled with Paper 2 (AI and the Workforce) on Payhip. Nothing has been published yet — this is a human-gated review per this project's SOUL.md (no agent publishes autonomously).

YOUR REVIEW FOCUS: ${focus}

DEPLOYMENT GUIDE DRAFT (full prose, already reviewed once for content by the human founder — thesis statement, §2 and §7 recently expanded, §5 already judged strongest):
---
$(cat "$DRAFT")
---

PROPOSED PAYHIP BUNDLE LISTING COPY (draft, price left as placeholder for the human to set):
---
$(cat "$LISTING")
---

Give a verdict: APPROVE, APPROVE WITH NOTES, or BLOCK. Be specific and cite the exact passage if you flag something. Keep it under 400 words. This is advisory input for the human founder's final decision, not a publish action."

  REPORT=$(timeout 300 "$HERMES_BIN" -z "$PROMPT" 2>"/tmp/${agent}_review_err.log") || {
    echo "  ERROR: hermes exited nonzero for $agent" >&2
    cat "/tmp/${agent}_review_err.log" >&2
    continue
  }

  if [[ -z "${REPORT// /}" ]]; then
    echo "  ERROR: empty response for $agent" >&2
    continue
  fi

  OUT_FILE="${OUT_DIR}/deployment_guide_review_${agent}.md"
  {
    echo "# Deployment Guide Review — ${agent}"
    echo "_Generated $(date -u +%Y-%m-%dT%H:%M:%SZ) via Hermes/OmniRoute (advisory, not a publish action)_"
    echo
    echo "$REPORT"
  } > "$OUT_FILE"
  echo "  -> $OUT_FILE"
done
