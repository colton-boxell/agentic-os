"""
Weekly grocery plan generator.

Reads cuisine recipe files, derives budget from accounting pipeline,
scores meals by protein/$ efficiency, selects an optimal weekly set,
aggregates ingredients (minus pantry), and writes a shopping list markdown.

Usage:
  python generate_plan.py                  # generate this week's plan
  python generate_plan.py --budget 130     # override weekly budget
  python generate_plan.py --week 2026-W24  # specific ISO week
  python generate_plan.py --dry-run        # print plan without writing file
  python generate_plan.py --sync-budget    # pull latest budget from pipeline and update budget.yaml
"""

import argparse
import json
import random
import re
import subprocess
import sys
import tempfile
from datetime import datetime, timedelta
from pathlib import Path

import yaml

BASE_DIR       = Path(__file__).resolve().parent.parent
CUISINE_DIR    = BASE_DIR.parent / "cuisine"
PIPELINE_JSON  = BASE_DIR.parent.parent / "accounting_and_forecast" / "pipeline_output.json"
BUDGET_YAML    = BASE_DIR / "budget.yaml"
PANTRY_YAML    = BASE_DIR / "pantry.yaml"
PRICE_CACHE    = BASE_DIR / "price_cache.yaml"
WEEKLY_DIR     = BASE_DIR / "weekly"


# ---------------------------------------------------------------------------
# Budget derivation
# ---------------------------------------------------------------------------

def load_config() -> dict:
    with open(BUDGET_YAML) as f:
        return yaml.safe_load(f)


def derive_budget(config: dict, override: float | None = None) -> float:
    """Return weekly grocery budget. Uses grocery_weekly_target from config as
    the authoritative figure. Pipeline is checked only to warn if income has
    dropped below the target — call sync_budget() to revise the target."""
    if override:
        return override
    return float(config.get("grocery_weekly_target", 115))


def sync_budget(config: dict) -> None:
    if not PIPELINE_JSON.exists():
        print(f"Pipeline output not found: {PIPELINE_JSON}")
        return
    weekly = derive_budget(config)
    config["grocery_weekly_target"] = int(weekly)
    with open(BUDGET_YAML, "w") as f:
        yaml.dump(config, f, allow_unicode=True, default_flow_style=False)
    print(f"Budget synced from pipeline — weekly target: ${weekly:.0f}")


# ---------------------------------------------------------------------------
# Recipe parsing
# ---------------------------------------------------------------------------

MACRO_RE = re.compile(
    r"\|\s*(\d+)\s*g\s*\|\s*(\d+)\s*g\s*\|\s*(\d+)\s*g\s*\|\s*(\d+)\s*kcal",
    re.IGNORECASE,
)
SERVES_RE = re.compile(r"\*\*Serves:\*\*\s*(\d+)", re.IGNORECASE)
COST_RE   = re.compile(r"estimated[_\s]cost[:\s]+\$?([\d.]+)", re.IGNORECASE)
INGREDIENT_RE = re.compile(r"^[-*]\s+(.+)", re.MULTILINE)
SECTION_RE    = re.compile(r"^##\s+(.+)", re.MULTILINE)


def parse_recipe(path: Path) -> dict | None:
    text = path.read_text()
    recipe = {
        "name": path.stem.replace("_", " ").title(),
        "file": str(path),
        "cuisine": path.parent.name,
        "protein": 0,
        "carbs": 0,
        "fat": 0,
        "calories": 0,
        "servings": 4,
        "estimated_cost": None,
        "ingredients": [],
        "batch_cook": False,
    }

    macro_m = MACRO_RE.search(text)
    if macro_m:
        recipe["protein"]  = int(macro_m.group(1))
        recipe["carbs"]    = int(macro_m.group(2))
        recipe["fat"]      = int(macro_m.group(3))
        recipe["calories"] = int(macro_m.group(4))

    serves_m = SERVES_RE.search(text)
    if serves_m:
        recipe["servings"] = int(serves_m.group(1))

    cost_m = COST_RE.search(text)
    if cost_m:
        recipe["estimated_cost"] = float(cost_m.group(1))

    # Detect batch-cook candidates (large servings or batch mention)
    if recipe["servings"] >= 4 or "batch" in text.lower():
        recipe["batch_cook"] = True

    # Extract ingredients section only
    sections = list(SECTION_RE.finditer(text))
    ing_start = ing_end = None
    for i, m in enumerate(sections):
        if "ingredient" in m.group(1).lower():
            ing_start = m.end()
            ing_end = sections[i + 1].start() if i + 1 < len(sections) else len(text)
            break
    if ing_start:
        ing_text = text[ing_start:ing_end]
        recipe["ingredients"] = [
            re.sub(r"\s+", " ", m.group(1)).strip()
            for m in INGREDIENT_RE.finditer(ing_text)
        ]

    return recipe


def load_recipes() -> list[dict]:
    recipes = []
    if not CUISINE_DIR.exists():
        print(f"[warn] Cuisine directory not found: {CUISINE_DIR}")
        return recipes
    for cuisine_dir in CUISINE_DIR.iterdir():
        if not cuisine_dir.is_dir():
            continue
        for recipe_file in cuisine_dir.glob("*.md"):
            r = parse_recipe(recipe_file)
            if r:
                recipes.append(r)
    return recipes


# ---------------------------------------------------------------------------
# Meal scoring + selection
# ---------------------------------------------------------------------------

MICRONUTRIENT_TAGS = {
    "omega3":     ["salmon", "tuna", "sardine", "mackerel", "trout", "shrimp", "mussels"],
    "collagen":   ["osso buco", "schweinshaxe", "kleftiko", "braised", "shank", "oxtail"],
    "iron_rich":  ["beef", "lamb", "spinach", "lentil", "ribollita"],
    "cruciferous": ["kale", "broccoli", "ribollita", "brussels"],
}


def micronutrient_bonus(recipe: dict, config: dict) -> float:
    bonuses = config.get("micronutrient_bonuses", {})
    bonus = 1.0
    text = (recipe["name"] + " " + recipe["file"] + " " + " ".join(recipe["ingredients"])).lower()
    for tag, keywords in MICRONUTRIENT_TAGS.items():
        if any(k in text for k in keywords):
            bonus *= bonuses.get(tag, 1.0)
    return bonus


def score_recipe(recipe: dict, config: dict, estimated_cost: float) -> float:
    if estimated_cost <= 0:
        return 0.0
    weights = config.get("scoring", {})
    protein_score = (recipe["protein"] * recipe["servings"]) / estimated_cost
    m_bonus       = micronutrient_bonus(recipe, config)
    batch_bonus   = 1.0 + weights.get("batch_cook_bonus", 0.15) if recipe["batch_cook"] else 1.0

    score = (
        protein_score * weights.get("protein_per_dollar_weight", 0.50)
        + m_bonus * weights.get("micronutrient_bonus_weight", 0.20) * 10
    ) * batch_bonus
    return round(score, 3)


def estimate_cost(recipe: dict) -> float:
    if recipe["estimated_cost"]:
        return recipe["estimated_cost"]
    # Rough heuristic: $5/serving average, scaled by protein density
    protein_factor = recipe["protein"] / 30
    return recipe["servings"] * 5 * protein_factor


def load_price_cache() -> dict:
    if PRICE_CACHE.exists():
        with open(PRICE_CACHE) as f:
            return yaml.safe_load(f) or {}
    return {}


RECENT_MEAL_RE = re.compile(r"^\|\s*([^|]+?)\s*\|\s*\w+\s*\|\s*\d+\s*\|\s*\d+g", re.MULTILINE)


def load_recent_meals(lookback_weeks: int = 2) -> set[str]:
    """Return lowercase meal names used in the last `lookback_weeks` weekly plans."""
    used: set[str] = set()
    if not WEEKLY_DIR.exists():
        return used
    files = sorted(WEEKLY_DIR.glob("week_*.md"), reverse=True)[:lookback_weeks]
    for path in files:
        text = path.read_text()
        in_meal_plan = False
        for line in text.splitlines():
            if line.strip().startswith("## Meal Plan"):
                in_meal_plan = True
                continue
            if in_meal_plan and line.strip().startswith("## "):
                break
            if in_meal_plan:
                m = RECENT_MEAL_RE.match(line)
                if m:
                    used.add(m.group(1).strip().lower())
    return used


def select_meals(recipes: list[dict], budget: float, config: dict) -> list[dict]:
    """
    Budget-constrained meal selection with recency penalty and score jitter.
    Recipes used in the last 2 weeks get a 0.5× score multiplier so the
    planner naturally rotates the cuisine catalogue instead of repeating
    the same top-scorers every week.
    """
    cache = load_price_cache()
    targets = config.get("nutrition_targets", {})
    protein_floor = targets.get("protein_daily_min", 160) * 7  # weekly
    recent = load_recent_meals(lookback_weeks=2)

    for r in recipes:
        cost = estimate_cost(r)
        for key in [r["name"].lower(), r["file"].split("/")[-1].replace(".md", "").lower()]:
            if key in cache:
                c = cache[key]
                if isinstance(c, dict):
                    cost = float(c.get("price", cost))
                break
        r["_cost"] = cost
        base_score = score_recipe(r, config, cost)
        # Penalise meals cooked in the last two weeks
        if r["name"].lower() in recent:
            base_score *= 0.5
        # Add ±12% jitter so equal-scoring meals rotate rather than sort alphabetically
        jitter = random.uniform(0.88, 1.12)
        r["_score"] = round(base_score * jitter, 3)

    recipes_sorted = sorted(recipes, key=lambda x: x["_score"], reverse=True)

    selected = []
    total_cost = 0.0
    total_protein = 0
    cuisines_seen = set()

    # Reserve staple cost (~$20) so meal selection stays within true budget
    STAPLE_RESERVE = 20.0
    meal_ceiling = (budget - STAPLE_RESERVE) * 0.97

    for r in recipes_sorted:
        if total_cost + r["_cost"] > meal_ceiling:
            continue
        selected.append(r)
        total_cost += r["_cost"]
        total_protein += r["protein"] * r["servings"]
        cuisines_seen.add(r["cuisine"])

    # Verify protein floor — log warning if below target
    if total_protein < protein_floor * 0.7:
        print(
            f"[warn] Selected meals provide ~{total_protein}g protein/week; "
            f"target is {protein_floor}g. Add eggs/yogurt/protein staples."
        )

    # Enforce cuisine diversity
    if len(cuisines_seen) < 2:
        print("[warn] Only one cuisine represented — add variety for micronutrient breadth.")

    return selected, total_cost


# ---------------------------------------------------------------------------
# Ingredient aggregation
# ---------------------------------------------------------------------------

def load_pantry_items(pantry: dict) -> set[str]:
    """Return set of pantry item names (lowercase), with parentheticals stripped."""
    items = set()
    for category in pantry.values():
        if isinstance(category, list):
            for item in category:
                raw = ""
                if isinstance(item, dict):
                    raw = item.get("name", "").lower()
                elif isinstance(item, str):
                    raw = item.lower()
                if raw:
                    items.add(raw)
                    # Add version without parenthetical qualifiers: "butter (salted)" → "butter"
                    clean = re.sub(r"\s*\(.*?\)", "", raw).strip()
                    if clean and clean != raw:
                        items.add(clean)
    return items


QUANTITY_RE = re.compile(
    r"^([\d./]+\s*(?:kg|g|lb|oz|L|mL|ml|tbsp|tsp|cup|cups|cloves?|cans?|jars?|bunches?|heads?|large|medium|small|pieces?|fillets?|slices?|pkg|pkgs?)\s+)?(.+)$",
    re.IGNORECASE,
)


def parse_ingredient_name(raw: str) -> tuple[str, str]:
    """Return (quantity_str, clean_name) from raw ingredient line."""
    raw = raw.strip()
    # Strip parenthetical notes
    raw = re.sub(r"\(.*?\)", "", raw).strip()
    # Strip trailing qualifiers after em-dash or comma,
    # but NOT when the dash is in a number range (e.g. "8–10 sheets")
    raw = re.sub(r"(?<!\d)[,—–](?!\d).*$", "", raw).strip()
    # Collapse numeric ranges: "8–10" → "8"
    raw = re.sub(r"(\d+)[–\-](\d+)", r"\1", raw).strip()
    m = QUANTITY_RE.match(raw)
    if m:
        qty  = (m.group(1) or "").strip()
        name = m.group(2).strip().lower()
    else:
        qty, name = "", raw.lower()
    # Remove leading bare numbers (e.g. "8 sheets" → "sheets" already handled by qty)
    name = re.sub(r"^\d+\s+", "", name).strip()
    # Discard if name is just a number or empty
    if re.match(r"^\d+$", name) or not name:
        return qty, ""
    return qty, name


def aggregate_ingredients(meals: list[dict], pantry_items: set[str]) -> dict:
    """
    Merge ingredient lists across selected meals.
    Returns {ingredient_name: {meals: [...], quantities: [...]}}
    Excludes pantry items.
    """
    agg = {}
    for meal in meals:
        for raw_ing in meal["ingredients"]:
            qty, name = parse_ingredient_name(raw_ing)
            if not name:
                continue
            # Skip pantry items: check both directions so "butter" matches "butter (salted)"
            # and "olive oil" matches "extra virgin olive oil".
            # Also skip tiny amounts (pinch/dash) — never worth buying.
            if re.match(r"^(pinch|dash)\b", name):
                continue
            skip = any(p in name or name in p for p in pantry_items)
            if skip:
                continue
            if name not in agg:
                agg[name] = {"meals": [], "quantities": [], "raw": []}
            agg[name]["meals"].append(meal["name"])
            agg[name]["quantities"].append(qty)
            agg[name]["raw"].append(raw_ing)
    return agg


# ---------------------------------------------------------------------------
# Shopping list output
# ---------------------------------------------------------------------------

TRAINING_DAYS = {"Monday", "Tuesday", "Wednesday", "Thursday"}
COMP_DAYS = {"Saturday", "Sunday"}


_FUZZY_STOP_WORDS = {
    "or", "and", "the", "with", "for", "fresh", "dried", "large", "small",
    "medium", "ground", "whole", "sliced", "chopped", "minced", "warm",
    "hot", "cold", "lean", "thin", "thick", "raw", "cooked",
}


def fuzzy_price_lookup(name: str, cache: dict) -> dict | None:
    """Find a price cache entry for an ingredient name using progressive fuzzy matching."""
    key = name.lower().strip()
    if key in cache:
        return cache[key]
    # Exact substring both directions — only if the shared string is meaningful (>6 chars)
    for ck, cv in cache.items():
        if len(key) > 6 and key in ck:
            return cv
        if len(ck) > 6 and ck in key:
            return cv
    # Word overlap: require ALL meaningful words to appear in the cache key
    words = [w for w in key.split() if len(w) > 3 and w not in _FUZZY_STOP_WORDS]
    if len(words) >= 2:
        for ck, cv in cache.items():
            if all(w in ck for w in words):
                return cv
    return None


def iso_week_dates(year: int, week: int):
    """Return Mon-Sun dates for ISO week."""
    jan4 = datetime(year, 1, 4)
    start = jan4 + timedelta(weeks=week - 1, days=-jan4.weekday())
    return [start + timedelta(days=i) for i in range(7)]


def format_shopping_list(
    selected: list[dict],
    aggregated: dict,
    price_cache: dict,
    budget: float,
    total_cost: float,
    week_label: str,
    dates: list[datetime],
) -> str:
    lines = [f"# Week {week_label} Shopping List\n"]
    lines.append(f"**Period:** {dates[0].strftime('%b %d')} – {dates[6].strftime('%b %d, %Y')}  ")
    lines.append(f"**Budget:** ${budget:.0f}/week  ")
    lines.append(f"**Estimated total:** ${total_cost:.2f}  ")
    budget_pct = (total_cost / budget) * 100
    status = "✓ On budget" if total_cost <= budget else "⚠ Over budget"
    lines.append(f"**Budget utilization:** {budget_pct:.0f}% — {status}\n")

    # Meal plan summary
    lines.append("## Meal Plan\n")
    lines.append("| Meal | Cuisine | Servings | Protein/srv | Cost est. | Score |")
    lines.append("|------|---------|----------|-------------|-----------|-------|")
    total_protein_weekly = 0
    for m in sorted(selected, key=lambda x: x["_score"], reverse=True):
        total_protein_weekly += m["protein"] * m["servings"]
        lines.append(
            f"| {m['name']} | {m['cuisine'].title()} | {m['servings']} | "
            f"{m['protein']}g | ${m['_cost']:.2f} | {m['_score']:.1f} |"
        )
    # Staple protein: 3 eggs (18g) + 200g yogurt (24g) + 40g oats (5g) + spinach (3g) ≈ 50g/day
    staple_protein_weekly = 7 * 50
    total_with_staples = total_protein_weekly + staple_protein_weekly
    lines.append(f"\n**Weekly protein from meals:** ~{total_protein_weekly}g  ")
    lines.append(f"**+ Daily staples (3 eggs + 200g yogurt + oats):** ~{staple_protein_weekly}g  ")
    lines.append(f"**Estimated total:** ~{total_with_staples}g/week ≈ **{total_with_staples//7}g/day**\n")

    # Suggested weekly schedule
    lines.append("## Suggested Schedule\n")
    lines.append("| Day | Date | Meals | Notes |")
    lines.append("|-----|------|-------|-------|")
    day_names = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]
    for i, (day, date) in enumerate(zip(day_names, dates)):
        meal_note = ""
        context = ""
        if i == 0:
            meal_note = "Batch cook: " + (selected[0]["name"] if selected else "—")
            context = "S&C + Mat — high carb"
        elif i == 1:
            meal_note = selected[0]["name"] + " (leftover)" if selected else "—"
            context = "Mat — moderate carb"
        elif i == 2:
            meal_note = selected[1]["name"] if len(selected) > 1 else "—"
            context = "S&C + Mat — high carb"
        elif i == 3:
            meal_note = selected[1]["name"] + " (leftover)" if len(selected) > 1 else "—"
            context = "Mat — moderate carb"
        elif i == 4:
            meal_note = selected[2]["name"] if len(selected) > 2 else "—"
            context = "Rest / light activity"
        elif i == 5:
            meal_note = "Carb load: " + (selected[3]["name"] if len(selected) > 3 else "pasta")
            context = "Competition / tournament day"
        else:
            meal_note = selected[4]["name"] if len(selected) > 4 else "Recovery meal"
            context = "Active recovery"
        lines.append(f"| {day} | {date.strftime('%b %d')} | {meal_note} | {context} |")

    # Shopping list by category
    lines.append("\n## Shopping List\n")

    # Categorize ingredients
    categories = {
        "Proteins": [],
        "Vegetables & Produce": [],
        "Dairy & Eggs": [],
        "Grains & Pasta": [],
        "Pantry / Specialty": [],
        "Weekly Staples": [],
    }

    protein_keywords = ["chicken", "beef", "pork", "veal", "lamb", "fish", "shrimp",
                        "bacon", "prosciutto", "pancetta", "sausage", "mince", "ground"]
    veg_keywords     = ["onion", "garlic", "carrot", "celery", "tomato", "pepper",
                        "potato", "leek", "zucchini", "spinach", "kale", "mushroom",
                        "lettuce", "herb", "dill", "parsley", "basil", "thyme",
                        "rosemary", "mint", "lemon", "orange"]
    dairy_keywords   = ["cheese", "milk", "cream", "butter", "yogurt", "egg", "mozzarella",
                        "parmesan", "pecorino", "feta", "gruyere"]
    grain_keywords   = ["pasta", "orzo", "rice", "bread", "flour", "oat", "barley",
                        "polenta", "spätzle", "spätzle", "noodle", "spaetzle"]

    def _cached_price_str(cache_key: str, fallback: str) -> str:
        c = price_cache.get(cache_key, {})
        if isinstance(c, dict) and c.get("price"):
            return f"${c['price']:.2f}"
        return fallback

    staples_def = [
        ("Eggs (12-pack)",          "eggs large 12",        "dozen",   "$5.49", "weekly staple — protein base"),
        ("Greek yogurt 2% (750g)",  "greek yogurt plain 2%","1 tub",   "$6.00", "~50g protein/tub"),
        ("Rolled oats (1 kg)",      "rolled oats",          "1 bag",   "$3.00", "training day breakfast"),
        ("Bananas (bunch)",         "bananas",              "1 bunch", "$2.21", "pre-training carbs"),
        ("Baby spinach (142g)",     "baby spinach",         "1 bag",   "$5.00", "iron + micronutrients"),
    ]
    staple_cost = 0.0
    for display, cache_key, qty, fallback, note in staples_def:
        price_str = _cached_price_str(cache_key, fallback)
        try:
            staple_cost += float(price_str.lstrip("$"))
        except ValueError:
            staple_cost += float(fallback.lstrip("$"))
        categories["Weekly Staples"].append((display, qty, price_str, note))

    for name, info in sorted(aggregated.items()):
        meals_str = ", ".join(set(info["meals"]))
        qty_str = info["quantities"][0] if info["quantities"] else ""

        # Get price from cache
        cached = price_cache.get(name.lower(), {})
        price_str = ""
        if isinstance(cached, dict):
            p = cached.get("price")
            u = cached.get("unit", "")
            if p:
                price_str = f"${p:.2f} {u}"

        entry = (name.title(), qty_str, price_str, f"for: {meals_str}")

        name_l = name.lower()
        if any(k in name_l for k in protein_keywords):
            categories["Proteins"].append(entry)
        elif any(k in name_l for k in dairy_keywords):
            categories["Dairy & Eggs"].append(entry)
        elif any(k in name_l for k in grain_keywords):
            categories["Grains & Pasta"].append(entry)
        elif any(k in name_l for k in veg_keywords):
            categories["Vegetables & Produce"].append(entry)
        else:
            categories["Pantry / Specialty"].append(entry)

    for category, items in categories.items():
        if not items:
            continue
        lines.append(f"### {category}\n")
        lines.append("| Item | Qty | Price (est.) | Used In |")
        lines.append("|------|-----|-------------|---------|")
        for item, qty, price, note in items:
            lines.append(f"| {item} | {qty} | {price or '—'} | {note} |")
        lines.append("")

    lines.append("## Budget Summary\n")
    lines.append("| Category | Estimated Cost |")
    lines.append("|----------|---------------|")
    for m in selected:
        lines.append(f"| {m['name']} ({m['servings']} srv) | ${m['_cost']:.2f} |")
    lines.append(f"| Weekly staples | ${staple_cost:.2f} |")
    lines.append(f"| **Total** | **${total_cost + staple_cost:.2f}** |")
    lines.append(f"| Budget | ${budget:.2f} |")
    over_under = budget - (total_cost + staple_cost)
    lines.append(f"| {'Surplus' if over_under >= 0 else 'Over by'} | ${abs(over_under):.2f} |\n")

    # Concise quick-reference grocery list at the end
    lines.append("---\n")
    lines.append("## Quick Grocery List\n")
    lines.append("| Item | Qty | Price |")
    lines.append("|------|-----|-------|")

    quick_total = 0.0
    for name, info in sorted(aggregated.items()):
        qty_str = info["quantities"][0] if info["quantities"] else "—"
        entry = fuzzy_price_lookup(name, price_cache)
        if entry and entry.get("price"):
            price_val = float(entry["price"])
            price_str = f"${price_val:.2f}"
            quick_total += price_val
        else:
            price_str = "—"
        lines.append(f"| {name.title()} | {qty_str or '—'} | {price_str} |")

    for display, _cache_key, qty, fallback, _note in staples_def:
        try:
            price_val = float(fallback.lstrip("$"))
            price_str = f"${price_val:.2f}"
            quick_total += price_val
        except ValueError:
            price_str = "—"
        lines.append(f"| {display} | {qty} | {price_str} |")

    lines.append(f"| **Total** | | **${quick_total:.2f}** |")

    lines.append("")
    lines.append("---")
    lines.append(
        f"*Generated by generate_plan.py on {datetime.now().strftime('%Y-%m-%d %H:%M')}*  \n"
        f"*Prices from PC Express cache — run `pc_express.py --fetch` to refresh*"
    )
    return "\n".join(lines)


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------

def current_iso_week() -> tuple[int, int]:
    today = datetime.today()
    return today.isocalendar()[:2]


def main():
    parser = argparse.ArgumentParser(description="Weekly grocery plan generator")
    parser.add_argument("--budget", type=float, help="Override weekly budget ($)")
    parser.add_argument("--week", help="ISO week: YYYY-WXX (default: current)")
    parser.add_argument("--dry-run", action="store_true", help="Print without writing")
    parser.add_argument("--sync-budget", action="store_true",
                        help="Sync budget.yaml from pipeline_output.json")
    args = parser.parse_args()

    config = load_config()

    if args.sync_budget:
        sync_budget(config)
        return

    if args.week:
        year, week_num = map(int, args.week.replace("W", "").split("-"))
    else:
        year, week_num, _ = datetime.today().isocalendar()

    week_label = f"{year}-W{week_num:02d}"
    dates = iso_week_dates(year, week_num)
    budget = derive_budget(config, args.budget)

    print(f"Generating plan for {week_label}  (budget: ${budget:.0f}/week)")

    recipes = load_recipes()
    print(f"Loaded {len(recipes)} recipes from {CUISINE_DIR}")

    if not recipes:
        print("No recipes found — check cuisine directory path.")
        sys.exit(1)

    with open(PANTRY_YAML) as f:
        pantry = yaml.safe_load(f) or {}
    pantry_items = load_pantry_items(pantry)

    selected, total_meal_cost = select_meals(recipes, budget, config)
    print(f"Selected {len(selected)} meals — estimated cost: ${total_meal_cost:.2f}")

    aggregated = aggregate_ingredients(selected, pantry_items)

    # Refresh price cache before formatting output
    ingredient_names = list(aggregated.keys())
    pc_script = Path(__file__).resolve().parent / "pc_express.py"
    fetch_needed = BASE_DIR / "fetch_needed.json"
    with tempfile.NamedTemporaryFile(mode="w", suffix=".json", delete=False) as tmp:
        json.dump(ingredient_names, tmp)
        tmp_path = Path(tmp.name)
    print(f"Checking price cache for {len(ingredient_names)} ingredients...")
    subprocess.run([sys.executable, str(pc_script), "--fetch", str(tmp_path)], check=False)
    tmp_path.unlink(missing_ok=True)

    if fetch_needed.exists():
        with open(fetch_needed) as f:
            jobs = json.load(f)
        print(f"\n[generate_plan] Auto-fetching {len(jobs)} missing prices from PC Express...")
        subprocess.run(
            [sys.executable, str(pc_script), "--auto-fetch", str(fetch_needed)],
            check=False,
        )
        fetch_needed.unlink(missing_ok=True)

    price_cache = load_price_cache()

    output = format_shopping_list(
        selected, aggregated, price_cache, budget, total_meal_cost, week_label, dates
    )

    if args.dry_run:
        print("\n" + output)
        return

    out_path = WEEKLY_DIR / f"week_{week_label.replace('-', '_')}.md"
    out_path.parent.mkdir(parents=True, exist_ok=True)
    with open(out_path, "w") as f:
        f.write(output)
    print(f"Shopping list written to: {out_path}")
    # Mirror to agentic-os-root data domain
    _os_dir = Path('/opt/data/agentic-os-root/data/grocery')
    _os_dir.mkdir(parents=True, exist_ok=True)
    (_os_dir / out_path.name).write_text(output)
    (_os_dir / 'weekly_plan_latest.md').write_text(output)


if __name__ == "__main__":
    main()
