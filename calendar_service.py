# utils/calendar_service.py
import os
import json
from google.oauth2.credentials import Credentials
from google.auth.transport.requests import Request
from google_auth_oauthlib.flow import InstalledAppFlow
from googleapiclient.discovery import build
from datetime import datetime, timedelta, time as dt_time
import pytz

SCOPES = ["https://www.googleapis.com/auth/calendar.events"]

# Adjust timezone as needed
TIMEZONE = os.getenv("TIMEZONE", "Asia/Kolkata")

def ensure_google_credentials():
    """
    Ensures we have valid credentials.
    Will launch local browser OAuth flow if token.json not present.
    Returns google.oauth2.credentials.Credentials or None.
    """
    creds = None
    token_path = "token.json"
    client_secrets_file = os.getenv("GOOGLE_OAUTH_CLIENT_SECRETS", "credentials.json")

    if os.path.exists(token_path):
        creds = Credentials.from_authorized_user_file(token_path, scopes=SCOPES)

    if not creds or not creds.valid:
        if creds and creds.expired and creds.refresh_token:
            try:
                creds.refresh(Request())
            except Exception:
                creds = None
        if not creds:
            if not os.path.exists(client_secrets_file):
                raise FileNotFoundError(
                    f"Google OAuth client secrets file ({client_secrets_file}) not found. "
                    "Create OAuth credentials in Google Cloud Console and put the file here."
                )
            flow = InstalledAppFlow.from_client_secrets_file(client_secrets_file, SCOPES)
            creds = flow.run_local_server(port=0)
            # Save credentials
            with open(token_path, "w") as f:
                f.write(creds.to_json())
    return creds

def create_study_events(plan_rows, start_date, creds, calendar_id="primary", extra_note=""):
    """
    plan_rows: list of dicts each containing: day (int), topic (str), hours (float), focus (str), resources (list)
    start_date: datetime.date (first day)
    creds: google Credentials
    """
    service = build("calendar", "v3", credentials=creds)
    created_event_ids = []
    tz = pytz.timezone(TIMEZONE)

    for r in plan_rows:
        # determine event date: start_date + (day - 1)
        day_index = int(r.get("day", 1))
        event_date = start_date + timedelta(days=day_index - 1)

        # default start time 10:00 local, duration hours -> end time
        start_dt = datetime.combine(event_date, dt_time(hour=10, minute=0))
        # localize
        start_dt = tz.localize(start_dt)
        hours = float(r.get("hours", 1))
        end_dt = start_dt + timedelta(hours=hours)

        description_lines = [
            f"Focus: {r.get('focus', '')}",
            "Resources:",
        ]
        resources = r.get("resources", [])
        for res in resources:
            description_lines.append(f"- {res}")
        if extra_note:
            description_lines.append(f"\nNote: {extra_note}")

        event = {
            "summary": f"Study: {r.get('topic', 'Topic')}",
            "description": "\n".join(description_lines),
            "start": {"dateTime": start_dt.isoformat(), "timeZone": TIMEZONE},
            "end": {"dateTime": end_dt.isoformat(), "timeZone": TIMEZONE},
        }

        created = service.events().insert(calendarId=calendar_id, body=event).execute()
        created_event_ids.append(created.get("id"))
    return created_event_ids
