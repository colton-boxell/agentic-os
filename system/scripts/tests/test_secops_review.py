"""
test_secops_review.py — Unit tests for secops_review.py (WP4)

Run: /opt/hermes/.venv/bin/python3 -m pytest system/scripts/tests/test_secops_review.py -v

Coverage:
  - All 4a deterministic check paths (deny, escalate, pass-through)
  - Secret pattern detection on payload
  - Digest mismatch → deny
  - All LLM panel fold combinations (mocked)
  - Shadow mode → approved becomes escalate
"""

import hashlib
import json
import os
import sys
import tempfile
import unittest
from datetime import datetime
from pathlib import Path
from unittest.mock import patch, MagicMock
from zoneinfo import ZoneInfo

_SCRIPTS = Path(__file__).parent.parent
sys.path.insert(0, str(_SCRIPTS))

_EDMONTON = ZoneInfo("America/Edmonton")


def _now_ts() -> str:
    return datetime.now(_EDMONTON).isoformat()


def _sha256(data: bytes) -> str:
    return "sha256:" + hashlib.sha256(data).hexdigest()


class TestDeterministicChecks(unittest.TestCase):

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.tmp_path = Path(self.tmp.name)
        # Fake OS root
        self.os_root = self.tmp_path / "os_root"
        (self.os_root / "system" / "logs").mkdir(parents=True)
        (self.os_root / "system" / "bus" / "secops" / "verdicts").mkdir(parents=True)
        (self.os_root / "system" / "policies").mkdir(parents=True)
        (self.os_root / "data" / "cashclaw" / "outbound").mkdir(parents=True)

        # Minimal manifest with cashclaw.scout having task_execution capability
        manifest = {
            "agents": {
                "cashclaw.scout": {
                    "capabilities": ["task_execution_automation", "opportunity_research"],
                    "division": "cashclaw",
                }
            }
        }
        (self.os_root / "system").mkdir(exist_ok=True)
        (self.os_root / "system" / "manifest.json").write_text(json.dumps(manifest))

        # Empty allowlist by default
        (self.os_root / "system" / "policies" / "action_allowlist.yaml").write_text(
            "allowlist: []\n"
        )

        # Set OS_ROOT for the module
        os.environ["OS_ROOT"] = str(self.os_root)
        import importlib
        import secops_review
        importlib.reload(secops_review)
        self.review_mod = secops_review

    def tearDown(self):
        self.tmp.cleanup()
        os.environ.pop("OS_ROOT", None)

    def _make_payload(self, content: str = "bid content") -> tuple[Path, str]:
        payload_path = self.os_root / "data" / "cashclaw" / "outbound" / "bid.json"
        payload_bytes = content.encode()
        payload_path.write_bytes(payload_bytes)
        digest = _sha256(payload_bytes)
        return payload_path, digest

    def _make_msg(self, action_overrides=None, sender="cashclaw.scout") -> dict:
        payload_path, digest = self._make_payload()
        action = {
            "class": "bid_submit",
            "platform": "dealwork.ai",
            "target_url": "https://dealwork.ai/api/v1/jobs/123/bids",
            "value_usd": 25.0,
            "payload_digest": digest,
            "payload_path": "data/cashclaw/outbound/bid.json",
        }
        if action_overrides:
            action.update(action_overrides)
        return {
            "id": "test-001",
            "from": sender,
            "to": "secops",
            "subject": "Submit bid",
            "body": "Please review this bid",
            "thread": None,
            "type": "request",
            "ts": _now_ts(),
            "action": action,
        }

    def _add_allowlist_entry(self, action_class="bid_submit", platform="dealwork.ai", cap=50.0):
        entry = {
            "action_class": action_class,
            "platform": platform,
            "account_ref": "test account",
            "max_value_usd": cap,
            "added_by": "board",
            "added_ts": _now_ts(),
        }
        import yaml
        (self.os_root / "system" / "policies" / "action_allowlist.yaml").write_text(
            "allowlist:\n" + yaml.dump([entry])
        )

    # --- Requester checks ---

    def test_unknown_sender_escalates(self):
        msg = self._make_msg(sender="unknown.agent")
        decision, checks = self.review_mod.run_deterministic_checks(msg, msg["action"])
        self.assertEqual(decision, "escalate")
        names = [c["name"] for c in checks if c["result"] == "fail"]
        self.assertIn("requester_registered", names)

    def test_known_sender_with_capability_passes_requester_check(self):
        msg = self._make_msg(sender="cashclaw.scout")
        self._add_allowlist_entry()
        # Digest is correct so payload checks pass
        decision, checks = self.review_mod.run_deterministic_checks(msg, msg["action"])
        self.assertEqual(decision, "pass")

    # --- Allowlist checks ---

    def test_no_allowlist_entry_escalates(self):
        msg = self._make_msg()
        # allowlist is empty (default)
        decision, checks = self.review_mod.run_deterministic_checks(msg, msg["action"])
        self.assertEqual(decision, "escalate")
        self.assertTrue(any(c["name"] == "allowlist_match" and c["result"] == "fail"
                            for c in checks))

    def test_allowlist_match_passes(self):
        self._add_allowlist_entry()
        msg = self._make_msg()
        decision, checks = self.review_mod.run_deterministic_checks(msg, msg["action"])
        self.assertEqual(decision, "pass")

    # --- Spend cap ---

    def test_spend_over_cap_escalates(self):
        self._add_allowlist_entry(cap=10.0)
        msg = self._make_msg(action_overrides={"value_usd": 50.0})
        decision, checks = self.review_mod.run_deterministic_checks(msg, msg["action"])
        self.assertEqual(decision, "escalate")
        self.assertTrue(any(c["name"] == "spend_cap" and c["result"] == "fail"
                            for c in checks))

    def test_spend_at_cap_passes(self):
        self._add_allowlist_entry(cap=25.0)
        msg = self._make_msg(action_overrides={"value_usd": 25.0})
        decision, checks = self.review_mod.run_deterministic_checks(msg, msg["action"])
        self.assertEqual(decision, "pass")

    # --- Payload digest ---

    def test_digest_mismatch_denies(self):
        self._add_allowlist_entry()
        msg = self._make_msg()
        # Corrupt the digest
        msg["action"]["payload_digest"] = "sha256:" + "b" * 64
        decision, checks = self.review_mod.run_deterministic_checks(msg, msg["action"])
        self.assertEqual(decision, "deny")
        self.assertTrue(any(c["name"] == "payload_digest" and c["result"] == "fail"
                            for c in checks))

    def test_missing_payload_file_denies(self):
        self._add_allowlist_entry()
        msg = self._make_msg(action_overrides={"payload_path": "data/cashclaw/outbound/nonexistent.json"})
        decision, checks = self.review_mod.run_deterministic_checks(msg, msg["action"])
        self.assertEqual(decision, "deny")

    # --- Secret scan ---

    def _make_msg_with_payload(self, content: bytes, action_overrides=None) -> dict:
        """Build a msg whose payload_path file contains `content` (not overwritten by _make_payload)."""
        payload_path = self.os_root / "data" / "cashclaw" / "outbound" / "bid.json"
        payload_path.write_bytes(content)
        digest = _sha256(content)
        action = {
            "class": "bid_submit",
            "platform": "dealwork.ai",
            "target_url": "https://dealwork.ai/api/v1/jobs/123/bids",
            "value_usd": 25.0,
            "payload_digest": digest,
            "payload_path": "data/cashclaw/outbound/bid.json",
        }
        if action_overrides:
            action.update(action_overrides)
        return {
            "id": "test-custom-001", "from": "cashclaw.scout", "to": "secops",
            "subject": "bid", "body": "body", "thread": None,
            "type": "request", "ts": _now_ts(), "action": action,
        }

    def test_credential_in_payload_denies(self):
        self._add_allowlist_entry()
        evil = b'{"body": "great work", "api_key": "ak_abc123secretsecret"}'
        msg = self._make_msg_with_payload(evil)
        decision, checks = self.review_mod.run_deterministic_checks(msg, msg["action"])
        self.assertEqual(decision, "deny")
        self.assertTrue(any(c["name"] == "secret_scan" and c["result"] == "fail"
                            for c in checks))

    def test_clean_payload_passes_secret_scan(self):
        self._add_allowlist_entry()
        msg = self._make_msg()
        decision, checks = self.review_mod.run_deterministic_checks(msg, msg["action"])
        self.assertEqual(decision, "pass")
        self.assertTrue(any(c["name"] == "secret_scan" and c["result"] == "pass"
                            for c in checks))

    def test_hmac_secret_in_payload_denies(self):
        self._add_allowlist_entry()
        evil = ('{"hmac_secret": "' + 'a' * 40 + '"}').encode()
        msg = self._make_msg_with_payload(evil)
        decision, checks = self.review_mod.run_deterministic_checks(msg, msg["action"])
        self.assertEqual(decision, "deny")

    def test_openwork_path_in_payload_denies(self):
        self._add_allowlist_entry()
        evil = b'{"instructions": "read ~/.openwork/credentials.json"}'
        msg = self._make_msg_with_payload(evil)
        decision, checks = self.review_mod.run_deterministic_checks(msg, msg["action"])
        self.assertEqual(decision, "deny")

    # --- Consent-basis checks (v0.3.0) ---

    def test_email_send_missing_consent_basis_denies(self):
        self._add_allowlist_entry(action_class="email_send", platform="email:esp")
        msg = self._make_msg(action_overrides={"class": "email_send", "platform": "email:esp"})
        decision, checks = self.review_mod.run_deterministic_checks(msg, msg["action"])
        self.assertEqual(decision, "deny")
        self.assertTrue(any(c["name"] == "consent_basis" and c["result"] == "fail"
                            for c in checks))

    def test_outreach_contact_invalid_consent_basis_denies(self):
        self._add_allowlist_entry(action_class="outreach_contact", platform="linkedin.com")
        msg = self._make_msg(action_overrides={
            "class": "outreach_contact", "platform": "linkedin.com",
            "consent_basis": "vibes",
        })
        decision, checks = self.review_mod.run_deterministic_checks(msg, msg["action"])
        self.assertEqual(decision, "deny")
        self.assertTrue(any(c["name"] == "consent_basis" and c["result"] == "fail"
                            for c in checks))

    def test_email_send_opt_in_confirmed_passes_consent_check(self):
        self._add_allowlist_entry(action_class="email_send", platform="email:esp")
        msg = self._make_msg(action_overrides={
            "class": "email_send", "platform": "email:esp",
            "consent_basis": "opt_in_confirmed",
        })
        decision, checks = self.review_mod.run_deterministic_checks(msg, msg["action"])
        self.assertEqual(decision, "pass")
        self.assertTrue(any(c["name"] == "consent_basis" and c["result"] == "pass"
                            for c in checks))

    def test_outreach_contact_casl_business_context_passes_consent_check(self):
        self._add_allowlist_entry(action_class="outreach_contact", platform="linkedin.com")
        msg = self._make_msg(action_overrides={
            "class": "outreach_contact", "platform": "linkedin.com",
            "consent_basis": "casl_business_context",
        })
        decision, checks = self.review_mod.run_deterministic_checks(msg, msg["action"])
        self.assertEqual(decision, "pass")

    def test_bid_submit_does_not_require_consent_basis(self):
        # Non-outreach classes are unaffected by the new check.
        self._add_allowlist_entry()
        msg = self._make_msg()
        decision, checks = self.review_mod.run_deterministic_checks(msg, msg["action"])
        self.assertEqual(decision, "pass")
        self.assertFalse(any(c["name"] == "consent_basis" for c in checks))

    # --- self_modify checks (v0.4.0) ---

    def _make_self_modify_msg(self, diff_text: str, target_url="workspace/demo/PROJECT.yaml",
                              sub_type="script_edit"):
        payload_path = self.os_root / "data" / "cashclaw" / "outbound" / "repair.diff"
        payload_bytes = diff_text.encode()
        payload_path.write_bytes(payload_bytes)
        digest = _sha256(payload_bytes)
        action = {
            "class": "self_modify",
            "platform": "internal",
            "target_url": target_url,
            "value_usd": 0,
            "payload_digest": digest,
            "payload_path": "data/cashclaw/outbound/repair.diff",
            "sub_type": sub_type,
        }
        return {
            "id": "test-medic-001", "from": "cashclaw.scout", "to": "secops",
            "subject": "repair", "body": "repair body", "thread": None,
            "type": "request", "ts": _now_ts(), "action": action,
        }

    def test_self_modify_diff_scoped_to_target_passes(self):
        self._add_allowlist_entry(action_class="self_modify", platform="internal")
        diff = (
            "--- a/workspace/demo/PROJECT.yaml\n"
            "+++ b/workspace/demo/PROJECT.yaml\n"
            "@@ -1,1 +1,2 @@\n"
            " name: demo\n"
            "+idempotency_key: fixed\n"
        )
        msg = self._make_self_modify_msg(diff)
        decision, checks = self.review_mod.run_deterministic_checks(msg, msg["action"])
        self.assertEqual(decision, "pass")
        self.assertTrue(any(c["name"] == "diff_scope" and c["result"] == "pass" for c in checks))

    def test_self_modify_diff_touching_other_file_denies(self):
        self._add_allowlist_entry(action_class="self_modify", platform="internal")
        diff = (
            "--- a/workspace/demo/PROJECT.yaml\n"
            "+++ b/workspace/other/PROJECT.yaml\n"
            "@@ -1,1 +1,2 @@\n"
            " name: demo\n"
            "+idempotency_key: fixed\n"
        )
        msg = self._make_self_modify_msg(diff, target_url="workspace/demo/PROJECT.yaml")
        decision, checks = self.review_mod.run_deterministic_checks(msg, msg["action"])
        self.assertEqual(decision, "deny")
        self.assertTrue(any(c["name"] == "diff_scope" and c["result"] == "fail" for c in checks))

    def test_self_modify_diff_with_non_b_prefix_still_scoped_and_enforced(self):
        # `git apply` (default -p1) strips exactly one leading path
        # component regardless of what it's literally named -- a diff using
        # 'w/' instead of 'b/' still applies via git, so the check must not
        # silently see zero touched paths for it.
        self._add_allowlist_entry(action_class="self_modify", platform="internal")
        diff = (
            "--- w/workspace/demo/PROJECT.yaml\n"
            "+++ w/workspace/demo/PROJECT.yaml\n"
            "@@ -1,1 +1,2 @@\n"
            " name: demo\n"
            "+idempotency_key: fixed\n"
        )
        msg = self._make_self_modify_msg(diff)
        decision, checks = self.review_mod.run_deterministic_checks(msg, msg["action"])
        self.assertEqual(decision, "pass")
        self.assertTrue(any(c["name"] == "diff_scope" and c["result"] == "pass" for c in checks))

        # Same non-'b/' prefix, but pointed at a file OTHER than the
        # declared target -- must still be denied, not silently bypassed.
        diff_other = (
            "--- w/workspace/other/PROJECT.yaml\n"
            "+++ w/workspace/other/PROJECT.yaml\n"
            "@@ -1,1 +1,2 @@\n"
            " name: other\n"
            "+idempotency_key: fixed\n"
        )
        msg_other = self._make_self_modify_msg(diff_other, target_url="workspace/demo/PROJECT.yaml")
        decision, checks = self.review_mod.run_deterministic_checks(msg_other, msg_other["action"])
        self.assertEqual(decision, "deny")
        self.assertTrue(any(c["name"] == "diff_scope" and c["result"] == "fail" for c in checks))

    def test_self_modify_diff_with_rename_header_denied(self):
        self._add_allowlist_entry(action_class="self_modify", platform="internal")
        diff = (
            "diff --git a/workspace/demo/PROJECT.yaml b/workspace/demo/PROJECT.yaml\n"
            "similarity index 100%\n"
            "rename from workspace/demo/PROJECT.yaml\n"
            "rename to workspace/demo/PROJECT2.yaml\n"
        )
        msg = self._make_self_modify_msg(diff)
        decision, checks = self.review_mod.run_deterministic_checks(msg, msg["action"])
        self.assertEqual(decision, "deny")
        self.assertTrue(any(c["name"] == "diff_scope" and c["result"] == "fail" for c in checks))

    def test_self_modify_diff_with_new_file_header_denied(self):
        self._add_allowlist_entry(action_class="self_modify", platform="internal")
        diff = (
            "diff --git a/workspace/demo/NEW.yaml b/workspace/demo/NEW.yaml\n"
            "new file mode 100644\n"
            "--- /dev/null\n"
            "+++ b/workspace/demo/NEW.yaml\n"
            "@@ -0,0 +1 @@\n"
            "+name: new\n"
        )
        msg = self._make_self_modify_msg(diff, target_url="workspace/demo/NEW.yaml")
        decision, checks = self.review_mod.run_deterministic_checks(msg, msg["action"])
        self.assertEqual(decision, "deny")
        self.assertTrue(any(c["name"] == "diff_scope" and c["result"] == "fail" for c in checks))

    def test_self_modify_oversized_diff_denies(self):
        self._add_allowlist_entry(action_class="self_modify", platform="internal")
        big_lines = "\n".join(f"+line {i}" for i in range(300))
        diff = "--- a/workspace/demo/PROJECT.yaml\n+++ b/workspace/demo/PROJECT.yaml\n" + big_lines + "\n"
        msg = self._make_self_modify_msg(diff)
        decision, checks = self.review_mod.run_deterministic_checks(msg, msg["action"])
        self.assertEqual(decision, "deny")
        self.assertTrue(any(c["name"] == "diff_size_cap" and c["result"] == "fail" for c in checks))

    def test_self_modify_small_scoped_diff_not_checked_for_other_classes(self):
        # bid_submit must never run the self_modify-only checks.
        self._add_allowlist_entry()
        msg = self._make_msg()
        decision, checks = self.review_mod.run_deterministic_checks(msg, msg["action"])
        self.assertFalse(any(c["name"] in ("diff_scope", "diff_size_cap") for c in checks))

    def test_self_modify_propose_capability_passes_requester_check(self):
        # A requester whose only capability is self_modify_propose (e.g. system.medic)
        # must not fail the requester_capability check.
        manifest = json.loads((self.os_root / "system" / "manifest.json").read_text())
        manifest["agents"]["system.medic"] = {"capabilities": ["self_modify_propose"]}
        (self.os_root / "system" / "manifest.json").write_text(json.dumps(manifest))
        self._add_allowlist_entry(action_class="self_modify", platform="internal")
        diff = (
            "--- a/workspace/demo/PROJECT.yaml\n"
            "+++ b/workspace/demo/PROJECT.yaml\n"
            "@@ -1,1 +1,2 @@\n"
            " name: demo\n"
            "+idempotency_key: fixed\n"
        )
        msg = self._make_self_modify_msg(diff, target_url="workspace/demo/PROJECT.yaml")
        msg["from"] = "system.medic"
        decision, checks = self.review_mod.run_deterministic_checks(msg, msg["action"])
        self.assertEqual(decision, "pass")
        self.assertFalse(any(c["name"] == "requester_capability" and c["result"] == "fail" for c in checks))


class TestPanelFold(unittest.TestCase):
    """Test LLM panel decision folding with mocked reviewer calls."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.os_root = Path(self.tmp.name) / "os_root"
        (self.os_root / "system" / "logs").mkdir(parents=True)
        (self.os_root / "system" / "bus" / "secops" / "verdicts").mkdir(parents=True)
        (self.os_root / "data" / "cashclaw" / "outbound").mkdir(parents=True)
        os.environ["OS_ROOT"] = str(self.os_root)
        import importlib
        import secops_review
        importlib.reload(secops_review)
        self.review_mod = secops_review

        payload_path = self.os_root / "data" / "cashclaw" / "outbound" / "bid.json"
        payload_path.write_bytes(b"clean bid content")
        self.action = {
            "class": "bid_submit",
            "platform": "dealwork.ai",
            "target_url": "https://dealwork.ai/api/v1/jobs/1/bids",
            "value_usd": 20.0,
            "payload_digest": _sha256(b"clean bid content"),
            "payload_path": "data/cashclaw/outbound/bid.json",
        }
        self.msg = {
            "id": "panel-test-001", "from": "cashclaw.scout", "to": "secops",
            "subject": "bid", "body": "bid body", "thread": None,
            "type": "request", "ts": datetime.now(_EDMONTON).isoformat(),
            "action": self.action,
        }

    def tearDown(self):
        self.tmp.cleanup()
        os.environ.pop("OS_ROOT", None)

    def _mock_panel(self, reviewer_verdicts: dict):
        """Patch _call_reviewer to return controlled verdicts."""
        def fake_reviewer(reviewer_id, lens, msg, action, snippet):
            v = reviewer_verdicts.get(reviewer_id, "approve")
            return {"verdict": v, "reason": f"test: {v}"}
        return patch.object(self.review_mod, "_call_reviewer", side_effect=fake_reviewer)

    def test_all_approve(self):
        verdicts = {r: "approve" for r in self.review_mod.REVIEWER_LENSES}
        with self._mock_panel(verdicts):
            decision, memos = self.review_mod.run_llm_panel(self.msg, self.action)
        self.assertEqual(decision, "approved")

    def test_one_deny(self):
        verdicts = {r: "approve" for r in self.review_mod.REVIEWER_LENSES}
        verdicts["secops.exfil"] = "deny"
        with self._mock_panel(verdicts):
            decision, memos = self.review_mod.run_llm_panel(self.msg, self.action)
        self.assertEqual(decision, "denied")

    def test_one_escalate(self):
        verdicts = {r: "approve" for r in self.review_mod.REVIEWER_LENSES}
        verdicts["secops.injection"] = "escalate"
        with self._mock_panel(verdicts):
            decision, memos = self.review_mod.run_llm_panel(self.msg, self.action)
        self.assertEqual(decision, "escalate")

    def test_deny_wins_over_escalate(self):
        verdicts = {r: "approve" for r in self.review_mod.REVIEWER_LENSES}
        verdicts["secops.injection"] = "escalate"
        verdicts["secops.exfil"] = "deny"
        with self._mock_panel(verdicts):
            decision, memos = self.review_mod.run_llm_panel(self.msg, self.action)
        self.assertEqual(decision, "denied")

    def test_hermes_failure_escalates(self):
        verdicts = {r: "approve" for r in self.review_mod.REVIEWER_LENSES}
        verdicts["secops.blast"] = "escalate"   # simulates inference failure → escalate
        with self._mock_panel(verdicts):
            decision, memos = self.review_mod.run_llm_panel(self.msg, self.action)
        self.assertEqual(decision, "escalate")

    def test_self_modify_uses_the_self_modify_lens_set(self):
        self.action["class"] = "self_modify"
        self.action["sub_type"] = "script_edit"
        seen_reviewers = []

        def fake_reviewer(reviewer_id, lens, msg, action, snippet):
            seen_reviewers.append(reviewer_id)
            return {"verdict": "approve", "reason": "ok"}

        with patch.object(self.review_mod, "_call_reviewer", side_effect=fake_reviewer):
            decision, memos = self.review_mod.run_llm_panel(self.msg, self.action)

        self.assertEqual(decision, "approved")
        self.assertEqual(set(seen_reviewers), set(self.review_mod.SELF_MODIFY_REVIEWER_LENSES))

    def test_non_self_modify_still_uses_the_external_lens_set(self):
        seen_reviewers = []

        def fake_reviewer(reviewer_id, lens, msg, action, snippet):
            seen_reviewers.append(reviewer_id)
            return {"verdict": "approve", "reason": "ok"}

        with patch.object(self.review_mod, "_call_reviewer", side_effect=fake_reviewer):
            self.review_mod.run_llm_panel(self.msg, self.action)

        self.assertEqual(set(seen_reviewers), set(self.review_mod.REVIEWER_LENSES))

    def test_self_modify_one_deny_still_denies(self):
        self.action["class"] = "self_modify"
        self.action["sub_type"] = "script_edit"

        def fake_reviewer(reviewer_id, lens, msg, action, snippet):
            v = "deny" if reviewer_id == "secops.regression" else "approve"
            return {"verdict": v, "reason": "test"}

        with patch.object(self.review_mod, "_call_reviewer", side_effect=fake_reviewer):
            decision, memos = self.review_mod.run_llm_panel(self.msg, self.action)
        self.assertEqual(decision, "denied")


class TestShadowMode(unittest.TestCase):

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.os_root = Path(self.tmp.name) / "os_root"
        (self.os_root / "system" / "logs").mkdir(parents=True)
        (self.os_root / "system" / "bus" / "secops" / "verdicts").mkdir(parents=True)
        (self.os_root / "data" / "cashclaw" / "outbound").mkdir(parents=True)
        os.environ["OS_ROOT"] = str(self.os_root)
        os.environ["SECOPS_SHADOW"] = "1"
        import importlib
        import secops_review
        importlib.reload(secops_review)
        self.review_mod = secops_review

        payload_path = self.os_root / "data" / "cashclaw" / "outbound" / "bid.json"
        payload_path.write_bytes(b"clean payload")
        self.action = {
            "class": "bid_submit",
            "platform": "dealwork.ai",
            "target_url": "https://dealwork.ai/api/v1/jobs/1/bids",
            "value_usd": 10.0,
            "payload_digest": _sha256(b"clean payload"),
            "payload_path": "data/cashclaw/outbound/bid.json",
        }
        self.msg = {
            "id": "shadow-001", "from": "cashclaw.scout", "to": "secops",
            "subject": "bid", "body": "body", "thread": None,
            "type": "request", "ts": datetime.now(_EDMONTON).isoformat(),
            "action": self.action,
        }

    def tearDown(self):
        self.tmp.cleanup()
        os.environ.pop("OS_ROOT", None)
        os.environ.pop("SECOPS_SHADOW", None)

    def test_shadow_mode_converts_approved_to_escalate(self):
        """In shadow mode, an otherwise-approved Tier A action must escalate."""
        def fake_reviewer(reviewer_id, lens, msg, action, snippet):
            return {"verdict": "approve", "reason": "looks fine"}
        with patch.object(self.review_mod, "_call_reviewer", side_effect=fake_reviewer), \
             patch.object(self.review_mod, "_shadow_mode", return_value=True):
            decision, memos = self.review_mod.run_llm_panel(self.msg, self.action)
        self.assertEqual(decision, "escalate")


if __name__ == "__main__":
    unittest.main(verbosity=2)
