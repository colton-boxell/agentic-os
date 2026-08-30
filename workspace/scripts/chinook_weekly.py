#!/usr/bin/env python3
"""chinook_weekly.py — Session 9: synthesizes the week's daily posts into one
longform article. Gated on content_gates.json's weekly_unlocked (GOAL.md gate
3: 30-day GA4 referral sessions non-zero AND 14 consecutive daily days),
written by tools/payhip_ga4.py (Session 11).

Reuses chinook_daily.py's hermes call, platform-tailoring, and queue-write
end to end rather than re-implementing them — same approve->publish path
(Session 6, content-type agnostic: it just deploys the site and schedules
whatever's in queue/), same shared content.config.ts schema (Session 3), just
a different prompt/URL path/output collection (weekly/ not daily/).
"""
import json
import sys
from datetime import date, datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

sys.path.insert(0, str(Path(__file__).parent))
import chinook_daily as cd  # noqa: E402

OS_ROOT     = cd.OS_ROOT
WEEKLY_DIR  = OS_ROOT / "workspace" / "chinook_site" / "src" / "content" / "weekly"
GATES_PATH  = (OS_ROOT / "workspace" / "research_synthesis" / "marketing"
               / "analytics" / "content_gates.json")
QUEUE_DIR   = cd.QUEUE_DIR  # same queue dir/schema chinook_publish.sh already reads
SITE_URL    = cd.SITE_URL

# ponytail: mirrors chinook_daily.py's MAX_DIGEST_BYTES guard. Session 12
# moved call_hermes() to hermes_lite.py --stdin, so this is a model-context
# size guard now, not an OS argv-limit workaround — kept for the same reason.
MAX_INPUT_BYTES = 90_000


def weekly_unlocked() -> bool:
    if not GATES_PATH.exists():
        return False
    try:
        return bool(json.loads(GATES_PATH.read_text()).get("weekly_unlocked"))
    except (json.JSONDecodeError, OSError):
        return False


def week_window(today: date) -> tuple[date, date]:
    """Mon..Sun of the week ending on the most recent Sunday on/before today."""
    end = today - timedelta(days=(today.weekday() + 1) % 7)
    start = end - timedelta(days=6)
    return start, end


def collect_week_posts(start: date, end: date) -> list[tuple[str, str]]:
    posts = []
    day = start
    while day <= end:
        path = cd.DAILY_DIR / f"{day.isoformat()}.md"
        if path.exists():
            posts.append(cd.read_post_title_and_body(path))
        day += timedelta(days=1)
    return posts


def build_weekly_prompt(posts: list[tuple[str, str]]) -> str:
    joined = "\n\n---\n\n".join(f"# {t}\n\n{b}" for t, b in posts)[:MAX_INPUT_BYTES]
    return f"""Below are this week's Chinook Brief daily posts (one per AI-stack
layer: physical, model, knowledge, context, execution, deployment,
application). Synthesize them into one longform weekly article that finds the
throughline across the week, not a recap of each post in turn — what pattern
tied the week's stack together, where the layers reinforced or contradicted
each other, what a reader should take away for the week. Voice:
unattributed/machine-generated, no "I"/"we", direct unhedged assertions,
opinionated and specific, no corporate language (content_strategy.md §1).
~900-1200 words.

Output exactly this format, nothing else:
===SOURCES===
<one source URL per line, only the ones you actually used>
===POST===
<markdown: H1 title, then the article body>

This week's posts:

{joined}"""


def ensure_weekly_post(start: date, end: date, out_path: Path) -> tuple[str, str] | None:
    if out_path.exists():
        print(f"[chinook_weekly] {out_path} already exists, skipping (rerun-safe)")
        return cd.read_post_title_and_body(out_path)

    posts = collect_week_posts(start, end)
    if not posts:
        print(f"[chinook_weekly] no daily posts found for {start}..{end}, skipping", file=sys.stderr)
        return None

    raw = cd.call_hermes(build_weekly_prompt(posts))
    sources, post_raw = cd.parse_layer_response(raw)
    title, body = cd.extract_title_and_body(post_raw)
    description = cd.make_description(body)

    WEEKLY_DIR.mkdir(parents=True, exist_ok=True)
    cd.write_post(out_path, title, end, description, "weekly", sources, body)
    print(f"[chinook_weekly] wrote {out_path}")
    return title, body


def ensure_queue(end: date, title: str, body: str) -> None:
    queue_path = QUEUE_DIR / f"weekly-{end.isoformat()}.json"
    if queue_path.exists():
        print(f"[chinook_weekly] {queue_path} already exists, skipping (rerun-safe)")
        return

    url = f"{SITE_URL}/weekly/{end.isoformat()}/"
    raw = cd.call_hermes(cd.build_platform_prompt(title, body, url))
    variants = cd.parse_platform_variants(raw)
    for platform in variants:
        variants[platform] = cd.enforce_limit(variants[platform], url, cd._LEN_LIMITS.get(platform),
                                              platform, "chinook_weekly")

    QUEUE_DIR.mkdir(parents=True, exist_ok=True)
    queue_path.write_text(json.dumps(
        {"date": end.isoformat(), "url": url, **variants}, indent=2) + "\n")
    print(f"[chinook_weekly] wrote {queue_path}")


def main() -> int:
    if not weekly_unlocked():
        print("[chinook_weekly] weekly not unlocked yet per content_gates.json, skipping")
        return 0

    today = datetime.now(ZoneInfo("America/Edmonton")).date()
    start, end = week_window(today)
    out_path = WEEKLY_DIR / f"{end.isoformat()}.md"

    post = ensure_weekly_post(start, end, out_path)
    if post is None:
        return 0
    title, body = post
    ensure_queue(end, title, body)
    return 0


if __name__ == "__main__":
    sys.exit(main())
