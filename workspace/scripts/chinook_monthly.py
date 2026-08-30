#!/usr/bin/env python3
"""chinook_monthly.py — Session 10: escalates the month's weekly longforms
into one paywalled research brief. This is the one tier authorized off
`:free` (GOAL.md carve-out) — it runs via headless `claude -p` driving the
`academic-research-skills` plugin's `/ars-full` pipeline, not Hermes.

Gated on content_gates.json's monthly_unlocked (GOAL.md: unlocks once the
weekly line shows measurable click-through to a product page). Rerun-safe:
writes one trigger per calendar month and never rewrites it.

Doesn't invoke `claude -p` itself. The plan's own constraint (Session 10):
"Reuse BuildManager, don't fork it" — a second concurrent `claude -p` from a
separate cron process would collide with the single worktree/single-flight
lock telegram_daemon.py's BuildManager already enforces. So this script only
gathers the month's source material and drops a trigger flag + work order;
telegram_daemon.py's poll loop (already running every ~25s) picks it up and
runs it through the *same* BuildManager instance, with its own longer
timeout for this path only.
"""
import json
import sys
from datetime import date, datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

sys.path.insert(0, str(Path(__file__).parent))
import chinook_daily as cd  # noqa: E402

OS_ROOT      = cd.OS_ROOT
WEEKLY_DIR   = OS_ROOT / "workspace" / "chinook_site" / "src" / "content" / "weekly"
GATES_PATH   = (OS_ROOT / "workspace" / "research_synthesis" / "marketing"
                / "analytics" / "content_gates.json")
TRIGGER_FLAG = OS_ROOT / "data" / "vera" / "chinook_monthly_build_flag"
QUEUE_DIR    = cd.QUEUE_DIR  # reuse: .triggered marker lives alongside daily/weekly queue state


def monthly_unlocked() -> bool:
    if not GATES_PATH.exists():
        return False
    try:
        return bool(json.loads(GATES_PATH.read_text()).get("monthly_unlocked"))
    except (json.JSONDecodeError, OSError):
        return False


def month_window(today: date) -> tuple[date, date]:
    """First..last day of the previous full calendar month."""
    first_of_this_month = today.replace(day=1)
    last_of_prev = first_of_this_month - timedelta(days=1)
    return last_of_prev.replace(day=1), last_of_prev


def collect_month_weeklies(start: date, end: date) -> list[Path]:
    if not WEEKLY_DIR.exists():
        return []
    return sorted(
        p for p in WEEKLY_DIR.glob("*.md")
        if start <= date.fromisoformat(p.stem) <= end
    )


def build_request(month_label: str, weekly_paths: list[Path]) -> str:
    sources = "\n".join(
        f"- workspace/chinook_site/src/content/weekly/{p.name}" for p in weekly_paths)
    return f"""/ars-full Write the {month_label} Chinook Brief — a paywalled monthly
research synthesis for The Chinook Brief (an AI-infrastructure/agentic-systems
newsletter). Source material is this month's weekly longforms — read them
directly from the repo, don't ask for their content:
{sources}

Voice: unattributed/machine-generated, direct unhedged assertions, no
corporate hedging (workspace/research_synthesis/content_strategy.md §1).

When the pipeline finishes, in this same commit:
1. Write tools/render_pdf.py's content.json schema (title, title_short,
   author, date, contact_email, executive_summary, key_takeaways, body,
   methodology, references) to
   workspace/research_synthesis/marketing/monthly/{month_label}.json, then
   render it with
   `python3 workspace/research_synthesis/tools/render_pdf.py <content.json> <pdf>`
   to workspace/research_synthesis/marketing/monthly/{month_label}.pdf.
2. Write a free abstract-only page (frontmatter: title, date, description,
   sources) to workspace/chinook_site/src/content/monthly/{month_label}.md —
   executive summary + key takeaways only, ending with a CTA to the Payhip
   listing (link placeholder `{{PAYHIP_URL}}`; Colton fills in the real URL
   once he lists it — there is no Payhip listing API). Append
   `?utm_source=chinook_site&utm_medium=referral&utm_campaign=chinook_monthly`
   to that link (Session 11: every outbound link is UTM-tagged so GA4 can
   attribute it — this is also literally the signal
   payhip_ga4.py's monthly_unlocked gate measures).
3. Draft Payhip listing copy (title + description, matching the style of
   workspace/research_synthesis/product/payhip_listing_copy_APPROVED.md) at
   workspace/research_synthesis/product/payhip_listing_{month_label}_draft.md.

Commit everything on this branch. Do not deploy or publish anything —
merging this branch ("merge <branch>" on Telegram) is the human approval
gate for this paid artifact."""


def main() -> int:
    if not monthly_unlocked():
        print("[chinook_monthly] monthly not unlocked yet per content_gates.json, skipping")
        return 0

    today = datetime.now(ZoneInfo("America/Edmonton")).date()
    start, end = month_window(today)
    month_label = start.strftime("%Y-%m")
    triggered_marker = QUEUE_DIR / f"monthly-{month_label}.triggered"

    if triggered_marker.exists():
        print(f"[chinook_monthly] {triggered_marker} already exists, skipping (rerun-safe)")
        return 0

    weeklies = collect_month_weeklies(start, end)
    if not weeklies:
        print(f"[chinook_monthly] no weekly posts found for {month_label}, skipping",
              file=sys.stderr)
        return 0

    TRIGGER_FLAG.parent.mkdir(parents=True, exist_ok=True)
    TRIGGER_FLAG.write_text(build_request(month_label, weeklies))
    QUEUE_DIR.mkdir(parents=True, exist_ok=True)
    triggered_marker.write_text(datetime.now().isoformat())
    print(f"[chinook_monthly] wrote {TRIGGER_FLAG} for {month_label} "
          f"({len(weeklies)} weeklies) — telegram_daemon picks this up on its next poll")
    return 0


if __name__ == "__main__":
    sys.exit(main())
