"""
test_bus.py — Tests for the WP3 file bus: bus.py, consult_router.py, board_gateway.sh

Run with:  /opt/hermes/venv/bin/python3 -m pytest system/scripts/tests/test_bus.py -v
Or:        /opt/hermes/venv/bin/python3 system/scripts/tests/test_bus.py

Coverage:
  - bus.py: valid round-trip; each malformed variant rejected+logged; unknown recipient
    rejected; learning message appends exactly one pointer line.
  - consult_router.py: fixture RFC "scraping reliability" routes to semantically-adjacent
    agent outside poster's division + correct mandatory reviewers.
  - board_gateway.sh: board card correct in dry-run; approve → verdict; aged-out → safe
    default + log.
"""

import json
import os
import shutil
import sqlite3
import subprocess
import sys
import tempfile
import time
import unittest
from datetime import datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

# ---------------------------------------------------------------------------
# Locate the scripts dir and make bus.py/consult_router.py importable
# ---------------------------------------------------------------------------
_SCRIPTS = Path(__file__).parent.parent  # system/scripts/
sys.path.insert(0, str(_SCRIPTS))

_EDMONTON = ZoneInfo("America/Edmonton")
_OS_ROOT_REAL = Path("/opt/data/agentic-os-root")
_PYTHON = sys.executable  # /opt/hermes/venv/bin/python3 when run correctly


def _now_ts() -> str:
    return datetime.now(_EDMONTON).isoformat()


# ---------------------------------------------------------------------------
# Fixture helpers
# ---------------------------------------------------------------------------

def _valid_msg(**overrides) -> dict:
    base = {
        "id": "test-msg-001",
        "from": "executive.orchestrator",
        "to": "executive.planner",
        "subject": "Test message",
        "body": "Hello from test",
        "thread": None,
        "type": "memo",
        "ts": _now_ts(),
    }
    base.update(overrides)
    return base


def _write_msg(d: dict, tmp_dir: Path) -> Path:
    p = tmp_dir / f"{d.get('id','msg')}.json"
    p.write_text(json.dumps(d))
    return p


def _setup_fake_root(tmp: Path) -> Path:
    """
    Create a minimal fake OS root with:
      - system/bus/schema.json (copied from real)
      - system/bus/reviewer_matrix.yaml (copied from real)
      - system/manifest.json with two test agents in different divisions
      - system/logs/ dir
      - memory/agents/ dir
    Returns the fake root path.
    """
    root = tmp / "fake_os"

    # Copy schema and reviewer matrix from real location
    real_bus = _OS_ROOT_REAL / "system" / "bus"
    (root / "system" / "bus").mkdir(parents=True)
    shutil.copy(real_bus / "schema.json", root / "system" / "bus" / "schema.json")
    shutil.copy(real_bus / "reviewer_matrix.yaml", root / "system" / "bus" / "reviewer_matrix.yaml")
    (root / "system" / "bus" / "_open").mkdir()

    # Minimal manifest: two agents in different divisions
    manifest = {
        "agents": {
            "executive.orchestrator": {
                "division": "engineering",
                "reports_to": "board",
                "soul": str(root / "workspace" / "vera" / "SOUL.md"),
            },
            "executive.planner": {
                "division": "engineering",
                "reports_to": "executive.orchestrator",
            },
            "storefront.scout": {
                "division": "storefront",
                "reports_to": "board",
            },
            "petty_cash.scout": {
                "division": "cashclaw",
                "reports_to": "board",
            },
            "engineering.editor": {
                "division": "products-rnd",
                "reports_to": "board",
            },
            "finance.pipeline": {
                "division": "finance",
                "reports_to": "board",
            },
            "engineering.lead": {
                "division": "engineering",
                "reports_to": "board",
            },
        }
    }
    (root / "system").mkdir(parents=True, exist_ok=True)
    (root / "system" / "manifest.json").write_text(json.dumps(manifest))
    (root / "system" / "logs").mkdir(parents=True, exist_ok=True)
    (root / "memory" / "agents").mkdir(parents=True, exist_ok=True)

    return root


# ---------------------------------------------------------------------------
# bus.py tests
# ---------------------------------------------------------------------------

class TestBusValidate(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.root = _setup_fake_root(self.tmp)
        os.environ["OS_ROOT"] = str(self.root)
        # Re-import bus with the new OS_ROOT
        import importlib
        import bus
        bus._reload_paths()
        importlib.reload(bus)
        self.bus = bus

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)
        os.environ.pop("OS_ROOT", None)

    def _validate(self, msg: dict) -> list:
        return self.bus._validate_message(msg)

    # --- Valid message ---
    def test_valid_message_no_errors(self):
        errors = self._validate(_valid_msg())
        self.assertEqual(errors, [], f"unexpected errors: {errors}")

    def test_valid_rfc_with_open_to(self):
        errors = self._validate(_valid_msg(type="rfc", to="_open"))
        self.assertEqual(errors, [])

    def test_valid_learning(self):
        errors = self._validate(_valid_msg(type="learning"))
        self.assertEqual(errors, [])

    def test_valid_null_thread(self):
        errors = self._validate(_valid_msg(thread=None))
        self.assertEqual(errors, [])

    def test_valid_string_thread(self):
        errors = self._validate(_valid_msg(thread="parent-id-001"))
        self.assertEqual(errors, [])

    # --- M6: bool must not pass as thread (["string","null"] typed field) ---
    def test_thread_boolean_rejected(self):
        """thread=True is a bool, not a string or null — must be REJECTED (M6 fix)."""
        errors = self._validate(_valid_msg(thread=True))
        self.assertTrue(
            any("thread" in e for e in errors),
            f"Expected thread bool to be rejected, got errors: {errors}"
        )

    def test_thread_null_accepted(self):
        """thread=null is valid per schema — must be ACCEPTED."""
        errors = self._validate(_valid_msg(thread=None))
        self.assertEqual(errors, [], f"Unexpected errors: {errors}")

    def test_thread_string_accepted(self):
        """thread='abc' is a valid string — must be ACCEPTED."""
        errors = self._validate(_valid_msg(thread="abc"))
        self.assertEqual(errors, [], f"Unexpected errors: {errors}")

    # --- Missing required fields ---
    def test_missing_id(self):
        msg = _valid_msg()
        del msg["id"]
        errors = self._validate(msg)
        self.assertTrue(any("id" in e for e in errors), errors)

    def test_missing_from(self):
        msg = _valid_msg()
        del msg["from"]
        errors = self._validate(msg)
        self.assertTrue(any("from" in e for e in errors), errors)

    def test_missing_to(self):
        msg = _valid_msg()
        del msg["to"]
        errors = self._validate(msg)
        self.assertTrue(any("to" in e for e in errors), errors)

    def test_missing_subject(self):
        msg = _valid_msg()
        del msg["subject"]
        errors = self._validate(msg)
        self.assertTrue(any("subject" in e for e in errors), errors)

    def test_missing_body(self):
        msg = _valid_msg()
        del msg["body"]
        errors = self._validate(msg)
        self.assertTrue(any("body" in e for e in errors), errors)

    def test_missing_type(self):
        msg = _valid_msg()
        del msg["type"]
        errors = self._validate(msg)
        self.assertTrue(any("type" in e for e in errors), errors)

    def test_missing_ts(self):
        msg = _valid_msg()
        del msg["ts"]
        errors = self._validate(msg)
        self.assertTrue(any("ts" in e for e in errors), errors)

    # --- Bad type enum ---
    def test_bad_type_value(self):
        errors = self._validate(_valid_msg(type="announcement"))
        self.assertTrue(any("type" in e for e in errors), errors)

    # --- Bad ts pattern ---
    def test_bad_ts_no_offset(self):
        errors = self._validate(_valid_msg(ts="2026-07-07T14:30:00"))
        self.assertTrue(any("ts" in e for e in errors), errors)

    def test_bad_ts_utc_z(self):
        errors = self._validate(_valid_msg(ts="2026-07-07T14:30:00Z"))
        self.assertTrue(any("ts" in e for e in errors), errors)

    def test_bad_ts_not_iso(self):
        errors = self._validate(_valid_msg(ts="July 7 2026"))
        self.assertTrue(any("ts" in e for e in errors), errors)

    def test_good_ts_minus_offset(self):
        errors = self._validate(_valid_msg(ts="2026-07-07T14:30:00-06:00"))
        self.assertEqual(errors, [])

    def test_good_ts_plus_offset(self):
        errors = self._validate(_valid_msg(ts="2026-07-07T14:30:00+00:00"))
        self.assertEqual(errors, [])

    # --- Extra fields ---
    def test_extra_field_rejected(self):
        msg = _valid_msg()
        msg["extra_field"] = "oops"
        errors = self._validate(msg)
        self.assertTrue(any("extra_field" in e for e in errors), errors)

    # --- Empty required string ---
    def test_empty_id_rejected(self):
        errors = self._validate(_valid_msg(id=""))
        self.assertTrue(any("id" in e for e in errors), errors)

    def test_empty_from_rejected(self):
        errors = self._validate(_valid_msg(**{"from": ""}))
        self.assertTrue(any("from" in e for e in errors), errors)


class TestBusSend(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.root = _setup_fake_root(self.tmp)
        os.environ["OS_ROOT"] = str(self.root)
        import importlib
        import bus
        bus._reload_paths()
        importlib.reload(bus)
        self.bus = bus

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)
        os.environ.pop("OS_ROOT", None)

    def _send(self, msg: dict):
        """Send msg via bus.cmd_send; return (exit_code, inbox_path)."""
        p = self.tmp / "msg.json"
        p.write_text(json.dumps(msg))

        class Args:
            file = str(p)
        rc = self.bus.cmd_send(Args())
        inbox = self.root / "system" / "bus" / msg.get("to", "") / "inbox"
        return rc, inbox

    # --- Valid round-trip ---
    def test_valid_send_roundtrip(self):
        msg = _valid_msg(id="roundtrip-001", to="storefront.scout", type="memo")
        rc, inbox = self._send(msg)
        self.assertEqual(rc, 0)
        files = list(inbox.glob("*.json"))
        self.assertEqual(len(files), 1)
        saved = json.loads(files[0].read_text())
        self.assertEqual(saved["id"], "roundtrip-001")
        self.assertEqual(saved["to"], "storefront.scout")

    # --- run_id populated from AOS_RUN_ID env var ---
    def test_send_populates_run_id_from_env(self):
        os.environ["AOS_RUN_ID"] = "test-run-abc123"
        try:
            import importlib
            importlib.reload(self.bus)
            self.bus._reload_paths()
            msg = _valid_msg(id="run-id-001", to="storefront.scout")
            rc, inbox = self._send(msg)
        finally:
            os.environ.pop("AOS_RUN_ID", None)
        self.assertEqual(rc, 0)
        files = list(inbox.glob("*.json"))
        saved = json.loads(files[0].read_text())
        self.assertEqual(saved["run_id"], "test-run-abc123")

    def test_send_omits_run_id_when_env_unset(self):
        os.environ.pop("AOS_RUN_ID", None)
        import importlib
        importlib.reload(self.bus)
        self.bus._reload_paths()
        msg = _valid_msg(id="run-id-002", to="storefront.scout")
        rc, inbox = self._send(msg)
        self.assertEqual(rc, 0)
        files = list(inbox.glob("*.json"))
        saved = json.loads(files[0].read_text())
        self.assertNotIn("run_id", saved)

    # --- Unknown recipient rejected ---
    def test_unknown_recipient_rejected(self):
        msg = _valid_msg(to="nonexistent.agent")
        rc, _ = self._send(msg)
        self.assertNotEqual(rc, 0)
        # Check log contains rejection
        log = (self.root / "system" / "logs" / "bus.log").read_text()
        self.assertIn("unknown_recipient", log)

    # --- RFC goes to _open ---
    def test_rfc_to_open_channel(self):
        msg = _valid_msg(id="rfc-001", type="rfc", to="_open", subject="RFC: test proposal")
        p = self.tmp / "rfc001.json"
        p.write_text(json.dumps(msg))

        class Args:
            file = str(p)
        rc = self.bus.cmd_send(Args())
        self.assertEqual(rc, 0)
        open_dir = self.root / "system" / "bus" / "_open"
        files = list(open_dir.glob("*.json"))
        self.assertEqual(len(files), 1)

    # --- Learning type appends exactly one pointer line ---
    def test_learning_appends_exactly_one_line(self):
        recipient = "storefront.scout"
        mem_file = self.root / "memory" / "agents" / f"{recipient}.md"
        # Ensure it doesn't exist yet
        mem_file.unlink(missing_ok=True)

        msg = _valid_msg(
            id="learn-001", type="learning", to=recipient,
            subject="FTS scraping insight"
        )
        rc, _ = self._send(msg)
        self.assertEqual(rc, 0)

        self.assertTrue(mem_file.exists(), "memory file should be created")
        content = mem_file.read_text()
        lines = [l for l in content.splitlines() if "LEARNINGS INTAKE" in l]
        self.assertEqual(len(lines), 1, f"expected exactly 1 pointer line, got: {lines}")

    def test_learning_appends_one_more_line_on_second_send(self):
        """Two learning sends → exactly two pointer lines."""
        recipient = "storefront.scout"
        mem_file = self.root / "memory" / "agents" / f"{recipient}.md"
        mem_file.unlink(missing_ok=True)

        for i in range(2):
            msg = _valid_msg(id=f"learn-{i:03d}", type="learning", to=recipient,
                             subject=f"Insight {i}")
            p = self.tmp / f"learn{i}.json"
            p.write_text(json.dumps(msg))

            class Args:
                file = str(p)
            self.bus.cmd_send(Args())

        content = mem_file.read_text()
        lines = [l for l in content.splitlines() if "LEARNINGS INTAKE" in l]
        self.assertEqual(len(lines), 2)

    # --- Schema errors rejected and logged ---
    def test_malformed_missing_field_rejected_and_logged(self):
        msg = _valid_msg()
        del msg["body"]
        rc, _ = self._send(msg)
        self.assertNotEqual(rc, 0)
        log = (self.root / "system" / "logs" / "bus.log").read_text()
        self.assertIn("rejected", log)

    def test_malformed_bad_type_rejected(self):
        msg = _valid_msg(type="bad_type")
        rc, _ = self._send(msg)
        self.assertNotEqual(rc, 0)

    def test_malformed_bad_ts_rejected(self):
        msg = _valid_msg(ts="not-a-timestamp")
        rc, _ = self._send(msg)
        self.assertNotEqual(rc, 0)

    # --- Atomic write: dest file is valid JSON ---
    def test_written_file_is_valid_json(self):
        msg = _valid_msg(id="json-check-001", to="storefront.scout")
        rc, inbox = self._send(msg)
        self.assertEqual(rc, 0)
        for f in inbox.glob("*.json"):
            loaded = json.loads(f.read_text())
            self.assertEqual(loaded["id"], "json-check-001")

    # --- Learning type not appended for _open or board ---
    def test_learning_to_board_no_pointer(self):
        msg = _valid_msg(id="learn-board-001", type="learning", to="board")
        p = self.tmp / "learnboard.json"
        p.write_text(json.dumps(msg))

        class Args:
            file = str(p)
        rc = self.bus.cmd_send(Args())
        self.assertEqual(rc, 0)
        mem_file = self.root / "memory" / "agents" / "board.md"
        self.assertFalse(mem_file.exists(), "board should not get a memory pointer")

    # --- List command ---
    def test_list_shows_sent_message(self):
        msg = _valid_msg(id="list-001", to="storefront.scout", type="memo")
        rc, inbox = self._send(msg)
        self.assertEqual(rc, 0)

        class Args:
            agent_id = "storefront.scout"
            folder = "inbox"
        import io
        from contextlib import redirect_stdout
        buf = io.StringIO()
        with redirect_stdout(buf):
            self.bus.cmd_list(Args())
        out = buf.getvalue()
        self.assertIn("list-001", out)


class TestBusPropose(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.root = _setup_fake_root(self.tmp)
        os.environ["OS_ROOT"] = str(self.root)
        import importlib
        import bus
        bus._reload_paths()
        importlib.reload(bus)
        self.bus = bus

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)
        os.environ.pop("OS_ROOT", None)

    def _propose(self, **kwargs):
        class Args:
            pass
        a = Args()
        a.__dict__.update({
            "from_": kwargs.get("from_", "executive.orchestrator"),
            "project": kwargs.get("project", "contracting"),
            "subject": kwargs.get("subject", "Draft outreach email"),
            "body": kwargs.get("body", ""),
        })
        return self.bus.cmd_propose(a)

    def test_propose_delivers_task_proposal_to_board_inbox(self):
        rc = self._propose(from_="executive.orchestrator", project="contracting",
                            subject="Draft outreach email")
        self.assertEqual(rc, 0)
        inbox = self.root / "system" / "bus" / "board" / "inbox"
        files = list(inbox.glob("*.json"))
        self.assertEqual(len(files), 1)
        msg = json.loads(files[0].read_text())
        self.assertEqual(msg["type"], "task_proposal")
        self.assertEqual(msg["to"], "board")
        self.assertEqual(msg["from"], "executive.orchestrator")
        self.assertEqual(msg["project"], "contracting")
        self.assertEqual(msg["subject"], "Draft outreach email")
        self.assertEqual(msg["thread"], None)

    def test_propose_rejects_unknown_from_agent(self):
        rc = self._propose(from_="nonexistent.agent")
        self.assertNotEqual(rc, 0)
        inbox = self.root / "system" / "bus" / "board" / "inbox"
        self.assertEqual(list(inbox.glob("*.json")), [])

    def test_propose_rejects_empty_subject(self):
        rc = self._propose(subject="")
        self.assertNotEqual(rc, 0)

    def test_propose_two_calls_produce_two_distinct_files(self):
        rc1 = self._propose(project="contracting", subject="Task A")
        rc2 = self._propose(project="contracting", subject="Task B")
        self.assertEqual(rc1, 0)
        self.assertEqual(rc2, 0)
        inbox = self.root / "system" / "bus" / "board" / "inbox"
        self.assertEqual(len(list(inbox.glob("*.json"))), 2)


# ---------------------------------------------------------------------------
# consult_router.py tests
# ---------------------------------------------------------------------------

class TestConsultRouter(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.root = _setup_fake_root(self.tmp)

        # Build a minimal FTS5 index with agent soul content so routing is testable
        self._build_test_index()

        os.environ["OS_ROOT"] = str(self.root)
        import importlib
        import consult_router
        consult_router._reload_paths()
        importlib.reload(consult_router)
        self.router = consult_router

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)
        os.environ.pop("OS_ROOT", None)

    def _build_test_index(self):
        """Build a small FTS5 index so routing tests can find results."""
        vectors_dir = self.root / "memory" / "vectors"
        vectors_dir.mkdir(parents=True, exist_ok=True)
        db_path = vectors_dir / "index.db"
        conn = sqlite3.connect(str(db_path))
        conn.execute("""
            CREATE VIRTUAL TABLE IF NOT EXISTS docs USING fts5(
                doc_id, collection, agent_id, project, doc_type,
                source_path, content, ingested_at,
                tokenize = "porter unicode61"
            )
        """)
        now = datetime.now(_EDMONTON).isoformat()
        # storefront.scout knows about web scraping
        conn.execute("INSERT INTO docs VALUES (?,?,?,?,?,?,?,?)", (
            "storefront_soul", "agent_souls", "storefront.scout",
            "storefront", "soul", "/fake/SOUL.md",
            "I scrape web pages and monitor product listings. Reliability of web scraping "
            "pipelines is my core competency. I handle network failures and retry logic.",
            now
        ))
        # petty_cash.scout also knows about scraping
        conn.execute("INSERT INTO docs VALUES (?,?,?,?,?,?,?,?)", (
            "pettycash_soul", "agent_souls", "petty_cash.scout",
            "cashclaw", "soul", "/fake/SOUL.md",
            "I research platforms and verify legitimacy using web scraping and automated data "
            "collection. Scraping reliability and anti-bot detection are recurring challenges.",
            now
        ))
        # engineering.editor — products-rnd division, knows about data reliability
        conn.execute("INSERT INTO docs VALUES (?,?,?,?,?,?,?,?)", (
            "james_soul", "agent_souls", "engineering.editor",
            "research_synthesis", "soul", "/fake/SOUL.md",
            "Academic research synthesis. Data reliability, systematic review methodology, "
            "evidence-based analysis. Systematic scraping of academic databases.",
            now
        ))
        # executive.orchestrator — engineering, unrelated to scraping
        conn.execute("INSERT INTO docs VALUES (?,?,?,?,?,?,?,?)", (
            "vera_soul", "agent_souls", "executive.orchestrator",
            "system", "soul", "/fake/SOUL.md",
            "Vera is the orchestration engine and rule engine. I schedule cron jobs and "
            "coordinate agent passes. I do not do web scraping.",
            now
        ))
        conn.commit()
        conn.close()

    def _write_rfc(self, **kwargs) -> Path:
        rfc = {
            "id": "rfc-scraping-001",
            "from": "executive.orchestrator",  # engineering division
            "to": "_open",
            "subject": "RFC: scraping reliability improvements",
            "body": "Our web scraping pipelines have been unreliable. Proposing a retry "
                    "mechanism and circuit breaker pattern for scraping jobs.",
            "thread": None,
            "type": "rfc",
            "ts": _now_ts(),
        }
        rfc.update(kwargs)
        p = self.root / "system" / "bus" / "_open" / f"{rfc['id']}.json"
        p.write_text(json.dumps(rfc))
        return p

    def test_rfc_routes_to_adjacent_agent_outside_division(self):
        """Fixture RFC about 'scraping reliability' should route to agents outside
        the sender's division (executive.orchestrator is in 'engineering')."""
        rfc_path = self._write_rfc()
        rc = self.router.route_rfc(rfc_path, dry_run=True)
        # route_rfc returns 0 on success (even with no recipients if index is empty)
        self.assertEqual(rc, 0)

        # Check: semantic matches should include storefront or petty_cash or research
        # (all outside 'engineering' division)
        semantic = self.router._query_fts5(
            "scraping reliability improvements web pipelines",
            exclude_agent="executive.orchestrator",
            top_n=3
        )
        # At least one result should be outside engineering
        non_engineering_agents = {"storefront.scout", "petty_cash.scout", "engineering.editor"}
        hits_outside = [a for a in semantic if a in non_engineering_agents]
        self.assertTrue(
            len(hits_outside) > 0,
            f"Expected agents outside engineering division, got: {semantic}"
        )

    def test_mandatory_reviewer_eng_lead_for_automation(self):
        """RFC mentioning 'new automation' or 'pipeline' triggers engineering.lead."""
        rfc = {
            "id": "rfc-auto-001",
            "from": "storefront.scout",
            "to": "_open",
            "subject": "RFC: new automation pipeline",
            "body": "Proposing a new automation cron script for daily data pipeline.",
            "thread": None,
            "type": "rfc",
            "ts": _now_ts(),
        }
        manifest = json.loads((self.root / "system" / "manifest.json").read_text())
        mandatory = self.router._get_mandatory_reviewers(rfc, manifest)
        self.assertIn("engineering.lead", mandatory, f"engineering.lead expected in mandatory: {mandatory}")

    def test_mandatory_reviewer_finance_cfo_for_money(self):
        """RFC mentioning 'budget' triggers finance.cfo."""
        rfc = {
            "id": "rfc-money-001",
            "from": "storefront.scout",
            "to": "_open",
            "subject": "RFC: budget increase request",
            "body": "We need more budget to cover API costs and revenue tracking.",
            "thread": None,
            "type": "rfc",
            "ts": _now_ts(),
        }
        manifest = json.loads((self.root / "system" / "manifest.json").read_text())
        mandatory = self.router._get_mandatory_reviewers(rfc, manifest)
        self.assertIn("finance.cfo", mandatory, f"finance.cfo expected in mandatory: {mandatory}")

    def test_mandatory_reviewer_legal_for_external_platform(self):
        """RFC mentioning 'publish' or 'external platform' triggers legal.counsel."""
        rfc = {
            "id": "rfc-legal-001",
            "from": "storefront.scout",
            "to": "_open",
            "subject": "RFC: publish new product on Amazon",
            "body": "Proposing to publish our first product on Amazon marketplace.",
            "thread": None,
            "type": "rfc",
            "ts": _now_ts(),
        }
        manifest = json.loads((self.root / "system" / "manifest.json").read_text())
        mandatory = self.router._get_mandatory_reviewers(rfc, manifest)
        self.assertIn("legal.counsel", mandatory, f"legal.counsel expected in mandatory: {mandatory}")

    def test_rejects_non_rfc_type(self):
        """consult_router should reject messages that are not type: rfc."""
        not_rfc = _valid_msg(type="memo", to="_open")
        p = self.root / "system" / "bus" / "_open" / "not_rfc.json"
        p.write_text(json.dumps(not_rfc))
        rc = self.router.route_rfc(p, dry_run=True)
        self.assertNotEqual(rc, 0)

    def test_rejects_wrong_to_field(self):
        """consult_router should reject RFC not addressed to _open."""
        bad_rfc = _valid_msg(type="rfc", to="executive.planner")
        p = self.root / "system" / "bus" / "_open" / "bad_rfc.json"
        p.write_text(json.dumps(bad_rfc))
        rc = self.router.route_rfc(p, dry_run=True)
        self.assertNotEqual(rc, 0)

    def test_delivers_copies_to_inboxes(self):
        """route_rfc (non-dry) writes copies to recipient inboxes."""
        rfc_path = self._write_rfc()
        # Add engineering.lead keyword to body to trigger mandatory reviewer
        rfc = json.loads(rfc_path.read_text())
        rfc["body"] += " This requires new automation infrastructure."
        rfc_path.write_text(json.dumps(rfc))

        rc = self.router.route_rfc(rfc_path, dry_run=False)
        self.assertEqual(rc, 0)

        # engineering.lead inbox should have a copy
        eng_lead_inbox = self.root / "system" / "bus" / "engineering.lead" / "inbox"
        files = list(eng_lead_inbox.glob("*.json")) if eng_lead_inbox.exists() else []
        self.assertTrue(len(files) >= 1, "engineering.lead inbox should have the RFC copy")


# ---------------------------------------------------------------------------
# board_gateway.sh tests
# ---------------------------------------------------------------------------

class TestBoardGateway(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.root = _setup_fake_root(self.tmp)
        # Create board inbox/processed/verdicts
        (self.root / "system" / "bus" / "board" / "inbox").mkdir(parents=True)
        (self.root / "system" / "bus" / "board" / "processed").mkdir(parents=True)
        (self.root / "system" / "bus" / "board" / "verdicts").mkdir(parents=True)
        self.gateway = _SCRIPTS.parent / "system" / "scripts" / "board_gateway.sh"
        # Use the real gateway script
        self.gateway = Path("/opt/data/agentic-os-root/system/scripts/board_gateway.sh")

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def _write_request(self, req_id: str, requester: str = "storefront.scout",
                       subject: str = "Request: publish product",
                       body: str = "Please approve publishing to Amazon.",
                       ts_offset_secs: int = 0) -> Path:
        """Write a request message to board inbox."""
        board_inbox = self.root / "system" / "bus" / "board" / "inbox"
        ts = datetime.now(_EDMONTON)
        if ts_offset_secs:
            ts = ts - timedelta(seconds=ts_offset_secs)
        ts_str = ts.isoformat()
        ts_safe = ts_str.replace(":", "").replace("+", "p").replace("-", "").replace("T", "T")
        msg = {
            "id": req_id,
            "from": requester,
            "to": "board",
            "subject": subject,
            "body": body,
            "thread": None,
            "type": "request",
            "ts": ts_str,
        }
        fname = f"{ts_safe}-{req_id}.json"
        p = board_inbox / fname
        p.write_text(json.dumps(msg))
        return p

    def _run_gateway(self, args: list[str], stdin: str | None = None) -> subprocess.CompletedProcess:
        env = os.environ.copy()
        env["OS_ROOT"] = str(self.root)
        env["TZ"] = "America/Edmonton"
        env["PYTHON"] = _PYTHON
        result = subprocess.run(
            ["bash", str(self.gateway)] + args,
            capture_output=True, text=True, env=env,
            input=stdin
        )
        return result

    def test_dry_run_card_format(self):
        """board_gateway.sh --dry-run should print a card without sending Telegram."""
        self._write_request("req-001")
        result = self._run_gateway(["--dry-run"])
        self.assertEqual(result.returncode, 0, f"stderr: {result.stderr}")
        out = result.stdout
        self.assertIn("req-001", out)
        self.assertIn("DRY-RUN", out)
        # Card should mention timeout default
        self.assertIn("DENY", out)

    def test_dry_run_card_contains_subject(self):
        """Card should contain the request subject."""
        self._write_request("req-002", subject="RFC: deploy new automation")
        result = self._run_gateway(["--dry-run"])
        self.assertEqual(result.returncode, 0)
        self.assertIn("deploy new automation", result.stdout)

    def test_approve_reply_creates_verdict(self):
        """'approve <id>' reply should create a verdict message in requester inbox."""
        req_id = "req-approve-001"
        requester = "storefront.scout"
        self._write_request(req_id, requester=requester)

        # First, process inbox (dry-run to emit card without Telegram)
        self._run_gateway(["--dry-run"])

        # Now send an approve reply
        result = self._run_gateway(["--reply", f"approve {req_id}"])
        self.assertEqual(result.returncode, 0, f"stderr: {result.stderr}")

        # Check verdict appeared in storefront.scout inbox
        inbox = self.root / "system" / "bus" / requester / "inbox"
        # Also check board processed
        processed = self.root / "system" / "bus" / "board" / "processed"
        verdict_files = (
            list(inbox.glob("*.json")) if inbox.exists() else []
        )
        # Verdict should be in requester inbox OR in verdicts dir (fallback)
        verdicts_dir = self.root / "system" / "bus" / "board" / "verdicts"
        fallback_files = list(verdicts_dir.glob("*.json")) if verdicts_dir.exists() else []
        all_verdict_files = verdict_files + fallback_files
        self.assertTrue(
            len(all_verdict_files) >= 1,
            f"Expected verdict file in inbox or verdicts dir. "
            f"inbox={verdict_files}, verdicts={fallback_files}"
        )
        # Check verdict content
        for vf in all_verdict_files:
            content = json.loads(vf.read_text())
            if "verdict" in content.get("type", ""):
                self.assertEqual(content["type"], "verdict")
                self.assertIn("approved", content["body"].lower() + content["subject"].lower())
                break

    def test_no_reply_creates_deny_verdict(self):
        """'no <id>' reply should create a denied verdict."""
        req_id = "req-deny-001"
        requester = "storefront.scout"
        self._write_request(req_id, requester=requester)
        self._run_gateway(["--dry-run"])

        result = self._run_gateway(["--reply", f"no {req_id}"])
        self.assertEqual(result.returncode, 0, f"stderr: {result.stderr}")

        # Find verdict
        inbox = self.root / "system" / "bus" / requester / "inbox"
        verdicts_dir = self.root / "system" / "bus" / "board" / "verdicts"
        all_files = (
            list(inbox.glob("*.json")) if inbox.exists() else []
        ) + (
            list(verdicts_dir.glob("*.json")) if verdicts_dir.exists() else []
        )
        found_deny = False
        for vf in all_files:
            content = json.loads(vf.read_text())
            if content.get("type") == "verdict":
                if "denied" in content.get("body", "").lower() + content.get("subject", "").lower():
                    found_deny = True
                    break
        self.assertTrue(found_deny, f"Expected denied verdict in: {[f.name for f in all_files]}")

    def test_aged_out_applies_safe_default_and_logs(self):
        """Requests older than BOARD_TIMEOUT_SECS should be denied with a log entry."""
        req_id = "req-aged-001"
        requester = "storefront.scout"
        # Write a request 3 days old (> default 48h timeout)
        self._write_request(req_id, requester=requester, ts_offset_secs=3 * 86400)

        env = os.environ.copy()
        env["OS_ROOT"] = str(self.root)
        env["TZ"] = "America/Edmonton"
        env["PYTHON"] = _PYTHON
        env["BOARD_TIMEOUT_SECS"] = "1"  # 1 second timeout for test

        result = subprocess.run(
            ["bash", str(self.gateway), "--timeout-check"],
            capture_output=True, text=True, env=env
        )
        self.assertEqual(result.returncode, 0, f"stderr: {result.stderr}")
        out = result.stdout
        self.assertIn("TIMEOUT", out)
        self.assertIn(req_id, out)

        # Check log has entry
        log = (self.root / "system" / "logs" / "bus.log").read_text()
        self.assertIn("aged_out", log)
        self.assertIn(req_id, log)

        # Check request was moved to processed
        processed = self.root / "system" / "bus" / "board" / "processed"
        self.assertTrue(
            any(req_id in f.name for f in processed.glob("*.json")),
            "Aged-out request should be in processed"
        )

    def test_dry_run_no_telegram_send(self):
        """Dry-run mode must not invoke send_telegram.sh."""
        self._write_request("req-notelegram-001")
        # We can verify by checking that send_telegram.sh is never called
        # (it would fail in test env anyway due to missing token)
        result = self._run_gateway(["--dry-run"])
        # Should succeed without telegram
        self.assertEqual(result.returncode, 0)
        # Must contain DRY-RUN marker
        self.assertIn("DRY-RUN", result.stdout)

    def test_approve_via_stdin_dry_run(self):
        """In dry-run mode, stdin reply processing works."""
        req_id = "req-stdin-001"
        self._write_request(req_id)
        # Process inbox in dry-run mode with stdin reply
        result = self._run_gateway(["--dry-run"], stdin=f"approve {req_id}\n")
        self.assertEqual(result.returncode, 0, f"stderr: {result.stderr}")
        # Should process the reply
        self.assertIn(req_id, result.stdout)

    def test_log_entry_written_for_send(self):
        """board_gateway.sh should write log entries to bus.log."""
        self._write_request("req-log-001")
        self._run_gateway(["--dry-run"])
        log_path = self.root / "system" / "logs" / "bus.log"
        self.assertTrue(log_path.exists(), "bus.log should be created")
        log = log_path.read_text()
        self.assertIn("board_gateway", log)


# ---------------------------------------------------------------------------
# Integration: bus.py validate CLI
# ---------------------------------------------------------------------------

class TestBusCLI(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.root = _setup_fake_root(self.tmp)

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def _run_bus(self, args: list[str]) -> subprocess.CompletedProcess:
        env = os.environ.copy()
        env["OS_ROOT"] = str(self.root)
        return subprocess.run(
            [_PYTHON, str(_SCRIPTS / "bus.py")] + args,
            capture_output=True, text=True, env=env
        )

    def _write_msg_file(self, msg: dict) -> Path:
        p = self.tmp / f"{msg['id']}.json"
        p.write_text(json.dumps(msg))
        return p

    def test_cli_validate_valid(self):
        msg = _valid_msg(to="storefront.scout")
        p = self._write_msg_file(msg)
        result = self._run_bus(["validate", str(p)])
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("OK", result.stdout)

    def test_cli_validate_invalid(self):
        msg = _valid_msg(to="storefront.scout")
        del msg["subject"]
        p = self._write_msg_file(msg)
        result = self._run_bus(["validate", str(p)])
        self.assertNotEqual(result.returncode, 0)

    def test_cli_send_valid(self):
        msg = _valid_msg(id="cli-send-001", to="storefront.scout")
        p = self._write_msg_file(msg)
        result = self._run_bus(["send", str(p)])
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("SENT", result.stdout)

    def test_cli_send_unknown_recipient(self):
        msg = _valid_msg(id="cli-unk-001", to="ghost.agent")
        p = self._write_msg_file(msg)
        result = self._run_bus(["send", str(p)])
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("REJECTED", result.stderr)

    def test_cli_list_after_send(self):
        msg = _valid_msg(id="cli-list-001", to="storefront.scout")
        self._run_bus(["send", str(self._write_msg_file(msg))])
        result = self._run_bus(["list", "storefront.scout"])
        self.assertEqual(result.returncode, 0)
        self.assertIn("cli-list-001", result.stdout)


# ---------------------------------------------------------------------------
# WP3 — action field tests (schema v2, secops gate)
# ---------------------------------------------------------------------------

def _valid_action_msg(**overrides) -> dict:
    """A valid request message with a well-formed action block."""
    action = {
        "class": "bid_submit",
        "platform": "dealwork.ai",
        "target_url": "https://dealwork.ai/api/v1/jobs/123/bids",
        "value_usd": 25.0,
        "payload_digest": "sha256:" + "a" * 64,
        "payload_path": "data/cashclaw/outbound/bid-123.json",
    }
    action.update(overrides.pop("action_overrides", {}))
    base = _valid_msg(type="request")
    base["action"] = action
    base.update(overrides)
    return base


class TestActionField(unittest.TestCase):
    def _validate(self, msg):
        import importlib.util, sys as _sys
        spec = importlib.util.spec_from_file_location(
            "bus_wp3",
            str(_SCRIPTS / "bus.py"),
        )
        mod = importlib.util.module_from_spec(spec)
        old_root = os.environ.get("OS_ROOT")
        os.environ["OS_ROOT"] = str(_OS_ROOT_REAL)
        spec.loader.exec_module(mod)
        mod._reload_paths()
        errors = mod._validate_message(msg)
        if old_root is None:
            os.environ.pop("OS_ROOT", None)
        else:
            os.environ["OS_ROOT"] = old_root
        return errors

    def test_valid_action_no_errors(self):
        errors = self._validate(_valid_action_msg())
        self.assertEqual(errors, [], errors)

    def test_legacy_msg_no_action_still_valid(self):
        """Messages without an action block must still validate (backward compat)."""
        errors = self._validate(_valid_msg())
        self.assertEqual(errors, [], errors)

    def test_action_missing_class(self):
        msg = _valid_action_msg(action_overrides={"class": None})
        msg["action"].pop("class")
        errors = self._validate(msg)
        self.assertTrue(any("action." in e and "class" in e for e in errors), errors)

    def test_action_bad_class_enum(self):
        errors = self._validate(_valid_action_msg(action_overrides={"class": "wire_transfer"}))
        self.assertTrue(any("action.class" in e for e in errors), errors)

    def test_action_missing_platform(self):
        msg = _valid_action_msg()
        msg["action"].pop("platform")
        errors = self._validate(msg)
        self.assertTrue(any("platform" in e for e in errors), errors)

    def test_action_negative_value_usd(self):
        errors = self._validate(_valid_action_msg(action_overrides={"value_usd": -1.0}))
        self.assertTrue(any("value_usd" in e for e in errors), errors)

    def test_action_bad_digest_format(self):
        errors = self._validate(_valid_action_msg(action_overrides={"payload_digest": "md5:abc"}))
        self.assertTrue(any("payload_digest" in e for e in errors), errors)

    def test_action_digest_correct_length(self):
        """64 hex chars after sha256: must pass."""
        errors = self._validate(_valid_action_msg(
            action_overrides={"payload_digest": "sha256:" + "f" * 64}
        ))
        self.assertEqual(errors, [], errors)

    def test_action_digest_short_hex_rejected(self):
        errors = self._validate(_valid_action_msg(
            action_overrides={"payload_digest": "sha256:" + "a" * 63}
        ))
        self.assertTrue(any("payload_digest" in e for e in errors), errors)

    def test_action_extra_field_rejected(self):
        msg = _valid_action_msg()
        msg["action"]["sneaky"] = "extra"
        errors = self._validate(msg)
        self.assertTrue(any("sneaky" in e for e in errors), errors)

    def test_action_zero_value_usd_ok(self):
        """Non-monetary actions (e.g. deliverable_post) use 0."""
        errors = self._validate(_valid_action_msg(action_overrides={"value_usd": 0}))
        self.assertEqual(errors, [], errors)

    def test_action_empty_payload_path_rejected(self):
        errors = self._validate(_valid_action_msg(action_overrides={"payload_path": ""}))
        self.assertTrue(any("payload_path" in e for e in errors), errors)


# ---------------------------------------------------------------------------
# run_id threading (Task 2)
# ---------------------------------------------------------------------------

def test_log_line_includes_run_id_from_env(tmp_path, monkeypatch):
    """bus.py._log appends run_id=<AOS_RUN_ID> when the env var is set."""
    monkeypatch.setenv("OS_ROOT", str(tmp_path))
    monkeypatch.setenv("AOS_RUN_ID", "test-run-abc123")
    import importlib
    import bus
    importlib.reload(bus)
    bus._reload_paths()

    bus._log("send", "ok", "id=msg1 from=a to=b")

    log_path = tmp_path / "system" / "logs" / "bus.log"
    line = log_path.read_text().strip()
    assert "run_id=test-run-abc123" in line
    assert line.endswith("run_id=test-run-abc123")


def test_log_line_omits_run_id_when_env_unset(tmp_path, monkeypatch):
    """No AOS_RUN_ID set -> no run_id field at all (no bare 'run_id=' either)."""
    monkeypatch.setenv("OS_ROOT", str(tmp_path))
    monkeypatch.delenv("AOS_RUN_ID", raising=False)
    import importlib
    import bus
    importlib.reload(bus)
    bus._reload_paths()

    bus._log("send", "ok", "id=msg1")

    log_path = tmp_path / "system" / "logs" / "bus.log"
    line = log_path.read_text().strip()
    assert "run_id=" not in line


# ---------------------------------------------------------------------------
# Runner
# ---------------------------------------------------------------------------

if __name__ == "__main__":
    unittest.main(verbosity=2)
