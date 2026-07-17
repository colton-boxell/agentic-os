import sys
from datetime import datetime, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from qualify import score_signal, qualify, expire_leads

NOW = datetime.fromisoformat("2026-07-16T07:00:00-06:00")
CFG = {"qualify_threshold": 60, "expiry_hours": 48, "niche": "ev_chargers",
       "niche_label": "EV charger installs"}

def _sig(sid="abc123def456", summary="Need EV charger installed, have permit",
         urgency="this_month", area="Mill Woods"):
    return {"id": sid, "niche": "ev_chargers", "source": f"https://kijiji.ca/{sid}",
            "job_summary": summary, "location_area": area, "urgency": urgency,
            "discovered_at": NOW.isoformat()}

def test_score_rewards_niche_terms_and_urgency():
    hot = score_signal(_sig(urgency="asap"), CFG["niche_label"])
    cold = score_signal(_sig(summary="general electrical question", urgency="unknown"), CFG["niche_label"])
    assert hot > cold and hot >= 60

def test_qualify_promotes_and_dedupes():
    existing = [{"id": "abc123def456", "status": "qualified"}]
    out = qualify([_sig(), _sig(sid="fresh0000001")], existing, CFG, NOW)
    assert [l["id"] for l in out] == ["fresh0000001"]
    lead = out[0]
    assert lead["status"] == "qualified" and lead["contact"] == {}
    assert lead["expiry"] == (NOW + timedelta(hours=48)).isoformat()

def test_below_threshold_not_promoted():
    weak = _sig(sid="weak00000001", summary="misc question", urgency="unknown")
    assert qualify([weak], [], CFG, NOW) == []

def test_synonym_signal_qualifies():
    s = _sig(sid="tesla0000001", summary="Looking for electrician quote, Tesla wall connector", urgency="flexible", area="Windermere")
    assert score_signal(s, CFG["niche_label"]) >= 60

def test_expire_leads():
    stale = {"id": "x", "status": "qualified", "expiry": (NOW - timedelta(hours=1)).isoformat()}
    fresh = {"id": "y", "status": "qualified", "expiry": (NOW + timedelta(hours=1)).isoformat()}
    delivered = {"id": "z", "status": "delivered", "expiry": (NOW - timedelta(hours=9)).isoformat()}
    n = expire_leads([stale, fresh, delivered], NOW)
    assert n == 1 and stale["status"] == "expired" and delivered["status"] == "delivered"
