#!/usr/bin/env python3
"""chinook_daily.py — Sessions 4-5 of the Chinook Brief distribution pipeline.

Cuts today's Orion digest (data/research/orion/<date>.md) into one Chinook
Brief daily post (workspace/chinook_site/src/content/daily/<date>.md), then
tailors it into 3 platform bodies (marketing/social_media/queue/<date>.json)
for LinkedIn/X/Bluesky, each carrying the post's canonical URL.

Random-samples 5 items (not the first N — see plan Session 4: always taking
whatever Orion listed first biased every post toward the same category) and
asks Hermes to synthesize them into one roundup with a throughline, matching
the unattributed/no-first-person voice in content_strategy.md §1.
"""
import json
import random
import re
import subprocess
import sys
from datetime import date
from pathlib import Path
from zoneinfo import ZoneInfo
from datetime import datetime

OS_ROOT = Path(__file__).resolve().parents[2]
DIGEST_DIR = OS_ROOT / "data" / "research" / "orion"
DAILY_DIR = OS_ROOT / "workspace" / "chinook_site" / "src" / "content" / "daily"
QUEUE_DIR = (OS_ROOT / "workspace" / "research_synthesis" / "marketing"
             / "social_media" / "queue")
HERMES_LITE = OS_ROOT / "system" / "scripts" / "hermes_lite.py"
SITE_URL = "https://chinook.srv1698338.hstgr.cloud"

_ITEM_RE = re.compile(r"^## (.+)$", re.MULTILINE)


def parse_digest_items(text: str) -> list[dict]:
    """Split an Orion digest into its `## `-delimited items."""
    headers = list(_ITEM_RE.finditer(text))
    items = []
    for i, h in enumerate(headers):
        title = h.group(1).strip()
        body_start = h.end()
        body_end = headers[i + 1].start() if i + 1 < len(headers) else len(text)
        body = text[body_start:body_end]
        source_match = re.search(r"\*\*Source:\*\*\s*(\S+)", body)
        items.append({
            "title": title,
            "body": body.strip(),
            "source": source_match.group(1) if source_match else "",
        })
    return items


def build_prompt(items: list[dict]) -> str:
    digest = "\n\n".join(
        f"### {it['title']}\n{it['body']}" for it in items
    )
    return f"""Write a Chinook Brief daily post: a roundup of these {len(items)} AI/agent
news items with one throughline paragraph connecting them. Follow this voice
exactly: unattributed and machine-generated, no "I"/"we", direct unhedged
assertions ("The evidence is clear:" not "I've found that..."), opinionated
and specific, no corporate language. Output markdown: an H1 title line, then
a short (1-2 sentence) description-style opening, then one H2 section per
item with 2-4 sentences of analysis, then a closing "## The throughline"
section tying all {len(items)} together. Do not include frontmatter or a
title different from the H1 you write.

Source items:

{digest}"""


def call_hermes(prompt: str) -> str:
    result = subprocess.run(
        [sys.executable, str(HERMES_LITE), "-q", prompt],
        capture_output=True, text=True, timeout=310,
    )
    if result.returncode != 0:
        raise RuntimeError(f"hermes_lite.py failed: {result.stderr[:2000]}")
    return result.stdout.strip()


def extract_title_and_body(raw: str) -> tuple[str, str]:
    lines = raw.splitlines()
    title = "Chinook Brief"
    body_lines = lines
    if lines and lines[0].startswith("# "):
        title = lines[0][2:].strip()
        body_lines = lines[1:]
    body = "\n".join(body_lines).strip()
    return title, body


def make_description(body: str) -> str:
    for para in body.split("\n\n"):
        para = para.strip()
        if para and not para.startswith("#"):
            if len(para) <= 280:
                return para
            return para[:280].rsplit(" ", 1)[0] + "…"
    return "Today's Chinook Brief roundup."


def yaml_escape(s: str) -> str:
    return s.replace('"', '\\"')


def write_post(out_path: Path, title: str, day: date, description: str,
                sources: list[str], body: str) -> None:
    sources_yaml = "\n".join(f'  - "{yaml_escape(s)}"' for s in sources) or "  []"
    frontmatter = (
        "---\n"
        f'title: "{yaml_escape(title)}"\n'
        f"date: {day.isoformat()}\n"
        f'description: "{yaml_escape(description)}"\n'
        "sources:\n"
        f"{sources_yaml}\n"
        "---\n\n"
    )
    out_path.write_text(frontmatter + body + "\n")


def read_post_title_and_body(path: Path) -> tuple[str, str]:
    text = path.read_text()
    _, frontmatter, body = text.split("---\n", 2)
    title_match = re.search(r'^title:\s*"(.*)"\s*$', frontmatter, re.MULTILINE)
    title = title_match.group(1).replace('\\"', '"') if title_match else "Chinook Brief"
    return title, body.strip()


def ensure_site_post(day: date, digest_path: Path, out_path: Path) -> tuple[str, str] | None:
    """Write today's site post if missing. Returns (title, body) or None on skip."""
    if out_path.exists():
        print(f"[chinook_daily] {out_path} already exists, skipping (rerun-safe)")
        return read_post_title_and_body(out_path)

    if not digest_path.exists():
        print(f"[chinook_daily] no digest at {digest_path}, skipping", file=sys.stderr)
        return None

    items = parse_digest_items(digest_path.read_text())
    if not items:
        print(f"[chinook_daily] {digest_path} has no items, skipping", file=sys.stderr)
        return None

    sample = items if len(items) <= 5 else random.sample(items, 5)

    raw = call_hermes(build_prompt(sample))
    title, body = extract_title_and_body(raw)
    description = make_description(body)
    sources = [it["source"] for it in sample if it["source"]]

    DAILY_DIR.mkdir(parents=True, exist_ok=True)
    write_post(out_path, title, day, description, sources, body)
    print(f"[chinook_daily] wrote {out_path}")
    return title, body


_SECTION_RE = re.compile(r"===(LINKEDIN|X|BLUESKY)===\s*\n(.*?)(?=\n===[A-Z]+===|\Z)", re.DOTALL)

_LEN_LIMITS = {"x": 280, "bluesky": 300}


def build_platform_prompt(title: str, body: str, url: str) -> str:
    return f"""Below is a Chinook Brief daily post. Write 3 social bodies promoting it,
one per platform, each ending with this exact URL on its own line: {url}
Voice: unattributed/machine-generated, no "I"/"we", direct unhedged
assertions, opinionated and specific, no corporate language (content_strategy.md §1).

LINKEDIN: hook line, tension line, blank line, 3-5 short insight lines (one
idea per line), blank line, closing CTA line, then 3-5 hashtags on their own
line, then the URL on its own line.

X: a short, punchy variant, {_LEN_LIMITS['x']} characters maximum INCLUDING the URL.

BLUESKY: similar to X but up to {_LEN_LIMITS['bluesky']} characters maximum
INCLUDING the URL.

Output exactly this format, nothing else:
===LINKEDIN===
<body>
===X===
<body>
===BLUESKY===
<body>

Post title: {title}

Post body:
{body}"""


def parse_platform_variants(raw: str) -> dict[str, str]:
    variants = {}
    for m in _SECTION_RE.finditer(raw):
        variants[m.group(1).lower()] = m.group(2).strip()
    missing = {"linkedin", "x", "bluesky"} - variants.keys()
    if missing:
        raise RuntimeError(f"hermes response missing platform sections: {sorted(missing)}")
    return variants


def enforce_limit(text: str, url: str, limit: int) -> str:
    """Hard-enforce a platform character limit, url always intact at the end.

    Hermes is asked to respect the limit itself but free-tier models don't
    reliably count characters — this is the actual guarantee."""
    if text.endswith(url):
        text = text[: -len(url)].rstrip()
    budget = limit - len(url) - 1  # 1 for the newline before the url
    if len(text) > budget:
        text = text[:budget].rsplit(" ", 1)[0] + "…"
    return f"{text}\n{url}"


def ensure_queue(day: date, title: str, body: str) -> None:
    queue_path = QUEUE_DIR / f"{day.isoformat()}.json"
    if queue_path.exists():
        print(f"[chinook_daily] {queue_path} already exists, skipping (rerun-safe)")
        return

    url = f"{SITE_URL}/daily/{day.isoformat()}/"
    raw = call_hermes(build_platform_prompt(title, body, url))
    variants = parse_platform_variants(raw)

    for platform, limit in _LEN_LIMITS.items():
        variants[platform] = enforce_limit(variants[platform], url, limit)

    QUEUE_DIR.mkdir(parents=True, exist_ok=True)
    queue_path.write_text(json.dumps(
        {"date": day.isoformat(), "url": url, **variants}, indent=2) + "\n")
    print(f"[chinook_daily] wrote {queue_path}")


def main() -> int:
    day = datetime.now(ZoneInfo("America/Edmonton")).date()
    digest_path = DIGEST_DIR / f"{day.isoformat()}.md"
    out_path = DAILY_DIR / f"{day.isoformat()}.md"

    post = ensure_site_post(day, digest_path, out_path)
    if post is None:
        return 0
    title, body = post

    ensure_queue(day, title, body)
    return 0


if __name__ == "__main__":
    sys.exit(main())
