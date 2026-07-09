from pathlib import Path
#!/usr/bin/env python3
"""ttl_sweep.py — guardrail: expire auto-promoted rules past TTL (cron, daily).

Scans SOUL.md / promoted-rules files for auto-promotion stamps of the form:

    <!-- promoted: 2026-06-01 ttl: 30d slug: some-rule -->
    <rule body...>
    (until the next stamp, or a PROTECTED marker, or EOF)

For each stamped block whose promoted-date + ttl is <= today, the rule is
EXPIRED unless there is log evidence it was re-earned: a matching entry in
system/logs/promotions.log (or the re-earn evidence log) with the same slug and
a timestamp AFTER the promoted date. Re-earned rules get their stamp date
refreshed to the re-earn date (TTL clock restarts); expired rules are MOVED to:

    memory/archive/<agent_id>/<date>-<slug>.md

Archived, never deleted — restorable by moving the file back. Protected spans
are never touched. Deterministic; no LLM. Idempotent: re-running finds nothing
new to expire.

DOES NOT install any crontab entry (cron-ready only).

Usage:
    ttl_sweep.py [--now YYYY-MM-DD] [--soul FILE ...] [--dry-run]
    (default: sweeps every workspace/*/SOUL.md)

Exit code 0 always on a clean sweep (expiries are normal); 1 on IO error.
"""
import argparse
import datetime
import glob
import os
import re
import sys

OS_ROOT = os.environ.get("OS_ROOT", str(Path(__file__).parent.parent.parent))
GUARD_LOG = os.path.join(OS_ROOT, "system", "logs", "guardrails.log")
PROMO_LOG = os.path.join(OS_ROOT, "system", "logs", "promotions.log")
ARCHIVE_DIR = os.path.join(OS_ROOT, "memory", "archive")
GUARD_AGENT = "eng.platform"

STAMP_RE = re.compile(
    r"<!--\s*promoted:\s*(?P<date>\d{4}-\d{2}-\d{2})\s+ttl:\s*(?P<ttl>\d+)d"
    r"(?:\s+slug:\s*(?P<slug>\S+))?\s*-->"
)
OPEN_RE = re.compile(r"^\s*<!--\s*PROTECTED\s*-->\s*$")
CLOSE_RE = re.compile(r"^\s*<!--\s*/PROTECTED\s*-->\s*$")
# re-earn evidence: any promotions.log approved line for this slug after date.
REEARN_RE = re.compile(
    r"^(?P<ts>\S+)\t(?P<agent>\S+)\tpromotion\tapproved\t.*?slug=(?P<slug>\S+)"
)


def _tz_now():
    prev = os.environ.get("TZ")
    os.environ["TZ"] = "America/Edmonton"
    try:
        import time
        time.tzset()
    except Exception:
        pass
    now = datetime.datetime.now()
    if prev is not None:
        os.environ["TZ"] = prev
    else:
        os.environ.pop("TZ", None)
    try:
        import time
        time.tzset()
    except Exception:
        pass
    return now


def log(agent, action, outcome, detail=""):
    os.makedirs(os.path.dirname(GUARD_LOG), exist_ok=True)
    line = f"{_tz_now().isoformat(timespec='seconds')}\t{agent}\tttl_sweep\t{action}\t{outcome}"
    if detail:
        line += f"\t{detail}"
    with open(GUARD_LOG, "a") as fh:
        fh.write(line + "\n")


def agent_id_for(soul_path):
    """Derive an agent id from a workspace SOUL.md path (workspace/<name>/SOUL.md)."""
    parts = os.path.normpath(soul_path).split(os.sep)
    try:
        i = parts.index("workspace")
        return parts[i + 1]
    except (ValueError, IndexError):
        return os.path.basename(os.path.dirname(soul_path))


def reearned_after(slug, promoted_date, promo_log=PROMO_LOG):
    """Return the latest re-earn date strictly after promoted_date for slug, or None."""
    if not slug or not os.path.exists(promo_log):
        return None
    latest = None
    with open(promo_log) as fh:
        for raw in fh:
            m = REEARN_RE.match(raw.rstrip("\n"))
            if not m or m.group("slug") != slug:
                continue
            try:
                ts = datetime.datetime.fromisoformat(m.group("ts")).date()
            except ValueError:
                continue
            if ts > promoted_date and (latest is None or ts > latest):
                latest = ts
    return latest


def parse_blocks(lines):
    """Yield (stamp_line_idx, stamp_match, body_start, body_end) for each
    auto-promotion stamp. body runs until the next stamp / PROTECTED marker / EOF.
    Stamps inside a PROTECTED span are ignored (protected, never swept)."""
    n = len(lines)
    depth = 0
    stamps = []
    for i, ln in enumerate(lines):
        if OPEN_RE.match(ln):
            depth += 1
            continue
        if CLOSE_RE.match(ln):
            depth = max(0, depth - 1)
            continue
        if depth > 0:
            continue
        m = STAMP_RE.search(ln)
        if m:
            stamps.append((i, m))
    blocks = []
    for k, (idx, m) in enumerate(stamps):
        body_start = idx + 1
        # body ends at next stamp line, or next PROTECTED open, or EOF
        body_end = n
        for j in range(body_start, n):
            if STAMP_RE.search(lines[j]) or OPEN_RE.match(lines[j]):
                body_end = j
                break
        blocks.append((idx, m, body_start, body_end))
    return blocks


def sweep_file(soul_path, now, promo_log=PROMO_LOG, archive_dir=ARCHIVE_DIR,
               dry_run=False):
    """Sweep one SOUL.md. Returns list of (action, slug) for expiries/re-earns."""
    with open(soul_path) as fh:
        content = fh.read()
    lines = content.splitlines()
    blocks = parse_blocks(lines)
    if not blocks:
        return []

    agent = agent_id_for(soul_path)
    events = []
    # Process from bottom to top so line indices stay valid while we splice.
    drop_ranges = []   # (start_idx_inclusive, end_idx_exclusive) to remove
    replace_stamp = {} # idx -> new stamp line
    for idx, m, body_start, body_end in blocks:
        promoted = datetime.date.fromisoformat(m.group("date"))
        ttl = int(m.group("ttl"))
        slug = m.group("slug") or "rule"
        expiry = promoted + datetime.timedelta(days=ttl)
        if now.date() < expiry:
            continue  # still live
        reearn = reearned_after(slug, promoted, promo_log)
        if reearn is not None:
            # refresh the stamp date to the re-earn date; TTL clock restarts.
            new_stamp = STAMP_RE.sub(
                f"<!-- promoted: {reearn.isoformat()} ttl: {ttl}d slug: {slug} -->",
                lines[idx], count=1)
            replace_stamp[idx] = new_stamp
            events.append(("reearned", slug))
        else:
            drop_ranges.append((idx, body_end, slug, promoted, ttl))
            events.append(("expired", slug))

    if dry_run or not events:
        return events

    # Archive dropped blocks, then rebuild the file without them.
    for (start, end, slug, promoted, ttl) in drop_ranges:
        block_text = "\n".join(lines[start:end]).rstrip() + "\n"
        adir = os.path.join(archive_dir, agent)
        os.makedirs(adir, exist_ok=True)
        fname = f"{now.date().isoformat()}-{slug}.md"
        apath = os.path.join(adir, fname)
        header = (
            f"<!-- archived by ttl_sweep on {now.date().isoformat()} "
            f"from {os.path.relpath(soul_path, OS_ROOT)} — "
            f"promoted {promoted.isoformat()} ttl {ttl}d; "
            f"restore by moving this block back -->\n"
        )
        with open(apath, "w") as fh:
            fh.write(header + block_text)
        log(agent, "expire", "archived",
            f"slug={slug}\tarchive={os.path.relpath(apath, OS_ROOT)}")

    # Build kept-lines set.
    drop_line_set = set()
    for (start, end, *_rest) in drop_ranges:
        drop_line_set.update(range(start, end))
    new_lines = []
    for i, ln in enumerate(lines):
        if i in drop_line_set:
            continue
        new_lines.append(replace_stamp.get(i, ln))
    new_content = "\n".join(new_lines)
    if content.endswith("\n") and not new_content.endswith("\n"):
        new_content += "\n"
    with open(soul_path, "w") as fh:
        fh.write(new_content)

    for idx in replace_stamp:
        # find its slug for the log
        pass
    for ev, slug in events:
        if ev == "reearned":
            log(agent, "reearn", "refreshed", f"slug={slug}")
    return events


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--now", help="override date YYYY-MM-DD (testing)")
    ap.add_argument("--soul", action="append", help="specific SOUL.md (repeatable)")
    ap.add_argument("--promo-log", default=PROMO_LOG)
    ap.add_argument("--archive-dir", default=ARCHIVE_DIR)
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args(argv)

    if args.now:
        try:
            now = datetime.datetime.fromisoformat(args.now)
        except ValueError:
            print(f"error: bad --now: {args.now}", file=sys.stderr)
            return 1
    else:
        now = _tz_now()

    souls = args.soul or sorted(
        glob.glob(os.path.join(OS_ROOT, "workspace", "*", "SOUL.md")))
    total_expired = total_reearned = 0
    try:
        for soul in souls:
            events = sweep_file(soul, now, args.promo_log, args.archive_dir,
                                args.dry_run)
            for ev, _slug in events:
                if ev == "expired":
                    total_expired += 1
                elif ev == "reearned":
                    total_reearned += 1
    except OSError as e:
        log(GUARD_AGENT, "sweep", "error", str(e))
        print(f"error: {e}", file=sys.stderr)
        return 1

    log(GUARD_AGENT, "sweep", "complete",
        f"expired={total_expired}\treearned={total_reearned}\tfiles={len(souls)}")
    print(f"swept {len(souls)} files: {total_expired} expired, "
          f"{total_reearned} re-earned")
    return 0


if __name__ == "__main__":
    sys.exit(main())
