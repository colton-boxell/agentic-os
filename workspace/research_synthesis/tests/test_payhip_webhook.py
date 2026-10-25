"""Self-check for payhip_webhook.py's sale-record + ledger-post wiring (no
real Flask server, no live Payhip token, no touching the real ledger)."""
import json
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
import payhip_webhook  # noqa: E402


def _post_sale(monkeypatch, tmp, ledger_script):
    out_dir = Path(tmp)
    out_dir.mkdir(parents=True, exist_ok=True)
    monkeypatch.setattr(payhip_webhook, "OUT_DIR", out_dir)
    monkeypatch.setattr(payhip_webhook, "SALES_FILE", out_dir / "sales.json")
    monkeypatch.setattr(payhip_webhook, "TELEGRAM_SCRIPT", Path("/nonexistent"))
    monkeypatch.setattr(payhip_webhook, "LEDGER_SCRIPT", ledger_script)
    # No token configured in this fixture .env -> load_env returns None -> the
    # webhook's token check is skipped, same as the real deployment default.
    empty_env = out_dir.parent / "empty.env"
    empty_env.write_text("")
    monkeypatch.setattr(payhip_webhook, "ENV_FILE", empty_env)
    payhip_webhook.app.testing = True
    client = payhip_webhook.app.test_client()
    return client.post(
        "/payhip/webhook",
        data={
            "product_name": "Chinook Brief",
            "product_id": "p1",
            "purchase_id": "abc123",
            "price": "10.00",
            "currency": "USD",
            "quantity": "1",
            "country": "CA",
        },
    )


def test_webhook_writes_sale_and_calls_ledger(monkeypatch, tmp_path):
    # A fake ledger.py that just records the argv it was called with, so this
    # test verifies the wiring (record_revenue is actually invoked with the
    # right stream/amount/source) without touching the real revenue ledger.
    ledger_script = tmp_path / "fake_ledger.py"
    call_log = tmp_path / "calls.json"
    ledger_script.write_text(
        "import sys, json\n"
        f"json.dump(sys.argv[1:], open({str(call_log)!r}, 'w'))\n"
    )

    resp = _post_sale(monkeypatch, str(tmp_path / "analytics"), ledger_script)
    assert resp.status_code == 200

    sales = json.loads((tmp_path / "analytics" / "sales.json").read_text())
    assert len(sales) == 1
    assert sales[0]["purchase_id"] == "abc123"

    argv = json.loads(call_log.read_text())
    assert argv[0] == "record-revenue"
    assert "--stream" in argv and argv[argv.index("--stream") + 1] == "chinook_brief"
    assert "--amount" in argv and argv[argv.index("--amount") + 1] == "10.00"
    assert "--source" in argv and argv[argv.index("--source") + 1] == "payhip"


def test_webhook_survives_missing_ledger_script(monkeypatch, tmp_path):
    # LEDGER_SCRIPT doesn't exist -> record_revenue must no-op, not raise, so
    # the webhook still returns 200 and the sale still gets recorded.
    resp = _post_sale(monkeypatch, str(tmp_path / "analytics"), tmp_path / "no_such_ledger.py")
    assert resp.status_code == 200
    sales = json.loads((tmp_path / "analytics" / "sales.json").read_text())
    assert len(sales) == 1


if __name__ == "__main__":
    import pytest
    raise SystemExit(pytest.main([__file__, "-v"]))
