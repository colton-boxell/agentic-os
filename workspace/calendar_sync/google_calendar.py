#!/usr/bin/env python3
"""google_calendar.py — thin Google Calendar client + auth loader."""
import os


class CalendarAuthError(Exception):
    pass


class CalendarClient:
    """Wraps a googleapiclient Calendar `service`. All methods that mutate the
    calendar act ONLY on events tagged extendedProperties.private.agentic_os."""

    OWNER_PROP = "agentic_os"

    def __init__(self, service, tz, calendar_id="primary"):
        self.service = service
        self.tz = tz
        self.calendar_id = calendar_id

    def list_all_calendar_ids(self):
        res = self.service.calendarList().list().execute()
        return [c["id"] for c in res.get("items", [])]

    def list_busy_raw(self, time_min, time_max):
        out = []
        for cid in self.list_all_calendar_ids():
            res = self.service.events().list(
                calendarId=cid, timeMin=time_min, timeMax=time_max,
                singleEvents=True, orderBy="startTime").execute()
            out.extend(res.get("items", []))
        return out

    def list_owned(self, time_min, time_max):
        # ponytail: no server-side filter — Google's privateExtendedProperty is
        # exact-match only (no wildcards); filter client-side, window is small.
        res = self.service.events().list(
            calendarId=self.calendar_id, timeMin=time_min, timeMax=time_max,
            singleEvents=True).execute()
        owned = {}
        for e in res.get("items", []):
            key = e.get("extendedProperties", {}).get("private", {}).get(self.OWNER_PROP)
            if key:
                owned[key] = e
        return owned

    def to_google_event(self, d):
        event = {
            "summary": d.title,
            "start": {"dateTime": d.start.isoformat(), "timeZone": str(self.tz)},
            "end": {"dateTime": d.end.isoformat(), "timeZone": str(self.tz)},
            "transparency": "opaque",
            "extendedProperties": {"private": {self.OWNER_PROP: d.key}},
        }
        if getattr(d, "description", ""):
            event["description"] = d.description
        return event

    def create(self, d):
        self.service.events().insert(
            calendarId=self.calendar_id, body=self.to_google_event(d)).execute()

    def patch(self, event_id, d):
        self.service.events().patch(
            calendarId=self.calendar_id, eventId=event_id,
            body=self.to_google_event(d)).execute()

    def delete(self, event_id):
        self.service.events().delete(
            calendarId=self.calendar_id, eventId=event_id).execute()


def load_service(creds_path, token_path, scopes):
    from google.oauth2.credentials import Credentials
    from google.auth.transport.requests import Request
    from googleapiclient.discovery import build
    if not os.path.exists(token_path):
        raise CalendarAuthError(
            f"no token at {token_path} — run calendar_auth.py --setup")
    creds = Credentials.from_authorized_user_file(token_path, scopes)
    if not creds.valid:
        if creds.expired and creds.refresh_token:
            creds.refresh(Request())
            with open(token_path, "w") as f:
                f.write(creds.to_json())
        else:
            raise CalendarAuthError("token invalid and not refreshable — re-run --setup")
    return build("calendar", "v3", credentials=creds, cache_discovery=False)
