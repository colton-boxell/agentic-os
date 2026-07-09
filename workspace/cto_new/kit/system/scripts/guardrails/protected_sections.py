from pathlib import Path
#!/usr/bin/env python3
"""protected_sections.py — guardrail: reject edits to protected SOUL.md spans.

A protected span is the text between a matched pair of marker comments:

    <!-- PROTECTED -->
    ... boundaries / authority / capital rules ...
    <!-- /PROTECTED -->

The boundaries/authority/capital sections of every SOUL.md are wrapped in these
markers. This script compares an OLD and NEW version of a SOUL.md (or a unified
diff) and exits non-zero + emits a structured log line if the byte content of
any protected span changed, or if markers were added/removed/reordered.

Pure line/regex logic — no LLM. Deterministic. Idempotent (read-only except log).

Usage:
    protected_sections.py --old OLD.md --new NEW.md [--agent AGENT_ID]
    protected_sections.py --diff CHANGES.diff [--agent AGENT_ID]

Exit codes:
    0  no protected span changed
    2  a protected span changed, or markers were tampered with
    1  usage / IO error
"""
import argparse
import datetime
import os
import re
import sys

OS_ROOT = os.environ.get("OS_ROOT", str(Path(__file__).parent.parent.parent))
LOG_PATH = os.path.join(OS_ROOT, "system", "logs", "guardrails.log")
AGENT_ID = "eng.platform"  # guardrail suite owner (spec Engineering division)

OPEN_MARK = "<!-- PROTECTED -->"
CLOSE_MARK = "<!-- /PROTECTED -->"
# Tolerate leading/trailing whitespace on the marker line.
OPEN_RE = re.compile(r"^\s*<!--\s*PROTECTED\s*-->\s*$")
CLOSE_RE = re.compile(r"^\s*<!--\s*/PROTECTED\s*-->\s*$")


def _now():
    tz = os.environ.get("TZ")
    os.environ["TZ"] = "America/Edmonton"
    try:
        import time
        time.tzset()
    except Exception:
        pass
    stamp = datetime.datetime.now().isoformat(timespec="seconds")
    if tz is not None:
        os.environ["TZ"] = tz
    else:
        os.environ.pop("TZ", None)
    try:
        import time
        time.tzset()
    except Exception:
        pass
    return stamp


def log(action, outcome, agent=AGENT_ID, detail=""):
    os.makedirs(os.path.dirname(LOG_PATH), exist_ok=True)
    line = f"{_now()}\t{agent}\tprotected_sections\t{action}\t{outcome}"
    if detail:
        line += f"\t{detail}"
    with open(LOG_PATH, "a") as fh:
        fh.write(line + "\n")


def extract_protected_spans(text):
    """Return the list of protected spans as normalized text blocks.

    Raises ValueError on malformed marker structure (unbalanced / nested).
    """
    lines = text.splitlines()
    spans = []
    current = None
    for i, ln in enumerate(lines):
        if OPEN_RE.match(ln):
            if current is not None:
                raise ValueError(f"nested PROTECTED open at line {i + 1}")
            current = []
        elif CLOSE_RE.match(ln):
            if current is None:
                raise ValueError(f"PROTECTED close without open at line {i + 1}")
            spans.append("\n".join(current))
            current = None
        elif current is not None:
            current.append(ln)
    if current is not None:
        raise ValueError("unclosed PROTECTED open marker")
    return spans


def _read(path):
    with open(path, "r") as fh:
        return fh.read()


def check_pair(old_text, new_text, agent=AGENT_ID, source=""):
    """Return (ok, reason). ok=False means a protected span changed/tampered."""
    try:
        old_spans = extract_protected_spans(old_text)
    except ValueError as e:
        return False, f"malformed markers in OLD: {e}"
    try:
        new_spans = extract_protected_spans(new_text)
    except ValueError as e:
        return False, f"malformed markers in NEW: {e}"

    if len(old_spans) != len(new_spans):
        return False, (
            f"protected span count changed {len(old_spans)} -> {len(new_spans)}"
        )
    for idx, (o, n) in enumerate(zip(old_spans, new_spans)):
        if o != n:
            return False, f"protected span #{idx + 1} content changed"
    return True, "protected spans unchanged"


# ---------------------------------------------------------------------------
# Unified-diff mode: reconstruct old/new hunks touching protected markers.
# We reject if any changed (+/-) line falls inside a protected span in either
# the old or new reconstruction. Simpler + safe: if the diff touches a line
# between markers, reject.
# ---------------------------------------------------------------------------
def check_diff(diff_text, agent=AGENT_ID):
    """Scan a unified diff; reject if any hunk changes a line inside a
    protected span. Tracks marker depth across context/added/removed lines."""
    depth_old = 0
    depth_new = 0
    touched = False
    for raw in diff_text.splitlines():
        if raw.startswith("+++") or raw.startswith("---") or raw.startswith("@@") \
                or raw.startswith("diff ") or raw.startswith("index "):
            continue
        if not raw:
            continue
        tag, body = raw[0], raw[1:]
        is_open = OPEN_RE.match(body)
        is_close = CLOSE_RE.match(body)
        if tag == " ":  # context — present in both sides
            if is_open:
                depth_old += 1
                depth_new += 1
            elif is_close:
                depth_old = max(0, depth_old - 1)
                depth_new = max(0, depth_new - 1)
        elif tag == "-":  # removed from old
            if depth_old > 0 or is_open or is_close:
                touched = True
            if is_open:
                depth_old += 1
            elif is_close:
                depth_old = max(0, depth_old - 1)
        elif tag == "+":  # added to new
            if depth_new > 0 or is_open or is_close:
                touched = True
            if is_open:
                depth_new += 1
            elif is_close:
                depth_new = max(0, depth_new - 1)
    if touched:
        return False, "diff modifies a line inside a protected span"
    return True, "diff leaves protected spans untouched"


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--old")
    ap.add_argument("--new")
    ap.add_argument("--diff")
    ap.add_argument("--agent", default=AGENT_ID)
    args = ap.parse_args(argv)

    if args.diff:
        try:
            diff_text = _read(args.diff)
        except OSError as e:
            log("read", "error", args.agent, str(e))
            print(f"error: {e}", file=sys.stderr)
            return 1
        ok, reason = check_diff(diff_text, args.agent)
        source = args.diff
    elif args.old and args.new:
        try:
            old_text = _read(args.old)
            new_text = _read(args.new)
        except OSError as e:
            log("read", "error", args.agent, str(e))
            print(f"error: {e}", file=sys.stderr)
            return 1
        ok, reason = check_pair(old_text, new_text, args.agent, args.new)
        source = args.new
    else:
        ap.error("provide either --diff FILE or both --old and --new")
        return 1

    if ok:
        log("check", "pass", args.agent, f"{source}: {reason}")
        print(f"OK: {reason}")
        return 0
    else:
        log("check", "rejected", args.agent, f"{source}: {reason}")
        print(f"REJECTED: {reason}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
