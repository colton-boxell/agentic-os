#!/usr/bin/env python3
"""
Per-stream revenue/cost ledger — the number the portfolio allocator
(docs/TODO.md monthly re-derive, Vera) needs to rank streams on actual dollars
instead of narrative. See GOALS.md done-when block.

Two append-only CSVs in the OS finance data domain (not the workspace project,
since other streams' agents write here too):
  data/finance/revenue_ledger.csv  date,stream,source,amount_cad,status,allocation,note
  data/finance/cost_ledger.csv     date,stream,vendor,amount_cad,note

Wage/career income is deliberately excluded — this ledger covers only the
streams GOAL.md is trying to grow. amount_cad is always positive; sign is
implied by which file the row is in. The "platform" stream is pure overhead
(VPS, domains, API subscriptions) not attributable to a single revenue
stream — it carries costs only, so it always nets negative and the ledger
total is the platform's true profit net of what it costs to run.

Usage:
  ledger.py record-revenue --stream products --amount 10 --source payhip [--status received|expected] [--allocation retained|reinvest] [--date YYYY-MM-DD] [--note ...]
  ledger.py record-cost    --stream gym_management --amount 0 --vendor firecrawl [--date YYYY-MM-DD] [--note ...]
  ledger.py report [--json]
"""
import argparse
import csv
import json
import math
import os
import sys
from datetime import datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

OS_ROOT = Path(__file__).resolve().parents[3]
FINANCE_DIR = Path(os.environ.get("AOS_FINANCE_DIR", OS_ROOT / "data" / "finance"))
REVENUE_FILE = FINANCE_DIR / "revenue_ledger.csv"
COST_FILE = FINANCE_DIR / "cost_ledger.csv"
REPORT_MD = FINANCE_DIR / "streams_pnl.md"
REPORT_JSON = FINANCE_DIR / "streams_pnl.json"
# Referenced by other consumers as a fixed contract (sales/agents/scout/invoke.sh
# reads column 2 for its stream list, cto_new's SOUL.md/GOALS.md, docs/TODO.md's
# schema spec) but never actually written anywhere until Session 11 — this is
# that file, derived from the same revenue/cost ledgers as streams_pnl.*, not a
# separately hand-maintained one.
STREAM_LEDGER_FILE = FINANCE_DIR / "stream_ledger.csv"
STREAM_LEDGER_HEADER = ["month", "stream", "revenue", "cost_estimate", "notes"]

TZ = ZoneInfo("America/Edmonton")

# Fixed stream taxonomy — mirrors GOAL.md's stream table. Free-text streams
# would fragment the ledger silently and the rollup would quietly
# under-report, so this is a hard validation boundary, not a suggestion.
STREAMS = ["website_leads", "gym_management", "chinook_brief", "products", "platform", "other"]

# Destination for received business income. Same hard-validation-boundary
# reasoning as STREAMS — a free-text field would fragment silently.
# "retained" is the default: income sits undecided until deliberately
# allocated, it doesn't get invented a destination at record time.
ALLOCATIONS = ["retained", "reinvest"]

REVENUE_HEADER = ["date", "stream", "source", "amount_cad", "status", "allocation", "note"]
COST_HEADER = ["date", "stream", "vendor", "amount_cad", "note"]
STATUSES = ["expected", "received"]


class LedgerError(ValueError):
    pass


def _today() -> str:
    return datetime.now(TZ).date().isoformat()


def _validate_stream(stream: str) -> str:
    if stream not in STREAMS:
        raise LedgerError(f"unknown stream '{stream}' — valid: {', '.join(STREAMS)}")
    return stream


def _validate_allocation(allocation: str) -> str:
    if allocation not in ALLOCATIONS:
        raise LedgerError(f"unknown allocation '{allocation}' — valid: {', '.join(ALLOCATIONS)}")
    return allocation


def _validate_amount(amount) -> str:
    try:
        val = float(amount)
    except (TypeError, ValueError):
        raise LedgerError(f"amount_cad must be numeric, got {amount!r}")
    if not math.isfinite(val) or val <= 0:
        raise LedgerError(f"amount_cad must be positive, got {val}")
    return f"{val:.2f}"


def _validate_date(date_str) -> str:
    date_str = date_str or _today()
    try:
        datetime.strptime(date_str, "%Y-%m-%d")
    except ValueError:
        raise LedgerError(f"date must be YYYY-MM-DD, got {date_str!r}")
    return date_str


def _append_row(path: Path, header: list, row: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    is_new = not path.exists()
    # ponytail: plain append, no with_lock — single-writer volume today
    # (a handful of rows/week). Add system.scripts.lib.common with_lock if
    # concurrent agent writers ever become real.
    with path.open("a", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=header)
        if is_new:
            writer.writeheader()
        writer.writerow(row)


def record_revenue(stream, amount, source, status="received", allocation="retained",
                    date=None, note=""):
    stream = _validate_stream(stream)
    amount = _validate_amount(amount)
    date = _validate_date(date)
    allocation = _validate_allocation(allocation)
    if status not in STATUSES:
        raise LedgerError(f"status must be one of {STATUSES}, got {status!r}")
    row = {"date": date, "stream": stream, "source": source,
           "amount_cad": amount, "status": status, "allocation": allocation, "note": note}
    _append_row(REVENUE_FILE, REVENUE_HEADER, row)
    return row


def record_cost(stream, amount, vendor, date=None, note=""):
    stream = _validate_stream(stream)
    amount = _validate_amount(amount)
    date = _validate_date(date)
    row = {"date": date, "stream": stream, "vendor": vendor,
           "amount_cad": amount, "note": note}
    _append_row(COST_FILE, COST_HEADER, row)
    return row


def _read_csv(path: Path) -> list:
    if not path.exists():
        return []
    with path.open(newline="") as f:
        return list(csv.DictReader(f))


def _sum_window(rows, amount_key, date_key, start, end, extra_filter=None):
    total = 0.0
    for r in rows:
        d = datetime.strptime(r[date_key], "%Y-%m-%d").date()
        if start <= d <= end and (extra_filter is None or extra_filter(r)):
            total += float(r[amount_key])
    return total


def build_report():
    revenue_rows = _read_csv(REVENUE_FILE)
    cost_rows = _read_csv(COST_FILE)
    today = datetime.now(TZ).date()
    windows = {
        "30d": (today - timedelta(days=30), today),
        "ytd": (today.replace(month=1, day=1), today),
        "lifetime": (datetime(1970, 1, 1).date(), today),
    }

    streams_out = {}
    for stream in STREAMS:
        received = lambda r, stream=stream: r["stream"] == stream and r["status"] == "received"
        expected = lambda r, stream=stream: r["stream"] == stream and r["status"] == "expected"
        cost_f = lambda r, stream=stream: r["stream"] == stream

        entry = {}
        for label, (start, end) in windows.items():
            rev = _sum_window(revenue_rows, "amount_cad", "date", start, end, received)
            exp = _sum_window(revenue_rows, "amount_cad", "date", start, end, expected)
            cost = _sum_window(cost_rows, "amount_cad", "date", start, end, cost_f)
            entry[label] = {
                "revenue": round(rev, 2),
                "expected": round(exp, 2),
                "cost": round(cost, 2),
                "net": round(rev - cost, 2),
            }
        streams_out[stream] = entry

    totals = {
        label: {
            key: round(sum(streams_out[s][label][key] for s in STREAMS), 2)
            for key in ("revenue", "expected", "cost", "net")
        }
        for label in windows
    }

    return {
        "generated": datetime.now(TZ).isoformat(),
        "streams": streams_out,
        "total": totals,
    }


def write_stream_ledger() -> None:
    """Upserts this calendar month's row per stream into stream_ledger.csv.
    Full rewrite of the current month's rows each run (like streams_pnl.*),
    not append-only like revenue/cost ledgers — any other months' rows are
    left untouched, so this safely accumulates one snapshot per month over
    time as report_cmd() runs on its weekly cron."""
    revenue_rows = _read_csv(REVENUE_FILE)
    cost_rows = _read_csv(COST_FILE)
    today = datetime.now(TZ).date()
    month_start, month_label = today.replace(day=1), today.strftime("%Y-%m")

    new_rows = []
    for stream in STREAMS:
        received = lambda r, stream=stream: r["stream"] == stream and r["status"] == "received"
        cost_f = lambda r, stream=stream: r["stream"] == stream
        rev = _sum_window(revenue_rows, "amount_cad", "date", month_start, today, received)
        cost = _sum_window(cost_rows, "amount_cad", "date", month_start, today, cost_f)
        new_rows.append({"month": month_label, "stream": stream,
                         "revenue": f"{rev:.2f}", "cost_estimate": f"{cost:.2f}", "notes": ""})

    existing = [r for r in _read_csv(STREAM_LEDGER_FILE) if r.get("month") != month_label]
    all_rows = sorted(existing + new_rows, key=lambda r: (r["month"], r["stream"]))

    FINANCE_DIR.mkdir(parents=True, exist_ok=True)
    with STREAM_LEDGER_FILE.open("w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=STREAM_LEDGER_HEADER)
        writer.writeheader()
        writer.writerows(all_rows)


def render_markdown(report) -> str:
    lines = [
        "# Per-stream revenue / cost ledger",
        f"*Generated: {report['generated']}*",
        "",
        "Wage/career income excluded by design — see GOAL.md; this tracks only",
        "the digital/business streams the portfolio is trying to grow.",
        "",
        "| Stream | 30d net | YTD net | Lifetime net | Lifetime revenue | Lifetime expected | Lifetime cost |",
        "|---|---|---|---|---|---|---|",
    ]
    for stream in STREAMS:
        s = report["streams"][stream]
        lines.append(
            f"| {stream} | ${s['30d']['net']:,.2f} | ${s['ytd']['net']:,.2f} "
            f"| ${s['lifetime']['net']:,.2f} | ${s['lifetime']['revenue']:,.2f} "
            f"| ${s['lifetime']['expected']:,.2f} | ${s['lifetime']['cost']:,.2f} |"
        )
    t = report["total"]
    lines.append(
        f"| **total** | **${t['30d']['net']:,.2f}** | **${t['ytd']['net']:,.2f}** "
        f"| **${t['lifetime']['net']:,.2f}** | **${t['lifetime']['revenue']:,.2f}** "
        f"| **${t['lifetime']['expected']:,.2f}** | **${t['lifetime']['cost']:,.2f}** |"
    )
    lines.append("")
    return "\n".join(lines)


def report_cmd(as_json: bool):
    report = build_report()
    FINANCE_DIR.mkdir(parents=True, exist_ok=True)
    REPORT_JSON.write_text(json.dumps(report, indent=2) + "\n")
    REPORT_MD.write_text(render_markdown(report))
    write_stream_ledger()
    if as_json:
        print(json.dumps(report, indent=2))
    else:
        print(render_markdown(report))


def main():
    p = argparse.ArgumentParser(description=__doc__)
    sub = p.add_subparsers(dest="cmd", required=True)

    rev = sub.add_parser("record-revenue")
    rev.add_argument("--stream", required=True)
    rev.add_argument("--amount", required=True)
    rev.add_argument("--source", required=True)
    rev.add_argument("--status", default="received", choices=STATUSES)
    rev.add_argument("--allocation", default="retained", choices=ALLOCATIONS)
    rev.add_argument("--date")
    rev.add_argument("--note", default="")

    cost = sub.add_parser("record-cost")
    cost.add_argument("--stream", required=True)
    cost.add_argument("--amount", required=True)
    cost.add_argument("--vendor", required=True)
    cost.add_argument("--date")
    cost.add_argument("--note", default="")

    rep = sub.add_parser("report")
    rep.add_argument("--json", action="store_true")

    args = p.parse_args()
    try:
        if args.cmd == "record-revenue":
            row = record_revenue(args.stream, args.amount, args.source,
                                  args.status, args.allocation, args.date, args.note)
            print(f"recorded: {row}")
        elif args.cmd == "record-cost":
            row = record_cost(args.stream, args.amount, args.vendor,
                               args.date, args.note)
            print(f"recorded: {row}")
        elif args.cmd == "report":
            report_cmd(args.json)
    except LedgerError as e:
        print(f"ERROR: {e}", file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    main()
