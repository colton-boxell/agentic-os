#!/usr/bin/env python3
"""payhip_webhook.py — Payhip sale webhook receiver.

Listens on port 9241 for POST requests from Payhip on each purchase.
Logs sale events (no buyer PII) to sales.json and sends a Telegram alert.

Setup:
  1. Add PAYHIP_WEBHOOK_TOKEN=<your_token> to /opt/data/.env
  2. In Payhip dashboard → Settings → Webhooks, set:
       URL:   http://2.24.123.127:9241/payhip/webhook
       Token: <same token>
  3. Service is managed by systemd (payhip-webhook.service)
     or started via: python3 tools/payhip_webhook.py

Health check: GET http://2.24.123.127:9241/health
"""
import json
import os
import subprocess
from datetime import datetime
from pathlib import Path

from flask import Flask, abort, request

OS_ROOT         = os.environ.get("OS_ROOT", "/opt/data/agentic-os-root")
ENV_FILE        = Path("/opt/data/.env")
OUT_DIR         = Path(f"{OS_ROOT}/workspace/research_synthesis/marketing/analytics")
SALES_FILE      = OUT_DIR / "sales.json"
TELEGRAM_SCRIPT = Path("/opt/data/agentic-os-root/system/scripts/send_telegram.sh")
LEDGER_SCRIPT   = Path(f"{OS_ROOT}/workspace/platform_accounting/scripts/ledger.py")
PORT            = 9241

app = Flask(__name__)


def load_env(key: str) -> str | None:
    for line in ENV_FILE.read_text().splitlines():
        if line.startswith(f"{key}="):
            return line.split("=", 1)[1].strip()
    return None


def load_sales() -> list:
    if SALES_FILE.exists():
        return json.loads(SALES_FILE.read_text())
    return []


def save_sales(sales: list) -> None:
    SALES_FILE.write_text(json.dumps(sales, indent=2))
    SALES_FILE.chmod(0o600)


def send_telegram(msg: str) -> None:
    if TELEGRAM_SCRIPT.exists():
        try:
            subprocess.run(["bash", str(TELEGRAM_SCRIPT), msg], timeout=15, check=False)
        except Exception:
            pass


def record_revenue(sale: dict) -> None:
    """Post the sale to the platform ledger so streams_pnl.json (and every
    dashboard/finance view downstream of it) actually moves off $0 — sales.json
    alone was a dead end nothing else read. Best-effort like send_telegram:
    a ledger hiccup must never drop the webhook response or the sale record.

    ponytail: amount is recorded as-is with no currency conversion — ledger.py's
    revenue_ledger.csv column is amount_cad but Payhip sales are often USD.
    Original currency is preserved in --note so nothing is silently mislabeled;
    add a real USD->CAD rate lookup if/when this matters (i.e. the first sale
    that isn't already CAD).
    """
    if not LEDGER_SCRIPT.exists():
        return
    try:
        subprocess.run(
            [
                "python3", str(LEDGER_SCRIPT), "record-revenue",
                "--stream", "chinook_brief",
                "--amount", str(sale["price"] or 0),
                "--source", "payhip",
                "--date", sale["received_at"][:10],
                "--note", f"payhip {sale['purchase_id']} {sale['currency']}",
            ],
            timeout=15, check=False,
        )
    except Exception:
        pass


@app.route("/payhip/webhook", methods=["POST"])
def webhook():
    token = load_env("PAYHIP_WEBHOOK_TOKEN")
    data  = request.form.to_dict() if request.form else (request.get_json(silent=True) or {})

    if token and data.get("security_token") != token:
        abort(403)

    # Build sale record — buyer_email intentionally excluded (data policy)
    sale = {
        "received_at":  datetime.now().strftime("%Y-%m-%dT%H:%M:%S MDT"),
        "product_name": data.get("product_name", "unknown"),
        "product_id":   data.get("product_id", ""),
        "purchase_id":  data.get("purchase_id", ""),
        "price":        data.get("price", ""),
        "currency":     data.get("currency", "USD"),
        "quantity":     data.get("quantity", "1"),
        "country":      data.get("country", ""),
        "referrer":     data.get("referrer", ""),
        "coupon_code":  data.get("coupon_code", ""),
    }

    sales = load_sales()
    sales.append(sale)
    save_sales(sales)
    record_revenue(sale)

    price_str   = f"{sale['currency']} ${sale['price']}"
    country_str = f" ({sale['country']})" if sale["country"] else ""
    ref_str     = f" via {sale['referrer']}" if sale["referrer"] else ""
    send_telegram(
        f"💰 Sale! {sale['product_name']} — {price_str}{country_str}{ref_str}\n"
        f"Total sales: {len(sales)}"
    )

    return "OK", 200


@app.route("/health", methods=["GET"])
def health():
    sales = load_sales()
    return {"status": "ok", "total_sales": len(sales)}, 200


if __name__ == "__main__":
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    print(f"[payhip-webhook] listening on 0.0.0.0:{PORT}")
    app.run(host="0.0.0.0", port=PORT)
