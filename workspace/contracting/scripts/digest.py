#!/usr/bin/env python3
"""digest.py — render the daily approval digest for Colton's Telegram.

Nothing external moves without an approval reply; unapproved scraped leads
simply expire (qualify.py). Approvals are applied by moving outreach drafts
from outreach/pending/ to outreach/approved/ — that move is the audit record.
"""
import argparse
import glob
import json
from datetime import datetime, timedelta
from pathlib import Path


def render_digest(leads: list[dict], pending_outreach: list[Path], now: datetime,
                  warnings: list[str] = ()) -> str:
    lines = [f"CONTRACTING DIGEST — {now:%a %b %d, %H:%M}"]
    # Only leads not already surfaced in a prior digest: qualify.py's expiry
    # window spans multiple daily runs, so an unexpired lead from yesterday's
    # file would otherwise get re-listed as "new" today.
    qualified = [l for l in leads if l.get("status") == "qualified" and not l.get("notified")]
    if qualified:
        lines.append(f"\nNew qualified leads ({len(qualified)}):")
        for i, l in enumerate(qualified, 1):
            lines.append(f"{i}. [{l['score']}] {l['job_summary']} — {l['location_area']}, "
                         f"{l['urgency']} (expires {l['expiry'][:16]}) {l['source']}")
    if pending_outreach:
        lines.append(f"\nOutreach drafts awaiting approval ({len(pending_outreach)}):")
        for p in pending_outreach:
            lines.append(f"- {p.stem}")
    if warnings:
        lines.append("\nWARNINGS:")
        lines.extend(f"! {w}" for w in warnings)
    if len(lines) == 1:
        return ""
    lines.append("\nReply: 'approve <n>[,<n>]' / 'approve outreach <name>' / 'hold <n>' / 'edit <n>: ...'")
    return "\n".join(lines)


def signal_drought_warning(signals_dir: Path, now: datetime):
    """Spec source-health check: last 3 daily files all empty/missing -> flag drift."""
    for delta in range(3):
        f = signals_dir / f"signals_{now - timedelta(days=delta):%Y-%m-%d}.json"
        if f.exists() and json.loads(f.read_text()):
            return None
    return "no parseable signals for 3 consecutive days — scrape sources likely drifted"


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--leads-dir", required=True)
    ap.add_argument("--pending-dir", required=True)
    ap.add_argument("--signals-dir", required=True)
    ap.add_argument("--out-dir", required=True)
    args = ap.parse_args()
    now = datetime.now().astimezone()
    files = sorted(glob.glob(f"{args.leads_dir}/leads_*.json"))[-2:]  # today + yesterday
    by_file = {f: json.loads(Path(f).read_text()) for f in files}
    leads = [l for ls in by_file.values() for l in ls]
    pending = sorted(Path(args.pending_dir).glob("*.md"))
    warn = signal_drought_warning(Path(args.signals_dir), now)
    text = render_digest(leads, pending, now, warnings=[warn] if warn else [])
    if not text:
        print("EMPTY")
        raise SystemExit(0)
    shown = {l["id"] for l in leads if l.get("status") == "qualified" and not l.get("notified")}
    for f, ls in by_file.items():
        changed = False
        for l in ls:
            if l.get("id") in shown:
                l["notified"] = True
                changed = True
        if changed:
            Path(f).write_text(json.dumps(ls, indent=2))
    out = Path(args.out_dir) / f"digest_{now:%Y-%m-%d}.md"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(text)
    print(out)
