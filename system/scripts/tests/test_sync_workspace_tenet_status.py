"""
test_sync_workspace_tenet_status.py — covers the architecture_audit wiring
added to sync_workspace.py. Does not re-test sync_workspace's existing
registration behavior (untouched by this change).
Run: /opt/hermes/.venv/bin/python3 -m pytest system/scripts/tests/test_sync_workspace_tenet_status.py -v
"""
import json
import sys
import tempfile
import unittest
from pathlib import Path

_SCRIPTS = Path(__file__).parent.parent
sys.path.insert(0, str(_SCRIPTS))

import sync_workspace as sw  # noqa: E402


class TestSetTenetStatus(unittest.TestCase):

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.manifest_path = Path(self.tmp.name) / "manifest.json"
        self.manifest_path.write_text(json.dumps({
            "agents": {"demo.scout": {"name": "Scout", "capabilities": []}}
        }))

    def tearDown(self):
        self.tmp.cleanup()

    def test_sets_gaps_open_when_gaps_present(self):
        sw.set_tenet_status(["demo.scout"], has_gaps=True, manifest_path=self.manifest_path)
        manifest = json.loads(self.manifest_path.read_text())
        self.assertEqual(manifest["agents"]["demo.scout"]["tenet_status"], "gaps_open")

    def test_sets_clean_when_no_gaps(self):
        sw.set_tenet_status(["demo.scout"], has_gaps=False, manifest_path=self.manifest_path)
        manifest = json.loads(self.manifest_path.read_text())
        self.assertEqual(manifest["agents"]["demo.scout"]["tenet_status"], "clean")

    def test_unknown_agent_id_is_skipped_without_error(self):
        sw.set_tenet_status(["ghost.agent"], has_gaps=True, manifest_path=self.manifest_path)
        manifest = json.loads(self.manifest_path.read_text())
        self.assertNotIn("ghost.agent", manifest["agents"])


if __name__ == "__main__":
    unittest.main(verbosity=2)
