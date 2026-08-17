"""
test_secops_e2e.py — WP6 enforcement tests for Ren's external action lane.

Tests:
  1. Valid token → executes once, token marked consumed
  2. Replay (consumed token) → refused
  3. Expired token → refused
  4. Tampered payload (digest mismatch at execution time) → refused
  5. Absent token (no token file) → refused
  6. Valid token, no payload file → refused

Run:
  cd /opt/data/agentic-os-root
  /opt/hermes/.venv/bin/python3 -m pytest system/scripts/tests/test_secops_e2e.py -v
"""

import hashlib
import json
import os
import sys
import tempfile
import time
import unittest
from datetime import datetime, timedelta
from pathlib import Path
from unittest.mock import patch, MagicMock
from zoneinfo import ZoneInfo

_EDMONTON = ZoneInfo("America/Edmonton")


def _sha256(data: bytes) -> str:
    return "sha256:" + hashlib.sha256(data).hexdigest()


def _now_iso(offset_hours: float = 0) -> str:
    dt = datetime.now(_EDMONTON) + timedelta(hours=offset_hours)
    return dt.isoformat()


class TestRenExternalActionEnforcement(unittest.TestCase):

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.tmp_path = Path(self.tmp.name)
        self.os_root = self.tmp_path / "os_root"

        # Directory structure
        (self.os_root / "system" / "logs").mkdir(parents=True)
        (self.os_root / "system" / "bus" / "secops" / "verdicts").mkdir(parents=True)
        (self.os_root / "system" / "bus" / "cashclaw.scout" / "inbox").mkdir(parents=True)
        (self.os_root / "data" / "cashclaw" / "outbound").mkdir(parents=True)
        (self.os_root / "workspace" / "network_coordinator").mkdir(parents=True)

        os.environ["OS_ROOT"] = str(self.os_root)

        # Import after setting OS_ROOT so module paths resolve correctly
        import importlib
        # Ren uses module-level OS_ROOT constant — patch it on the module
        daemon_path = Path("/opt/data/agentic-os-root/workspace/network_coordinator")
        if str(daemon_path) not in sys.path:
            sys.path.insert(0, str(daemon_path))
        import daemon
        importlib.reload(daemon)
        self.daemon = daemon

        # Point Ren's _VERDICTS_DIR to our test tree
        self.daemon._VERDICTS_DIR = self.os_root / "system" / "bus" / "secops" / "verdicts"
        self.daemon.OS_ROOT = self.os_root
        self.daemon.BUS_DIR = self.os_root / "system" / "bus"

    def tearDown(self):
        self.tmp.cleanup()
        os.environ.pop("OS_ROOT", None)

    # ── helpers ──────────────────────────────────────────────────────────────

    def _write_payload(self, content: bytes = b"legit bid content") -> tuple[Path, str]:
        p = self.os_root / "data" / "cashclaw" / "outbound" / "bid.json"
        p.write_bytes(content)
        return p, _sha256(content)

    def _write_token(self, req_id: str, digest: str,
                     consumed: bool = False,
                     offset_hours: float = 24.0) -> Path:
        token = {
            "req_id": req_id,
            "decision": "approved",
            "payload_digest": digest,
            "issued_ts": _now_iso(),
            "expires_ts": _now_iso(offset_hours),
            "consumed": consumed,
        }
        tp = self.daemon._VERDICTS_DIR / f"{req_id}.token.json"
        tp.write_text(json.dumps(token, indent=2))
        return tp

    def _make_msg(self, req_id: str, digest: str,
                  body_verdict_token: str = None) -> dict:
        if body_verdict_token is None:
            body_verdict_token = req_id
        return {
            "id": f"exec-{req_id}",
            "from": "cashclaw.scout",
            "to": "devops.network_coordinator",
            "subject": "Execute bid",
            "body": json.dumps({"verdict_token": body_verdict_token}),
            "thread": req_id,
            "type": "request",
            "ts": _now_iso(),
            "action": {
                "class": "bid_submit",
                "platform": "dealwork.ai",
                "target_url": "https://dealwork.ai/api/v1/jobs/123/bids",
                "value_usd": 20.0,
                "payload_digest": digest,
                "payload_path": "data/cashclaw/outbound/bid.json",
            },
        }

    # ── tests ─────────────────────────────────────────────────────────────────

    def test_valid_token_executes_and_marks_consumed(self):
        """A valid, unexpired, unconsumed token with matching digest should execute."""
        _, digest = self._write_payload()
        token_path = self._write_token("req-001", digest)
        msg = self._make_msg("req-001", digest)

        mock_resp = MagicMock()
        mock_resp.status = 201
        mock_resp.read.return_value = b'{"status":"accepted"}'
        mock_resp.__enter__ = lambda s: s
        mock_resp.__exit__ = MagicMock(return_value=False)

        with patch("urllib.request.urlopen", return_value=mock_resp):
            result = self.daemon._execute_external_action(
                msg, msg["action"], "cashclaw.scout", msg["id"]
            )

        self.assertTrue(result)
        # Token must now be consumed
        token = json.loads(token_path.read_text())
        self.assertTrue(token["consumed"])

    def test_replay_refused(self):
        """A consumed token must be refused — no double-spend."""
        _, digest = self._write_payload()
        self._write_token("req-replay", digest, consumed=True)
        msg = self._make_msg("req-replay", digest)

        with patch("urllib.request.urlopen") as mock_url:
            result = self.daemon._execute_external_action(
                msg, msg["action"], "cashclaw.scout", msg["id"]
            )

        # urlopen must NOT have been called
        mock_url.assert_not_called()
        self.assertTrue(result)  # handled (denied), not deferred

    def test_expired_token_refused(self):
        """A token past its expires_ts must be refused."""
        _, digest = self._write_payload()
        self._write_token("req-expired", digest, offset_hours=-1)  # expired 1h ago
        msg = self._make_msg("req-expired", digest)

        with patch("urllib.request.urlopen") as mock_url:
            result = self.daemon._execute_external_action(
                msg, msg["action"], "cashclaw.scout", msg["id"]
            )

        mock_url.assert_not_called()
        self.assertTrue(result)

    def test_tampered_payload_refused(self):
        """If the payload file is changed after approval, digest mismatch stops execution."""
        payload_path, digest = self._write_payload(b"original content")
        self._write_token("req-tamper", digest)

        # Overwrite payload after token was written
        payload_path.write_bytes(b"evil tampered content")

        msg = self._make_msg("req-tamper", digest)

        with patch("urllib.request.urlopen") as mock_url:
            result = self.daemon._execute_external_action(
                msg, msg["action"], "cashclaw.scout", msg["id"]
            )

        mock_url.assert_not_called()
        self.assertTrue(result)

    def test_absent_token_refused(self):
        """If no token file exists for the req_id, execution is refused."""
        _, digest = self._write_payload()
        # No token file written
        msg = self._make_msg("req-absent", digest)

        with patch("urllib.request.urlopen") as mock_url:
            result = self.daemon._execute_external_action(
                msg, msg["action"], "cashclaw.scout", msg["id"]
            )

        mock_url.assert_not_called()
        self.assertTrue(result)

    def test_missing_payload_file_refused(self):
        """If payload_path file doesn't exist at execution time, refuse."""
        _, digest = self._write_payload()
        self._write_token("req-nopayload", digest)

        # Delete the payload
        (self.os_root / "data" / "cashclaw" / "outbound" / "bid.json").unlink()

        msg = self._make_msg("req-nopayload", digest)

        with patch("urllib.request.urlopen") as mock_url:
            result = self.daemon._execute_external_action(
                msg, msg["action"], "cashclaw.scout", msg["id"]
            )

        mock_url.assert_not_called()
        self.assertTrue(result)


if __name__ == "__main__":
    unittest.main(verbosity=2)
