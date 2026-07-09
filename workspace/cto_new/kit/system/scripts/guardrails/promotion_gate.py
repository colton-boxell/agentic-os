from pathlib import Path
#!/usr/bin/env python3
"""promotion_gate.py — guardrail: rate-limit + size-cap auto-promotions.

An "auto-promotion" is a self-scoped rule moving from an agent's LEARNINGS into
its SOUL.md (or a promoted-rules file). Tier-1 self-improvement (spec §6) is
autonomous only inside deterministic guardrails:

  * max ONE auto-promotion per agent per 7 days
  * diff size cap: <= 15 changed lines per promotion
  * every promoted rule is stamped:  promoted: <YYYY-MM-DD> ttl: 30d

This script is the gate. Given an agent id and a proposed promotion (a rule
body, plus the changed-line count), it either APPROVES and appends a stamped
ledger entry, or REJECTS (non-zero) and logs the reason. Deterministic; no LLM.

The promotion ledger lives at:
    memory/archive/../  -> no; ledger stays with the agent's memory:
    system/logs/promotions.log    (append-only structured event log)
and the authoritative per-agent last-promotion record is derived from that log
so the gate is idempotent and needs no separate state file.

Usage:
    promotion_gate.py --agent AGENT_ID --lines N \\
        [--rule-file RULE.md | --rule "text"] [--now YYYY-MM-DD] [--apply-to SOUL.md]

Exit codes:
    0  approved (stamp printed to stdout; appended to --apply-to if given)
    2  rejected by rate limit or size cap
    1  usage / IO error
"""
import argparse
import datetime
import os
import re
import sys

OS_ROOT = os.environ.get("OS_ROOT", str(Path(__file__).parent.parent.parent))
GUARD_LOG = os.path.join(OS_ROOT, "system", "logs", "guardrails.log")
PROMO_LOG = os.path.join(OS_ROOT, "system", "logs", "promotions.log")

MAX_LINES = 15
RATE_DAYS = 7
TTL_DAYS = 30
GUARD_AGENT = "eng.platform"

# A promotion event line in PROMO_LOG:
#   <iso_ts>\t<agent_id>\tpromotion\tapproved\tslug=<slug>\tlines=<n>\tttl=30d
PROMO_RE = re.compile(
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


def log(path, agent, action, outcome, detail=""):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    line = f"{_tz_now().isoformat(timespec='seconds')}\t{agent}\tpromotion\t{action}\t{outcome}"
    if detail:
        line += f"\t{detail}"
    with open(path, "a") as fh:
        fh.write(line + "\n")


def slugify(text, maxlen=48):
    s = re.sub(r"[^a-z0-9]+", "-", text.strip().lower()).strip("-")
    return (s[:maxlen] or "rule").rstrip("-")


def last_promotion_date(agent, promo_log=PROMO_LOG):
    """Return the datetime of the agent's most recent approved promotion, or None."""
    if not os.path.exists(promo_log):
        return None
    latest = None
    with open(promo_log) as fh:
        for raw in fh:
            m = PROMO_RE.match(raw.rstrip("\n"))
            if not m or m.group("agent") != agent:
                continue
            try:
                ts = datetime.datetime.fromisoformat(m.group("ts"))
            except ValueError:
                continue
            if latest is None or ts > latest:
                latest = ts
    return latest


def check(agent, lines, now, promo_log=PROMO_LOG):
    """Return (ok, reason)."""
    if lines > MAX_LINES:
        return False, f"diff cap exceeded: {lines} > {MAX_LINES} changed lines"
    last = last_promotion_date(agent, promo_log)
    if last is not None:
        delta = (now.date() - last.date()).days
        if delta < RATE_DAYS:
            return False, (
                f"rate limit: last promotion {delta}d ago (< {RATE_DAYS}d)"
            )
    return True, "within rate limit and size cap"


def stamp_line(now):
    return f"promoted: {now.date().isoformat()} ttl: {TTL_DAYS}d"


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--agent", required=True)
    ap.add_argument("--lines", type=int, required=True)
    ap.add_argument("--rule-file")
    ap.add_argument("--rule")
    ap.add_argument("--now", help="override date YYYY-MM-DD (testing)")
    ap.add_argument("--apply-to", help="SOUL.md/promoted-rules file to append to")
    ap.add_argument("--promo-log", default=PROMO_LOG)
    ap.add_argument("--guard-log", default=GUARD_LOG)
    args = ap.parse_args(argv)

    if args.now:
        try:
            now = datetime.datetime.fromisoformat(args.now)
        except ValueError:
            print(f"error: bad --now: {args.now}", file=sys.stderr)
            return 1
    else:
        now = _tz_now()

    rule_text = ""
    if args.rule_file:
        try:
            with open(args.rule_file) as fh:
                rule_text = fh.read()
        except OSError as e:
            log(args.guard_log, args.agent, "read", "error", str(e))
            print(f"error: {e}", file=sys.stderr)
            return 1
    elif args.rule:
        rule_text = args.rule
    slug = slugify(rule_text.splitlines()[0] if rule_text.strip() else args.agent)

    ok, reason = check(args.agent, args.lines, now, args.promo_log)
    if not ok:
        log(args.promo_log, args.agent, "rejected", "blocked",
            f"slug={slug}\tlines={args.lines}\treason={reason}")
        log(args.guard_log, args.agent, "rejected", "blocked", reason)
        print(f"REJECTED: {reason}", file=sys.stderr)
        return 2

    stamp = stamp_line(now)
    if args.apply_to and rule_text.strip():
        try:
            with open(args.apply_to, "a") as fh:
                fh.write(f"\n<!-- {stamp} slug: {slug} -->\n{rule_text.rstrip()}\n")
        except OSError as e:
            log(args.guard_log, args.agent, "apply", "error", str(e))
            print(f"error: {e}", file=sys.stderr)
            return 1

    log(args.promo_log, args.agent, "approved", "promoted",
        f"slug={slug}\tlines={args.lines}\tttl={TTL_DAYS}d")
    log(args.guard_log, args.agent, "approved", "promoted", f"slug={slug} {stamp}")
    print(stamp)
    print(f"slug: {slug}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
