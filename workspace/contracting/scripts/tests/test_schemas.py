import json
from pathlib import Path
import pytest
jsonschema = pytest.importorskip("jsonschema")

SCHEMAS = Path(__file__).resolve().parents[2] / "schemas"

def _load(name):
    return json.loads((SCHEMAS / name).read_text())

def test_job_lead_valid():
    lead = {"id": "a1b2", "niche": "ev_chargers", "source": "https://kijiji.ca/x",
            "status": "raw", "job_summary": "EV charger install, garage",
            "location_area": "Mill Woods", "urgency": "this_month",
            "contact": {}, "delivered_to": None,
            "discovered_at": "2026-07-16T07:00:00-06:00",
            "expiry": "2026-07-18T07:00:00-06:00"}
    jsonschema.validate(lead, _load("job_lead.json"))

def test_job_lead_rejects_bad_status():
    lead = {"id": "a1b2", "niche": "ev_chargers", "source": "x", "status": "sold",
            "job_summary": "s", "location_area": "a",
            "discovered_at": "2026-07-16T07:00:00-06:00",
            "expiry": "2026-07-18T07:00:00-06:00"}
    with pytest.raises(jsonschema.ValidationError):
        jsonschema.validate(lead, _load("job_lead.json"))

def test_client_valid():
    client = {"id": "c1", "company": "Sparks Ltd", "niche_fit": "high",
              "pipeline_stage": "prospect", "pricing_model": None,
              "created_at": "2026-07-16T07:00:00-06:00"}
    jsonschema.validate(client, _load("client.json"))
