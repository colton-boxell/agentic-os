#!/usr/bin/env python3
"""payhip_ga4.py — Pull Payhip store view data from GA4 Data API.

Uses a service account key for headless access.

Setup (one-time):
  1. google.com/analytics → create GA4 property for your Payhip store
  2. Payhip dashboard → Settings → Integrations → Google Analytics
     Enter your Measurement ID (G-XXXXXXXXXX)
  3. Google Cloud Console → IAM → Service Accounts → create account
     Grant it "Viewer" on the GA4 property (Admin → Account Access Management)
     Download JSON key → save to /opt/data/life/payhip_ga4_service_account.json
  4. Add to /opt/data/.env:
       GA4_PROPERTY_ID=123456789   (numeric ID, not the G-XXXX measurement ID)
       GA4_SERVICE_ACCOUNT_KEY=/opt/data/life/payhip_ga4_service_account.json

Usage:
  python3 tools/payhip_ga4.py              # last 30 days
  python3 tools/payhip_ga4.py --days 7     # last 7 days
  python3 tools/payhip_ga4.py --days 90    # last 90 days
"""
import argparse
import json
import os
from datetime import datetime
from pathlib import Path

from google.analytics.data_v1beta import BetaAnalyticsDataClient
from google.analytics.data_v1beta.types import (
    DateRange,
    Dimension,
    Metric,
    RunReportRequest,
)
from google.oauth2 import service_account

OS_ROOT  = os.environ.get("OS_ROOT", "/opt/data/agentic-os-root")
ENV_FILE = Path("/opt/data/.env")
OUT_DIR  = Path(f"{OS_ROOT}/workspace/research_synthesis/marketing/analytics")


def load_env(key: str) -> str | None:
    for line in ENV_FILE.read_text().splitlines():
        if line.startswith(f"{key}="):
            return line.split("=", 1)[1].strip()
    return None


def get_client() -> BetaAnalyticsDataClient:
    key_path = load_env("GA4_SERVICE_ACCOUNT_KEY")
    if not key_path or not Path(key_path).exists():
        raise RuntimeError(
            "GA4_SERVICE_ACCOUNT_KEY not set or file missing.\n"
            "See setup instructions at the top of this file."
        )
    creds = service_account.Credentials.from_service_account_file(
        key_path,
        scopes=["https://www.googleapis.com/auth/analytics.readonly"],
    )
    return BetaAnalyticsDataClient(credentials=creds)


def run_report(client, property_id: str, days: int) -> dict:
    date_range = f"{days}daysAgo"

    # ── Sessions + pageviews overview ─────────────────────────────────────────
    overview_req = RunReportRequest(
        property=f"properties/{property_id}",
        date_ranges=[DateRange(start_date=date_range, end_date="today")],
        metrics=[
            Metric(name="sessions"),
            Metric(name="screenPageViews"),
            Metric(name="totalUsers"),
        ],
    )
    overview = client.run_report(overview_req)
    row = overview.rows[0].metric_values if overview.rows else []
    sessions   = row[0].value if row else "0"
    pageviews  = row[1].value if row else "0"
    users      = row[2].value if row else "0"

    # ── Top referrers ─────────────────────────────────────────────────────────
    ref_req = RunReportRequest(
        property=f"properties/{property_id}",
        date_ranges=[DateRange(start_date=date_range, end_date="today")],
        dimensions=[Dimension(name="sessionSource")],
        metrics=[Metric(name="sessions")],
        limit=10,
    )
    ref_resp = client.run_report(ref_req)
    referrers = [
        {"source": r.dimension_values[0].value, "sessions": r.metric_values[0].value}
        for r in ref_resp.rows
    ]

    # ── Top countries ─────────────────────────────────────────────────────────
    country_req = RunReportRequest(
        property=f"properties/{property_id}",
        date_ranges=[DateRange(start_date=date_range, end_date="today")],
        dimensions=[Dimension(name="country")],
        metrics=[Metric(name="sessions")],
        limit=10,
    )
    country_resp = client.run_report(country_req)
    countries = [
        {"country": r.dimension_values[0].value, "sessions": r.metric_values[0].value}
        for r in country_resp.rows
    ]

    return {
        "fetched_at": datetime.now().strftime("%Y-%m-%d %H:%M MDT"),
        "period_days": days,
        "sessions":   sessions,
        "pageviews":  pageviews,
        "users":      users,
        "referrers":  referrers,
        "countries":  countries,
    }


def write_outputs(data: dict) -> None:
    today = datetime.now().strftime("%Y-%m-%d")

    json_path = OUT_DIR / f"ga4_{today}.json"
    json_path.write_text(json.dumps(data, indent=2))
    print(f"[ga4] JSON → {json_path}")

    md_lines = [
        f"# GA4 Analytics — {data['fetched_at']} (last {data['period_days']} days)",
        "",
        "## Overview",
        f"- **Sessions**: {data['sessions']}",
        f"- **Pageviews**: {data['pageviews']}",
        f"- **Users**: {data['users']}",
        "",
        "## Top Referrers",
        "| Source | Sessions |",
        "|--------|----------|",
    ]
    for r in data["referrers"]:
        md_lines.append(f"| {r['source']} | {r['sessions']} |")

    md_lines += ["", "## Countries", "| Country | Sessions |", "|---------|----------|"]
    for c in data["countries"]:
        md_lines.append(f"| {c['country']} | {c['sessions']} |")

    md_path = OUT_DIR / "ga4_latest.md"
    md_path.write_text("\n".join(md_lines))
    print(f"[ga4] markdown → {md_path}")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--days", type=int, default=30)
    args = parser.parse_args()

    property_id = load_env("GA4_PROPERTY_ID")
    if not property_id:
        raise RuntimeError("GA4_PROPERTY_ID not set in /opt/data/.env")

    client = get_client()
    data   = run_report(client, property_id, args.days)
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    write_outputs(data)
    print(f"[ga4] done — {data['sessions']} sessions, {data['pageviews']} pageviews")


if __name__ == "__main__":
    main()
