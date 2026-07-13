import json
import subprocess
import sys
from datetime import date
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import roadmap_status as rs

FIXTURE = """
milestones:
  - id: red_seal
    name: Red Seal 309A exam
    phase: red_seal_prep
    status: in_progress
    target: 2027-01-31
  - id: net_plus
    name: CompTIA Network+
    phase: apprentice
    status: done
    target: 2026-09-30
  - id: blue_seal
    name: Blue Seal coursework
    phase: post_red_seal
    status: pending
    window_start: 2027-02-01
    target: 2029-06-30
    prerequisites: [red_seal]
    actions: ["Enroll at NAIT Continuing Ed"]
  - id: sec_plus
    name: CompTIA Security+
    phase: post_red_seal
    status: pending
    window_start: 2026-10-01
    target: 2027-06-30
    prerequisites: [net_plus]
    actions: ["Book SY0-701 exam"]
  - id: bicsi
    name: BICSI Installer
    phase: post_red_seal
    status: pending
"""


@pytest.fixture
def roadmap(tmp_path):
    p = tmp_path / "ROADMAP.yaml"
    p.write_text(FIXTURE)
    return p


def test_load_roadmap_returns_milestones(roadmap):
    ms = rs.load_roadmap(roadmap)
    assert [m["id"] for m in ms] == ["red_seal", "net_plus", "blue_seal", "sec_plus", "bicsi"]


def test_load_roadmap_rejects_malformed(tmp_path):
    p = tmp_path / "bad.yaml"
    p.write_text("milestones: {not: a list}")
    with pytest.raises(ValueError):
        rs.load_roadmap(p)


def test_load_roadmap_rejects_bad_status(tmp_path):
    p = tmp_path / "bad.yaml"
    p.write_text("milestones:\n  - {id: x, name: X, phase: apprentice, status: bogus}\n")
    with pytest.raises(ValueError):
        rs.load_roadmap(p)


def test_open_now_requires_window_passed_and_prereqs_done(roadmap):
    ms = rs.load_roadmap(roadmap)
    st = rs.compute_status(ms, date(2026, 10, 15))
    # sec_plus window opened 2026-10-01 and its prereq (net_plus) is done
    assert [m["id"] for m in st["open_now"]] == ["sec_plus"]
    # blue_seal prereq red_seal not done -> backlog, not open (even after window)
    st2 = rs.compute_status(ms, date(2027, 3, 1))
    assert "blue_seal" not in [m["id"] for m in st2["open_now"]]


def test_upcoming_30d(roadmap):
    ms = rs.load_roadmap(roadmap)
    st = rs.compute_status(ms, date(2026, 9, 15))
    assert [m["id"] for m in st["upcoming_30d"]] == ["sec_plus"]


def test_buckets(roadmap):
    ms = rs.load_roadmap(roadmap)
    st = rs.compute_status(ms, date(2026, 9, 15))
    assert [m["id"] for m in st["in_progress"]] == ["red_seal"]
    assert [m["id"] for m in st["done"]] == ["net_plus"]
    assert "bicsi" in [m["id"] for m in st["backlog"]]  # no window_start


def test_phase_line_names_nearest_target(roadmap):
    ms = rs.load_roadmap(roadmap)
    st = rs.compute_status(ms, date(2026, 7, 12))
    assert st["phase_line"] == "Phase: Red Seal prep — Red Seal 309A exam target in 203 days"


def test_unknown_prereq_warns(tmp_path):
    p = tmp_path / "r.yaml"
    p.write_text("milestones:\n  - {id: a, name: A, phase: apprentice, status: pending, prerequisites: [ghost]}\n")
    st = rs.compute_status(rs.load_roadmap(p), date(2026, 7, 12))
    assert any("ghost" in w for w in st["warnings"])


def test_cli_json(roadmap):
    out = subprocess.run(
        [sys.executable, str(Path(rs.__file__)), "--roadmap", str(roadmap),
         "--date", "2026-10-15", "--format", "json"],
        capture_output=True, text=True)
    assert out.returncode == 0
    data = json.loads(out.stdout)
    assert data["open_now"][0]["id"] == "sec_plus"


def test_cli_malformed_exits_1(tmp_path):
    p = tmp_path / "bad.yaml"
    p.write_text("milestones: 3")
    out = subprocess.run(
        [sys.executable, str(Path(rs.__file__)), "--roadmap", str(p), "--format", "json"],
        capture_output=True, text=True)
    assert out.returncode == 1
    assert out.stderr.strip()
