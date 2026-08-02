#!/usr/bin/env python3
"""Render cover.html to cover.png at 1400x1400 via headless chromium.

Run with the system interpreter (playwright lives there, not the Hermes venv):
    /usr/bin/python3 workspace/cto_new/cover/render_cover.py
"""
from pathlib import Path

from playwright.sync_api import sync_playwright

HERE = Path(__file__).parent
HTML_PATH = HERE / "cover.html"
PNG_PATH = HERE / "cover.png"

with sync_playwright() as p:
    browser = p.chromium.launch()
    page = browser.new_page(viewport={"width": 1400, "height": 1400})
    page.goto(HTML_PATH.resolve().as_uri())
    page.screenshot(path=str(PNG_PATH))
    browser.close()

print(f"cover written -> {PNG_PATH.resolve()}")
