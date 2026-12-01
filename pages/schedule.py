"""Study schedule page: plan study sessions and record actual study time."""

from datetime import date, datetime, time
from pathlib import Path
import sys
from typing import Any, Dict, List

import pandas as pd
import streamlit as st

_ROOT_DIR = str(Path(__file__).resolve().parent.parent)
if _ROOT_DIR not in sys.path:
    sys.path.insert(0, _ROOT_DIR)

import database


def _parse_iso_date(value: str) -> date:
    try:
        return datetime.strptime(value, "%Y-%m-%d").date()
    except ValueError:
        return date.today()


def _parse_hhmm(value: str, fallback: time) -> time:
    try:
        return datetime.strptime(value, "%H:%M").time()
    except ValueError:
        return fallback


def _format_time_slot(start_str: str, end_str: str) -> str:
    if not start_str and not end_str:
        return "Flexible"
    parts = []
    for raw in (start_str, end_str):
        if raw:
            try:
                parts.append(datetime.strptime(raw, "%H:%M").strftime("%I:%M %p").lstrip("0"))
            except ValueError:
                parts.append(raw)
    return " - ".join(parts) if len(parts) == 2 else parts[0]


def _render_add_session_form(subjects: List[Dict[str, Any]]) -> None:
    st.subheader("Schedule a Study Session")
    subject_map = {s["subject_name"]: s["subject_id"] for s in subjects}

    with st.form("add_session_form", clear_on_submit=True):
        col1, col2, col3 = st.columns(3)
        with col1:
            subject_name = st.selectbox("Subject", list(subject_map.keys()))
            study_date = st.date_input("Date", value=date.today())
        with col2:
            start_t = st.time_input("Start Time", value=time(9, 0))
            end_t = st.time_input("End Time", value=time(10, 0))
        with col3:
            topic = st.text_input("Activity / Topic", placeholder="e.g., Practice coding")
            planned_minutes = st.number_input(
                "Planned Duration (minutes)",
                min_value=5,
                max_value=720,
                value=60,
                step=15,
            )

        actual_raw = st.number_input(
            "Actual Time Studied (minutes, 0 if not yet completed)",
            min_value=0,
            max_value=720,
            value=0,
            step=5,
        )

        if st.form_submit_button("Add Study Session"):
            if end_t <= start_t:
                st.error("End time must be after start time.")
                return
            try:
                actual_val = int(actual_raw) if actual_raw > 0 else None
                database.add_study_session(
                    subject_id=subject_map[subject_name],
                    study_date=study_date.isoformat(),
                    duration=int(planned_minutes),
                    topic=topic,
                    start_time=start_t.strftime("%H:%M"),
                    end_time=end_t.strftime("%H:%M"),
                    actual_duration=actual_val,
                )
                st.success("Study session added.")
                st.experimental_rerun()
            except ValueError as exc:
                st.error(str(exc))


def _render_session_list(
    sessions: List[Dict[str, Any]],
    subjects: List[Dict[str, Any]],
) -> None:
    if not sessions:
        st.info("No study sessions logged yet. Schedule one above!")
        return

    filter_mode = st.radio(
        "View",
        ["All Sessions", "Today's Schedule"],
        horizontal=True,
    )
    today_iso = date.today().isoformat()
    visible = (
        [s for s in sessions if s["study_date"] == today_iso]
        if filter_mode == "Today's Schedule"
        else sessions
    )

    if not visible:
        st.info("No sessions scheduled for today.")
        return

    rows = [
        {
            "Date": s["study_date"],
            "Time": _format_time_slot(s.get("start_time", ""), s.get("end_time", "")),
            "Subject": s["subject_name"],
            "Activity / Topic": s["topic"],
            "Planned (min)": s["duration"],
            "Actual Studied (min)": (
                s["actual_duration"] if s["actual_duration"] is not None else "Not recorded"
            ),
        }
        for s in visible
    ]
    st.dataframe(pd.DataFrame(rows), use_container_width=True)

    st.markdown("#### Log Actual Study Time, Edit, or Delete")
    subject_names = [s["subject_name"] for s in subjects]
    subject_map = {s["subject_name"]: s["subject_id"] for s in subjects}

    for s in visible:
        sid = s["session_id"]
        slot = _format_time_slot(s.get("start_time", ""), s.get("end_time", ""))
        actual_txt = f"{s['actual_duration']} min" if s["actual_duration"] is not None else "Pending"
        header = f"{s['study_date']} ({slot}) · {s['subject_name']} — {s['topic']} [{actual_txt}]"
        with st.expander(header):
            with st.form(f"edit_session_{sid}"):
                col1, col2 = st.columns(2)
                with col1:
                    cur_idx = (
                        subject_names.index(s["subject_name"])
                        if s["subject_name"] in subject_names
                        else 0
                    )
                    new_sub = st.selectbox("Subject", subject_names, index=cur_idx, key=f"ss_sub_{sid}")
                    new_date = st.date_input(
                        "Date",
                        value=_parse_iso_date(s["study_date"]),
                        key=f"ss_date_{sid}",
                    )
                    new_topic = st.text_input("Activity / Topic", value=s["topic"], key=f"ss_top_{sid}")
                with col2:
                    new_start = st.time_input(
                        "Start Time",
                        value=_parse_hhmm(s.get("start_time", ""), time(9, 0)),
                        key=f"ss_st_{sid}",
                    )
                    new_end = st.time_input(
                        "End Time",
                        value=_parse_hhmm(s.get("end_time", ""), time(10, 0)),
                        key=f"ss_et_{sid}",
                    )
                    new_dur = st.number_input(
                        "Planned Duration (min)",
                        min_value=5,
                        max_value=720,
                        value=int(s["duration"]),
                        step=5,
                        key=f"ss_dur_{sid}",
                    )
                new_actual = st.number_input(
                    "Actual Time Studied (min)",
                    min_value=0,
                    max_value=720,
                    value=int(s["actual_duration"]) if s["actual_duration"] is not None else int(s["duration"]),
                    step=5,
                    key=f"ss_act_{sid}",
                )

                if st.form_submit_button("Save / Log Actual Time"):
                    if new_end <= new_start:
                        st.error("End time must be after start time.")
                    else:
                        try:
                            database.update_study_session(
                                session_id=sid,
                                subject_id=subject_map[new_sub],
                                study_date=new_date.isoformat(),
                                duration=int(new_dur),
                                topic=new_topic,
                                start_time=new_start.strftime("%H:%M"),
                                end_time=new_end.strftime("%H:%M"),
                                actual_duration=int(new_actual),
                            )
                            st.success("Study session updated.")
                            st.experimental_rerun()
                        except ValueError as exc:
                            st.error(str(exc))

            if st.button("Delete Session", key=f"del_session_{sid}"):
                database.delete_study_session(sid)
                st.success("Study session deleted.")
                st.experimental_rerun()


def show() -> None:
    """Render the Study Schedule page."""
    database.init_db()
    st.title("Study Schedule")
    st.write("Plan study blocks by date and time, and record the actual minutes you studied.")
    st.markdown("---")

    subjects = database.get_subjects()
    if not subjects:
        st.warning("No subjects found. Please add at least one subject on the Subjects page first.")
        return

    _render_add_session_form(subjects)
    st.markdown("---")
    st.subheader("Scheduled & Logged Sessions")
    sessions = database.get_study_sessions()
    _render_session_list(sessions, subjects)


if __name__ == "__main__":
    st.set_page_config(
        page_title="Study Schedule | AI-Powered Study Planner",
        page_icon="📅",
        layout="wide",
    )
    show()
