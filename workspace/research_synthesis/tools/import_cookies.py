#!/usr/bin/env python3
"""import_cookies.py — Convert browser-exported cookies into Playwright session format.

Reads a Netscape cookies.txt file (exported from Chrome/Firefox via
"Get cookies.txt LOCALLY" extension or similar) and writes it to the
payhip_analytics.py cookie file so the scraper can run headlessly.

Usage:
  python3 import_cookies.py /path/to/cookies.txt

After running, test with:
  python3 payhip_analytics.py --headless
"""
import json
import sys
import time
from pathlib import Path

OUT_DIR     = Path("/opt/data/agentic-os-root/workspace/research_synthesis/marketing/analytics")
COOKIE_FILE = OUT_DIR / ".payhip_session.json"

OUT_DIR.mkdir(parents=True, exist_ok=True)

SAMESITE_MAP = {"TRUE": "None", "FALSE": "Lax"}


def parse_netscape(text: str) -> list[dict]:
    cookies = []
    for line in text.splitlines():
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        parts = line.split("\t")
        if len(parts) < 7:
            continue
        domain, include_subdomains, path, secure, expiry, name, value = parts[:7]
        cookies.append({
            "name":     name,
            "value":    value,
            "domain":   domain,
            "path":     path,
            "expires":  float(expiry) if expiry.isdigit() else time.time() + 86400 * 30,
            "httpOnly": False,
            "secure":   secure.upper() == "TRUE",
            "sameSite": "None" if secure.upper() == "TRUE" else "Lax",
        })
    return cookies


def main():
    if len(sys.argv) < 2:
        print("Usage: python3 import_cookies.py /path/to/cookies.txt")
        sys.exit(1)

    src = Path(sys.argv[1])
    if not src.exists():
        print(f"File not found: {src}")
        sys.exit(1)

    text = src.read_text()
    cookies = parse_netscape(text)

    # Filter to payhip.com cookies only
    payhip = [c for c in cookies if "payhip" in c["domain"]]
    if not payhip:
        print("No payhip.com cookies found — make sure you exported from payhip.com while logged in.")
        sys.exit(1)

    COOKIE_FILE.write_text(json.dumps(payhip, indent=2))
    COOKIE_FILE.chmod(0o600)
    print(f"Saved {len(payhip)} payhip cookies → {COOKIE_FILE}")
    print("Now run: python3 tools/payhip_analytics.py --headless")


if __name__ == "__main__":
    main()
