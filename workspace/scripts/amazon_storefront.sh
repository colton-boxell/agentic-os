#!/usr/bin/env bash
# amazon_storefront.sh — Weekly FBA product pipeline (storefront.scout)
# Bootstrap (first run): discovers niche, creates brand identity and launch strategy
# Weekly: finds top niche-aligned product, researches suppliers, generates listing copy
# Cron: 0 8 * * 0 /bin/bash ${WORKSPACE}/scripts/amazon_storefront.sh >> /opt/data/agentic-os-root/system/logs/amazon_storefront.log 2>&1

set -euo pipefail

export HERMES_HOME="/opt/data"
OS_ROOT="${OS_ROOT:-${HERMES_HOME}/agentic-os-root}"
WORKSPACE="${WORKSPACE:-$OS_ROOT/workspace}"
HERMES_BIN="${HERMES_BIN:-/opt/hermes/.venv/bin/hermes}"
source "${OS_ROOT}/system/scripts/lib/common.sh"
PROJECT_DIR="${WORKSPACE}/amazon_storefront"
BRAND_FILE="$PROJECT_DIR/brand/brand.md"
STRATEGY_FILE="$PROJECT_DIR/brand/strategy.md"
PRODUCTS_DIR="$PROJECT_DIR/products"
DATA_DIR="$OS_ROOT/data/amazon_storefront"
SHORT_TERM_DIR="$OS_ROOT/memory/short-term"
MEMORY_FILE="${OS_ROOT}/memory/agents/storefront.scout.md"
LOG_TAG="[amazon_storefront]"
TODAY=$(TZ=America/Edmonton date +%Y-%m-%d)
WEEK=$(TZ=America/Edmonton date +%G-W%V)
SCRATCH=$(mktemp -d)
trap '_aos_emit_run_end $?; rm -rf "$SCRATCH"' EXIT

echo "$LOG_TAG Starting run — $TODAY (week $WEEK)"

"$OS_ROOT/system/scripts/preflight.sh" amazon_storefront || exit 1

mkdir -p "$DATA_DIR" "$SHORT_TERM_DIR" "$PRODUCTS_DIR" "$PROJECT_DIR/brand"

# ── Hermes runner ─────────────────────────────────────────────────────────────
hermes_query() {
    local mode="$1" prompt="$2"
    local start rc out
    start=$(date +%s)
    if [[ "$mode" == "web" ]]; then
        out=$(HERMES_HOME=/opt/data "$HERMES_BIN" -t web -m openrouter/google/gemini-2.5-flash -z "$prompt") && rc=0 || rc=$?
    else
        out=$(HERMES_HOME=/opt/data "$HERMES_BIN" -m openrouter/google/gemini-2.5-flash -z "$prompt") && rc=0 || rc=$?
    fi
    emit_event infer "$([[ $rc -eq 0 ]] && echo ok || echo error)" \
      "mode=$mode duration_s=$(( $(date +%s) - start )) chars=${#out}"
    printf '%s\n' "$out"
    return "$rc"
}

# ── Slug generator ────────────────────────────────────────────────────────────
make_slug() {
    printf '%s' "$1" | python3 -c "
import re, sys
print(re.sub(r'[^a-z0-9]+', '-', sys.stdin.read().strip().lower()).strip('-'))
"
}

# ── Bootstrap: runs once, writes brand/ ──────────────────────────────────────
run_bootstrap() {
    echo "$LOG_TAG [bootstrap] No brand file found — running bootstrap"

    # Step 1: niche discovery
    echo "$LOG_TAG [bootstrap] Step 1: niche discovery"
    PROMPT_1=$(python3 << 'PYEOF'
print("List 10 low-competition household product niches on Amazon where monthly category sales exceed $60,000, competition is thin (fewer than 3 dominant brands), and a private label brand could realistically enter. For each niche estimate: monthly sales volume, average selling price, number of top competing ASINs. Rank by private-label opportunity score. Format as a numbered list, one niche per line.")
PYEOF
)
    NICHE_LIST=$(hermes_query web "$PROMPT_1")
    echo "$NICHE_LIST" > "$SCRATCH/niche_list.txt"
    echo "$LOG_TAG [bootstrap] Niche list received (${#NICHE_LIST} chars)"

    # Extract top-ranked niche name from the numbered list
    NICHE=$(python3 - "$SCRATCH/niche_list.txt" << 'PYEOF'
import re, sys
text = open(sys.argv[1]).read()
m = re.search(r'^\s*1[.)]\s+\*{0,2}([^*\n:(]+)', text, re.MULTILINE)
niche = m.group(1).strip().lower() if m else 'household kitchen accessories'
print(niche)
PYEOF
)
    echo "$LOG_TAG [bootstrap] Niche selected: $NICHE"

    # Step 3: brand creation
    echo "$LOG_TAG [bootstrap] Step 3: brand creation for niche: $NICHE"
    PROMPT_3=$(python3 - "$NICHE" << 'PYEOF'
import sys
niche = sys.argv[1]
print(f"""Create a brand identity for a private label Amazon storefront selling {niche} products. Provide:
1. Brand name — memorable, easy to spell, not trademarked, 1-2 words max
2. Slogan — one line, benefit-focused, under 10 words
3. Logo concept — visual style, colour palette (name 2-3 specific colours), icon concept descriptive enough for a graphic designer
The brand should feel premium but accessible. Avoid generic words like Pro, Max, Plus, Prime, Elite.
Format your response with these exact labels on their own lines: Brand Name:, Slogan:, Logo Concept:""")
PYEOF
)
    BRAND_OUTPUT=$(hermes_query plain "$PROMPT_3")
    echo "$BRAND_OUTPUT" > "$SCRATCH/brand_output.txt"

    # Step 5: launch strategy
    echo "$LOG_TAG [bootstrap] Step 5: launch strategy"
    PROMPT_5=$(python3 - "$NICHE" << 'PYEOF'
import sys
niche = sys.argv[1]
print(f"""Outline a step-by-step plan to scale a {niche} private label brand on Amazon from $0 to $10,000/month profit within 12 months. Include:
- Startup cost breakdown: initial inventory MOQ cost, product photography, PPC launch budget, Amazon FBA fees estimate
- Launch sequence: listing optimization approach, Vine review program strategy, PPC campaign structure (exact campaign types and starting budgets)
- Monthly revenue and profit milestones for months 1 through 12
Be specific about dollar amounts, timelines, and concrete action steps.""")
PYEOF
)
    STRATEGY_OUTPUT=$(hermes_query plain "$PROMPT_5")

    # Write brand.md with machine-readable header fields
    python3 - "$SCRATCH/brand_output.txt" "$NICHE" "$BRAND_FILE" << 'PYEOF'
import re, sys
brand_text = open(sys.argv[1]).read()
niche, brand_file = sys.argv[2], sys.argv[3]

m = re.search(r'Brand Name:\s*\*{0,2}([^\n*]+)', brand_text, re.IGNORECASE)
brand_name = m.group(1).strip() if m else 'Unnamed Brand'

m = re.search(r'Slogan:\s*\*{0,2}([^\n*]+)', brand_text, re.IGNORECASE)
slogan = m.group(1).strip() if m else 'Quality You Can Trust'

header = f"**Niche:** {niche}\n**Brand:** {brand_name}\n**Slogan:** {slogan}\n\n"
with open(brand_file, 'w') as f:
    f.write(header + brand_text)
print(f"brand.md written: {brand_name} / {slogan}")
PYEOF

    # Write strategy.md
    echo "$STRATEGY_OUTPUT" > "$STRATEGY_FILE"

    echo "$LOG_TAG [bootstrap] Complete — niche locked: $NICHE"
    echo "$LOG_TAG [bootstrap] Files: $BRAND_FILE / $STRATEGY_FILE"
}

# ── Weekly pipeline ───────────────────────────────────────────────────────────
run_weekly() {
    local niche brand_name slogan
    niche=$(grep '^\*\*Niche:\*\*' "$BRAND_FILE" | sed 's/\*\*Niche:\*\* //')
    brand_name=$(grep '^\*\*Brand:\*\*' "$BRAND_FILE" | sed 's/\*\*Brand:\*\* //')
    slogan=$(grep '^\*\*Slogan:\*\*' "$BRAND_FILE" | sed 's/\*\*Slogan:\*\* //')
    echo "$LOG_TAG [weekly] Niche: $niche | Brand: $brand_name"

    # Step 1: niche-constrained product discovery
    echo "$LOG_TAG [weekly] Step 1: product discovery within niche"
    PROMPT_W1=$(python3 - "$niche" << 'PYEOF'
import sys
niche = sys.argv[1]
print(f"""List 10 specific low-competition products within the {niche} category on Amazon. Monthly sales should exceed $60,000 with fewer than 3 dominant brands. For each product provide: estimated monthly sales, average selling price, number of top competing ASINs, and a one-sentence opportunity summary. Rank by private-label opportunity score. Format as a numbered list.""")
PYEOF
)
    PRODUCT_LIST=$(hermes_query web "$PROMPT_W1")
    echo "$PRODUCT_LIST" > "$SCRATCH/product_list.txt"

    # Select top non-duplicate product
    PRODUCT=$(python3 - "$SCRATCH/product_list.txt" "$PRODUCTS_DIR" << 'PYEOF'
import re, sys, pathlib

text = open(sys.argv[1]).read()
products_dir = pathlib.Path(sys.argv[2])

existing_slugs = set()
if products_dir.exists():
    for d in products_dir.iterdir():
        if d.is_dir():
            parts = d.name.split('_', 1)
            if len(parts) > 1:
                existing_slugs.add(parts[1])

items = re.findall(r'^\s*\d+[.)]\s+\*{0,2}([^*\n:(]+)', text, re.MULTILINE)
for item in items:
    name = item.strip()
    slug = re.sub(r'[^a-z0-9]+', '-', name.lower()).strip('-')
    if slug not in existing_slugs:
        print(name)
        sys.exit(0)

# All items already researched — pick first anyway (rare edge case after 10+ weeks)
print(items[0].strip() if items else 'household organizer set')
PYEOF
)
    echo "$LOG_TAG [weekly] Product selected: $PRODUCT"

    SLUG=$(make_slug "$PRODUCT")
    PRODUCT_DIR="$PRODUCTS_DIR/${WEEK}_${SLUG}"
    mkdir -p "$PRODUCT_DIR"

    # Write full research list as research.md
    {
        echo "# Product Research — $WEEK"
        echo "**Selected product:** $PRODUCT"
        echo "**Niche:** $niche"
        echo ""
        echo "$PRODUCT_LIST"
    } > "$PRODUCT_DIR/research.md"

    # Step 2: supplier research
    echo "$LOG_TAG [weekly] Step 2: supplier research"
    PROMPT_W2=$(python3 - "$PRODUCT" "$niche" << 'PYEOF'
import sys
product, niche = sys.argv[1], sys.argv[2]
print(f"""Suggest 5 trusted manufacturers for {product} (a {niche} product) suitable for Amazon FBA private labelling. For each supplier provide: company name, typical MOQ (target under 500 units), price range per unit, estimated lead time, whether they offer private label/custom branding, and how to find them (Alibaba search term or trade show name). Prefer Alibaba Gold Suppliers or trade-show-recognized manufacturers. Format as a numbered list.""")
PYEOF
)
    SUPPLIERS=$(hermes_query web "$PROMPT_W2")
    {
        echo "# Supplier Research — $PRODUCT ($WEEK)"
        echo ""
        echo "$SUPPLIERS"
    } > "$PRODUCT_DIR/suppliers.md"

    # Step 4: listing copy
    echo "$LOG_TAG [weekly] Step 4: listing copy"
    PROMPT_W4=$(python3 - "$PRODUCT" "$brand_name" "$slogan" "$niche" << 'PYEOF'
import sys
product, brand, slogan, niche = sys.argv[1], sys.argv[2], sys.argv[3], sys.argv[4]
print(f"""Write a complete Amazon product listing for {product} under the brand {brand} (slogan: "{slogan}"). Include:
1. Title — keyword-rich, under 200 characters, include the brand name
2. Five bullet points — each starting with a bold ALL-CAPS benefit phrase, followed by keyword-rich supporting copy
3. Product description — 150-200 words of persuasive prose, addresses the top 3 buyer objections for this product type, ends with a call to action
Optimize for buyers searching for {product} in the {niche} category on Amazon.""")
PYEOF
)
    LISTING=$(hermes_query plain "$PROMPT_W4")
    {
        echo "# Amazon Listing — $PRODUCT ($WEEK)"
        echo "**Brand:** $brand_name | **Niche:** $niche"
        echo "**Status:** PENDING HUMAN REVIEW — do not submit without approval"
        echo ""
        echo "$LISTING"
    } > "$PRODUCT_DIR/listing.md"

    # Write latest_opportunity.md for daily brief
    mkdir -p "$DATA_DIR"
    python3 - "$PRODUCT_DIR/research.md" "$PRODUCT" "$niche" "$brand_name" "$WEEK" "$SLUG" \
              "$DATA_DIR/latest_opportunity.md" << 'PYEOF'
import sys, re
research_file, product, niche, brand, week, slug, outfile = sys.argv[1:]
text = open(research_file).read()
word = product.split()[0].lower()
lines = [l.strip() for l in text.split('\n') if word in l.lower() and len(l.strip()) > 20]
summary = lines[0][:200] if lines else f"Low-competition product opportunity in {niche}."
content = f"""**Week:** {week}
**Niche:** {niche}
**Brand:** {brand}
**Product:** {product}
**Opportunity:** {summary}
**Listing:** products/{week}_{slug}/listing.md
**Suppliers:** products/{week}_{slug}/suppliers.md
**Status:** Pending human review — do not contact suppliers or submit listing without approval
"""
with open(outfile, 'w') as f:
    f.write(content)
print(f"latest_opportunity.md written for {product}")
PYEOF

    # Update MEMORY.md
    python3 - "$MEMORY_FILE" "$niche" "$brand_name" "$PRODUCT" "$WEEK" "$TODAY" << 'PYEOF'
import sys, re
memory_file, niche, brand, product, week, today = sys.argv[1:]
try:
    text = open(memory_file).read()
except FileNotFoundError:
    text = "# storefront.scout — MEMORY\n\n"

def set_field(text, key, value):
    pattern = rf'^\*\*{re.escape(key)}:\*\*.*$'
    new_line = f'**{key}:** {value}'
    if re.search(pattern, text, re.MULTILINE):
        return re.sub(pattern, new_line, text, flags=re.MULTILINE)
    return text.rstrip() + f'\n{new_line}\n'

for key, val in [('Status', 'active'), ('Niche', niche), ('Brand', brand),
                 ('Latest Product', product), ('Latest Week', week),
                 ('Last Run', today), ('Pipeline', 'weekly — active')]:
    text = set_field(text, key, val)

with open(memory_file, 'w') as f:
    f.write(text.strip() + '\n')
PYEOF

    # Session buffer for audit trail
    python3 - "$SHORT_TERM_DIR/amazon_storefront_${WEEK}.md" \
              "$niche" "$brand_name" "$PRODUCT" "$SLUG" "$WEEK" "$TODAY" << 'PYEOF'
import sys
outfile, niche, brand, product, slug, week, today = sys.argv[1:]
content = f"""# amazon_storefront session buffer — {week}
Generated: {today}

**Niche:** {niche}
**Brand:** {brand}
**Product selected:** {product}
**Product slug:** {slug}

**Files written:**
- products/{week}_{slug}/research.md
- products/{week}_{slug}/suppliers.md
- products/{week}_{slug}/listing.md
- data/amazon_storefront/latest_opportunity.md

**Status:** Pending human review — no external action taken
"""
with open(outfile, 'w') as f:
    f.write(content)
PYEOF

    echo "$LOG_TAG [weekly] Done — $PRODUCT | dir: ${WEEK}_${SLUG}"
}

# ── Entry point ───────────────────────────────────────────────────────────────
if [[ ! -f "$BRAND_FILE" ]]; then
    run_bootstrap
else
    run_weekly
fi

TZ=America/Edmonton date +%Y-%m-%dT%H:%M:%S > /opt/data/agentic-os-root/data/amazon_storefront/.last_success
mkdir -p "$(dirname ${OS_ROOT}/memory/agents/storefront.scout.learnings.md)"
echo "$(TZ=America/Edmonton date +%Y-%m-%d) — run completed successfully" >> ${OS_ROOT}/memory/agents/storefront.scout.learnings.md
echo "$LOG_TAG Done"
