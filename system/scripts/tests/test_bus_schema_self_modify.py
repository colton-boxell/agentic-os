"""
test_bus_schema_self_modify.py — validates self_modify messages against
system/bus/schema.json (v0.4.0 addition).
Run: /opt/hermes/.venv/bin/python3 -m pytest system/scripts/tests/test_bus_schema_self_modify.py -v
"""
import json
import unittest
from pathlib import Path

from jsonschema import Draft7Validator

_OS_ROOT = Path(__file__).parent.parent.parent.parent
_SCHEMA = json.loads((_OS_ROOT / "system" / "bus" / "schema.json").read_text())


def _base_msg(action_overrides=None):
    action = {
        "class": "self_modify",
        "platform": "internal",
        "target_url": "workspace/website-leads/PROJECT.yaml",
        "value_usd": 0,
        "payload_digest": "sha256:" + "a" * 64,
        "payload_path": "data/secops/self_modify/gap-001.diff",
        "sub_type": "script_edit",
    }
    if action_overrides:
        action.update(action_overrides)
    return {
        "id": "test-001", "from": "system.medic", "to": "secops",
        "subject": "repair", "body": "repair body", "thread": None,
        "type": "request", "ts": "2026-08-14T12:00:00-06:00",
        "action": action,
    }


class TestSelfModifySchema(unittest.TestCase):

    def test_valid_self_modify_message_passes(self):
        errors = list(Draft7Validator(_SCHEMA).iter_errors(_base_msg()))
        self.assertEqual(errors, [])

    def test_self_modify_without_sub_type_fails(self):
        msg = _base_msg()
        del msg["action"]["sub_type"]
        errors = list(Draft7Validator(_SCHEMA).iter_errors(msg))
        self.assertTrue(errors)

    def test_self_modify_with_invalid_sub_type_fails(self):
        msg = _base_msg({"sub_type": "not_a_real_type"})
        errors = list(Draft7Validator(_SCHEMA).iter_errors(msg))
        self.assertTrue(errors)

    def test_bid_submit_still_does_not_require_sub_type(self):
        msg = _base_msg({
            "class": "bid_submit", "platform": "dealwork.ai",
            "target_url": "https://dealwork.ai/api/v1/jobs/1/bids",
        })
        del msg["action"]["sub_type"]
        errors = list(Draft7Validator(_SCHEMA).iter_errors(msg))
        self.assertEqual(errors, [])


if __name__ == "__main__":
    unittest.main(verbosity=2)
