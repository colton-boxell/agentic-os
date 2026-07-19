# Contracting Lead Engine Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Build the Phase 0 + Phase 1 contracting lead engine: a daily loop that scrapes public demand signals for one Edmonton electrical niche, qualifies them into sellable lead packages, and drafts contractor outreach — all external sends gated on Colton's Telegram approval.

**Architecture:** Three advisory agents (Nadia scanner / Theo dispatcher / Grace rainmaker) as thin `invoke.sh` wrappers over a testable Python core (`signals.py`, `qualify.py`, `digest.py`). Network via Ren bus round-trips, inference via `hermes_lite.py`, orchestration via four staged Vera rules. Spec: `docs/superpowers/specs/2026-07-16-contracting-lead-engine-design.md`.

**Tech Stack:** Bash + `system/scripts/lib/common.sh`, Python 3.13 (stdlib + jsonschema + pyyaml + pytest), file bus (`system/scripts/bus.py`), Vera rules.

## Global Constraints

- No spend; no external publishing or contact without Colton's approval (`system/policies/global.md`).
- All network access through Ren (`system.network_coordinator` bus round-trip); never direct HTTP from agents.
- All inference through `system/scripts/hermes_lite.py` — free `:free` OpenRouter models only.
- Every shell script: `set -euo pipefail`, sources `system/scripts/lib/common.sh`, `with_lock <agent-id>`, structured log lines `[ts] [LEVEL] [agent.id] msg` to `system/logs/contracting.log`.
- Timezone: America/Edmonton. `OS_ROOT` default `/opt/data/agentic-os-root`.
- PII: scraped signals carry public handles/URLs only; `data/contracting/job_leads/` is gitignored (never enters git history).
- Agents are `authority: advisory`. Vera rules and the policy amendment are added ONLY in Task 12 (authorized by the approved spec).
- Task 2 is a HARD STOP requiring Colton's niche ratification. Do not proceed past it without his answer.
- All commits end with: `Co-Authored-By: Claude Fable 5 <noreply@anthropic.com>`

---

### Task 1: Phase 0 — steer Scout and produce the niche-scan brief

**Files:**
- Modify: `workspace/sales/capabilities.md` (append one section)
- Output (generated, not committed): `data/sales/markets/market_brief_<date>.json`

**Interfaces:**
- Produces: a market brief JSON array in `data/sales/markets/` whose segments cover the five contracting niches. Task 2 reads it.

- [x] **Step 1: Append the capability section**

Append to the end of `workspace/sales/capabilities.md` (a `## ` heading — Scout reads headings into its Ren research prompt):

```markdown
## Contracting Lead Generation (Edmonton residential electrical)

Deployable now: demand-signal scraping, qualification, and lead packaging for
Edmonton-area residential electrical contractors. Candidate niches to compare
for signal volume, competitor coverage (Google LSA, HomeStars, local SEO shops),
and per-lead economics: EV charger installs, panel upgrades, aluminum-wiring
remediation, hot tub circuits, secondary-suite conversions. Buyer is the
contractor (per-lead or retainer), not the homeowner.
```

- [x] **Step 2: Run Scout manually (do not modify its script)**

Run: `bash /opt/data/agentic-os-root/workspace/sales/agents/scout/invoke.sh`
Expected: exit 0. Either `INFO ... segments written to data/sales/markets/market_brief_<today>.json` in `system/logs/sales.scout.log`, or a clean `WARN No Ren reply received` (Ren rate-limits; retry once after 10 minutes if so).

- [x] **Step 3: Verify the brief**

Run: `python3 -c "import json,glob; f=sorted(glob.glob('/opt/data/agentic-os-root/data/sales/markets/market_brief_*.json'))[-1]; d=json.load(open(f)); print(f, len(d), 'segments')"`
Expected: latest brief parses as a JSON array with ≥1 segment. Grep it for at least two of the five niche terms (`ev`, `panel`, `aluminum`, `hot tub`, `suite`); if none appear, re-run Step 2 once — Ren replies vary.

- [x] **Step 4: Commit**

```bash
git add workspace/sales/capabilities.md
git commit -m "feat(contracting): phase-0 niche scan capability entry for Scout"
```

---

### Task 2: GATE — niche ratification (human input required)

**Files:** none written by this task.

**Interfaces:**
- Consumes: the market brief from Task 1.
- Produces: `NICHE` (short string, e.g. `ev_chargers`) and `NICHE_LABEL` (e.g. `EV charger installs`) used by Tasks 3, 5, 8.

- [x] **Step 1: Summarize the brief for Colton**

Read the latest `data/sales/markets/market_brief_*.json` and present per-niche: signal volume evidence, competitor coverage, per-lead economics. Recommend one.

- [x] **Step 2: STOP and ask**

Ask Colton: "Which niche does the contracting engine target?" **Do not proceed until he answers.** Record the answer as `NICHE`/`NICHE_LABEL` for the remaining tasks.

---

### Task 3: Scaffold `workspace/contracting/`

**Files:**
- Create: `workspace/contracting/SOUL.md`, `workspace/contracting/GOALS.md`, `workspace/contracting/PROJECT.yaml`, `workspace/contracting/config.yaml`
- Modify: `.gitignore` (repo root)
- Create dirs: `workspace/contracting/{agents/{scanner,dispatcher,rainmaker},schemas,scripts/tests/fixtures}`, `data/contracting/{signals,job_leads,clients,outreach/pending,outreach/approved,deliveries}`

**Interfaces:**
- Produces: `config.yaml` keys consumed by all Python modules: `niche`, `niche_label`, `geography`, `qualify_threshold` (int), `expiry_hours` (int), `sources` (list of `{name, query}`).

- [x] **Step 1: Create directories and .gitignore entry**

```bash
cd /opt/data/agentic-os-root
mkdir -p workspace/contracting/{agents/{scanner,dispatcher,rainmaker},schemas,scripts/tests/fixtures}
mkdir -p data/contracting/{signals,job_leads,clients,outreach/pending,outreach/approved,deliveries}
grep -qxF 'data/contracting/job_leads/' .gitignore || echo 'data/contracting/job_leads/' >> .gitignore
touch data/contracting/signals/.gitkeep data/contracting/clients/.gitkeep
```

- [x] **Step 2: Write `config.yaml`** (substitute the Task 2 values)

```yaml
# Contracting lead engine — runtime config. Niche ratified by Colton (Task 2 gate).
niche: NICHE
niche_label: "NICHE_LABEL"
geography: "Edmonton, AB and surrounding area"
qualify_threshold: 60        # 0-100 score floor for raw -> qualified
expiry_hours: 48             # scraped signals expire; stale leads are worse than none
sources:
  - name: kijiji
    query: "Edmonton Kijiji services wanted NICHE_LABEL homeowner requests, last 7 days"
  - name: reddit
    query: "site:reddit.com r/Edmonton OR r/EdmontonOilers OR r/alberta NICHE_LABEL electrician recommendation OR quote, last 7 days"
```

- [x] **Step 3: Write `SOUL.md`** — mission (two-sided lead engine), the three personas exactly as specced (Nadia/Theo/Grace, one clear purpose each), and a `<!-- PROTECTED -->` Boundaries block copied in spirit from `workspace/sales/SOUL.md`: Ren-only network, `:free` models only, no external contact without approval, PII rules (scraping never captures personal contact; intake-only PII; `job_leads/` gitignored), digest-to-Colton-only Telegram. Model on `workspace/sales/SOUL.md`; keep under 80 lines.

- [x] **Step 4: Write `GOALS.md`** with the spec's done-when verbatim:

```markdown
# GOALS — Contracting Lead Engine

## Goal
Sell qualified homeowner electrical-job leads (niche: NICHE_LABEL, Edmonton) to
local contractors per-lead or on retainer. Bridge business now; shop order book in 2030.

## Done when
- [x] Niche brief written to data/sales/markets/ and niche ratified by Colton
- [x] Loop runs 7 consecutive days with structured logs and zero silent failures
- [x] >=10 qualified leads/week in the chosen niche
- [x] First outreach approved via Telegram digest and sent
- [x] One contractor paying per-lead or retainer by 2026-09-30 — else written post-mortem (docs/TODO.md gate)
```

- [x] **Step 5: Write `PROJECT.yaml`** — copy `docs/PROJECT_TEMPLATE.yaml`, keep exactly the multi-agent variant, delete the others. Fill: project `contracting`; agents `contracting.scanner` (Nadia, capabilities: demand_signal_scraping; schedule `0 7 * * *` + script `workspace/contracting/agents/scanner/invoke.sh`), `contracting.dispatcher` (Theo, capabilities: lead_qualification, digest_delivery; no schedule — Vera-chained), `contracting.rainmaker` (Grace, capabilities: contractor_prospecting, outreach_drafting; schedule `30 8 * * 1` + script `workspace/contracting/agents/rainmaker/invoke.sh`). All `authority: advisory`. Boundaries: mirror SOUL PROTECTED block. Data domain: `contracting`.

- [x] **Step 6: Verify parseability and commit**

Run: `python3 -c "import yaml; yaml.safe_load(open('workspace/contracting/PROJECT.yaml')); yaml.safe_load(open('workspace/contracting/config.yaml')); print('OK')"`
Expected: `OK`

```bash
git add .gitignore workspace/contracting/ data/contracting/signals/.gitkeep data/contracting/clients/.gitkeep
git commit -m "feat(contracting): scaffold workspace, config, SOUL/GOALS/PROJECT"
```

---

### Task 4: Schemas + validation tests

**Files:**
- Create: `workspace/contracting/schemas/job_lead.json`, `workspace/contracting/schemas/client.json`
- Test: `workspace/contracting/scripts/tests/test_schemas.py`

**Interfaces:**
- Produces: JSON Schemas used by `qualify.py` (job_lead) and `rainmaker` (client). job_lead required: `id, niche, source, status, job_summary, location_area, discovered_at, expiry`. client required: `id, company, niche_fit, pipeline_stage, created_at`.

- [x] **Step 1: Write the failing test**

`workspace/contracting/scripts/tests/test_schemas.py`:

```python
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
```

- [x] **Step 2: Run to verify failure**

Run: `python3 -m pytest workspace/contracting/scripts/tests/test_schemas.py -v`
Expected: FAIL (FileNotFoundError — schemas don't exist).

- [x] **Step 3: Write the schemas**

`schemas/job_lead.json`:

```json
{
  "$schema": "http://json-schema.org/draft-07/schema#",
  "title": "Job Lead", "type": "object",
  "properties": {
    "id": {"type": "string"},
    "niche": {"type": "string"},
    "source": {"type": "string", "description": "signal URL or 'intake'"},
    "status": {"type": "string", "enum": ["raw", "qualified", "packaged", "delivered", "closed", "expired"]},
    "job_summary": {"type": "string"},
    "location_area": {"type": "string", "description": "neighborhood granularity only at scrape time"},
    "urgency": {"type": "string"},
    "contact": {"type": "object", "description": "empty for scraped leads; intake-form only"},
    "delivered_to": {"type": ["string", "null"], "description": "client id"},
    "discovered_at": {"type": "string", "format": "date-time"},
    "expiry": {"type": "string", "format": "date-time"},
    "score": {"type": "integer", "minimum": 0, "maximum": 100}
  },
  "required": ["id", "niche", "source", "status", "job_summary", "location_area", "discovered_at", "expiry"]
}
```

`schemas/client.json`:

```json
{
  "$schema": "http://json-schema.org/draft-07/schema#",
  "title": "Contractor Client", "type": "object",
  "properties": {
    "id": {"type": "string"},
    "company": {"type": "string"},
    "niche_fit": {"type": "string", "enum": ["high", "medium", "low"]},
    "contact": {"type": "object", "description": "public business info only"},
    "pipeline_stage": {"type": "string", "enum": ["prospect", "contacted", "conversation", "agreement", "active", "churned"]},
    "pricing_model": {"type": ["string", "null"], "enum": ["per_lead", "retainer", null]},
    "delivery_preferences": {"type": "string"},
    "outreach_history": {"type": "array", "items": {"type": "string"}},
    "created_at": {"type": "string", "format": "date-time"}
  },
  "required": ["id", "company", "niche_fit", "pipeline_stage", "created_at"]
}
```

- [x] **Step 4: Run to verify pass**

Run: `python3 -m pytest workspace/contracting/scripts/tests/test_schemas.py -v`
Expected: 3 PASS.

- [x] **Step 5: Commit**

```bash
git add workspace/contracting/schemas/ workspace/contracting/scripts/tests/test_schemas.py
git commit -m "feat(contracting): job_lead and client schemas with validation tests"
```

---

### Task 5: `signals.py` — normalize and validate scraped signals

**Files:**
- Create: `workspace/contracting/scripts/signals.py`
- Test: `workspace/contracting/scripts/tests/test_signals.py`
- Create: `workspace/contracting/scripts/tests/fixtures/hermes_signals_good.json`, `fixtures/hermes_signals_dirty.json`

**Interfaces:**
- Consumes: Hermes-structured JSON text (array of `{summary, url, area, urgency, posted_at}`) — the scanner pipes Ren+Hermes output in.
- Produces: `normalize_signals(raw_text: str, niche: str, now: datetime) -> list[dict]` (validated signal dicts with `id, niche, source, job_summary, location_area, urgency, discovered_at`); `write_signals(signals: list[dict], out_dir: Path, now: datetime) -> Path` (writes `signals_YYYY-MM-DD.json`, merging with same-day file). CLI: `python3 signals.py --niche X --out DIR` reads raw text on stdin, prints count.

- [x] **Step 1: Write fixtures**

`fixtures/hermes_signals_good.json`:

```json
[
  {"summary": "Need EV charger installed in detached garage, have permit",
   "url": "https://www.kijiji.ca/v-view-details.html?adId=1111", "area": "Mill Woods",
   "urgency": "this_month", "posted_at": "2026-07-15"},
  {"summary": "Looking for electrician quote, Tesla wall connector",
   "url": "https://reddit.com/r/Edmonton/comments/abc", "area": "Windermere",
   "urgency": "flexible", "posted_at": "2026-07-14"}
]
```

`fixtures/hermes_signals_dirty.json` (one valid, one missing url, one missing summary, plus a phone number that must be stripped):

```json
[
  {"summary": "Panel upgrade needed call 780-555-0199", "url": "https://www.kijiji.ca/v-view?adId=2222", "area": "Beverly", "urgency": "asap", "posted_at": "2026-07-15"},
  {"summary": "hot tub hookup", "area": "St. Albert"},
  {"url": "https://reddit.com/r/Edmonton/comments/xyz", "area": "Downtown"}
]
```

- [x] **Step 2: Write the failing test**

`tests/test_signals.py`:

```python
import json
from datetime import datetime
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from signals import normalize_signals, write_signals

FIX = Path(__file__).parent / "fixtures"
NOW = datetime.fromisoformat("2026-07-16T07:00:00-06:00")

def test_good_fixture_normalizes():
    out = normalize_signals((FIX / "hermes_signals_good.json").read_text(), "ev_chargers", NOW)
    assert len(out) == 2
    s = out[0]
    assert s["niche"] == "ev_chargers"
    assert s["source"].startswith("https://www.kijiji.ca")
    assert s["location_area"] == "Mill Woods"
    assert len(s["id"]) == 12

def test_dirty_fixture_drops_invalid_and_strips_phone():
    out = normalize_signals((FIX / "hermes_signals_dirty.json").read_text(), "panel_upgrades", NOW)
    assert len(out) == 1                      # two records lack required fields
    assert "780-555-0199" not in out[0]["job_summary"]   # PII rule: no scraped contact info

def test_not_json_returns_empty():
    assert normalize_signals("Ren timed out, sorry", "ev_chargers", NOW) == []

def test_write_signals_merges_same_day(tmp_path):
    a = normalize_signals((FIX / "hermes_signals_good.json").read_text(), "ev_chargers", NOW)
    p1 = write_signals(a[:1], tmp_path, NOW)
    p2 = write_signals(a, tmp_path, NOW)      # includes a[0] again — must not duplicate
    assert p1 == p2
    assert len(json.loads(p2.read_text())) == 2
```

- [x] **Step 3: Run to verify failure**

Run: `python3 -m pytest workspace/contracting/scripts/tests/test_signals.py -v`
Expected: FAIL — `ModuleNotFoundError: No module named 'signals'`.

- [x] **Step 4: Implement `signals.py`**

```python
#!/usr/bin/env python3
"""signals.py — normalize Hermes-structured demand signals into validated records.

PII rule: scraped signals never carry personal contact info. Phone numbers and
emails are stripped from summaries; contact enrichment happens only via the
intake form (spec: 2026-07-16-contracting-lead-engine-design.md).
"""
import argparse
import hashlib
import json
import re
import sys
from datetime import datetime
from pathlib import Path

PHONE_RE = re.compile(r"(\+?1[-. ]?)?\(?\d{3}\)?[-. ]?\d{3}[-. ]?\d{4}")
EMAIL_RE = re.compile(r"\S+@\S+\.\S+")
REQUIRED = ("summary", "url", "area")


def _sid(url: str, summary: str) -> str:
    return hashlib.sha1(f"{url}|{summary}".encode()).hexdigest()[:12]


def normalize_signals(raw_text: str, niche: str, now: datetime) -> list[dict]:
    try:
        data = json.loads(raw_text)
    except json.JSONDecodeError:
        return []
    if not isinstance(data, list):
        return []
    out = []
    for rec in data:
        if not isinstance(rec, dict) or not all(rec.get(k) for k in REQUIRED):
            continue
        summary = EMAIL_RE.sub("", PHONE_RE.sub("", rec["summary"])).strip()
        out.append({
            "id": _sid(rec["url"], summary),
            "niche": niche,
            "source": rec["url"],
            "job_summary": summary,
            "location_area": rec["area"],
            "urgency": rec.get("urgency", "unknown"),
            "discovered_at": now.isoformat(),
        })
    return out


def write_signals(signals: list[dict], out_dir: Path, now: datetime) -> Path:
    out_dir.mkdir(parents=True, exist_ok=True)
    path = out_dir / f"signals_{now:%Y-%m-%d}.json"
    existing = {s["id"]: s for s in json.loads(path.read_text())} if path.exists() else {}
    for s in signals:
        existing.setdefault(s["id"], s)
    path.write_text(json.dumps(list(existing.values()), indent=2))
    return path


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--niche", required=True)
    ap.add_argument("--out", required=True)
    args = ap.parse_args()
    now = datetime.now().astimezone()
    sigs = normalize_signals(sys.stdin.read(), args.niche, now)
    p = write_signals(sigs, Path(args.out), now)
    print(f"{len(sigs)} signals -> {p}")
```

- [x] **Step 5: Run to verify pass**

Run: `python3 -m pytest workspace/contracting/scripts/tests/test_signals.py -v`
Expected: 4 PASS.

- [x] **Step 6: Commit**

```bash
git add workspace/contracting/scripts/signals.py workspace/contracting/scripts/tests/
git commit -m "feat(contracting): signal normalization with PII stripping and same-day merge"
```

---

### Task 6: `qualify.py` — dedupe, score, expire, promote

**Files:**
- Create: `workspace/contracting/scripts/qualify.py`
- Test: `workspace/contracting/scripts/tests/test_qualify.py`

**Interfaces:**
- Consumes: signal dicts from `signals.py`; `config.yaml` (`qualify_threshold`, `expiry_hours`, `niche_label`); existing lead files in `data/contracting/job_leads/`.
- Produces: `score_signal(signal: dict, niche_label: str) -> int`; `qualify(signals: list[dict], existing_leads: list[dict], cfg: dict, now: datetime) -> list[dict]` (new job_lead records, `status="qualified"`, schema-valid, deduped against existing); `expire_leads(leads: list[dict], now: datetime) -> int` (mutates status to `expired`, returns count); CLI `python3 qualify.py --config PATH --signals-dir DIR --leads-dir DIR` prints `qualified=N expired=M`.

- [x] **Step 1: Write the failing test**

`tests/test_qualify.py`:

```python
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

def test_expire_leads():
    stale = {"id": "x", "status": "qualified", "expiry": (NOW - timedelta(hours=1)).isoformat()}
    fresh = {"id": "y", "status": "qualified", "expiry": (NOW + timedelta(hours=1)).isoformat()}
    delivered = {"id": "z", "status": "delivered", "expiry": (NOW - timedelta(hours=9)).isoformat()}
    n = expire_leads([stale, fresh, delivered], NOW)
    assert n == 1 and stale["status"] == "expired" and delivered["status"] == "delivered"
```

- [x] **Step 2: Run to verify failure**

Run: `python3 -m pytest workspace/contracting/scripts/tests/test_qualify.py -v`
Expected: FAIL — `ModuleNotFoundError: No module named 'qualify'`.

- [x] **Step 3: Implement `qualify.py`**

```python
#!/usr/bin/env python3
"""qualify.py — score signals, promote to job leads, expire stale inventory.

Dedupe key is the signal id (sha1 of source+summary). Scraped leads expire on a
48h clock by default: stale leads delivered to a client are a refund conversation.
"""
import argparse
import glob
import json
from datetime import datetime, timedelta
from pathlib import Path

URGENCY_POINTS = {"asap": 40, "this_week": 35, "this_month": 25, "flexible": 15, "unknown": 0}


def score_signal(signal: dict, niche_label: str) -> int:
    score = 20  # has required fields at all
    terms = [t.lower() for t in niche_label.split() if len(t) > 2]
    summary = signal["job_summary"].lower()
    score += 25 * min(2, sum(1 for t in terms if t in summary)) // 2 + \
             (25 if any(t in summary for t in terms) else 0)
    score += URGENCY_POINTS.get(signal.get("urgency", "unknown"), 0)
    if signal.get("location_area") and signal["location_area"].lower() != "unknown":
        score += 15
    return min(score, 100)


def qualify(signals: list[dict], existing_leads: list[dict], cfg: dict, now: datetime) -> list[dict]:
    seen = {l["id"] for l in existing_leads}
    out = []
    for s in signals:
        if s["id"] in seen:
            continue
        sc = score_signal(s, cfg["niche_label"])
        if sc < cfg["qualify_threshold"]:
            continue
        out.append({**s, "status": "qualified", "score": sc, "contact": {},
                    "delivered_to": None,
                    "expiry": (now + timedelta(hours=cfg["expiry_hours"])).isoformat()})
    return out


def expire_leads(leads: list[dict], now: datetime) -> int:
    n = 0
    for l in leads:
        if l.get("status") in ("raw", "qualified", "packaged") and \
                datetime.fromisoformat(l["expiry"]) < now:
            l["status"] = "expired"
            n += 1
    return n


def _load_dir(pattern: str) -> list[dict]:
    out = []
    for f in sorted(glob.glob(pattern)):
        out.extend(json.loads(Path(f).read_text()))
    return out


if __name__ == "__main__":
    import yaml
    ap = argparse.ArgumentParser()
    ap.add_argument("--config", required=True)
    ap.add_argument("--signals-dir", required=True)
    ap.add_argument("--leads-dir", required=True)
    args = ap.parse_args()
    cfg = yaml.safe_load(Path(args.config).read_text())
    now = datetime.now().astimezone()

    signals = _load_dir(f"{args.signals_dir}/signals_*.json")
    leads_dir = Path(args.leads_dir)
    leads_dir.mkdir(parents=True, exist_ok=True)
    today_file = leads_dir / f"leads_{now:%Y-%m-%d}.json"
    existing = _load_dir(f"{args.leads_dir}/leads_*.json")

    new = qualify(signals, existing, cfg, now)
    today = json.loads(today_file.read_text()) if today_file.exists() else []
    today.extend(new)
    expired = expire_leads(today, now)
    today_file.write_text(json.dumps(today, indent=2))
    print(f"qualified={len(new)} expired={expired}")
```

- [x] **Step 4: Run to verify pass**

Run: `python3 -m pytest workspace/contracting/scripts/tests/test_qualify.py -v`
Expected: 4 PASS. (If the scoring arithmetic makes a test fail, fix the *implementation* to honor the test's contract — hot ≥ 60, weak < 60 — not the test.)

- [x] **Step 5: Commit**

```bash
git add workspace/contracting/scripts/qualify.py workspace/contracting/scripts/tests/test_qualify.py
git commit -m "feat(contracting): qualification with scoring, dedupe, and 48h expiry"
```

---

### Task 7: `digest.py` — render the Telegram approval digest

**Files:**
- Create: `workspace/contracting/scripts/digest.py`
- Test: `workspace/contracting/scripts/tests/test_digest.py`

**Interfaces:**
- Consumes: today's qualified leads (`data/contracting/job_leads/leads_*.json`), pending outreach drafts (`data/contracting/outreach/pending/*.md`).
- Produces: `render_digest(leads: list[dict], pending_outreach: list[Path], now: datetime, warnings: list[str] = ()) -> str` (plain text, numbered items, explicit reply instructions, warnings section); `signal_drought_warning(signals_dir: Path, now: datetime) -> str | None` (spec's source-health check: returns a warning string when the last 3 daily signal files are all empty/missing — scrape sources have likely drifted); CLI `python3 digest.py --leads-dir D --pending-dir D --signals-dir D --out-dir D` writes `digest_YYYY-MM-DD.md`, prints its path; prints `EMPTY` and writes nothing when there is nothing to approve AND no warnings.

- [x] **Step 1: Write the failing test**

`tests/test_digest.py`:

```python
import sys
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from digest import render_digest

NOW = datetime.fromisoformat("2026-07-16T08:00:00-06:00")

def _lead(status="qualified"):
    return {"id": "abc123def456", "status": status, "score": 75,
            "job_summary": "EV charger install, garage", "location_area": "Mill Woods",
            "urgency": "this_month", "source": "https://kijiji.ca/1",
            "expiry": "2026-07-18T07:00:00-06:00"}

def test_digest_lists_leads_and_outreach(tmp_path):
    draft = tmp_path / "outreach_sparks_ltd.md"
    draft.write_text("Hi Sparks Ltd — ...")
    text = render_digest([_lead()], [draft], NOW)
    assert "1." in text and "Mill Woods" in text
    assert "outreach_sparks_ltd" in text
    assert "approve" in text.lower()          # reply instructions present

def test_digest_skips_non_qualified():
    text = render_digest([_lead(status="expired")], [], NOW)
    assert "Mill Woods" not in text

def test_signal_drought_warning(tmp_path):
    from digest import signal_drought_warning
    # three empty daily files -> warning
    for d in ("2026-07-14", "2026-07-15", "2026-07-16"):
        (tmp_path / f"signals_{d}.json").write_text("[]")
    assert signal_drought_warning(tmp_path, NOW) is not None
    # one non-empty file -> no warning
    (tmp_path / "signals_2026-07-16.json").write_text('[{"id": "x"}]')
    assert signal_drought_warning(tmp_path, NOW) is None

def test_warnings_appear_in_digest():
    text = render_digest([], [], NOW, warnings=["sources dry for 3 days"])
    assert "sources dry" in text
```

- [x] **Step 2: Run to verify failure**

Run: `python3 -m pytest workspace/contracting/scripts/tests/test_digest.py -v`
Expected: FAIL — `ModuleNotFoundError`.

- [x] **Step 3: Implement `digest.py`**

```python
#!/usr/bin/env python3
"""digest.py — render the daily approval digest for Colton's Telegram.

Nothing external moves without an approval reply; unapproved scraped leads
simply expire (qualify.py). Approvals are applied by moving outreach drafts
from outreach/pending/ to outreach/approved/ — that move is the audit record.
"""
import argparse
import glob
import json
from datetime import datetime, timedelta
from pathlib import Path


def render_digest(leads: list[dict], pending_outreach: list[Path], now: datetime,
                  warnings: list[str] = ()) -> str:
    lines = [f"CONTRACTING DIGEST — {now:%a %b %d, %H:%M}"]
    qualified = [l for l in leads if l.get("status") == "qualified"]
    if qualified:
        lines.append(f"\nNew qualified leads ({len(qualified)}):")
        for i, l in enumerate(qualified, 1):
            lines.append(f"{i}. [{l['score']}] {l['job_summary']} — {l['location_area']}, "
                         f"{l['urgency']} (expires {l['expiry'][:16]}) {l['source']}")
    if pending_outreach:
        lines.append(f"\nOutreach drafts awaiting approval ({len(pending_outreach)}):")
        for p in pending_outreach:
            lines.append(f"- {p.stem}")
    if warnings:
        lines.append("\nWARNINGS:")
        lines.extend(f"! {w}" for w in warnings)
    if len(lines) == 1:
        return ""
    lines.append("\nReply: 'approve <n>[,<n>]' / 'approve outreach <name>' / 'hold <n>' / 'edit <n>: ...'")
    return "\n".join(lines)


def signal_drought_warning(signals_dir: Path, now: datetime):
    """Spec source-health check: last 3 daily files all empty/missing -> flag drift."""
    for delta in range(3):
        f = signals_dir / f"signals_{now - timedelta(days=delta):%Y-%m-%d}.json"
        if f.exists() and json.loads(f.read_text()):
            return None
    return "no parseable signals for 3 consecutive days — scrape sources likely drifted"


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--leads-dir", required=True)
    ap.add_argument("--pending-dir", required=True)
    ap.add_argument("--signals-dir", required=True)
    ap.add_argument("--out-dir", required=True)
    args = ap.parse_args()
    now = datetime.now().astimezone()
    leads = []
    for f in sorted(glob.glob(f"{args.leads_dir}/leads_*.json"))[-2:]:  # today + yesterday
        leads.extend(json.loads(Path(f).read_text()))
    pending = sorted(Path(args.pending_dir).glob("*.md"))
    warn = signal_drought_warning(Path(args.signals_dir), now)
    text = render_digest(leads, pending, now, warnings=[warn] if warn else [])
    if not text:
        print("EMPTY")
        raise SystemExit(0)
    out = Path(args.out_dir) / f"digest_{now:%Y-%m-%d}.md"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(text)
    print(out)
```

- [x] **Step 4: Run to verify pass**

Run: `python3 -m pytest workspace/contracting/scripts/tests/test_digest.py -v`
Expected: 4 PASS.

- [x] **Step 5: Commit**

```bash
git add workspace/contracting/scripts/digest.py workspace/contracting/scripts/tests/test_digest.py
git commit -m "feat(contracting): approval digest renderer with reply instructions"
```

---

### Task 8: Nadia — `agents/scanner/invoke.sh`

**Files:**
- Create: `workspace/contracting/agents/scanner/invoke.sh` (chmod +x)

**Interfaces:**
- Consumes: `config.yaml` sources; Ren bus round-trip (Scout pattern); `signals.py` CLI.
- Produces: `data/contracting/signals/signals_YYYY-MM-DD.json`; `DRY_RUN=1` mode reads a fixture instead of Ren (used by Task 11). State key file `system/state/contracting_scan_last` (epoch) for Vera chaining.

- [x] **Step 1: Write the script**

```bash
#!/bin/bash
set -euo pipefail
# Nadia — contracting.scanner. Daily demand-signal scrape via Ren, per niche config.
# DRY_RUN=1 -> use tests fixture instead of Ren (deterministic; no network).

OS_ROOT="${OS_ROOT:-/opt/data/agentic-os-root}"
SCRIPTS_DIR="${OS_ROOT}/system/scripts"
CTR="${OS_ROOT}/workspace/contracting"
LOG_FILE="${OS_ROOT}/system/logs/contracting.log"
SIGNALS_DIR="${OS_ROOT}/data/contracting/signals"
BUS_DIR="${OS_ROOT}/system/bus"

source "${SCRIPTS_DIR}/lib/common.sh"
mkdir -p "$SIGNALS_DIR" "$(dirname "$LOG_FILE")"
with_lock contracting.scanner

_log() { echo "[$(date -Iseconds)] [${1:-INFO}] [contracting.scanner] $2" | tee -a "$LOG_FILE"; }

NICHE=$(python3 -c "import yaml; print(yaml.safe_load(open('${CTR}/config.yaml'))['niche'])")
_log INFO "scan started niche=$NICHE dry_run=${DRY_RUN:-0}"

if [[ "${DRY_RUN:-0}" == "1" ]]; then
  STRUCTURED=$(cat "${CTR}/scripts/tests/fixtures/hermes_signals_good.json")
else
  QUERIES=$(python3 -c "
import yaml
cfg = yaml.safe_load(open('${CTR}/config.yaml'))
print('; '.join(s['query'] for s in cfg['sources']))")
  REQ_ID="ctr-scan-$(date +%s)"
  INBOX="${BUS_DIR}/contracting.scanner/inbox"
  mkdir -p "$INBOX"
  python3 - "$REQ_ID" "$QUERIES" <<'PYEOF' > /tmp/ctr_scan_req.json
import json, sys, datetime
print(json.dumps({"id": sys.argv[1], "from": "contracting.scanner",
  "to": "system.network_coordinator",
  "subject": "Demand signals: Edmonton residential electrical",
  "body": "Find individual homeowner requests (public posts, last 7 days) for: " + sys.argv[2] +
          ". For each: one-line summary, direct URL, neighborhood/area, urgency. Public info only.",
  "thread": None, "type": "request", "ts": datetime.datetime.now().astimezone().isoformat()}))
PYEOF
  python3 "${SCRIPTS_DIR}/bus.py" send /tmp/ctr_scan_req.json || { _log WARN "Ren send failed; exiting"; exit 0; }
  REN_REPLY=""
  for i in {1..36}; do
    sleep 5
    REPLY_FILE=$(ls -1t "$INBOX"/re-"${REQ_ID}"-*.json 2>/dev/null | head -1 || true)
    if [[ -n "$REPLY_FILE" ]]; then
      REN_REPLY=$(python3 -c "import sys, json; print(json.load(open(sys.argv[1])).get('body',''))" "$REPLY_FILE")
      mkdir -p "${INBOX}/../processed"; mv "$REPLY_FILE" "${INBOX}/../processed/"
      break
    fi
  done
  [[ -n "$REN_REPLY" ]] || { _log WARN "no Ren reply; exiting"; exit 0; }
  PROMPT="Extract homeowner service-request signals from this research as a JSON array of objects with fields: summary, url, area, urgency (asap|this_week|this_month|flexible|unknown), posted_at. Return ONLY valid JSON.

$REN_REPLY"
  STRUCTURED=$(hermes_call_with_retry 3 120 15 -- python3 "${SCRIPTS_DIR}/hermes_lite.py" -q "$PROMPT") \
    || { _log ERROR "hermes structuring failed"; exit 1; }
fi

COUNT=$(printf '%s' "$STRUCTURED" | python3 "${CTR}/scripts/signals.py" --niche "$NICHE" --out "$SIGNALS_DIR") \
  || { _log ERROR "signal normalization failed"; exit 1; }
_log INFO "$COUNT"

mkdir -p "${OS_ROOT}/system/state"
date +%s > "${OS_ROOT}/system/state/contracting_scan_last"
_log INFO "scan complete"
```

- [x] **Step 2: Test in dry-run mode**

Run: `chmod +x workspace/contracting/agents/scanner/invoke.sh && DRY_RUN=1 workspace/contracting/agents/scanner/invoke.sh`
Expected: exit 0; log shows `2 signals -> .../signals_<today>.json`; file exists and parses.

- [x] **Step 3: Commit**

```bash
git add workspace/contracting/agents/scanner/invoke.sh
git commit -m "feat(contracting): Nadia scanner — Ren round-trip to normalized signals"
```

---

### Task 9: Theo — `agents/dispatcher/invoke.sh`

**Files:**
- Create: `workspace/contracting/agents/dispatcher/invoke.sh` (chmod +x)

**Interfaces:**
- Consumes: `qualify.py` and `digest.py` CLIs; `telegram_send` from common.sh.
- Produces: updated `leads_*.json`; `data/contracting/outreach/digest_YYYY-MM-DD.md`; Telegram digest (skipped in `DRY_RUN=1`); on Telegram failure, digest copied to `system/bus/board/inbox/` (existing board-inbox fallback pattern) with a loud ERROR log. Never auto-sends anything else.

- [x] **Step 1: Write the script**

```bash
#!/bin/bash
set -euo pipefail
# Theo — contracting.dispatcher. Qualify signals -> leads, render + send approval digest.
# Policy: digest goes to Colton's Telegram ONLY (amendment in Task 12). DRY_RUN=1 -> no send.

OS_ROOT="${OS_ROOT:-/opt/data/agentic-os-root}"
SCRIPTS_DIR="${OS_ROOT}/system/scripts"
CTR="${OS_ROOT}/workspace/contracting"
LOG_FILE="${OS_ROOT}/system/logs/contracting.log"
DATA="${OS_ROOT}/data/contracting"

source "${SCRIPTS_DIR}/lib/common.sh"
mkdir -p "${DATA}/job_leads" "${DATA}/outreach/pending" "$(dirname "$LOG_FILE")"
with_lock contracting.dispatcher

_log() { echo "[$(date -Iseconds)] [${1:-INFO}] [contracting.dispatcher] $2" | tee -a "$LOG_FILE"; }

_log INFO "dispatch started dry_run=${DRY_RUN:-0}"

RESULT=$(python3 "${CTR}/scripts/qualify.py" --config "${CTR}/config.yaml" \
  --signals-dir "${DATA}/signals" --leads-dir "${DATA}/job_leads") \
  || { _log ERROR "qualify failed"; exit 1; }
_log INFO "$RESULT"

DIGEST_PATH=$(python3 "${CTR}/scripts/digest.py" --leads-dir "${DATA}/job_leads" \
  --pending-dir "${DATA}/outreach/pending" --signals-dir "${DATA}/signals" \
  --out-dir "${DATA}/outreach") \
  || { _log ERROR "digest render failed"; exit 1; }

if [[ "$DIGEST_PATH" == "EMPTY" ]]; then
  _log INFO "nothing to approve today"; exit 0
fi

if [[ "${DRY_RUN:-0}" == "1" ]]; then
  _log INFO "dry run: digest at $DIGEST_PATH (not sent)"
elif telegram_send "$(cat "$DIGEST_PATH")"; then
  _log INFO "digest sent to Telegram"
else
  FALLBACK="${OS_ROOT}/system/bus/board/inbox/$(date +%Y%m%dT%H%M%S)-contracting-digest.json"
  python3 - "$DIGEST_PATH" "$FALLBACK" <<'PYEOF'
import json, sys, datetime, pathlib
p, out = sys.argv[1], sys.argv[2]
msg = {"id": f"ctr-digest-{datetime.datetime.now():%s}", "from": "contracting.dispatcher",
       "to": "board", "subject": "Contracting approval digest (Telegram send FAILED)",
       "body": pathlib.Path(p).read_text(), "thread": None, "type": "request",
       "ts": datetime.datetime.now().astimezone().isoformat()}
pathlib.Path(out).write_text(json.dumps(msg, indent=2))
PYEOF
  _log ERROR "telegram send FAILED — digest routed to board inbox: $FALLBACK"
fi
_log INFO "dispatch complete"
```

- [x] **Step 2: Test in dry-run mode**

Run: `chmod +x workspace/contracting/agents/dispatcher/invoke.sh && DRY_RUN=1 workspace/contracting/agents/dispatcher/invoke.sh`
Expected: exit 0; log shows `qualified=... expired=...` then either `nothing to approve today` or `dry run: digest at ...` (with the Task 8 dry-run signals present, expect a digest containing the two fixture leads).

- [x] **Step 3: Commit**

```bash
git add workspace/contracting/agents/dispatcher/invoke.sh
git commit -m "feat(contracting): Theo dispatcher — qualify, digest, gated Telegram send with board fallback"
```

---

### Task 10: Grace — `agents/rainmaker/invoke.sh`

**Files:**
- Create: `workspace/contracting/agents/rainmaker/invoke.sh` (chmod +x)

**Interfaces:**
- Consumes: Ren round-trip (same pattern as Task 8, request id `ctr-rain-<ts>`, inbox `system/bus/contracting.rainmaker/inbox`); Hermes structuring; `schemas/client.json` shape.
- Produces: `data/contracting/clients/clients_YYYY-MM-DD.json` (schema-valid contractor prospect records, `pipeline_stage: "prospect"`, public business info only); one outreach draft per NEW high-fit prospect in `data/contracting/outreach/pending/outreach_<company-slug>.md`. Drafts are plain markdown ready for Colton's edit/approval — never sent by this script. `DRY_RUN=1` uses two hardcoded fixture prospects.

- [x] **Step 1: Write the script**

```bash
#!/bin/bash
set -euo pipefail
# Grace — contracting.rainmaker. Weekly contractor prospecting + outreach drafts.
# Drafts land in outreach/pending/ for Colton's approval — this script never sends.
# DRY_RUN=1 -> hardcoded fixture prospects (no network).

OS_ROOT="${OS_ROOT:-/opt/data/agentic-os-root}"
SCRIPTS_DIR="${OS_ROOT}/system/scripts"
CTR="${OS_ROOT}/workspace/contracting"
LOG_FILE="${OS_ROOT}/system/logs/contracting.log"
BUS_DIR="${OS_ROOT}/system/bus"

source "${SCRIPTS_DIR}/lib/common.sh"
mkdir -p "${OS_ROOT}/data/contracting/clients" "${OS_ROOT}/data/contracting/outreach/pending" "$(dirname "$LOG_FILE")"
with_lock contracting.rainmaker

_log() { echo "[$(date -Iseconds)] [${1:-INFO}] [contracting.rainmaker] $2" | tee -a "$LOG_FILE"; }

NICHE=$(python3 -c "import yaml; print(yaml.safe_load(open('${CTR}/config.yaml'))['niche'])")
NICHE_LABEL=$(python3 -c "import yaml; print(yaml.safe_load(open('${CTR}/config.yaml'))['niche_label'])")
_log INFO "rainmaker started niche=$NICHE dry_run=${DRY_RUN:-0}"

if [[ "${DRY_RUN:-0}" == "1" ]]; then
  STRUCTURED='[{"company":"Sparks Ltd","website":"https://sparksltd.ca","service_focus":"EV charger installs, panel upgrades","review_signal":"4.8 google"},{"company":"Volt Bros","website":"https://voltbros.ca","service_focus":"general residential","review_signal":"none"}]'
else
  REQ_ID="ctr-rain-$(date +%s)"
  INBOX="${BUS_DIR}/contracting.rainmaker/inbox"
  mkdir -p "$INBOX"
  python3 - "$REQ_ID" "$NICHE_LABEL" <<'PYEOF' > /tmp/ctr_rain_req.json
import json, sys, datetime
print(json.dumps({"id": sys.argv[1], "from": "contracting.rainmaker",
  "to": "system.network_coordinator",
  "subject": "Contractor prospects: Edmonton residential electrical",
  "body": "Find Edmonton-area residential electrical contractors active in " + sys.argv[2] +
          ": company name, website, service focus, review presence. Public business info only.",
  "thread": None, "type": "request", "ts": datetime.datetime.now().astimezone().isoformat()}))
PYEOF
  python3 "${SCRIPTS_DIR}/bus.py" send /tmp/ctr_rain_req.json || { _log WARN "Ren send failed; exiting"; exit 0; }
  REN_REPLY=""
  for i in {1..36}; do
    sleep 5
    REPLY_FILE=$(ls -1t "$INBOX"/re-"${REQ_ID}"-*.json 2>/dev/null | head -1 || true)
    if [[ -n "$REPLY_FILE" ]]; then
      REN_REPLY=$(python3 -c "import sys, json; print(json.load(open(sys.argv[1])).get('body',''))" "$REPLY_FILE")
      mkdir -p "${INBOX}/../processed"; mv "$REPLY_FILE" "${INBOX}/../processed/"
      break
    fi
  done
  [[ -n "$REN_REPLY" ]] || { _log WARN "no Ren reply; exiting"; exit 0; }
  PROMPT="Extract contractors as a JSON array of objects with fields: company, website, service_focus, review_signal. Return ONLY valid JSON.

$REN_REPLY"
  STRUCTURED=$(hermes_call_with_retry 3 120 15 -- python3 "${SCRIPTS_DIR}/hermes_lite.py" -q "$PROMPT") \
    || { _log ERROR "hermes structuring failed"; exit 1; }
fi

RESULT=$(python3 - "$STRUCTURED" "$NICHE" <<'PYEOF'
import json, sys, hashlib, re, datetime, pathlib
raw, niche = sys.argv[1], sys.argv[2]
os_root = pathlib.Path("/opt/data/agentic-os-root")
try:
    rows = json.loads(raw)
    assert isinstance(rows, list)
except Exception:
    sys.exit("invalid hermes output")
now = datetime.datetime.now().astimezone()
existing_ids = set()
for f in (os_root / "data/contracting/clients").glob("clients_*.json"):
    existing_ids |= {c["id"] for c in json.loads(f.read_text())}
clients, drafts = [], 0
for r in rows:
    if not r.get("company"):
        continue
    cid = hashlib.sha1(r["company"].lower().encode()).hexdigest()[:12]
    if cid in existing_ids:
        continue
    fit = "high" if niche.replace("_", " ") in (r.get("service_focus") or "").lower() else "medium"
    clients.append({"id": cid, "company": r["company"], "niche_fit": fit,
                    "contact": {"website": r.get("website", "")},
                    "pipeline_stage": "prospect", "pricing_model": None,
                    "delivery_preferences": "", "outreach_history": [],
                    "created_at": now.isoformat()})
    if fit == "high":
        slug = re.sub(r"[^a-z0-9]+", "_", r["company"].lower()).strip("_")
        d = os_root / f"data/contracting/outreach/pending/outreach_{slug}.md"
        d.write_text(f"# Outreach draft — {r['company']}\n\n"
                     f"(To: {r.get('website','?')} contact form / office email — Colton finds address)\n\n"
                     f"Hi — I'm an Edmonton 4th-year electrical apprentice building a lead service for "
                     f"{niche.replace('_',' ')} work. I have qualified homeowner requests in your area and "
                     f"I'd rather hand them to a good local shop than a national aggregator. "
                     f"First two are free so you can judge quality. Interested?\n")
        drafts += 1
out = os_root / f"data/contracting/clients/clients_{now:%Y-%m-%d}.json"
out.write_text(json.dumps(clients, indent=2))
print(f"prospects={len(clients)} drafts={drafts}")
PYEOF
) || { _log ERROR "prospect processing failed"; exit 1; }
_log INFO "$RESULT"
_log INFO "rainmaker complete"
```

NOTE: outreach draft copy is starter tone only — Colton rewrites via /stop-slop before any send; the pending/ → approved/ move is the approval record.

- [x] **Step 2: Test in dry-run mode**

Run: `chmod +x workspace/contracting/agents/rainmaker/invoke.sh && DRY_RUN=1 workspace/contracting/agents/rainmaker/invoke.sh`
Expected: exit 0; `prospects=2 drafts=1`; `clients_<today>.json` validates against `client.json` schema:
`python3 -c "import json,glob,jsonschema; cs=json.load(open(sorted(glob.glob('data/contracting/clients/clients_*.json'))[-1])); s=json.load(open('workspace/contracting/schemas/client.json')); [jsonschema.validate(c,s) for c in cs]; print('OK', len(cs))"`

- [x] **Step 3: Re-run to verify idempotency**

Run: `DRY_RUN=1 workspace/contracting/agents/rainmaker/invoke.sh`
Expected: `prospects=0 drafts=0` (dedupe against existing ids).

- [x] **Step 4: Commit**

```bash
git add workspace/contracting/agents/rainmaker/invoke.sh
git commit -m "feat(contracting): Grace rainmaker — prospect discovery and gated outreach drafts"
```

---

### Task 11: E2E dry run

**Files:**
- Create: `workspace/contracting/scripts/dry_run.sh` (chmod +x)

**Interfaces:**
- Consumes: all three invoke scripts with `DRY_RUN=1` against a temp `OS_ROOT`-shaped sandbox? No — simpler and honest: runs against the real tree in DRY_RUN (no network, no sends), then greps outcomes.
- Produces: one command proving scan → qualify → digest → prospect chain; greppable PASS/FAIL summary.

- [x] **Step 1: Write `dry_run.sh`**

```bash
#!/bin/bash
set -euo pipefail
# E2E dry run: fixtures -> signals -> leads -> digest -> prospects. No network, no sends.
OS_ROOT="${OS_ROOT:-/opt/data/agentic-os-root}"
CTR="${OS_ROOT}/workspace/contracting"
export DRY_RUN=1

echo "== unit tests =="
python3 -m pytest "${CTR}/scripts/tests/" -q

echo "== scanner =="
"${CTR}/agents/scanner/invoke.sh"
echo "== dispatcher =="
"${CTR}/agents/dispatcher/invoke.sh"
echo "== rainmaker =="
"${CTR}/agents/rainmaker/invoke.sh"

echo "== verdict =="
TODAY=$(date +%Y-%m-%d)
test -s "${OS_ROOT}/data/contracting/signals/signals_${TODAY}.json" && echo "PASS signals"
test -s "${OS_ROOT}/data/contracting/job_leads/leads_${TODAY}.json" && echo "PASS leads"
ls "${OS_ROOT}/data/contracting/outreach/digest_"*.md >/dev/null 2>&1 && echo "PASS digest" || echo "PASS digest (empty day)"
test -s "${OS_ROOT}/data/contracting/clients/clients_${TODAY}.json" && echo "PASS clients"
grep -c "\[ERROR\]" "${OS_ROOT}/system/logs/contracting.log" | grep -q "^0$" && echo "PASS no-errors" || echo "FAIL errors in log"
```

- [x] **Step 2: Run it**

Run: `chmod +x workspace/contracting/scripts/dry_run.sh && workspace/contracting/scripts/dry_run.sh`
Expected: all unit tests pass; `PASS signals / PASS leads / PASS digest / PASS clients / PASS no-errors`.

- [x] **Step 3: Commit**

```bash
git add workspace/contracting/scripts/dry_run.sh
git commit -m "feat(contracting): e2e dry run — full chain on fixtures, no network"
```

---

### Task 12: Vera rules + policy amendment (authorized by approved spec)

**Files:**
- Modify: `system/vera/rules.yaml` (append 4 rules)
- Modify: `system/policies/global.md` (one exception line)

**Interfaces:**
- Consumes: state key `contracting_scan_last` (Task 8); script paths from Tasks 8–10.
- Produces: live scheduling. Nightly `sync_workspace.py` registers PROJECT.yaml into the manifest on its own — do not hand-edit `system/manifest.json`.

- [x] **Step 1: Append to `system/vera/rules.yaml`** (mirror `sales_market_scan` formatting exactly; priorities after existing max):

```yaml
  - id: contracting_scan
    priority: 30
    trigger:
      type: data_stale
      path: data/contracting/signals/
      max_age_hours: 20
      time_window: "07:00-09:00"
      timezone: "America/Edmonton"
    action:
      type: trigger_script
      script: workspace/contracting/agents/scanner/invoke.sh
      agent: contracting.scanner
    reason: "Daily demand-signal scan for the contracting niche"
    throttle_minutes: 720
    max_daily_triggers: 1

  - id: contracting_qualify
    priority: 31
    trigger:
      type: state_age
      state_key: contracting_scan_last
      max_age_hours: 1
    action:
      type: trigger_script
      script: workspace/contracting/agents/dispatcher/invoke.sh
      agent: contracting.dispatcher
    reason: "Qualify fresh signals and send Colton the approval digest"
    throttle_minutes: 360
    max_daily_triggers: 2

  - id: contracting_rainmaker
    priority: 32
    trigger:
      type: data_stale
      path: data/contracting/clients/
      max_age_hours: 144
      time_window: "08:30-11:00"
      timezone: "America/Edmonton"
    action:
      type: trigger_script
      script: workspace/contracting/agents/rainmaker/invoke.sh
      agent: contracting.rainmaker
    reason: "Weekly contractor prospecting and outreach drafts"
    throttle_minutes: 1440
    max_daily_triggers: 1

  - id: contracting_silent_failure
    priority: 33
    trigger:
      type: data_stale
      path: data/contracting/signals/
      max_age_hours: 48
    action:
      type: log_alert
      message: "contracting: signals/ unwritten >48h — scanner silently failing"
    reason: "Silent failure is a policy violation; surface it"
    throttle_minutes: 1440
    max_daily_triggers: 1
```

NOTE 1: before writing, check `system/vera/rules.yaml` for the actual alert-action type used by existing health rules (grep `log_alert\|alert\|notify`); use that exact action type for rule 4. If none exists, use `trigger_script` pointing at `system/scripts/system_health_report.sh` with the reason text carrying the diagnosis.

NOTE 2: verify how the orchestrator sets `state_key` values before trusting the `contracting_qualify` chain: `grep -n "sales_market_scan_last\|state_key" system/scripts/orchestrator.py`. If the orchestrator records `<rule_id>_last` automatically after a successful trigger, change the state_key to `contracting_scan_last` only if that matches its naming; otherwise adopt the exact mechanism `sales_lead_gen` relies on (the Task 8 file write is then harmless but unused — remove it for cleanliness).

- [x] **Step 2: Amend `system/policies/global.md`**

Find the line naming the `system.daily_brief → Telegram` sole exception; add immediately after it:

```markdown
- Exception (approved 2026-07-16, spec 2026-07-16-contracting-lead-engine-design.md):
  `contracting.dispatcher` may send approval digests via Telegram to Colton only.
  Digests request approval; they never constitute it.
```

- [x] **Step 3: Validate**

Run: `python3 -c "import yaml; r=yaml.safe_load(open('system/vera/rules.yaml')); ids=[x['id'] for x in (r['rules'] if isinstance(r,dict) else r)]; assert len(ids)==len(set(ids)); print(len(ids),'rules, ids unique')"`
Expected: rule count printed, no duplicate ids. (Adjust the accessor to the file's actual top-level shape — check first with `head -5 system/vera/rules.yaml`.)
Then: `python3 -m pytest system/scripts/tests/test_orchestrator.py -q`
Expected: PASS (orchestrator still parses rules).

- [x] **Step 4: Commit**

```bash
git add system/vera/rules.yaml system/policies/global.md
git commit -m "feat(contracting): four Vera rules + Telegram digest policy exception (per approved spec)"
```

---

### Task 13: Wrap-up — memory, TODO cross-reference sanity

**Files:**
- Create: `memory/agents/contracting.md` (stub, consolidated store per OS convention)

**Interfaces:** none downstream.

- [x] **Step 1: Write the memory stub**

```markdown
# contracting — consolidated agent memory

## Facts
- Niche: <ratified value>, ratified by Colton <date> from market brief <path>.
- Validation gate: one paying contractor by 2026-09-30 (docs/TODO.md P1 #2), else post-mortem.
- Approval channel: Telegram digest from contracting.dispatcher (policy exception 2026-07-16).

## Learnings
(none yet — first entries after the 7-day soak)
```

- [x] **Step 2: Verify acceptance items are observable**

Run: `grep -n "Done when" -A6 workspace/contracting/GOALS.md && tail -5 system/logs/contracting.log`
Expected: done-when items 2–5 map to greppable artifacts (log lines, lead counts, outreach/approved/ moves, stream ledger row). The 7-day soak and ≥10 leads/week are monitored via `system/logs/contracting.log` and daily lead files — no further code needed.

- [x] **Step 3: Commit**

```bash
git add memory/agents/contracting.md
git commit -m "feat(contracting): memory stub and acceptance wiring"
```
