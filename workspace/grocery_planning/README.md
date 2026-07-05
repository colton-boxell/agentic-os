# grocery_planning/

**Role:** Meal planning and grocery list generation.

**Upstream dependencies (both required before generating output):**
1. `../cuisine/` — recipe source library; read `cuisine/index.md` for available dishes
2. `../accounting_and_forecast/output/` — budget authority; read the latest `forecast_*.md` for the current food budget ceiling before generating any plan

**Constraint:** Plans must not exceed the food budget figure in the latest `accounting_and_forecast` forecast output. If that figure is unavailable, halt and surface the missing dependency — do not proceed unconstrained.

**Note:** `grocery_planning` and `home_improvement` both draw budget constraints from `accounting_and_forecast` but have no direct relationship with each other. Do not infer a connection between them.

---

Meal selection, ingredient aggregation, and shopping list generation — budget-constrained
from the `accounting_and_forecast` pipeline, optimized for competitive athletic performance.

## System Architecture

```
accounting_and_forecast/pipeline_output.json
        │  (weekly budget derivation)
        ▼
grocery_planning/budget.yaml  ←──  user overrides
        │
        ▼
scripts/generate_plan.py
        │  (reads cuisine recipes, scores by protein/$ efficiency,
        │   selects optimal meal set, aggregates ingredients)
        ▼
scripts/pc_express.py  ←──  PC Express MCP (Playwright)
        │  (price lookup: searches pcexpress.ca per item,
        │   returns {name, price, unit, available, store_code})
        │  (falls back to price_cache.yaml if MCP unavailable)
        ▼
weekly/week_YYYY_WXX.md  (output: meal plan + consolidated shopping list)
```

## PC Express MCP Integration

`pc_express.py` is the interface layer between this system and the Loblaws PC Express
website. It is designed to be driven by a Hermes agent session using the Playwright MCP
toolset (`mcp__plugin_playwright_playwright__*`).

**To run a fresh price lookup:**
1. Open a Hermes session
2. Run: `python grocery_planning/scripts/pc_express.py --fetch shopping_list.json`
   The agent will navigate pcexpress.ca, search each ingredient, and write prices to
   `price_cache.yaml`.
3. Re-run `generate_plan.py` — it picks up the cached prices automatically.

**Authentication:** PC Express requires login. Store credentials in
`/opt/data/.env` as `PC_EXPRESS_EMAIL` and `PC_EXPRESS_PASSWORD`.
The script reads these via `os.environ`; never hardcode them.

**Store selection:** Default store is set in `budget.yaml` → `pc_express.store_code`.
Edmonton Loblaws stores: T5J / T6G area. Update to your nearest location.

## Optimization Objective

Given budget B ($/week), select N meals from `life/cuisine/` to maximize:

    score = Σ protein_g × micronutrient_bonus / (estimated_cost_$)

Subject to:
- Total ingredient cost ≤ B
- Daily protein ≥ 160 g (competition weight 77.3 kg × 2.1 g/kg)
- Training-day carbs ≥ 350 g
- At least 1 batch-cookable meal per week (efficiency)
- At least 2 different cuisines represented (micronutrient diversity)

Micronutrient bonus weights:
- Omega-3 sources (fish, shellfish): 1.2×
- Collagen sources (braised bone-in, shanks): 1.15×
- High-iron sources (red meat, leafy greens): 1.1×
- Cruciferous/dark leafy veg: 1.1×

## Files

| File | Purpose |
|------|---------|
| `budget.yaml` | Budget config + PC Express store settings |
| `pantry.yaml` | Standing pantry — excluded from shopping list |
| `price_cache.yaml` | Last fetched PC Express prices (auto-updated) |
| `scripts/generate_plan.py` | Main meal planner + shopping list generator |
| `scripts/pc_express.py` | PC Express MCP client + price fetcher |
| `weekly/week_YYYY_WXX.md` | Generated weekly shopping lists |

## Quick Start

```bash
cd /opt/data/life/grocery_planning

# Generate this week's plan (uses cached prices)
python scripts/generate_plan.py

# Refresh prices from PC Express (requires Hermes + Playwright MCP)
python scripts/pc_express.py --fetch weekly/week_$(date +%Y_W%V).json

# Override budget for this week only
python scripts/generate_plan.py --budget 130
```
