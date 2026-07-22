import os, sys, json, tempfile
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo
sys.path.insert(0, os.path.join(
    os.environ.get("OS_ROOT", "/opt/data/agentic-os-root"),
    "workspace", "calendar_sync"))
import calendar_sync as cs  # noqa: E402
import event_sources as es  # noqa: E402

TZ = ZoneInfo("America/Edmonton")

def _d(key):
    return es.DesiredEvent(key, "T", datetime(2026, 7, 25, 10, 0, tzinfo=TZ),
                           datetime(2026, 7, 25, 11, 0, tzinfo=TZ), "x")

class _RecordingClient:
    def __init__(self, owned):
        self._owned = owned; self.created = []; self.patched = []; self.deleted = []
    def list_owned(self, a, b): return self._owned
    def create(self, d): self.created.append(d.key)
    def patch(self, eid, d): self.patched.append(d.key)
    def delete(self, eid): self.deleted.append(eid)

def test_reconcile_creates_patches_deletes():
    owned = {"keep:1": {"id": "e_keep"}, "stale:1": {"id": "e_stale"}}
    client = _RecordingClient(owned)
    clear = [_d("new:1"), _d("keep:1")]        # new -> create, keep -> patch
    conflicting = []                            # stale:1 not desired -> delete
    res = cs.reconcile(client, clear, conflicting, "t0", "t1", dry_run=False)
    assert res["created"] == ["new:1"]
    assert res["patched"] == ["keep:1"]
    assert client.deleted == ["e_stale"]

def test_reconcile_deletes_now_conflicting_owned():
    owned = {"c:1": {"id": "e_c"}}
    client = _RecordingClient(owned)
    res = cs.reconcile(client, [], [_d("c:1")], "t0", "t1", dry_run=False)
    assert client.deleted == ["e_c"]           # was created, now conflicts

def test_dry_run_writes_nothing():
    client = _RecordingClient({"stale:1": {"id": "e"}})
    cs.reconcile(client, [_d("new:1")], [], "t0", "t1", dry_run=True)
    assert client.created == [] and client.deleted == []

def test_new_conflicts_dedupe():
    p = str(Path(tempfile.mkdtemp()) / "state.json")
    assert cs.new_conflicts({"a", "b"}, p) == sorted(["a", "b"])
    assert cs.new_conflicts({"a", "b"}, p) == []          # already alerted
    assert cs.new_conflicts({"a", "b", "c"}, p) == ["c"]  # only the new one
    assert cs.new_conflicts({"a"}, p) == []               # b,c cleared; a still known
