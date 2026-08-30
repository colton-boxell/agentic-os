#!/usr/bin/env python3
"""
Self-check for ledger.py. Run: python3 test_ledger.py
Uses a tmp dir (AOS_FINANCE_DIR) so it never touches the real ledgers.
"""
import importlib
import os
import shutil
import sys
import tempfile
from datetime import datetime
from pathlib import Path

tmp = Path(tempfile.mkdtemp(prefix="ledger_test_"))
os.environ["AOS_FINANCE_DIR"] = str(tmp)

sys.path.insert(0, str(Path(__file__).parent))
import ledger  # noqa: E402
importlib.reload(ledger)  # pick up AOS_FINANCE_DIR set above


def run():
    # round-trip: one revenue row (received), one expected, one cost row
    ledger.record_revenue("products", 10, "payhip", status="received",
                           date="2026-08-01", note="sale")
    ledger.record_revenue("website_leads", 500, "acme co", status="expected",
                           date="2026-08-02", note="invoiced, unpaid")
    ledger.record_cost("products", 2.50, "payhip_fee", date="2026-08-01")

    # old-dated row: outside the 30d window relative to "today" but should
    # still land in ytd/lifetime — use a date safely in the past year.
    ledger.record_revenue("gym_management", 1, "design_partner", status="received",
                           date="2020-01-01", note="ancient")

    report = ledger.build_report()

    products = report["streams"]["products"]
    assert products["lifetime"]["revenue"] == 10.0, products
    assert products["lifetime"]["cost"] == 2.5, products
    assert products["lifetime"]["net"] == 7.5, products

    website_leads = report["streams"]["website_leads"]
    assert website_leads["lifetime"]["revenue"] == 0.0, website_leads  # expected excluded from net
    assert website_leads["lifetime"]["expected"] == 500.0, website_leads
    assert website_leads["lifetime"]["net"] == 0.0, website_leads

    gym_management = report["streams"]["gym_management"]
    assert gym_management["lifetime"]["revenue"] == 1.0, gym_management
    assert gym_management["30d"]["revenue"] == 0.0, "old row must not count in 30d window"

    # empty stream renders at $0, not an error
    other = report["streams"]["other"]
    assert other["lifetime"]["net"] == 0.0, other

    # chinook_brief: its own stream now (split out of products), not the
    # generic products umbrella — record_revenue/record_cost must accept it
    ledger.record_revenue("chinook_brief", 10, "gumroad", status="received",
                           date="2026-08-06", note="brief sale")
    ledger.record_cost("chinook_brief", 1, "claude_api", date="2026-08-06")
    report = ledger.build_report()
    chinook_brief = report["streams"]["chinook_brief"]
    assert chinook_brief["lifetime"]["revenue"] == 10.0, chinook_brief
    assert chinook_brief["lifetime"]["cost"] == 1.0, chinook_brief
    assert chinook_brief["lifetime"]["net"] == 9.0, chinook_brief

    # platform stream: cost-only overhead (VPS/domains/APIs), no matching
    # revenue — should net negative and still roll into the total.
    ledger.record_cost("platform", 15, "hostinger", date="2026-08-03", note="VPS")
    report = ledger.build_report()
    platform = report["streams"]["platform"]
    assert platform["lifetime"]["revenue"] == 0.0, platform
    assert platform["lifetime"]["cost"] == 15.0, platform
    assert platform["lifetime"]["net"] == -15.0, platform

    # total row sums correctly (products 7.5 net + gym_management 1.0 ancient revenue
    # + chinook_brief 9.0 net - platform 15.0 overhead)
    assert report["total"]["lifetime"]["net"] == 2.5, report["total"]

    # markdown renders without raising and mentions every stream
    md = ledger.render_markdown(report)
    for s in ledger.STREAMS:
        assert s in md

    # validation: bad stream, bad amount, bad date, bad allocation all reject
    # and append nothing
    before = len(ledger._read_csv(ledger.REVENUE_FILE))
    for kwargs in (
        dict(stream="not_a_stream", amount=1, source="x"),
        dict(stream="products", amount=-5, source="x"),
        dict(stream="products", amount="nan", source="x"),
        dict(stream="products", amount=1, source="x", date="not-a-date"),
        dict(stream="products", amount=1, source="x", allocation="crypto"),
    ):
        try:
            ledger.record_revenue(**kwargs)
            raise AssertionError(f"expected LedgerError for {kwargs}")
        except ledger.LedgerError:
            pass
    after = len(ledger._read_csv(ledger.REVENUE_FILE))
    assert before == after, "rejected rows must not be appended"

    # allocation: defaults to "retained" when not specified, round-trips when given
    row = ledger.record_revenue("products", 5, "payhip", date="2026-08-04")
    assert row["allocation"] == "retained", row
    row = ledger.record_revenue("products", 5, "payhip", date="2026-08-05",
                                 allocation="reinvest")
    assert row["allocation"] == "reinvest", row
    rows = ledger._read_csv(ledger.REVENUE_FILE)
    assert any(r["allocation"] == "reinvest" for r in rows)

    # Session 11: stream_ledger.csv — one row per stream for the current
    # month, schema fixed by docs/TODO.md and other consumers (sales/scout
    # invoke.sh reads column 2). All the dates recorded above are in the
    # current test month, so they must show up here too.
    ledger.write_stream_ledger()
    this_month = datetime.now(ledger.TZ).strftime("%Y-%m")
    ledger_rows = ledger._read_csv(ledger.STREAM_LEDGER_FILE)
    assert {r["stream"] for r in ledger_rows} == set(ledger.STREAMS)
    assert all(r["month"] == this_month for r in ledger_rows)
    products_row = next(r for r in ledger_rows if r["stream"] == "products")
    assert float(products_row["revenue"]) == 20.0, products_row  # 10 + 5 + 5 received this month
    assert float(products_row["cost_estimate"]) == 2.5, products_row

    # rerun is an upsert, not a duplicate append
    ledger.write_stream_ledger()
    assert len(ledger._read_csv(ledger.STREAM_LEDGER_FILE)) == len(ledger.STREAMS)

    print("OK — all ledger self-checks passed")


try:
    run()
finally:
    shutil.rmtree(tmp, ignore_errors=True)
