# Amazon Storefront — Design Spec
**Date:** 2026-06-23  
**Status:** Approved for implementation

---

## 1. Overview

An autonomous weekly pipeline that discovers low-competition Amazon FBA product opportunities, generates supplier research and listing copy, and surfaces results in the daily Telegram brief for human review. Brand identity and niche are established once on first run and remain fixed — subsequent runs add new products that fit the established niche.

**Governing constraints:**
- All inference via Hermes (OpenRouter free tier) — no paid API keys
- Human approval required before any listing goes live, any supplier is contacted, or any capital is committed
- Idempotent brand/niche/strategy: once written, never overwritten by automation

---

## 2. Directory Structure

```
/opt/data/agentic-os-root/workspace/amazon_storefront/
├── SOUL.md                        — agent identity, brand guardian role, operating principles
├── MEMORY.md                      — current state: niche, active products, pipeline status
├── LEARNINGS.md                   — proposed rule updates (human-gated before SOUL.md integration)
├── brand/
│   ├── brand.md                   — niche, brand name, slogan, logo concept (FIXED after bootstrap)
│   └── strategy.md                — $10k/month launch plan, cost breakdown, milestones (FIXED)
└── products/
    └── YYYY-WNN_<slug>/           — one directory per weekly top-pick
        ├── research.md            — step 1 output: opportunity analysis for chosen product
        ├── suppliers.md           — step 2 output: manufacturer shortlist
        └── listing.md             — step 4 output: title, bullets, description

/opt/data/agentic-os-root/data/amazon_storefront/
    └── latest_opportunity.md      — symlinked summary for daily brief consumption
```

**Cron log:** `agentic-os-root/system/logs/amazon_storefront.log`  
**Session buffer:** `agentic-os-root/memory/short-term/amazon_storefront_YYYY-WNN.md`

---

## 3. Bootstrap Flow (first run only)

Triggered when `brand/brand.md` does not exist.

**Step 1 — Niche discovery:**
```
Prompt: "List 10 low-competition household product niches on Amazon where monthly 
category sales exceed $60,000, competition is thin (fewer than 3 dominant brands), 
and a private label brand could realistically enter. For each niche, estimate: 
monthly sales volume, average selling price, number of top competing ASINs. 
Rank by private-label opportunity score. Format as a numbered list."
```
Tool: `hermes -t web -z` (web search enabled)  
Top-ranked niche becomes the locked niche for all future runs.

**Step 3 — Brand creation:**
```
Prompt: "Create a brand identity for a private label Amazon storefront selling 
[NICHE] products. Provide:
1. Brand name — memorable, easy to spell, not trademarked
2. Slogan — one line, benefit-focused
3. Logo concept — visual style, colour palette, icon concept for a designer
The brand should feel premium but accessible. Avoid generic words like Pro, Max, Plus."
```
Tool: `hermes -z` (no web search needed)

**Step 5 — Launch strategy:**
```
Prompt: "Outline a step-by-step plan to scale a [NICHE] private label brand on 
Amazon from $0 to $10,000/month profit within 12 months. Include:
- Startup cost breakdown (inventory, photography, PPC budget)
- Launch sequence: listing optimization → Vine reviews → PPC campaign structure
- Monthly milestones with specific dollar targets
Be precise about dollar amounts and timelines."
```
Tool: `hermes -z`

**Bootstrap writes:**
- `brand/brand.md` — structured with machine-readable header fields (see §6)
- `brand/strategy.md` — full strategy text

Bootstrap runs **once**. Script checks for `brand/brand.md` at the top of every run and exits the bootstrap path if it exists.

---

## 4. Weekly Pipeline (every Sunday 8 AM)

Triggered when `brand/brand.md` exists. Reads `NICHE` and `BRAND_NAME` from the structured header.

**Step 1 — Niche-constrained product discovery:**
```
Prompt: "List 10 specific low-competition products within the [NICHE] category 
on Amazon. Monthly sales should exceed $60,000, with fewer than 3 dominant brands. 
For each product: estimated monthly sales, average price, top competing ASIN count, 
and a one-sentence opportunity summary. Rank by private-label opportunity score. 
Format as a numbered list."
```
Tool: `hermes -t web -z`  
Top-ranked product (item #1) becomes the weekly pick.

**Deduplication check:** if a product directory with the same slug already exists under `products/`, skip to item #2, and so on.

**Step 2 — Supplier research:**
```
Prompt: "Suggest 5 trusted manufacturers for [PRODUCT] with low minimum order 
quantity (under 500 units) and strong quality reputation. For each: typical MOQ, 
price range per unit, lead time, whether they offer private labelling. 
Prefer Alibaba-verified or trade-show-recognized suppliers."
```
Tool: `hermes -t web -z`

**Step 4 — Listing copy:**
```
Prompt: "Write a complete Amazon product listing for [PRODUCT] under the brand 
[BRAND_NAME] ([SLOGAN]). Include:
1. Title — keyword-rich, under 200 characters
2. Five bullet points — each leading with a benefit, packed with relevant keywords
3. Product description — 150–200 words, persuasive, addresses buyer objections
Optimize for buyers searching for [PRODUCT] in the [NICHE] category."
```
Tool: `hermes -z`

**Weekly writes:**
- `products/YYYY-WNN_<slug>/research.md`
- `products/YYYY-WNN_<slug>/suppliers.md`
- `products/YYYY-WNN_<slug>/listing.md`
- Updates `MEMORY.md` current product field
- Writes session buffer to `memory/short-term/amazon_storefront_YYYY-WNN.md`
- Writes `agentic-os-root/data/amazon_storefront/latest_opportunity.md` for daily brief

---

## 5. Niche Lock

The niche is settled on the **first bootstrap run** and written to `brand/brand.md` with machine-readable fields. The weekly pipeline reads these fields; it never overwrites them.

**`brand/brand.md` header format:**
```markdown
**Niche:** kitchen storage accessories
**Brand:** [brand name here]
**Slogan:** [slogan here]

[Full brand identity text below]
```

Niche extraction in bash:
```bash
NICHE=$(grep '^\*\*Niche:\*\*' "$BRAND_FILE" | sed 's/\*\*Niche:\*\* //')
BRAND_NAME=$(grep '^\*\*Brand:\*\*' "$BRAND_FILE" | sed 's/\*\*Brand:\*\* //')
SLOGAN=$(grep '^\*\*Slogan:\*\*' "$BRAND_FILE" | sed 's/\*\*Slogan:\*\* //')
```

---

## 6. Script Architecture

**File:** `/opt/data/agentic-os-root/workspace/scripts/amazon_storefront.sh`

```
exports → preflight check → bootstrap? 
  yes → step1_bootstrap → step3_brand → step5_strategy → write brand/ → done
  no  → read niche/brand → step1_weekly → dedup → step2_suppliers → step4_listing
      → write products/YYYY-WNN_<slug>/ → update MEMORY.md → write latest_opportunity.md
      → write session buffer → echo success signal
```

**Key conventions:**
- All prompts built via Python subprocess (not bash heredoc) — avoids `$` expansion from file contents
- No `timeout` wrapper on Python calls
- All hermes calls: `HERMES_HOME=/opt/data $HERMES_BIN [-t web] -z "$PROMPT"`
- Success signal: `[amazon_storefront] Done` (picked up by pipeline_status.sh)
- Product slug: lowercase, hyphens, derived from top product name (e.g. `silicone-utensil-rest`)

**Cron entry:**
```
0 8 * * 0 /bin/bash /opt/data/agentic-os-root/workspace/scripts/amazon_storefront.sh >> /opt/data/agentic-os-root/system/logs/amazon_storefront.log 2>&1
```

---

## 7. Daily Brief Integration

Add a `STOREFRONT` section to `scripts/daily_brief.sh`. It reads `latest_opportunity.md` if it exists and was written in the last 7 days.

```
STOREFRONT (pending human review)
Product: [product name]
Niche: [niche]
Opportunity: [one-sentence summary]
Action: Review listing → products/YYYY-WNN_<slug>/listing.md
```

If no opportunity exists yet (pre-bootstrap), section is omitted from the brief.

---

## 8. Pipeline Status Integration

Add to `pipeline_status.sh` job registry:
```bash
check_job "amazon_storefront" "$LOGS_DIR/amazon_storefront.log" "[amazon_storefront] Done" "0"
```
Schedule `"0"` = Sunday only (DOW=0 in `date +%u` is... actually 7. Need to handle DOW=7 for Sunday.)

> **Implementation note:** `date +%u` returns 7 for Sunday, not 0. The `check_job` schedule field must handle `"7"` for Sunday-only jobs.

---

## 9. Agent Registration

Add `storefront.scout` to:
- `agentic-os-root/system/manifest.json`
- `agentic-os-root/agents/storefront_scout.yaml`

Run `ingest_vectors.py` after writing SOUL.md to index the new agent.

---

## 10. Hard Rules (inherited from global.md + project-specific)

- **Never overwrite** `brand/brand.md` or `brand/strategy.md` — these are idempotent after bootstrap
- **Never contact suppliers or submit listings** without explicit written human approval
- **Never add new products outside the established niche** — the niche-constrained step 1 prompt enforces this
- **No paid API keys** — all inference via Hermes free tier
- Human must review `listing.md` before any content goes live on Amazon

---

## 11. Open Questions (pre-implementation)

1. **Sunday DOW handling in pipeline_status.sh:** `date +%u` = 7 on Sunday. The existing schedule field only handles `*`, `1-5`, `6`. Need to add `7` case for Sunday-only jobs.
2. **Bootstrap trigger:** Should bootstrap run immediately on script install, or wait until the first Sunday cron fire? Recommendation: wait for Sunday cron (consistent with all other jobs).
3. **latest_opportunity.md TTL:** Daily brief should show STOREFRONT only if `latest_opportunity.md` mtime ≤ 7 days. If older, omit the section rather than showing stale data.
