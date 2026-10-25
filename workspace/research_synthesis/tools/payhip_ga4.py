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
from datetime import datetime, timedelta
from pathlib import Path

from google.analytics.data_v1beta import BetaAnalyticsDataClient
from google.analytics.data_v1beta.types import (
    DateRange,
    Dimension,
    Filter,
    FilterExpression,
    Metric,
    OrderBy,
    RunReportRequest,
)
from google.oauth2 import service_account

OS_ROOT  = os.environ.get("OS_ROOT", "/opt/data/agentic-os-root")
ENV_FILE = Path("/opt/data/.env")
OUT_DIR  = Path(f"{OS_ROOT}/workspace/research_synthesis/marketing/analytics")
DAILY_DIR    = Path(f"{OS_ROOT}/workspace/chinook_site/src/content/daily")
GATES_PATH   = OUT_DIR / "content_gates.json"
CHINOOK_HOST = "chinook.srv1698338.hstgr.cloud"
PAYHIP_HOST  = "payhip.com"
SOCIAL_CHANNELS = {"Organic Social", "Paid Social"}
DAILY_STREAK_TARGET = 14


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
        "chinook_top_pages": chinook_top_pages(client, property_id, days),
    }


def chinook_top_pages(client, property_id: str, days: int, limit: int = 15) -> list[dict]:
    """Session 11: per-post pagePath breakdown, to rank which roundup posts
    actually get read — the thing the three-way host/channel split in
    yesterday_views() can't answer since it doesn't break out by path."""
    req = RunReportRequest(
        property=f"properties/{property_id}",
        date_ranges=[DateRange(start_date=f"{days}daysAgo", end_date="today")],
        dimensions=[Dimension(name="pagePath")],
        metrics=[Metric(name="screenPageViews")],
        dimension_filter=FilterExpression(
            filter=Filter(
                field_name="hostName",
                string_filter=Filter.StringFilter(value=CHINOOK_HOST, match_type=Filter.StringFilter.MatchType.EXACT),
            )
        ),
        order_bys=[OrderBy(metric=OrderBy.MetricOrderBy(metric_name="screenPageViews"), desc=True)],
        limit=limit,
    )
    resp = client.run_report(req)
    return [
        {"page_path": r.dimension_values[0].value, "views": int(r.metric_values[0].value)}
        for r in resp.rows
    ]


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

    md_lines += ["", "## Top Chinook Posts (by pageviews)", "| Page | Views |", "|------|-------|"]
    for p in data["chinook_top_pages"]:
        md_lines.append(f"| {p['page_path']} | {p['views']} |")

    md_path = OUT_DIR / "ga4_latest.md"
    md_path.write_text("\n".join(md_lines))
    print(f"[ga4] markdown → {md_path}")

    top_pages_path = OUT_DIR / "chinook_top_pages_latest.json"
    top_pages_path.write_text(json.dumps(
        {"fetched_at": data["fetched_at"], "period_days": data["period_days"],
         "pages": data["chinook_top_pages"]}, indent=2))
    print(f"[ga4] top pages → {top_pages_path}")


def chinook_referral_sessions(client, property_id: str, days: int) -> int:
    """Sessions on the chinook site (by hostName) whose source isn't '(direct)',
    i.e. sessions that arrived via a referral rather than typed/bookmarked."""
    req = RunReportRequest(
        property=f"properties/{property_id}",
        date_ranges=[DateRange(start_date=f"{days}daysAgo", end_date="today")],
        dimensions=[Dimension(name="sessionSource")],
        metrics=[Metric(name="sessions")],
        dimension_filter=FilterExpression(
            filter=Filter(
                field_name="hostName",
                string_filter=Filter.StringFilter(value=CHINOOK_HOST, match_type=Filter.StringFilter.MatchType.EXACT),
            )
        ),
    )
    resp = client.run_report(req)
    return sum(
        int(r.metric_values[0].value)
        for r in resp.rows
        if r.dimension_values[0].value != "(direct)"
    )


def chinook_to_payhip_clickthroughs(client, property_id: str, days: int) -> int:
    """Sessions on the Payhip product page whose source is the chinook site —
    GOAL.md gate: monthly unlocks once the weekly line shows measurable
    click-through to a product page."""
    req = RunReportRequest(
        property=f"properties/{property_id}",
        date_ranges=[DateRange(start_date=f"{days}daysAgo", end_date="today")],
        dimensions=[Dimension(name="sessionSource")],
        metrics=[Metric(name="sessions")],
        dimension_filter=FilterExpression(
            filter=Filter(
                field_name="hostName",
                string_filter=Filter.StringFilter(value=PAYHIP_HOST, match_type=Filter.StringFilter.MatchType.EXACT),
            )
        ),
    )
    resp = client.run_report(req)
    return sum(
        int(r.metric_values[0].value)
        for r in resp.rows
        if r.dimension_values[0].value == CHINOOK_HOST
    )


def daily_streak(today: datetime) -> int:
    """Consecutive calendar days (ending today) with a chinook_daily post on disk."""
    if not DAILY_DIR.exists():
        return 0
    have = {p.stem for p in DAILY_DIR.glob("*.md")}
    streak = 0
    day = today.date()
    while day.strftime("%Y-%m-%d") in have:
        streak += 1
        day -= timedelta(days=1)
    return streak


def compute_and_write_gates(client, property_id: str) -> dict:
    """GOAL.md gate 3: weekly cadence unlocks once 30-day GA4 referral sessions on
    the chinook site are non-zero AND the daily line has run 14 consecutive days."""
    now = datetime.now()
    referral_sessions = chinook_referral_sessions(client, property_id, 30)
    streak = daily_streak(now)
    clickthroughs = chinook_to_payhip_clickthroughs(client, property_id, 30)
    weekly_unlocked = referral_sessions > 0 and streak >= DAILY_STREAK_TARGET
    gates = {
        "checked_at": now.strftime("%Y-%m-%d %H:%M MDT"),
        "referral_sessions_30d": referral_sessions,
        "consecutive_daily_days": streak,
        "daily_streak_target": DAILY_STREAK_TARGET,
        "weekly_unlocked": weekly_unlocked,
        "chinook_to_payhip_clickthroughs_30d": clickthroughs,
        # GOAL.md gate: monthly unlocks once weekly shows measurable
        # click-through to a product page — weekly must already be live too.
        "monthly_unlocked": weekly_unlocked and clickthroughs > 0,
    }
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    GATES_PATH.write_text(json.dumps(gates, indent=2))
    print(f"[ga4] content gates → {GATES_PATH} "
          f"(weekly_unlocked={gates['weekly_unlocked']} monthly_unlocked={gates['monthly_unlocked']})")
    return gates


def yesterday_views(client, property_id: str) -> dict:
    """Yesterday's pageviews split three ways for the daily brief: the chinook
    site (news front, any source), the Payhip storefront (any source), and
    social-referred pageviews across both (sessionDefaultChannelGroup in
    Organic/Paid Social) — the three numbers Colton wants daily."""
    yday = (datetime.now() - timedelta(days=1)).strftime("%Y-%m-%d")
    req = RunReportRequest(
        property=f"properties/{property_id}",
        date_ranges=[DateRange(start_date=yday, end_date=yday)],
        dimensions=[Dimension(name="hostName"), Dimension(name="sessionDefaultChannelGroup")],
        metrics=[Metric(name="screenPageViews")],
    )
    resp = client.run_report(req)
    chinook_views = payhip_views = social_views = 0
    for r in resp.rows:
        host, channel = r.dimension_values[0].value, r.dimension_values[1].value
        views = int(r.metric_values[0].value)
        if host == CHINOOK_HOST:
            chinook_views += views
        if host == PAYHIP_HOST:
            payhip_views += views
        if channel in SOCIAL_CHANNELS:
            social_views += views
    return {
        "date": yday,
        "chinook_views": chinook_views,
        "payhip_views": payhip_views,
        "social_views": social_views,
    }


def write_yesterday_views(data: dict) -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    (OUT_DIR / f"daily_views_{data['date']}.json").write_text(json.dumps(data, indent=2))
    (OUT_DIR / "daily_views_latest.json").write_text(json.dumps(data, indent=2))
    print(f"[ga4] yesterday's views ({data['date']}) — chinook={data['chinook_views']} "
          f"payhip={data['payhip_views']} social={data['social_views']}")


def month_to_date_views(client, property_id: str) -> dict:
    """Calendar month-to-date pageviews for the chinook site and Payhip store,
    for the daily brief's running monthly total alongside yesterday_views()."""
    today = datetime.now()
    month_start = today.replace(day=1).strftime("%Y-%m-%d")
    req = RunReportRequest(
        property=f"properties/{property_id}",
        date_ranges=[DateRange(start_date=month_start, end_date="today")],
        dimensions=[Dimension(name="hostName")],
        metrics=[Metric(name="screenPageViews")],
    )
    resp = client.run_report(req)
    chinook_views = payhip_views = 0
    for r in resp.rows:
        host = r.dimension_values[0].value
        views = int(r.metric_values[0].value)
        if host == CHINOOK_HOST:
            chinook_views += views
        if host == PAYHIP_HOST:
            payhip_views += views
    return {
        "month": today.strftime("%Y-%m"),
        "start_date": month_start,
        "end_date": today.strftime("%Y-%m-%d"),
        "chinook_views": chinook_views,
        "payhip_views": payhip_views,
    }


def write_month_to_date_views(data: dict) -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    (OUT_DIR / "monthly_views_latest.json").write_text(json.dumps(data, indent=2))
    print(f"[ga4] month-to-date views ({data['month']}) — chinook={data['chinook_views']} "
          f"payhip={data['payhip_views']}")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--days", type=int, default=30)
    parser.add_argument("--yesterday", action="store_true",
                        help="Write yesterday's chinook/payhip/social view counts "
                             "for the daily brief, skip the 30-day report + gates")
    parser.add_argument("--month-to-date", action="store_true",
                        help="Write calendar month-to-date chinook/payhip view counts "
                             "for the daily brief, skip the 30-day report + gates")
    args = parser.parse_args()

    property_id = load_env("GA4_PROPERTY_ID")
    if not property_id:
        raise RuntimeError("GA4_PROPERTY_ID not set in /opt/data/.env")

    client = get_client()

    if args.yesterday:
        write_yesterday_views(yesterday_views(client, property_id))
        return

    if args.month_to_date:
        write_month_to_date_views(month_to_date_views(client, property_id))
        return

    data = run_report(client, property_id, args.days)
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    write_outputs(data)
    compute_and_write_gates(client, property_id)
    print(f"[ga4] done — {data['sessions']} sessions, {data['pageviews']} pageviews")


if __name__ == "__main__":
    main()
