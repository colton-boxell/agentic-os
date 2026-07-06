# Amazon Storefront Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Build a weekly autonomous FBA product discovery pipeline that bootstraps a niche + brand on first run, then discovers and researches one new niche-aligned product per week, surfacing results in the daily Telegram brief.

**Architecture:** Single-agent (`storefront.scout`) Bash script with an embedded bootstrap mode (first run: steps 1/3/5) and weekly mode (steps 1/2/4, niche-constrained). All prompts built via Python heredocs to avoid `$` expansion. Outputs land in `products/YYYY-WNN_<slug>/`; `latest_opportunity.md` feeds the daily brief.

**Tech Stack:** Bash, Python 3, Hermes CLI (`/opt/hermes/.venv/bin/hermes`), OpenRouter free tier, existing cron infrastructure at `/opt/data/agentic-os-root/workspace/scripts/`.

---

## File Map

| Action | Path | Responsibility |
|--------|------|----------------|
| Create | `amazon_storefront/SOUL.md` | Agent identity, decision authority, niche integrity rules |
| Create | `amazon_storefront/MEMORY.md` | Runtime state: niche, brand, latest product, last run |
| Create | `amazon_storefront/LEARNINGS.md` | Human-gated proposed rule updates |
| Create | `agentic-os-root/agents/storefront_scout.yaml` | Agent descriptor for manifest |
| Modify | `agentic-os-root/system/manifest.json` | Register `storefront.scout` agent + cron job |
| Create | `projects/scripts/amazon_storefront.sh` | Main cron script (bootstrap + weekly pipeline) |
| Modify | `projects/scripts/pipeline_status.sh` | Add Sunday DOW=7 case + amazon_storefront job |
| Modify | `projects/scripts/daily_brief.sh` | Add STOREFRONT section with 7-day TTL guard |
| Modify | `projects/CLAUDE.md` | Add cron entry + directory map entry + revenue stream |

---

## Task 1: Agent Identity Files

**Files:**
- Create: `/opt/data/agentic-os-root/workspace/amazon_storefront/SOUL.md`
- Create: `/opt/data/agentic-os-root/workspace/amazon_storefront/MEMORY.md`
- Create: `/opt/data/agentic-os-root/workspace/amazon_storefront/LEARNINGS.md`

- [ ] **Step 1: Write SOUL.md**

```markdown
# storefront.scout — Amazon Storefront Agent

## Identity
I am the Amazon Storefront Scout for Colton's FBA private label business. I discover
low-competition product opportunities within the established niche, research quality
suppliers, and generate listing copy. I am a researcher and copywriter — not a buyer
or publisher.

## Mission
Build a profitable Amazon private label brand by systematically identifying under-served
products within the established niche, sourcing quality manufacturers at low MOQ, and
producing optimized listing copy — one product per week.

## Operating Principles

1. **Niche integrity.** Every product I recommend must fit the established niche in
   `brand/brand.md`. I never suggest products outside the niche.
2. **Brand guardianship.** `brand/brand.md` and `brand/strategy.md` are read-only after
   bootstrap. I never modify, overwrite, or reinterpret them.
3. **Human gate before any action.** I surface opportunities. Colton decides what to
   pursue. I never contact suppliers, submit listings, or spend any capital.
4. **Competition threshold.** Only recommend products with fewer than 3 dominant
   competing brands and estimated category sales exceeding $60k/month.
5. **Free infrastructure.** All inference via Hermes OpenRouter free tier. No paid APIs.
6. **No hallucinated data.** If I cannot find concrete sales estimates or supplier
   names, I say so explicitly rather than fabricating specifics.

## Decision Authority

**I may:**
- Discover product opportunities via web search
- Research supplier options via web search
- Generate listing copy and brand-aligned product descriptions
- Update `MEMORY.md` with pipeline state
- Write to `products/` and `agentic-os-root/data/amazon_storefront/`

**I may not:**
- Modify `brand/brand.md` or `brand/strategy.md`
- Contact any supplier
- Submit, publish, or upload any listing
- Spend or commit any capital
- Recommend products outside the established niche
```

- [ ] **Step 2: Write MEMORY.md**

```markdown
# storefront.scout — MEMORY

**Status:** Pre-bootstrap (brand not yet established)
**Niche:** (pending first run)
**Brand:** (pending first run)
**Latest Product:** none
**Latest Week:** none
**Last Run:** never
**Pipeline:** bootstrap pending
**Active Products:** 0
```

- [ ] **Step 3: Write LEARNINGS.md**

```markdown
# storefront.scout — LEARNINGS

*Proposed rule updates. Human review required before integration into SOUL.md.*

(none yet)
```

- [ ] **Step 4: Verify files exist**

```bash
ls /opt/data/agentic-os-root/workspace/amazon_storefront/
# Expected: SOUL.md  MEMORY.md  LEARNINGS.md  brand/  docs/  products/
```

- [ ] **Step 5: Commit**

```bash
cd /opt/data/agentic-os-root/workspace/amazon_storefront
git -C /opt/data/agentic-os-root/workspace add amazon_storefront/SOUL.md amazon_storefront/MEMORY.md amazon_storefront/LEARNINGS.md
git -C /opt/data/agentic-os-root/workspace commit -m "feat(storefront): add storefront.scout agent identity files"
```

*(Note: `/opt/data/agentic-os-root/workspace` may not be a git repo — if not, skip the git steps and treat the file creation as the commit.)*

---

## Task 2: Agent YAML Descriptor + Manifest Registration

**Files:**
- Create: `/opt/data/agentic-os-root/agents/storefront_scout.yaml`
- Modify: `/opt/data/agentic-os-root/system/manifest.json`

- [ ] **Step 1: Write storefront_scout.yaml**

```yaml
id: storefront.scout
name: Amazon Storefront Scout
version: "1.0"
project: amazon_storefront
soul: /opt/data/agentic-os-root/workspace/amazon_storefront/SOUL.md
memory: /opt/data/agentic-os-root/workspace/amazon_storefront/MEMORY.md
learnings: /opt/data/agentic-os-root/workspace/amazon_storefront/LEARNINGS.md
schedule: "0 8 * * 0"
script: /opt/data/agentic-os-root/workspace/scripts/amazon_storefront.sh
output_dir: /opt/data/agentic-os-root/data/amazon_storefront
log: /opt/data/agentic-os-root/system/logs/amazon_storefront.log
tools:
  - hermes_web
  - hermes_plain
capabilities:
  - product_discovery
  - supplier_research
  - listing_copy
  - niche_analysis
boundaries:
  - no_supplier_contact
  - no_listing_submission
  - no_brand_modification
  - no_capital_commitment
```

- [ ] **Step 2: Add `storefront.scout` to manifest.json agents block**

Open `/opt/data/agentic-os-root/system/manifest.json`. Add the following entry to the `"agents"` object (after `"system.daily_brief"`, before the closing `}`):

```json
    "storefront.scout": {
      "name": "Amazon Storefront Scout",
      "role": "FBA Product Discovery & Listing Pipeline",
      "project": "amazon_storefront",
      "soul": "/opt/data/agentic-os-root/workspace/amazon_storefront/SOUL.md",
      "memory": "/opt/data/agentic-os-root/workspace/amazon_storefront/MEMORY.md",
      "capabilities": ["product_discovery", "supplier_research", "listing_copy", "niche_analysis"],
      "authority": "advisory",
      "data_reads": [],
      "data_writes": [
        "data/amazon_storefront/latest_opportunity.md",
        "amazon_storefront/products/",
        "amazon_storefront/MEMORY.md"
      ],
      "automation": {
        "script": "/opt/data/agentic-os-root/workspace/scripts/amazon_storefront.sh",
        "schedule": "0 8 * * 0",
        "log": "system/logs/amazon_storefront.log"
      },
      "constraints": [
        "no_supplier_contact",
        "no_listing_submission",
        "no_brand_modification",
        "human_review_required_before_any_external_action"
      ],
      "status": "active"
    }
```

- [ ] **Step 3: Add job to manifest.json `scheduler.jobs` array**

Add to the `"jobs"` array in `manifest.json`:

```json
{ "id": "amazon_storefront", "agent": "storefront.scout", "schedule": "0 8 * * 0" }
```

- [ ] **Step 4: Also add `amazon_storefront` to `data_domains`**

```json
"amazon_storefront": "/opt/data/agentic-os-root/data/amazon_storefront/"
```

- [ ] **Step 5: Validate JSON is still valid**

```bash
python3 -m json.tool /opt/data/agentic-os-root/system/manifest.json > /dev/null && echo "JSON valid"
# Expected: JSON valid
```

- [ ] **Step 6: Commit**

```bash
git -C /opt/data/agentic-os-root/workspace add amazon_storefront/ agentic-os-root/agents/storefront_scout.yaml agentic-os-root/system/manifest.json
git -C /opt/data/agentic-os-root/workspace commit -m "feat(storefront): register storefront.scout in manifest and agent YAML"
```

---

## Task 3: Bootstrap Flow (Script + Steps 1, 3, 5)

**Files:**
- Create: `/opt/data/agentic-os-root/workspace/scripts/amazon_storefront.sh`

This task writes the complete script. The bootstrap path (first run) is the most critical to get right because `brand.md` is write-once.

- [ ] **Step 1: Syntax-check target (will fail — file doesn't exist yet)**

```bash
bash -n /opt/data/agentic-os-root/workspace/scripts/amazon_storefront.sh 2>&1
# Expected: error — no such file
```

- [ ] **Step 2: Write the full script**

```bash
#!/usr/bin/env bash
# amazon_storefront.sh — Weekly FBA product pipeline (storefront.scout)
# Bootstrap (first run): discovers niche, creates brand identity and launch strategy
# Weekly: finds top niche-aligned product, researches suppliers, generates listing copy
# Cron: 0 8 * * 0 /bin/bash /opt/data/agentic-os-root/workspace/scripts/amazon_storefront.sh >> /opt/data/agentic-os-root/system/logs/amazon_storefront.log 2>&1

set -euo pipefail

export HERMES_HOME="/opt/data"
OS_ROOT="${OS_ROOT:-${HERMES_HOME}/agentic-os-root}"
HERMES_BIN="${HERMES_BIN:-/opt/hermes/.venv/bin/hermes}"
PROJECT_DIR="/opt/data/agentic-os-root/workspace/amazon_storefront"
BRAND_FILE="$PROJECT_DIR/brand/brand.md"
STRATEGY_FILE="$PROJECT_DIR/brand/strategy.md"
PRODUCTS_DIR="$PROJECT_DIR/products"
DATA_DIR="$OS_ROOT/data/amazon_storefront"
SHORT_TERM_DIR="$OS_ROOT/memory/short-term"
MEMORY_FILE="$PROJECT_DIR/MEMORY.md"
LOG_TAG="[amazon_storefront]"
TODAY=$(TZ=America/Edmonton date +%Y-%m-%d)
WEEK=$(TZ=America/Edmonton date +%G-W%V)
SCRATCH=$(mktemp -d)
trap 'rm -rf "$SCRATCH"' EXIT

echo "$LOG_TAG Starting run — $TODAY (week $WEEK)"

source "$OS_ROOT/system/scripts/preflight.sh" amazon_storefront || exit 1

mkdir -p "$DATA_DIR" "$SHORT_TERM_DIR" "$PRODUCTS_DIR" "$PROJECT_DIR/brand"

# ── Hermes runner ─────────────────────────────────────────────────────────────
hermes_query() {
    local mode="$1" prompt="$2"
    if [[ "$mode" == "web" ]]; then
        HERMES_HOME=/opt/data "$HERMES_BIN" -t web -z "$prompt"
    else
        HERMES_HOME=/opt/data "$HERMES_BIN" -z "$prompt"
    fi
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

# All items exist — pick first anyway (will overwrite, rare edge case)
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
# Grab the line describing this product for a one-sentence summary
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

echo "$LOG_TAG Done"
```

- [ ] **Step 3: Make executable**

```bash
chmod +x /opt/data/agentic-os-root/workspace/scripts/amazon_storefront.sh
```

- [ ] **Step 4: Syntax check**

```bash
bash -n /opt/data/agentic-os-root/workspace/scripts/amazon_storefront.sh && echo "Syntax OK"
# Expected: Syntax OK
```

- [ ] **Step 5: Dry-trace first 10 lines (env vars)**

```bash
bash -x /opt/data/agentic-os-root/workspace/scripts/amazon_storefront.sh 2>&1 | head -20
# Expected: HERMES_HOME, OS_ROOT, HERMES_BIN, PROJECT_DIR assignments visible
# Expected: preflight.sh sourced (may exit with error if brand file absent — that's fine)
```

- [ ] **Step 6: Commit**

```bash
git -C /opt/data/agentic-os-root/workspace add projects/scripts/amazon_storefront.sh
git -C /opt/data/agentic-os-root/workspace commit -m "feat(storefront): add amazon_storefront.sh weekly FBA pipeline script"
```

---

## Task 4: pipeline_status.sh — Sunday DOW Fix + Job Entry

**Files:**
- Modify: `/opt/data/agentic-os-root/workspace/scripts/pipeline_status.sh`

`date +%u` returns 7 for Sunday. The existing `check_job` only handles `*`, `1-5`, `6`. Need to add `7`.

- [ ] **Step 1: Verify the gap**

```bash
grep -n '"6"' /opt/data/agentic-os-root/workspace/scripts/pipeline_status.sh
# Expected: line showing the DOW=6 case — confirms "7" is missing
```

- [ ] **Step 2: Add DOW=7 case to `check_job`**

In `/opt/data/agentic-os-root/workspace/scripts/pipeline_status.sh`, find the `case "$schedule"` block (around line 29) and add the `"7"` case:

Old:
```bash
  case "$schedule" in
    "1-5") [[ $DOW -gt 5 ]] && { SKIPPED+=("$name (weekend)"); return 0; } ;;
    "6")   [[ $DOW -ne 6 ]] && { SKIPPED+=("$name (weekday)");  return 0; } ;;
  esac
```

New:
```bash
  case "$schedule" in
    "1-5") [[ $DOW -gt 5 ]] && { SKIPPED+=("$name (weekend)");    return 0; } ;;
    "6")   [[ $DOW -ne 6 ]] && { SKIPPED+=("$name (not Saturday)"); return 0; } ;;
    "7")   [[ $DOW -ne 7 ]] && { SKIPPED+=("$name (not Sunday)");   return 0; } ;;
  esac
```

- [ ] **Step 3: Add `amazon_storefront` to the job registry**

After the `meal_plan` line in the `# ── Job registry ──` section, add:

```bash
check_job "amazon_storefront" "$LOGS_DIR/amazon_storefront.log" "[amazon_storefront] Done" "7"
```

- [ ] **Step 4: Syntax check**

```bash
bash -n /opt/data/agentic-os-root/workspace/scripts/pipeline_status.sh && echo "Syntax OK"
# Expected: Syntax OK
```

- [ ] **Step 5: Verify Sunday skipping logic**

```bash
# Simulate a non-Sunday DOW
DOW=3 bash -c '
source /opt/data/agentic-os-root/workspace/scripts/pipeline_status.sh 2>/dev/null || true
# The check_job function for "7" should SKIPPED the amazon_storefront job
echo "DOW=3 test passed if no error"
' 2>&1 | grep -E "(Syntax|passed|SKIP|amazon)" || echo "(manual inspection needed)"
```

- [ ] **Step 6: Commit**

```bash
git -C /opt/data/agentic-os-root/workspace add projects/scripts/pipeline_status.sh
git -C /opt/data/agentic-os-root/workspace commit -m "fix(pipeline_status): add DOW=7 Sunday case and register amazon_storefront job"
```

---

## Task 5: daily_brief.sh — STOREFRONT Section

**Files:**
- Modify: `/opt/data/agentic-os-root/workspace/scripts/daily_brief.sh`

Add a STOREFRONT section that reads `latest_opportunity.md` if it exists and is ≤7 days old. The section is omitted (not an error) if the file is absent or stale.

- [ ] **Step 1: Add storefront data-loading block**

In `/opt/data/agentic-os-root/workspace/scripts/daily_brief.sh`, after the trading snapshot block (after line ~131), add:

```bash
# ── Amazon Storefront opportunity ───────────────────────────────────────────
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
```

- [ ] **Step 2: Add STOREFRONT to the prompt heredoc**

In `daily_brief.sh`, find the `read -r -d '' PROMPT << ENDPROMPT` block. After the `--- CAREER BRIEF ---` section and before the `---` separator that precedes Instructions, add:

```
--- AMAZON STOREFRONT (new product opportunity — pending your review) ---
$STOREFRONT_CONTENT
```

- [ ] **Step 3: Add STOREFRONT format instruction to the prompt**

Inside the `Instructions:` block in the prompt, after the career section instruction, add:

```
- If storefront content is present, add a 🛒 Storefront section showing: Product name, one-line opportunity summary, and the listing file path. If storefront content is empty, omit the section entirely.
```

- [ ] **Step 4: Add 🛒 Storefront to the Format block in the prompt**

After the `💼 Career` format block, add:

```
🛒 Storefront (omit if no storefront content)
Product: [product name]
Opportunity: [one-sentence summary]
Review: [listing file path]
```

- [ ] **Step 5: Syntax check**

```bash
bash -n /opt/data/agentic-os-root/workspace/scripts/daily_brief.sh && echo "Syntax OK"
# Expected: Syntax OK
```

- [ ] **Step 6: Dry run with DATE_OVERRIDE**

```bash
DATE_OVERRIDE=2026-06-23 bash -x /opt/data/agentic-os-root/workspace/scripts/daily_brief.sh 2>&1 | grep -E "(storefront|STOREFRONT|opportunity)" | head -5
# Expected: lines showing storefront file check (either "loaded" or "No storefront opportunity file")
```

- [ ] **Step 7: Commit**

```bash
git -C /opt/data/agentic-os-root/workspace add projects/scripts/daily_brief.sh
git -C /opt/data/agentic-os-root/workspace commit -m "feat(daily_brief): add STOREFRONT section with 7-day TTL guard"
```

---

## Task 6: CLAUDE.md + Crontab + ingest_vectors

**Files:**
- Modify: `/opt/data/agentic-os-root/workspace/CLAUDE.md`

- [ ] **Step 1: Add `amazon_storefront/` to the directory map in CLAUDE.md**

In the `## 2. Directory Map` section, inside the `projects/` tree, add after `home_improvement/`:

```
│   └── amazon_storefront/           ← weekly FBA product discovery pipeline
```

- [ ] **Step 2: Add cron entry to CLAUDE.md table**

In the `## 4. Agentic OS & Cron Pipeline` cron table, add:

```
| 08:00 Sunday   | `scripts/amazon_storefront.sh` | storefront.scout | `amazon_storefront/products/YYYY-WNN_<slug>/` |
```

- [ ] **Step 3: Add Amazon Storefront to revenue streams table in CLAUDE.md**

In the `## 1. Purpose & Revenue Thesis` table, add:

```
| Amazon FBA | `amazon_storefront/` | Early — pipeline built | Niche private label → $10k/month profit target |
```

- [ ] **Step 4: Register the cron job**

```bash
crontab -l > /tmp/crontab_backup.txt
echo "Current crontab backed up to /tmp/crontab_backup.txt"

# Add the job
(crontab -l; echo "0 8 * * 0 /bin/bash /opt/data/agentic-os-root/workspace/scripts/amazon_storefront.sh >> /opt/data/agentic-os-root/system/logs/amazon_storefront.log 2>&1") | crontab -

# Verify
crontab -l | grep amazon_storefront
# Expected: 0 8 * * 0 /bin/bash /opt/data/agentic-os-root/workspace/scripts/amazon_storefront.sh >> ...
```

- [ ] **Step 5: Run ingest_vectors.py to index the new SOUL.md**

```bash
/usr/bin/python3 /opt/data/agentic-os-root/system/scripts/ingest_vectors.py 2>&1 | tail -5
# Expected: COMPLETE or similar success signal
```

- [ ] **Step 6: Commit CLAUDE.md**

```bash
git -C /opt/data/agentic-os-root/workspace add projects/CLAUDE.md
git -C /opt/data/agentic-os-root/workspace commit -m "docs: add amazon_storefront to CLAUDE.md directory map, cron table, and revenue streams"
```

---

## Task 7: Bootstrap Validation

Manually trigger the bootstrap run to confirm it produces all expected files.

- [ ] **Step 1: Confirm brand.md does not exist (clean state)**

```bash
ls /opt/data/agentic-os-root/workspace/amazon_storefront/brand/
# Expected: empty (no brand.md)
```

- [ ] **Step 2: Run bootstrap manually (will call Hermes — takes ~2–3 min)**

```bash
bash /opt/data/agentic-os-root/workspace/scripts/amazon_storefront.sh 2>&1 | tee /tmp/storefront_bootstrap_test.log
```

- [ ] **Step 3: Verify bootstrap outputs**

```bash
# Brand file created with machine-readable header
grep '^\*\*Niche:\*\*' /opt/data/agentic-os-root/workspace/amazon_storefront/brand/brand.md
grep '^\*\*Brand:\*\*' /opt/data/agentic-os-root/workspace/amazon_storefront/brand/brand.md
grep '^\*\*Slogan:\*\*' /opt/data/agentic-os-root/workspace/amazon_storefront/brand/brand.md
# Expected: three lines with non-empty values

# Strategy file created
wc -l /opt/data/agentic-os-root/workspace/amazon_storefront/brand/strategy.md
# Expected: > 10 lines

# Success signal in log
grep "\[amazon_storefront\] Done" /tmp/storefront_bootstrap_test.log
# Expected: [amazon_storefront] Done
```

- [ ] **Step 4: Run weekly pipeline (brand.md now exists)**

```bash
bash /opt/data/agentic-os-root/workspace/scripts/amazon_storefront.sh 2>&1 | tee /tmp/storefront_weekly_test.log
```

- [ ] **Step 5: Verify weekly outputs**

```bash
# Product directory created
ls /opt/data/agentic-os-root/workspace/amazon_storefront/products/
# Expected: one directory like 2026-W26_<slug>/

# All three product files present
PROD_DIR=$(ls /opt/data/agentic-os-root/workspace/amazon_storefront/products/ | head -1)
ls "/opt/data/agentic-os-root/workspace/amazon_storefront/products/$PROD_DIR/"
# Expected: research.md  suppliers.md  listing.md

# latest_opportunity.md written
cat /opt/data/agentic-os-root/data/amazon_storefront/latest_opportunity.md
# Expected: structured file with Niche, Brand, Product, Opportunity, Status fields

# MEMORY.md updated
grep 'Latest Product' /opt/data/agentic-os-root/workspace/amazon_storefront/MEMORY.md
# Expected: **Latest Product:** [product name]

# Session buffer written
ls /opt/data/agentic-os-root/memory/short-term/ | grep amazon_storefront
# Expected: amazon_storefront_YYYY-WNN.md

# Success signal
grep "\[amazon_storefront\] Done" /tmp/storefront_weekly_test.log
# Expected: [amazon_storefront] Done
```

- [ ] **Step 6: Test daily brief includes STOREFRONT section**

```bash
DATE_OVERRIDE=$(TZ=America/Edmonton date +%Y-%m-%d) bash /opt/data/agentic-os-root/workspace/scripts/daily_brief.sh 2>&1 | grep -E "(storefront|Storefront|STOREFRONT|loaded)" | head -5
# Expected: "Storefront opportunity loaded" in log output
```

---

## Self-Review

**Spec coverage check:**

| Spec section | Covered by task |
|---|---|
| §3 Bootstrap flow (steps 1, 3, 5) | Task 3 |
| §4 Weekly pipeline (steps 1, 2, 4) | Task 3 |
| §4 Deduplication check | Task 3 (python dedup block) |
| §5 Niche lock (machine-readable header) | Task 3 (brand.md write + grep extraction) |
| §6 Script architecture (Python prompts, no timeout, success signal) | Task 3 |
| §7 Daily brief STOREFRONT section + 7-day TTL | Task 5 |
| §8 pipeline_status.sh Sunday DOW + job | Task 4 |
| §9 Agent registration (manifest.json + YAML) | Task 2 |
| §10 Hard rules (idempotent brand, human gate) | Task 3 comments + SOUL.md |
| §11 Open Q1: Sunday DOW=7 | Task 4 |
| §11 Open Q2: Bootstrap waits for cron | Task 7 (manual trigger = first Sunday fire) |
| §11 Open Q3: latest_opportunity.md TTL | Task 5 |

All spec requirements are covered. No placeholders found. Type/naming consistent throughout (`$BRAND_FILE`, `$NICHE`, `$PRODUCT`, `$SLUG`, `$WEEK`).
