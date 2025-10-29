import streamlit as st
import json
from datetime import date
from parse import extract_text
from gemini_response import generate_study_plan_json
from mcp_connector import get_fresh_google_credentials, create_study_events, list_user_calendars
import os


def extract_json_from_text(text: str) -> str | None:
    """Find a balanced JSON object substring in `text`.

    This scans from the first '{' and returns the substring that closes the top-level
    object by tracking brace depth while respecting double-quoted strings and escapes.
    Returns None if no balanced JSON object is found.
    """
    try:
        start = text.index("{")
    except ValueError:
        return None

    in_str = False
    escape = False
    depth = 0
    for i in range(start, len(text)):
        ch = text[i]

        if ch == '"' and not escape:
            in_str = not in_str

        if ch == '\\' and not escape:
            escape = True
            # continue to next char without resetting escape here so the next char
            # will see escape=True and be processed then reset
        else:
            escape = False

        if not in_str:
            if ch == '{':
                depth += 1
            elif ch == '}':
                depth -= 1
                if depth == 0:
                    return text[start:i+1]

    return None

st.set_page_config(page_title="Study Scheduler", layout="wide", page_icon="📚")
st.title("📚 Smart Study Scheduler (Gemini + Calendar)")

st.markdown(
    "Upload your syllabus (PDF/DOCX/TXT), enter total days and hours/day, the AI will create a prioritized study timetable and optionally sync to Google Calendar."
)

uploaded_file = st.file_uploader("Upload syllabus (PDF, DOCX, TXT)", type=["pdf", "docx", "txt"])
col1, col2, col3 = st.columns([1,1,1])
with col1:
    days = st.number_input("Total study days", min_value=1, max_value=365, value=10)
with col2:
    hours_per_day = st.number_input("Available study hours per day", min_value=0.5, max_value=24.0, value=1.0, step=0.5)
with col3:
    start_date = st.date_input("Start date", value=date.today())

sync_to_calendar = st.checkbox("Sync generated plan to Google Calendar", value=False)
email_note = st.text_input("(Optional) Add a note/email to event descriptions")

if st.button("Generate Study Plan"):
    if not uploaded_file:
        st.error("Please upload a syllabus file.")
        st.stop()

    with st.spinner("Extracting text from syllabus..."):
        try:
            syllabus_text = extract_text(uploaded_file)
        except Exception as e:
            st.error(f"Failed to extract text: {e}")
            st.stop()

    st.info("Sending content to Gemini for plan generation (may take a few seconds)...")
    try:
        raw = generate_study_plan_json(syllabus_text, int(days), float(hours_per_day))
    except Exception as e:
        st.error(f"LLM generation failed: {e}")
        st.stop()

    # Cleanup raw output (remove markdown fences if any)
    cleaned = raw.replace("```json", "").replace("```", "").strip()

    # Robust parsing: try full load, else try to find a balanced JSON substring
    plan_json = None
    try:
        plan_json = json.loads(cleaned)
    except Exception:
        candidate = extract_json_from_text(cleaned)
        if candidate:
            try:
                plan_json = json.loads(candidate)
            except Exception:
                st.error("Could not parse JSON found in model output. See raw output below for debugging.")
                st.code(cleaned)
                st.stop()
        else:
            st.error("Could not find a JSON object in model output. See raw output below for debugging.")
            st.code(cleaned)
            st.stop()

    # Validate keys
    if "plan" not in plan_json or not isinstance(plan_json["plan"], list):
        st.error("LLM output does not contain a valid 'plan' array.")
        st.code(plan_json)
        st.stop()

    st.success("Study plan generated successfully!")
    st.subheader("Summary")
    if plan_json.get("summary"):
        st.write(plan_json.get("summary"))

    st.subheader("Day-wise Plan")
        # Display plan nicely
    for day in plan_json["plan"]:
        st.markdown(f"### Day {day.get('day')}: {day.get('topic')}")
        st.write(f"**Hours:** {day.get('hours')} | **Focus:** {day.get('focus')}")
        if day.get("resources"):
            st.write("**Resources:**")
            for r in day.get("resources"):
                st.write(f"- {r}")
        if day.get("summary"):
            st.write(f"**Note:** {day.get('summary')}")
        st.divider()

    # Download button
    st.download_button("Download plan (JSON)", data=json.dumps(plan_json, indent=2), file_name="study_plan.json", mime="application/json")

    # Calendar sync
    if sync_to_calendar:
        st.info("Please sign in to choose your Google account and calendar...")
        try:
            # Fresh OAuth flow - user chooses Google account each time
            creds = get_fresh_google_credentials(client_secrets_path="credentials.json")
            
            # Fetch user's calendars and let them choose
            st.info("Loading your calendars...")
            calendars = list_user_calendars(creds)
            
            if len(calendars) > 1:
                # Multiple calendars - let user choose
                calendar_names = [f"{cal['summary']}" + (" (Primary)" if cal.get('primary') else "") for cal in calendars]
                selected_idx = st.selectbox(
                    "Choose which calendar to sync to:",
                    range(len(calendar_names)),
                    format_func=lambda i: calendar_names[i],
                    index=0
                )
                selected_calendar = calendars[selected_idx]['id']
                selected_name = calendars[selected_idx]['summary']
            else:
                # Only one calendar available
                selected_calendar = calendars[0]['id']
                selected_name = calendars[0]['summary']
                st.info(f"Using calendar: {selected_name}")
                
        except Exception as e:
            st.error(f"Google authentication error: {e}")
            st.stop()

        with st.spinner(f"Creating calendar events in '{selected_name}'..."):
            try:
                created_ids = create_study_events(
                    plan_json["plan"], 
                    start_date, 
                    creds, 
                    calendar_id=selected_calendar,
                    note=email_note
                )
                st.success(f"Created {len(created_ids)} events in '{selected_name}'.")
            except Exception as e:
                st.error(f"Failed to create calendar events: {e}")
