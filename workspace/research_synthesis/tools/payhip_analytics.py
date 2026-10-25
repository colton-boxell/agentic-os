#!/usr/bin/env python3
"""payhip_analytics.py — scrape Payhip analytics dashboard and write report.

First run: headed browser (visible) so you can solve Cloudflare Turnstile.
Subsequent runs: replays saved cookies, fully automated.

Output: /opt/data/agentic-os-root/workspace/research_synthesis/marketing/analytics/payhip_analytics_YYYY-MM-DD.json
        /opt/data/agentic-os-root/workspace/research_synthesis/marketing/analytics/latest.md  (human-readable)

Usage:
  python3 payhip_analytics.py          # auto: headed first time, then cookie replay
  python3 payhip_analytics.py --reset  # clear saved cookies, force fresh login
"""
import argparse
import json
import os
import sys
import time
from datetime import datetime
from pathlib import Path

from playwright.sync_api import sync_playwright, TimeoutError as PWTimeout
from playwright_stealth import Stealth

# ── Paths ─────────────────────────────────────────────────────────────────────
ENV_FILE    = Path("/opt/data/.env")
SCRIPT_DIR  = Path(__file__).parent
OUT_DIR     = Path("/opt/data/agentic-os-root/workspace/research_synthesis/marketing/analytics")
COOKIE_FILE = OUT_DIR / ".payhip_session.json"
TZ          = "America/Edmonton"

OUT_DIR.mkdir(parents=True, exist_ok=True)


def load_env(key: str) -> str:
    for line in ENV_FILE.read_text().splitlines():
        if line.startswith(f"{key}="):
            return line.split("=", 1)[1].strip()
    raise RuntimeError(f"{key} not found in {ENV_FILE}")


def save_cookies(context) -> None:
    cookies = context.cookies()
    COOKIE_FILE.write_text(json.dumps(cookies, indent=2))
    COOKIE_FILE.chmod(0o600)
    print(f"[payhip] session saved ({len(cookies)} cookies)")


def load_cookies(context) -> bool:
    if not COOKIE_FILE.exists():
        return False
    cookies = json.loads(COOKIE_FILE.read_text())
    context.add_cookies(cookies)
    print(f"[payhip] loaded {len(cookies)} saved cookies")
    return True


def is_cloudflare_challenge(page) -> bool:
    """True if the current page is a Cloudflare bot-check interstitial, not
    real Payhip content. Cloudflare serves this at the *same* URL you
    navigated to rather than redirecting, so a URL check alone (the old
    is_logged_in did exactly this) reports success while looking at nothing
    but a challenge page — verified 2026-09-20: two runs of this script,
    2026-07-05 and today, both printed "done ✓" against byte-identical
    Cloudflare interstitials with products: [] both times."""
    title = page.title()
    if "Just a moment" in title or "security verification" in title.lower():
        return True
    try:
        body_text = page.inner_text("body")
    except Exception:
        return False
    return "Performing security verification" in body_text or "Ray ID:" in body_text


def is_logged_in(page) -> bool:
    if is_cloudflare_challenge(page):
        return False
    return "payhip.com/account" in page.url or page.query_selector("a[href*='/logout']") is not None


def assert_not_challenged(page, step: str) -> None:
    """Fail loudly instead of silently harvesting a bot-check page as data."""
    if is_cloudflare_challenge(page):
        raise RuntimeError(
            f"[payhip] Cloudflare challenge blocked '{step}' — refusing to report "
            "success against an interstitial. This container cannot solve the "
            "challenge headless (verified: stealth + valid session cookies still "
            "get challenged). Fix requires either a headed run on a real display "
            "or switching this data source to the webhook "
            "(tools/payhip_webhook.py -> analytics/sales.json) instead of scraping."
        )


def login(page, email: str, password: str, headed: bool) -> None:
    """Navigate to login, handle Cloudflare, fill credentials."""
    print("[payhip] navigating to login…")
    page.goto("https://payhip.com/login", wait_until="domcontentloaded")

    # Cloudflare Turnstile — only solvable by a human in headed mode
    if "Performing security verification" in page.title() or "Just a moment" in page.title():
        if not headed:
            raise RuntimeError(
                "Cloudflare challenge detected in headless mode.\n"
                "Delete the cookie file and re-run without --headless to solve it once:\n"
                f"  rm {COOKIE_FILE}\n  python3 {__file__}"
            )
        print("[payhip] Cloudflare challenge — please tick 'Verify you are human' in the browser window.")
        print("[payhip] Waiting up to 60s for you to solve it…")
        try:
            page.wait_for_url("**/login**", timeout=5000)
        except PWTimeout:
            pass
        # Wait until Cloudflare is gone (title changes away from "Just a moment")
        for _ in range(60):
            time.sleep(1)
            title = page.title()
            if "Just a moment" not in title and "security verification" not in title.lower():
                print(f"[payhip] Cloudflare cleared (title: {title})")
                break
        else:
            raise RuntimeError("Cloudflare challenge not solved within 60s — aborting.")

    # Fill login form
    print("[payhip] filling login form…")
    page.wait_for_selector("input[name='email'], input[type='email']", timeout=10000)
    page.fill("input[name='email'], input[type='email']", email)
    page.fill("input[name='password'], input[type='password']", password)
    page.click("button[type='submit'], input[type='submit']")

    print("[payhip] waiting for dashboard…")
    page.wait_for_url("**/account**", timeout=20000)
    print("[payhip] logged in ✓")


def scrape_analytics(page) -> dict:
    """Scrape analytics pages and return structured data dict."""
    data: dict = {
        "scraped_at": datetime.now().strftime("%Y-%m-%d %H:%M MDT"),
        "products": [],
        "overview": {},
        "referrers": [],
        "countries": [],
    }

    # ── Overview / dashboard ──────────────────────────────────────────────────
    print("[payhip] loading analytics overview…")
    page.goto("https://payhip.com/account/analytics", wait_until="domcontentloaded", timeout=30000)
    time.sleep(2)
    assert_not_challenged(page, "analytics overview")

    # Total views and sales summary cards
    try:
        stats = page.query_selector_all(".analytics-stat, .stat-box, [class*='stat'], [class*='metric']")
        for s in stats:
            label = s.query_selector("[class*='label'], [class*='title'], h4, h5, small")
            value = s.query_selector("[class*='value'], [class*='count'], strong, b, .number")
            if label and value:
                k = label.inner_text().strip().lower().replace(" ", "_")
                v = value.inner_text().strip()
                data["overview"][k] = v
    except Exception as e:
        print(f"[payhip] overview stats error: {e}")

    # Grab full page text as fallback
    try:
        page_text = page.inner_text("main, #main-content, .container, body")
        data["overview"]["_raw_page_text"] = page_text[:4000]
    except Exception:
        pass

    # ── Products list ─────────────────────────────────────────────────────────
    print("[payhip] loading products…")
    page.goto("https://payhip.com/account/products", wait_until="domcontentloaded", timeout=30000)
    time.sleep(1)
    assert_not_challenged(page, "products list")
    try:
        product_rows = page.query_selector_all("tr[data-product-id], .product-row, [class*='product-item']")
        for row in product_rows:
            name_el = row.query_selector("[class*='name'], [class*='title'], td:first-child")
            name = name_el.inner_text().strip() if name_el else "unknown"
            link_el = row.query_selector("a[href*='/product/']")
            link = link_el.get_attribute("href") if link_el else ""
            data["products"].append({"name": name, "link": link})
        if not data["products"]:
            # Fallback: grab all product links
            links = page.query_selector_all("a[href*='/account/products/']")
            seen = set()
            for l in links:
                href = l.get_attribute("href") or ""
                text = l.inner_text().strip()
                if href not in seen and text:
                    data["products"].append({"name": text, "link": href})
                    seen.add(href)
    except Exception as e:
        print(f"[payhip] products error: {e}")

    # ── Per-product analytics ─────────────────────────────────────────────────
    print("[payhip] loading per-product analytics…")
    page.goto("https://payhip.com/account/analytics/products", wait_until="domcontentloaded", timeout=30000)
    time.sleep(2)
    assert_not_challenged(page, "per-product analytics")
    try:
        raw = page.inner_text("main, #content, .container, body")
        data["product_analytics_raw"] = raw[:5000]
    except Exception:
        pass

    # ── Referrers ─────────────────────────────────────────────────────────────
    print("[payhip] loading referrer analytics…")
    page.goto("https://payhip.com/account/analytics/referrers", wait_until="domcontentloaded", timeout=30000)
    time.sleep(2)
    assert_not_challenged(page, "referrer analytics")
    try:
        rows = page.query_selector_all("table tr, [class*='referrer-row']")
        for row in rows[1:]:  # skip header
            cells = row.query_selector_all("td")
            if len(cells) >= 2:
                data["referrers"].append({
                    "source": cells[0].inner_text().strip(),
                    "visits": cells[1].inner_text().strip(),
                    "sales": cells[2].inner_text().strip() if len(cells) > 2 else "0",
                })
    except Exception as e:
        print(f"[payhip] referrers error: {e}")
    try:
        raw = page.inner_text("main, #content, .container, body")
        data["referrers_raw"] = raw[:3000]
    except Exception:
        pass

    # ── Countries ─────────────────────────────────────────────────────────────
    print("[payhip] loading country analytics…")
    page.goto("https://payhip.com/account/analytics/countries", wait_until="domcontentloaded", timeout=30000)
    time.sleep(2)
    assert_not_challenged(page, "country analytics")
    try:
        rows = page.query_selector_all("table tr")
        for row in rows[1:]:
            cells = row.query_selector_all("td")
            if len(cells) >= 2:
                data["countries"].append({
                    "country": cells[0].inner_text().strip(),
                    "visits": cells[1].inner_text().strip(),
                    "sales": cells[2].inner_text().strip() if len(cells) > 2 else "0",
                })
    except Exception as e:
        print(f"[payhip] countries error: {e}")
    try:
        raw = page.inner_text("main, #content, .container, body")
        data["countries_raw"] = raw[:3000]
    except Exception:
        pass

    # ── Screenshot of overview for reference ─────────────────────────────────
    page.goto("https://payhip.com/account/analytics", wait_until="domcontentloaded", timeout=30000)
    time.sleep(2)
    screenshot_path = OUT_DIR / f"overview_{datetime.now().strftime('%Y-%m-%d')}.png"
    page.screenshot(path=str(screenshot_path), full_page=True)
    data["screenshot"] = str(screenshot_path)
    print(f"[payhip] screenshot saved → {screenshot_path}")

    return data


def write_outputs(data: dict) -> None:
    today = datetime.now().strftime("%Y-%m-%d")

    # JSON
    json_path = OUT_DIR / f"payhip_analytics_{today}.json"
    json_path.write_text(json.dumps(data, indent=2))
    print(f"[payhip] JSON → {json_path}")

    # Human-readable markdown summary
    md_lines = [
        f"# Payhip Analytics — {data['scraped_at']}",
        "",
        "## Overview",
    ]
    overview = {k: v for k, v in data.get("overview", {}).items() if not k.startswith("_")}
    if overview:
        for k, v in overview.items():
            md_lines.append(f"- **{k.replace('_', ' ').title()}**: {v}")
    else:
        raw = data.get("overview", {}).get("_raw_page_text", "(no data)")
        md_lines.append("```")
        md_lines.append(raw[:2000])
        md_lines.append("```")

    md_lines += ["", "## Referrers"]
    if data.get("referrers"):
        md_lines.append("| Source | Visits | Sales |")
        md_lines.append("|--------|--------|-------|")
        for r in data["referrers"]:
            md_lines.append(f"| {r['source']} | {r['visits']} | {r['sales']} |")
    elif data.get("referrers_raw"):
        md_lines.append("```")
        md_lines.append(data["referrers_raw"][:1500])
        md_lines.append("```")

    md_lines += ["", "## Countries"]
    if data.get("countries"):
        md_lines.append("| Country | Visits | Sales |")
        md_lines.append("|---------|--------|-------|")
        for c in data["countries"]:
            md_lines.append(f"| {c['country']} | {c['visits']} | {c['sales']} |")
    elif data.get("countries_raw"):
        md_lines.append("```")
        md_lines.append(data["countries_raw"][:1500])
        md_lines.append("```")

    if data.get("product_analytics_raw"):
        md_lines += ["", "## Product Analytics"]
        md_lines.append("```")
        md_lines.append(data["product_analytics_raw"][:2000])
        md_lines.append("```")

    md_path = OUT_DIR / "latest.md"
    md_path.write_text("\n".join(md_lines))
    print(f"[payhip] markdown → {md_path}")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--reset", action="store_true", help="Clear saved cookies and force fresh login")
    parser.add_argument("--headless", action="store_true", help="Force headless (will fail if no saved cookies)")
    args = parser.parse_args()

    if args.reset and COOKIE_FILE.exists():
        COOKIE_FILE.unlink()
        print("[payhip] cookies cleared")

    email    = load_env("PAYHIP_EMAIL")
    password = load_env("PAYHIP_PASSWORD")

    has_cookies = COOKIE_FILE.exists()
    headed = not args.headless and not has_cookies

    with Stealth().use_sync(sync_playwright()) as pw:
        browser = pw.chromium.launch(
            headless=not headed,
            slow_mo=100 if headed else 0,
            channel="chrome",
        )
        context = browser.new_context(
            viewport={"width": 1280, "height": 800},
        )
        page = context.new_page()

        try:
            if has_cookies:
                load_cookies(context)
                page.goto("https://payhip.com/account", wait_until="domcontentloaded", timeout=20000)
                time.sleep(1)
                if not is_logged_in(page):
                    print("[payhip] saved cookies expired — re-logging in")
                    COOKIE_FILE.unlink()
                    login(page, email, password, headed=True)
                    save_cookies(context)
                else:
                    print("[payhip] cookie login OK ✓")
            else:
                login(page, email, password, headed=headed)
                save_cookies(context)

            data = scrape_analytics(page)
            write_outputs(data)
            print("[payhip] done ✓")

        finally:
            browser.close()


if __name__ == "__main__":
    main()
