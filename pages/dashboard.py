"""Main dashboard page: today's tasks, upcoming deadlines, and progress summary."""

from datetime import date, datetime, timedelta
from pathlib import Path
import sys
from typing import Any, Dict, List, Tuple

import pandas as pd
import streamlit as st

_ROOT_DIR = str(Path(__file__).resolve().parent.parent)
if _ROOT_DIR not in sys.path:
    sys.path.insert(0, _ROOT_DIR)

from ai import recommendations
import database


def _session_minutes(session: Dict[str, Any]) -> int:
    """Return actual studied minutes if recorded, otherwise planned duration."""
    actual = session.get("actual_duration")
    return int(actual) if actual is not None else int(session["duration"])


def _format_display_date(iso_date: str) -> str:
    """Format YYYY-MM-DD as '05 December 2026', falling back to raw string."""
    try:
        return datetime.strptime(iso_date, "%Y-%m-%d").strftime("%d %B %Y")
    except ValueError:
        return iso_date


def _week_bounds(today: date) -> Tuple[date, date]:
    """Return (Monday, Sunday) dates for the week containing `today`."""
    start = today - timedelta(days=today.weekday())
    end = start + timedelta(days=6)
    return start, end


def _compute_weekly_progress(
    tasks: List[Dict[str, Any]],
    sessions: List[Dict[str, Any]],
    today: date,
) -> Dict[str, Any]:
    """Calculate weekly task completion percentage and daily study hours."""
    week_start, week_end = _week_bounds(today)
    start_iso = week_start.isoformat()
    end_iso = week_end.isoformat()

    week_tasks = [t for t in tasks if start_iso <= t["due_date"] <= end_iso]
    scoped_tasks = week_tasks if week_tasks else tasks
    scope_label = "This week's tasks" if week_tasks else "All tasks"

    if scoped_tasks:
        done_count = sum(1 for t in scoped_tasks if t["status"] == "Completed")
        progress_pct = int(round((done_count / len(scoped_tasks)) * 100))
    else:
        done_count = 0
        progress_pct = 0

    day_dates = [week_start + timedelta(days=i) for i in range(7)]
    hours_by_day = {d.isoformat(): 0.0 for d in day_dates}
    for session in sessions:
        s_date = session["study_date"]
        if s_date in hours_by_day:
            hours_by_day[s_date] += _session_minutes(session) / 60.0

    chart_df = pd.DataFrame(
        {
            "Day": [d.strftime("%a") for d in day_dates],
            "Hours": [round(hours_by_day[d.isoformat()], 2) for d in day_dates],
        }
    ).set_index("Day")

    return {
        "progress_pct": progress_pct,
        "done_count": done_count,
        "total_scoped": len(scoped_tasks),
        "scope_label": scope_label,
        "weekly_hours": round(sum(hours_by_day.values()), 1),
        "chart_df": chart_df,
    }


def _render_todays_tasks(tasks: List[Dict[str, Any]], today_iso: str) -> None:
    st.subheader("Today's Tasks")
    todays_tasks = [t for t in tasks if t["due_date"] == today_iso]
    if not todays_tasks:
        st.info("No tasks due today. Add or schedule tasks in the Tasks page.")
        return

    for task in todays_tasks:
        is_done = task["status"] == "Completed"
        label = f"{task['task_name']} ({task['subject_name']} — {task['priority']})"
        checked = st.checkbox(label, value=is_done, key=f"dash_today_{task['task_id']}")
        if checked != is_done:
            new_status = "Completed" if checked else "Pending"
            database.update_task_status(task["task_id"], new_status)
            st.experimental_rerun()


def _render_upcoming_deadlines(tasks: List[Dict[str, Any]], today_iso: str) -> None:
    st.subheader("Upcoming Deadlines")
    overdue = [t for t in tasks if t["status"] == "Pending" and t["due_date"] < today_iso]
    if overdue:
        st.warning(f"You have {len(overdue)} overdue task(s). Review them on the Tasks page.")

    upcoming = [t for t in tasks if t["status"] == "Pending" and t["due_date"] >= today_iso][:5]
    if not upcoming:
        st.info("No upcoming deadlines right now.")
        return

    for task in upcoming:
        st.write(
            f"- **{task['task_name']}** ({task['subject_name']}) — "
            f"{_format_display_date(task['due_date'])} · `{task['priority']}`"
        )


def show() -> None:
    """Render the main Dashboard view."""
    database.init_db()
    today = date.today()
    today_iso = today.isoformat()

    subjects = database.get_subjects()
    tasks = database.get_tasks()
    sessions = database.get_study_sessions()
    goals = database.get_goals()

    pending_count = sum(1 for t in tasks if t["status"] == "Pending")
    completed_count = sum(1 for t in tasks if t["status"] == "Completed")
    total_hours = round(sum(_session_minutes(s) for s in sessions) / 60.0, 1)

    st.title("AI Study Planner")
    st.write(f"Welcome back! Today is **{today.strftime('%A, %d %B %Y')}**.")
    st.markdown("---")

    col1, col2, col3, col4 = st.columns(4)
    col1.metric("Total Subjects", len(subjects))
    col2.metric("Pending Tasks", pending_count)
    col3.metric("Completed Tasks", completed_count)
    col4.metric("Total Study Hours", f"{total_hours} hrs")

    st.markdown("---")
    left_col, right_col = st.columns(2)
    with left_col:
        _render_todays_tasks(tasks, today_iso)
    with right_col:
        _render_upcoming_deadlines(tasks, today_iso)

    st.markdown("---")
    st.subheader("Weekly Progress")
    weekly = _compute_weekly_progress(tasks, sessions, today)
    st.progress(weekly["progress_pct"])
    st.caption(
        f"{weekly['scope_label']}: {weekly['done_count']}/{weekly['total_scoped']} completed "
        f"({weekly['progress_pct']}%) · Study logged this week: {weekly['weekly_hours']} hrs"
    )
    st.bar_chart(weekly["chart_df"])

    st.markdown("---")
    st.subheader("AI Study Recommendations")
    rec = recommendations.generate_recommendations(tasks, sessions, goals, today=today)
    st.info(rec["summary"])
    if rec["prioritized_tasks"]:
        st.markdown("**Recommended Study Order:**")
        for idx, item in enumerate(rec["prioritized_tasks"], start=1):
            st.write(
                f"{idx}. **{item['task_name']}** ({item['subject_name']}) — {item['reason']}"
            )
    for tip in rec["tips"]:
        st.caption(f"Tip: {tip}")


if __name__ == "__main__":
    st.set_page_config(
        page_title="Dashboard | AI-Powered Study Planner",
        page_icon="📚",
        layout="wide",
    )
    show()
