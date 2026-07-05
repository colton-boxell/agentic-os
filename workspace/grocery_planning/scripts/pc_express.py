"""
PC Express MCP client — price lookup and availability checking via Playwright.

Designed to run inside a Hermes agent session with the Playwright MCP toolset available.
When called as a standalone script (--fetch), it writes a JSON/YAML price cache and exits.

Usage:
  python pc_express.py --fetch ingredients.json   # fetch prices for item list
  python pc_express.py --search "chicken thighs"  # one-off price lookup
  python pc_express.py --cache-dump               # print current cache
"""

import argparse
import json
import os
import re
import subprocess
import sys
import time
from datetime import datetime, timedelta
from pathlib import Path

import yaml

HERMES_BIN = os.environ.get("HERMES_BIN", "/opt/hermes/.venv/bin/hermes")

CACHE_PATH        = Path(__file__).parent.parent / "price_cache.yaml"
CONFIG_PATH       = Path(__file__).parent.parent / "budget.yaml"
FETCH_NEEDED_PATH = Path(__file__).parent.parent / "fetch_needed.json"

# ---------------------------------------------------------------------------
# Cache helpers
# ---------------------------------------------------------------------------

def _load_cache() -> dict:
    if CACHE_PATH.exists():
        with open(CACHE_PATH) as f:
            return yaml.safe_load(f) or {}
    return {}


def _save_cache(cache: dict) -> None:
    with open(CACHE_PATH, "w") as f:
        yaml.dump(cache, f, allow_unicode=True, default_flow_style=False)


def _cache_stale(entry: dict, ttl_hours: int) -> bool:
    if "fetched_at" not in entry:
        return True
    fetched = datetime.fromisoformat(entry["fetched_at"])
    return datetime.now() - fetched > timedelta(hours=ttl_hours)


# ---------------------------------------------------------------------------
# PC Express search — runs in Playwright MCP context
#
# The functions below are designed to be called by a Hermes agent that has
# access to mcp__plugin_playwright_playwright__* tools.  They emit the
# instructions needed as docstrings / print statements so the agent can
# follow them.  In a future iteration these can be wired directly to the MCP
# tool calls if run inside the agent loop.
# ---------------------------------------------------------------------------

PC_EXPRESS_URL = "https://rapid.pcexpress.ca"
SEARCH_URL = f"{PC_EXPRESS_URL}/search?searchTerm={{query}}&pickupType=STORE"


def search_item(name: str, postal_code: str = "T5J2K6") -> dict:
    """
    Return the Playwright search parameters for a PC Express price lookup.

    This does NOT perform the fetch itself — MCP tool calls must be made by
    the Claude agent.  Returns a dict describing what to search so the caller
    can enqueue it in fetch_needed.json and let the agent execute the search.

    The agent should:
      1. browser_navigate → SEARCH_URL
      2. browser_wait_for selector ".chakra-text" (timeout 5 s)
      3. browser_snapshot to see the product grid
      4. browser_evaluate to extract {price, product_name, unit} from the first tile
      5. Call --update-cache with the result JSON
    """
    return {
        "name": name,
        "url": SEARCH_URL.format(query=name.replace(" ", "+")),
        "postal_code": postal_code,
    }


def get_cached_price(name: str, config: dict) -> dict | None:
    """Return cached price if available and fresh."""
    cache = _load_cache()
    key = name.lower().strip()
    if key in cache:
        ttl = config.get("pc_express", {}).get("cache_ttl_hours", 48)
        entry = cache[key]
        if not _cache_stale(entry, ttl):
            return entry
    return None


def get_price(name: str, config: dict, allow_stale: bool = True) -> dict | None:
    """
    Get price for ingredient.  Returns cached value (fresh or stale if allow_stale),
    then tries live fetch if cache misses.
    """
    cache = _load_cache()
    key = name.lower().strip()
    if key in cache:
        entry = cache[key]
        ttl = config.get("pc_express", {}).get("cache_ttl_hours", 48)
        if not _cache_stale(entry, ttl) or allow_stale:
            return entry
    return None


def update_price_cache(results: list[dict]) -> None:
    """Merge a list of fetched price results into the cache."""
    cache = _load_cache()
    for r in results:
        key = r["name"].lower().strip()
        r["fetched_at"] = datetime.now().isoformat()
        cache[key] = r
    _save_cache(cache)
    print(f"[pc_express] Cache updated: {len(results)} items — {CACHE_PATH}")


def price_for_ingredients(ingredient_list: list[str], config: dict) -> dict:
    """
    Return {ingredient_name: price_info} for a list of ingredients.
    Cache hits are returned immediately. Misses are written to fetch_needed.json
    so the Claude agent can use Playwright to fetch them.
    """
    results = {}
    need_fetch = []
    for item in ingredient_list:
        cached = get_price(item, config, allow_stale=True)
        if cached:
            results[item] = cached
        else:
            need_fetch.append(item)

    if need_fetch:
        fetch_jobs = [search_item(name) for name in need_fetch]
        with open(FETCH_NEEDED_PATH, "w") as f:
            json.dump(fetch_jobs, f, indent=2)
        print(f"[pc_express] {len(need_fetch)} items need live fetch → {FETCH_NEEDED_PATH}")
        for job in fetch_jobs:
            print(f"  - {job['name']}")
    else:
        FETCH_NEEDED_PATH.unlink(missing_ok=True)
        print("[pc_express] All items found in cache — no live fetch needed.")

    return results


def update_price_cache_from_file(results_path: Path) -> int:
    """
    Read a JSON array of price results written by the agent and merge into cache.
    Each entry: {name, product_name, price, unit, available}.
    Returns number of items written.
    """
    with open(results_path) as f:
        results = json.load(f)
    if not isinstance(results, list):
        results = [results]
    update_price_cache(results)
    return len(results)


# ---------------------------------------------------------------------------
# Automated live fetch via hermes browser toolset
# ---------------------------------------------------------------------------

def _parse_price_from_markdown(query: str, markdown: str) -> dict:
    """Extract the first product price from a PC Express search results page."""
    price_re = re.compile(r'^(?:sale)?\$(\d+\.\d{2})$')
    name_re  = re.compile(r'\*\*([^*]+)\*\*')
    unit_re  = re.compile(r'\(([^)]+(?:g|kg|L|ml|ct|pk)[^)]*)\)', re.IGNORECASE)

    lines = markdown.split('\n')
    for i, line in enumerate(lines):
        m = price_re.match(line.strip())
        if not m:
            continue
        price = float(m.group(1))
        # Scan the next 10 lines for a product name
        for j in range(i + 1, min(i + 10, len(lines))):
            nm = name_re.search(lines[j])
            if nm:
                product_name = nm.group(1).strip()
                um = unit_re.search(lines[j])
                unit = um.group(1) if um else 'each'
                return {
                    'name': query,
                    'product_name': product_name,
                    'price': price,
                    'unit': unit,
                    'available': True,
                }
    return {'name': query, 'product_name': None, 'price': None, 'unit': None, 'available': False}


def auto_fetch_prices(jobs: list[dict]) -> int:
    """
    Fetch live prices from rapid.pcexpress.ca via the Firecrawl MCP server directly
    (JSON-RPC over stdio). Returns number of prices successfully cached.
    """
    if not jobs:
        return 0

    env = os.environ.copy()
    env.setdefault('FIRECRAWL_API_KEY', 'fc-28d2669cf19044a99e1c9023d0fb0e57')

    try:
        proc = subprocess.Popen(
            ['npx', 'firecrawl-mcp'],
            stdin=subprocess.PIPE, stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL, text=True, env=env,
        )
    except Exception as e:
        print(f'[pc_express] Auto-fetch: could not start firecrawl-mcp: {e}')
        return 0

    def rpc(msg: dict) -> dict:
        proc.stdin.write(json.dumps(msg) + '\n')
        proc.stdin.flush()
        # Skip notification lines (no 'id')
        while True:
            line = proc.stdout.readline()
            if not line:
                return {}
            try:
                parsed = json.loads(line)
                if 'id' in parsed:
                    return parsed
            except json.JSONDecodeError:
                continue

    try:
        # Handshake
        rpc({'jsonrpc': '2.0', 'id': 0, 'method': 'initialize',
             'params': {'protocolVersion': '2024-11-05', 'capabilities': {},
                        'clientInfo': {'name': 'pc_express', 'version': '1.0'}}})

        results = []
        for i, job in enumerate(jobs):
            name = job['name']
            url  = SEARCH_URL.format(query=name.replace(' ', '+'))
            print(f'  [pc_express] Fetching: {name}')
            resp = rpc({'jsonrpc': '2.0', 'id': i + 1, 'method': 'tools/call',
                        'params': {'name': 'firecrawl_scrape',
                                   'arguments': {'url': url, 'formats': ['markdown']}}})
            try:
                raw  = resp['result']['content'][0]['text']
                md   = json.loads(raw).get('markdown', '')
                entry = _parse_price_from_markdown(name, md)
            except Exception:
                entry = {'name': name, 'product_name': None, 'price': None,
                         'unit': None, 'available': False}
            results.append(entry)

    finally:
        proc.terminate()

    valid = [r for r in results if r.get('available') and r.get('price') is not None]
    if valid:
        update_price_cache(valid)
        print(f'[pc_express] Auto-fetch: cached {len(valid)}/{len(jobs)} prices')
    else:
        print('[pc_express] Auto-fetch: no valid prices extracted')
    return len(valid)


# ---------------------------------------------------------------------------
# Playwright MCP agent instructions
# ---------------------------------------------------------------------------

AGENT_INSTRUCTIONS = """
PC Express Price Fetch — Hermes Agent Instructions (via Firecrawl MCP)
=======================================================================

Use the firecrawl_scrape MCP tool to fetch grocery prices from rapid.pcexpress.ca.

For each ingredient in the shopping list:

1. Call firecrawl_scrape with:
   url: "https://rapid.pcexpress.ca/search?searchTerm={INGREDIENT}&pickupType=STORE"
   (replace spaces with +)

2. Parse the returned markdown/text for the first product listing:
   - Product name
   - Price (as a float, e.g. 9.99)
   - Unit (per kg, each, 250g, etc.)

3. Record: {name, product_name, price, unit, available: true/false}

Notes:
- Use rapid.pcexpress.ca — the www subdomain is bot-blocked
- Edmonton store context: postal code T5J2K6
- Prefer "per kg" pricing; if only "each" is shown, note it
- If a product is not found, record available: false
"""


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------

def load_config() -> dict:
    if CONFIG_PATH.exists():
        with open(CONFIG_PATH) as f:
            return yaml.safe_load(f) or {}
    return {}


def main():
    parser = argparse.ArgumentParser(description="PC Express price lookup")
    parser.add_argument("--fetch", metavar="INGREDIENTS_JSON",
                        help="Check cache for ingredients; write fetch_needed.json for misses")
    parser.add_argument("--update-cache", metavar="RESULTS_JSON",
                        help="Write agent-fetched price results into the cache")
    parser.add_argument("--search", metavar="ITEM",
                        help="Look up a single item in cache")
    parser.add_argument("--auto-fetch", metavar="FETCH_NEEDED_JSON",
                        help="Auto-fetch missing prices via hermes browser and update cache")
    parser.add_argument("--cache-dump", action="store_true",
                        help="Print current price cache")
    args = parser.parse_args()

    config = load_config()

    if args.auto_fetch:
        with open(args.auto_fetch) as f:
            jobs = json.load(f)
        n = auto_fetch_prices(jobs)
        print(f"[pc_express] --auto-fetch complete: {n} prices written to cache.")
        return

    if args.cache_dump:
        cache = _load_cache()
        if not cache:
            print("Cache is empty.")
        else:
            print(yaml.dump(cache, allow_unicode=True))
        return

    if args.search:
        result = get_price(args.search, config, allow_stale=True)
        if result:
            print(f"Cached: {result}")
        else:
            job = search_item(args.search)
            print(f"Not in cache — search URL: {job['url']}")
        return

    if args.update_cache:
        n = update_price_cache_from_file(Path(args.update_cache))
        print(f"[pc_express] Wrote {n} price entries to cache.")
        return

    if args.fetch:
        with open(args.fetch) as f:
            data = json.load(f)
        ingredients = data if isinstance(data, list) else data.get("ingredients", [])
        results = price_for_ingredients(ingredients, config)
        print(f"[pc_express] {len(results)} cached / {len(ingredients) - len(results)} need fetch.")
        return

    parser.print_help()


if __name__ == "__main__":
    main()
