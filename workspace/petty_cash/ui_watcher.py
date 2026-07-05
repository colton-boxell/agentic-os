#!/usr/bin/env python3
"""
User Interviews study watcher.
Logs in, fetches available studies, filters by keyword match,
prints new matches to stdout for the shell wrapper to alert on.
"""
from __future__ import annotations
import json, os, sys, time, requests
from datetime import datetime
from pathlib import Path

BASE_URL  = "https://app.userinterviews.com"
STATE_FILE = Path("/opt/data/agentic-os-root/data/petty_cash/ui_seen_studies.json")
LOG_TAG   = "[ui_watcher]"

# Keywords that flag a study as relevant to a trades/instrumentation/industrial profile.
MATCH_KEYWORDS = [
    "instrumentation", "instrument tech", "control technician", "plc", "scada",
    "oil", "gas", "pipeline", "refinery", "petrochemical",
    "industrial", "manufacturing", "trades", "tradesperson", "skilled trade",
    "electrical", "electrician", "solar", "renewable", "energy",
    "construction", "hvac", "mechanical", "maintenance", "technician",
    "process", "automation", "field service", "apprentice",
    "engineer", "technical", "operator",
]


def log(msg: str) -> None:
    ts = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    print(f"{ts} {LOG_TAG} {msg}", flush=True)


def load_seen() -> set[str]:
    if STATE_FILE.exists():
        try:
            return set(json.loads(STATE_FILE.read_text()))
        except Exception:
            pass
    return set()


def save_seen(seen: set[str]) -> None:
    STATE_FILE.parent.mkdir(parents=True, exist_ok=True)
    tmp = STATE_FILE.with_suffix(".tmp")
    tmp.write_text(json.dumps(sorted(seen)))
    os.replace(tmp, STATE_FILE)


def study_matches(study: dict) -> bool:
    text = " ".join(filter(None, [
        study.get("title", ""),
        study.get("description", ""),
        study.get("short_description", ""),
        study.get("target_audience", ""),
        study.get("screener_description", ""),
        " ".join(study.get("tags", [])),
        " ".join(study.get("industries", [])),
        " ".join(study.get("job_titles", [])),
    ])).lower()
    return any(kw in text for kw in MATCH_KEYWORDS)


def study_id(study: dict) -> str:
    return str(study.get("id") or study.get("uuid") or study.get("slug") or "")


def login(session: requests.Session, email: str, password: str) -> bool:
    """Obtain a session cookie via Django login form."""
    try:
        r = session.get(f"{BASE_URL}/accounts/login/", timeout=15)
        csrf = session.cookies.get("csrftoken", "")
        r = session.post(
            f"{BASE_URL}/accounts/login/",
            data={"email": email, "password": password, "csrfmiddlewaretoken": csrf},
            headers={"Referer": f"{BASE_URL}/accounts/login/", "X-CSRFToken": csrf},
            timeout=15,
            allow_redirects=True,
        )
        # Successful login redirects away from /accounts/login/
        return "login" not in r.url and r.status_code < 400
    except Exception as e:
        log(f"login request failed: {e}")
        return False


def fetch_studies(session: requests.Session) -> list[dict]:
    """Try known API endpoints; return whichever returns a study list."""
    endpoints = [
        "/api/v1/participant/studies/",
        "/api/v1/studies/",
        "/api/participant/studies/",
        "/api/participant/opportunities/",
        "/api/v2/participant/studies/",
        "/api/studies/available/",
    ]
    headers = {"Accept": "application/json", "X-Requested-With": "XMLHttpRequest"}
    for ep in endpoints:
        try:
            r = session.get(f"{BASE_URL}{ep}", headers=headers, timeout=15)
            ct = r.headers.get("content-type", "")
            if r.status_code == 200 and "json" in ct:
                data = r.json()
                if isinstance(data, list) and data:
                    log(f"studies from {ep}: {len(data)}")
                    return data
                if isinstance(data, dict):
                    for key in ("results", "studies", "opportunities", "data"):
                        if isinstance(data.get(key), list):
                            log(f"studies from {ep}.{key}: {len(data[key])}")
                            return data[key]
        except Exception as e:
            log(f"endpoint {ep} error: {e}")
            continue
    return []


def format_alert(study: dict) -> str:
    title      = study.get("title", "Untitled study")
    pay        = (study.get("incentive") or study.get("pay") or
                  study.get("compensation") or study.get("incentive_amount") or "?")
    duration   = (study.get("duration") or study.get("length_minutes") or
                  study.get("session_length") or "?")
    study_type = study.get("type") or study.get("study_type") or ""
    apply_url  = (study.get("apply_url") or study.get("url") or
                  f"{BASE_URL}/studies/{study.get('slug', study.get('id', ''))}")
    lines = [
        f"🎯 New User Interviews study matched your profile",
        f"Title: {title}",
    ]
    if study_type:
        lines.append(f"Type: {study_type}")
    lines += [
        f"Pay: {pay}",
        f"Duration: {duration} min",
        f"Apply: {apply_url}",
    ]
    return "\n".join(lines)


def main() -> int:
    email    = os.environ.get("UI_EMAIL", "")
    password = os.environ.get("UI_PASSWORD", "")
    if not email or not password:
        log("ERROR: UI_EMAIL / UI_PASSWORD not set in environment")
        return 1

    session = requests.Session()
    session.headers["User-Agent"] = (
        "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 "
        "(KHTML, like Gecko) Chrome/124.0 Safari/537.36"
    )

    if not login(session, email, password):
        log("ERROR: login failed — check UI_EMAIL / UI_PASSWORD in .env")
        return 1
    log("login OK")

    studies = fetch_studies(session)
    if not studies:
        log("WARNING: no studies returned — API endpoint may have changed")
        # Exit 0 so cron doesn't fire a failure alert on every run
        return 0

    log(f"fetched {len(studies)} studies")
    seen = load_seen()
    new_matches: list[dict] = []

    for s in studies:
        sid = study_id(s)
        if not sid or sid in seen:
            continue
        seen.add(sid)
        if study_matches(s):
            new_matches.append(s)

    save_seen(seen)

    if new_matches:
        log(f"{len(new_matches)} new matching study(s)")
        for s in new_matches:
            # Print alert text prefixed so the shell wrapper can parse it
            print(f"ALERT:{format_alert(s)}")
    else:
        log("no new matching studies")

    return 0


if __name__ == "__main__":
    sys.exit(main())
