#!/usr/bin/env python3
"""chinook_daily.py — Sessions 4-5 + layer rotation of the Chinook Brief
distribution pipeline.

Cuts a 7-layer rotation post out of the last 7 days of Orion digests
(data/research/orion/<date>.md) into one Chinook Brief daily post
(workspace/chinook_site/src/content/daily/<date>.md), then tailors it into 3
platform bodies (marketing/social_media/queue/<date>.json) for
LinkedIn/X/Bluesky, each carrying the post's canonical URL.

Layer rotation (Mon..Sun): physical, model, knowledge, context, execution,
deployment, application — see the format/cadence plan for the rationale.
Governance ("Who's accountable") and business integration ("On your stack")
are fixed sections in every post, not separate layers.

Reads a 7-day window of digests (not just today's) and skips any source
already used (data/research/chinook_used_sources.json) so the layer filter
has real breadth to choose from instead of today's ~8 items.
"""
import json
import re
import subprocess
import sys
from datetime import date, timedelta
from pathlib import Path
from urllib.parse import urlencode
from zoneinfo import ZoneInfo
from datetime import datetime

OS_ROOT = Path(__file__).resolve().parents[2]
DIGEST_DIR = OS_ROOT / "data" / "research" / "orion"
DAILY_DIR = OS_ROOT / "workspace" / "chinook_site" / "src" / "content" / "daily"
QUEUE_DIR = (OS_ROOT / "workspace" / "research_synthesis" / "marketing"
             / "social_media" / "queue")
LEDGER_PATH = OS_ROOT / "data" / "research" / "chinook_used_sources.json"
HERMES_LITE = OS_ROOT / "system" / "scripts" / "hermes_lite.py"
SITE_URL = "https://chinook.srv1698338.hstgr.cloud"

DIGEST_WINDOW_DAYS = 7

# Session 12: call_hermes() now pipes the prompt via stdin (hermes_lite.py
# --stdin), so this is no longer load-bearing for the OS argv-length crash —
# it crashed twice on 2026-08-26 hitting os.posix_spawn's "Argument list too
# long" before that fix landed. Kept as a model-context-size guard: cap the
# candidate-item text so the prompt stays a sane size for the model, not
# because the OS demands it. Ceiling: if the item pool keeps growing, this
# needs to become a smarter select-then-expand two-pass instead of a flat
# byte cutoff.
MAX_DIGEST_BYTES = 90_000

# Monday=0 .. Sunday=6, bottom of the stack to the surface.
LAYERS = ["physical", "model", "knowledge", "context", "execution", "deployment", "application"]

LAYER_BLURB = {
    "physical": "silicon, energy, datacenters, robotics, embodiment",
    "model": "architecture, training, weights, quantization, capability",
    "knowledge": "data, embeddings, retrieval, RAG",
    "context": "prompts, memory, context windows, state",
    "execution": "agents, tools, orchestration, runtime behavior",
    "deployment": "serving, infra, ops, cost",
    "application": "products, verticals, what people do with it",
}

_ITEM_RE = re.compile(r"^## (.+)$", re.MULTILINE)


def layer_for(day: date) -> str:
    """Weekday -> layer. Monday is the substrate, Sunday is the surface."""
    return LAYERS[day.weekday()]


def load_ledger() -> dict:
    if LEDGER_PATH.exists():
        return json.loads(LEDGER_PATH.read_text())
    return {}


def save_ledger(ledger: dict) -> None:
    LEDGER_PATH.parent.mkdir(parents=True, exist_ok=True)
    LEDGER_PATH.write_text(json.dumps(ledger, indent=2, sort_keys=True) + "\n")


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


def collect_window_items(day: date, ledger: dict) -> list[dict]:
    """Unused items from the last DIGEST_WINDOW_DAYS days of digests, newest
    day first, capped at MAX_DIGEST_BYTES of combined item text so the
    resulting prompt never exceeds the argv limit (see MAX_DIGEST_BYTES)."""
    items = []
    total_bytes = 0
    for offset in range(DIGEST_WINDOW_DAYS):
        digest_path = DIGEST_DIR / f"{(day - timedelta(days=offset)).isoformat()}.md"
        if not digest_path.exists():
            continue
        for it in parse_digest_items(digest_path.read_text()):
            if it["source"] and it["source"] in ledger:
                continue
            size = len(it["title"].encode()) + len(it["body"].encode())
            if items and total_bytes + size > MAX_DIGEST_BYTES:
                return items
            items.append(it)
            total_bytes += size
    return items


# [ \t]*\n (not \s*\n) so an immediately-adjacent ===POST=== on the very next
# line still matches — the prompt's own "output an empty SOURCES list"
# instruction produces exactly "===SOURCES===\n===POST===", which the old
# \s*\n(.*?)\n===POST===\s*\n(.*) pattern rejected (crashed 2026-09-01: it
# required a newline *and* content before ===POST=== and a newline after).
_RESP_RE = re.compile(r"===SOURCES===[ \t]*\n(.*?)===POST===[ \t]*\n?(.*)", re.DOTALL)


MIN_TREND_SOURCES = 5


def build_prompt(layer: str, items: list[dict]) -> str:
    digest = "\n\n".join(f"### {it['title']}\nSource: {it['source']}\n{it['body']}" for it in items)
    return f"""You are writing today's Chinook Brief post for the "{layer}"
layer of the AI stack ({LAYER_BLURB[layer]}).

From the candidate items below, pick at least {MIN_TREND_SOURCES} that
genuinely belong to the "{layer}" layer — ignore items that belong to a
different layer, even if interesting. If fewer than {MIN_TREND_SOURCES}
belong to this layer, output an empty SOURCES list. Don't pad with off-layer
items to hit the count.

Follow this voice exactly (content_strategy.md §1): unattributed and
machine-generated, no "I"/"we", direct unhedged assertions ("The evidence is
clear:" not "I've found that..."), opinionated and specific, no corporate
language.

Output exactly this format, nothing else:
===SOURCES===
<one source URL per line, only the ones you actually used>
===POST===
<markdown: H1 title naming the trend, then a 2-3 sentence lede stating the
trend's claim across all the sources, then "## The trend" with ~350 words
weaving the picked items together into one throughline (what they have in
common, where they diverge, what the pattern means, what it changes) — this
is synthesis across the sources, not a rundown of any single one, then
"## Who's accountable" (~80 words: who owns the risk this trend creates —
export control, licensing, provenance, permissions, SLAs, or liability,
whichever applies to this layer), then "## On your stack" (~80 words: a
concrete integration tradeoff a business should price out because of this
trend — phrase it as a tradeoff to evaluate, e.g. "price this out if...",
never as a directive telling the reader what to do).>

Candidate items:

{digest}"""


def call_hermes(prompt: str) -> str:
    # --stdin, not -q <prompt> — a prompt this size plus this process's
    # environment can exceed the OS argv+environ limit (os.posix_spawn:
    # "Argument list too long"), which crashed this call twice on
    # 2026-08-26 (Session 12).
    result = subprocess.run(
        [sys.executable, str(HERMES_LITE), "--stdin"],
        input=prompt, capture_output=True, text=True, timeout=310,
    )
    if result.returncode != 0:
        raise RuntimeError(f"hermes_lite.py failed: {result.stderr[:2000]}")
    return result.stdout.strip()


def call_hermes_and_parse(prompt: str) -> tuple[list[str], str]:
    """call_hermes + parse_layer_response, retried once — free-tier models
    occasionally return a malformed/truncated response that isn't the
    prompt's own empty-SOURCES contract (parse_layer_response handles that
    directly), so one retry before giving up on this layer pass."""
    try:
        return parse_layer_response(call_hermes(prompt))
    except RuntimeError:
        return parse_layer_response(call_hermes(prompt))


def parse_layer_response(raw: str) -> tuple[list[str], str]:
    m = _RESP_RE.search(raw)
    if not m:
        raise RuntimeError(f"hermes response missing SOURCES/POST markers: {raw[:300]!r}")
    sources = [s.strip() for s in m.group(1).splitlines() if s.strip()]
    return sources, m.group(2).strip()


_MAX_BARE_TITLE_LEN = 120


def extract_title_and_body(raw: str) -> tuple[str, str]:
    """Split the model's markdown into (title, remaining body).

    The prompt asks for "an H1 title", but a free-tier model frequently
    emits the headline as a bare first line instead of `# Heading` — that
    used to fall through to the generic "Chinook Brief" fallback and leave
    the headline sitting in the body as an unlabeled first paragraph
    (duplicated again by make_description() picking it up as the lede).
    Second path below: treat a short, heading-less first line followed by
    blank-then-prose as an implicit title too.
    """
    lines = raw.splitlines()
    title = "Chinook Brief"
    body_lines = lines

    if lines and lines[0].startswith("# "):
        title = lines[0][2:].strip()
        body_lines = lines[1:]
    elif (
        lines
        and lines[0].strip()
        and not lines[0].lstrip().startswith("#")
        and len(lines[0].strip()) <= _MAX_BARE_TITLE_LEN
        and len(lines) > 1
    ):
        title = lines[0].strip()
        body_lines = lines[1:]

    body = "\n".join(body_lines).strip()
    return title, body


_HEADING_SPLIT_RE = re.compile(r"\n#{1,6}[ \t]")


def _split_lede(body: str) -> tuple[str, str]:
    """Split body into (lede_block, rest), where lede_block is whatever
    precedes the first markdown heading. The generator prompt doesn't
    reliably put a blank line before "## The trend" (confirmed on several
    live posts), so the boundary is the heading itself, not "\n\n" — a
    plain paragraph-split silently swallowed the entire body into the
    "lede" on those posts. Within lede_block, only its first blank-line
    paragraph is the actual lede (a body with no heading at all, or a lede
    that's itself multiple paragraphs, still isolates correctly)."""
    m = _HEADING_SPLIT_RE.search(body)
    head, rest = (body[: m.start()], body[m.start() + 1:]) if m else (body, "")
    lede, _, extra = head.partition("\n\n")
    rest = (extra + "\n\n" + rest) if extra.strip() else rest
    return lede.strip(), rest.strip()


def make_description(body: str) -> str:
    """Return the lede paragraph in full (no length cap) — this becomes the
    on-page deck, so it must read as prose, not a mid-sentence cutoff.
    Truncation for <meta>/OG purposes happens at render time instead."""
    lede, _ = _split_lede(body)
    if lede and not lede.startswith("#"):
        return " ".join(lede.split())
    return "Today's Chinook Brief roundup."


def strip_lede(body: str) -> str:
    """Drop the lede paragraph make_description() already captured as the
    deck, so the site doesn't render it twice (once as .deck, once as the
    body's opening paragraph)."""
    lede, rest = _split_lede(body)
    if lede and not lede.startswith("#") and rest:
        return rest
    return body


def yaml_escape(s: str) -> str:
    return s.replace('"', '\\"')


def write_post(out_path: Path, title: str, day: date, description: str,
                layer: str, sources: list[str], body: str) -> None:
    sources_yaml = "\n".join(f'  - "{yaml_escape(s)}"' for s in sources) or "  []"
    frontmatter = (
        "---\n"
        f'title: "{yaml_escape(title)}"\n'
        f"date: {day.isoformat()}\n"
        f'description: "{yaml_escape(description)}"\n'
        f"layer: {layer}\n"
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


def ensure_site_post(day: date, out_path: Path) -> tuple[str, str] | None:
    """Write today's rotation post if missing. Returns (title, body) or None on skip."""
    if out_path.exists():
        print(f"[chinook_daily] {out_path} already exists, skipping (rerun-safe)")
        return read_post_title_and_body(out_path)

    ledger = load_ledger()
    items = collect_window_items(day, ledger)
    if not items:
        print(f"[chinook_daily] no unused digest items in the last {DIGEST_WINDOW_DAYS} days, skipping", file=sys.stderr)
        return None

    layer = layer_for(day)
    sources, post_raw = call_hermes_and_parse(build_prompt(layer, items))

    if len(sources) < MIN_TREND_SOURCES:
        # Fallback: nothing (or too little) for today's layer in the window —
        # publish off-cycle from the strongest unused items of any layer
        # rather than skip the day. See plan "Source selection and the
        # fallback ladder".
        print(f"[chinook_daily] fewer than {MIN_TREND_SOURCES} items for layer={layer}, falling back to off-cycle", file=sys.stderr)
        layer = "off-cycle"
        sources, post_raw = call_hermes_and_parse(build_prompt("application", items))  # generic lens for the fallback pass
        if not sources or not post_raw:
            print("[chinook_daily] fallback also produced no items, skipping", file=sys.stderr)
            return None

    title, body = extract_title_and_body(post_raw)
    description = make_description(body)
    site_body = strip_lede(body)

    DAILY_DIR.mkdir(parents=True, exist_ok=True)
    write_post(out_path, title, day, description, layer, sources, site_body)
    print(f"[chinook_daily] wrote {out_path} (layer={layer})")

    for src in sources:
        ledger[src] = day.isoformat()
    save_ledger(ledger)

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
        raise RuntimeError(
            f"hermes response missing platform sections: {sorted(missing)}: {raw[:300]!r}")
    return variants


def call_hermes_and_parse_platform_variants(prompt: str) -> dict[str, str]:
    """call_hermes + parse_platform_variants, retried once — same rationale as
    call_hermes_and_parse: free-tier models occasionally return a
    malformed/truncated response missing the ===LINKEDIN/X/BLUESKY=== markers
    (crashed chinook_daily outright on 2026-09-14 with no retry here)."""
    try:
        return parse_platform_variants(call_hermes(prompt))
    except RuntimeError:
        return parse_platform_variants(call_hermes(prompt))


def utm_url(url: str, platform: str, campaign: str) -> str:
    """Session 11: UTM-tag every outbound link so GA4 can attribute referral
    sessions to the specific post/platform that sent them, not just
    "chinook.srv1698338.hstgr.cloud" in aggregate."""
    sep = "&" if "?" in url else "?"
    tag = urlencode({"utm_source": platform, "utm_medium": "social", "utm_campaign": campaign})
    return f"{url}{sep}{tag}"


def enforce_limit(text: str, url: str, limit: int | None, platform: str, campaign: str) -> str:
    """Swaps the model-echoed plain canonical `url` for its UTM-tagged
    variant and, when `limit` is given, hard-truncates to fit it — Hermes is
    asked to respect the limit itself but free-tier models don't reliably
    count characters, so this is the actual guarantee. `limit=None` (e.g.
    LinkedIn today) still gets the UTM swap, just no truncation."""
    tagged = utm_url(url, platform, campaign)
    if text.endswith(url):
        text = text[: -len(url)].rstrip()
    if limit is not None:
        # Postiz's server-side length check (posts:create -> stripHtmlValidation)
        # round-trips content through an HTML serializer before measuring it,
        # which turns every literal "&" into "&amp;" (+4 chars) and never
        # decodes it back for plain-text posts. This file's UTM tag always
        # has 2 "&"s, so a body that fits this raw-char budget can still get
        # rejected by Postiz as "too long" (confirmed 2026-09-02: 293 raw
        # chars -> 301 as Postiz measures it, over Bluesky's 300 limit).
        amp_inflation = tagged.count("&") * 4
        budget = limit - len(tagged) - amp_inflation - 1  # 1 for the newline before the url
        if len(text) > budget:
            text = text[:budget].rsplit(" ", 1)[0] + "…"
    return f"{text}\n{tagged}"


def ensure_queue(day: date, title: str, body: str) -> None:
    queue_path = QUEUE_DIR / f"{day.isoformat()}.json"
    if queue_path.exists():
        print(f"[chinook_daily] {queue_path} already exists, skipping (rerun-safe)")
        return

    url = f"{SITE_URL}/daily/{day.isoformat()}/"
    variants = call_hermes_and_parse_platform_variants(build_platform_prompt(title, body, url))

    for platform in variants:
        variants[platform] = enforce_limit(variants[platform], url, _LEN_LIMITS.get(platform),
                                           platform, "chinook_daily")

    QUEUE_DIR.mkdir(parents=True, exist_ok=True)
    queue_path.write_text(json.dumps(
        {"date": day.isoformat(), "url": url, **variants}, indent=2) + "\n")
    print(f"[chinook_daily] wrote {queue_path}")


def main() -> int:
    day = datetime.now(ZoneInfo("America/Edmonton")).date()
    out_path = DAILY_DIR / f"{day.isoformat()}.md"

    post = ensure_site_post(day, out_path)
    if post is None:
        return 0
    title, body = post

    ensure_queue(day, title, body)
    return 0


if __name__ == "__main__":
    sys.exit(main())
