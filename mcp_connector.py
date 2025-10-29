# mcp_connector.py
import os
import json
from datetime import datetime, timedelta, time as dt_time
import pytz
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import InstalledAppFlow
from googleapiclient.discovery import build
from google.auth.transport.requests import Request

# Scopes needed to create calendar events
SCOPES = ["https://www.googleapis.com/auth/calendar.events"]
TIMEZONE = os.getenv("TIMEZONE", "Asia/Kolkata")  # adjust or set in .env

def get_fresh_google_credentials(client_secrets_path="credentials.json"):
    """
    Get fresh Google OAuth credentials by launching browser flow every time.
    This allows users to choose which Google account to use each time.
    """
    flow = InstalledAppFlow.from_client_secrets_file(client_secrets_path, SCOPES)
    # Always launch fresh OAuth flow - no token persistence
    creds = flow.run_local_server(port=0, prompt="consent")
    return creds

def list_user_calendars(creds):
    """
    Get list of user's calendars with id and summary.
    Returns list of dicts: [{"id": "cal_id", "summary": "Calendar Name"}, ...]
    """
    try:
        service = build("calendar", "v3", credentials=creds)
        calendars_result = service.calendarList().list().execute()
        calendars = calendars_result.get('items', [])
        
        calendar_options = []
        for cal in calendars:
            # Only include calendars where user can create events
            if cal.get('accessRole') in ['owner', 'writer']:
                calendar_options.append({
                    "id": cal['id'],
                    "summary": cal.get('summary', cal['id']),
                    "primary": cal.get('primary', False)
                })
        
        return calendar_options
    except Exception as e:
        print(f"Error fetching calendars: {e}")
        return [{"id": "primary", "summary": "Primary Calendar", "primary": True}]

def create_study_events(plan_rows, start_date, creds, calendar_id="primary", default_start_hour=18, note=""):
    """
    plan_rows: list of dicts from the LLM plan JSON. Each should have:
        day (int), topic (str), hours (float), focus (str), resources (list)
    start_date: datetime.date object representing day 1
    creds: google.oauth2.credentials.Credentials
    default_start_hour: hour of day to schedule study (24h).
    Returns list of created event ids.
    """
    service = build("calendar", "v3", credentials=creds)
    tz = pytz.timezone(TIMEZONE)
    created_ids = []

    for row in plan_rows:
        try:
            day_index = int(row.get("day", 1))
            event_date = start_date + timedelta(days=day_index - 1)

            # schedule start at default_start_hour local time
            start_dt = datetime.combine(event_date, dt_time(hour=default_start_hour, minute=0))
            start_dt = tz.localize(start_dt)

            hours = float(row.get("hours", 1))
            end_dt = start_dt + timedelta(hours=hours)

            description_lines = [f"Focus: {row.get('focus','')}", ""]
            if row.get("resources"):
                description_lines.append("Resources:")
                for r in row.get("resources", []):
                    description_lines.append(f"- {r}")
            if note:
                description_lines.append(f"\nNote: {note}")

            event = {
                "summary": f"Study: {row.get('topic', 'Topic')}",
                "description": "\n".join(description_lines),
                "start": {"dateTime": start_dt.isoformat(), "timeZone": TIMEZONE},
                "end": {"dateTime": end_dt.isoformat(), "timeZone": TIMEZONE},
            }

            created = service.events().insert(calendarId=calendar_id, body=event).execute()
            created_ids.append(created.get("id"))
        except Exception as e:
            # continue on error but accumulate troubleshooting info
            print(f"[create_study_events] skipped row due to error: {e}")
            continue

    return created_ids
