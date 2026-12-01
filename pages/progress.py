"""Progress tracking and reports page: study hours, task stats, and goal completion."""

from pathlib import Path
import sys
from typing import Any, Dict, List

import pandas as pd
import streamlit as st

_ROOT_DIR = str(Path(__file__).resolve().parent.parent)
if _ROOT_DIR not in sys.path:
    sys.path.insert(0, _ROOT_DIR)

import database


def _effective_minutes(session: Dict[str, Any]) -> int:
    actual = session.get("actual_duration")
    return int(actual) if actual is not None else int(session["duration"])


def compute_study_reports(sessions: List[Dict[str, Any]]) -> Dict[str, pd.DataFrame]:
    """Build daily, weekly, monthly, and subject-wise study-hour DataFrames."""
    if not sessions:
        empty = pd.DataFrame(columns=["Hours"]).rename_axis("Period")
        return {
            "daily": empty,
            "weekly": empty,
            "monthly": empty,
            "by_subject": pd.DataFrame(columns=["Hours"]).rename_axis("Subject"),
        }

    df = pd.DataFrame(sessions)
    df["hours"] = [_effective_minutes(s) / 60.0 for s in sessions]
    df["date"] = pd.to_datetime(df["study_date"], errors="coerce")
    df = df.dropna(subset=["date"])

    daily = (
        df.groupby(df["date"].dt.strftime("%Y-%m-%d"))["hours"]
        .sum()
        .round(2)
        .rename("Hours")
        .to_frame()
    )
    daily.index.name = "Date"

    weekly_period = df["date"].dt.to_period("W").apply(lambda p: p.start_time.strftime("%Y-%m-%d"))
    weekly = (
        df.groupby(weekly_period)["hours"]
        .sum()
        .round(2)
        .rename("Hours")
        .to_frame()
    )
    weekly.index.name = "Week Starting"

    monthly = (
        df.groupby(df["date"].dt.strftime("%Y-%m"))["hours"]
        .sum()
        .round(2)
        .rename("Hours")
        .to_frame()
    )
    monthly.index.name = "Month"

    by_subject = (
        df.groupby("subject_name")["hours"]
        .sum()
        .round(2)
        .sort_values(ascending=False)
        .rename("Hours")
        .to_frame()
    )
    by_subject.index.name = "Subject"

    return {
        "daily": daily,
        "weekly": weekly,
        "monthly": monthly,
        "by_subject": by_subject,
    }


def compute_subject_task_progress(
    subjects: List[Dict[str, Any]],
    tasks: List[Dict[str, Any]],
) -> pd.DataFrame:
    """Summarize completed, pending, and completion percentage per subject."""
    if not subjects:
        return pd.DataFrame(columns=["Subject", "Completed", "Pending", "Total", "Completion %"])

    rows = []
    for sub in subjects:
        sub_tasks = [t for t in tasks if t["subject_id"] == sub["subject_id"]]
        completed = sum(1 for t in sub_tasks if t["status"] == "Completed")
        pending = sum(1 for t in sub_tasks if t["status"] == "Pending")
        total = len(sub_tasks)
        pct = round((completed / total) * 100, 1) if total > 0 else 0.0
        rows.append(
            {
                "Subject": sub["subject_name"],
                "Completed": completed,
                "Pending": pending,
                "Total": total,
                "Completion %": pct,
            }
        )
    return pd.DataFrame(rows)


def _render_goals_section() -> None:
    st.subheader("Study Goals & Completion")
    with st.form("add_goal_form", clear_on_submit=True):
        col1, col2, col3 = st.columns(3)
        with col1:
            goal_name = st.text_input("Goal Name", placeholder="e.g., Study Python")
        with col2:
            target_hours = st.number_input("Target Hours", min_value=0.5, max_value=500.0, value=10.0, step=0.5)
        with col3:
            completed_hours = st.number_input(
                "Completed Hours", min_value=0.0, max_value=500.0, value=0.0, step=0.5
            )
        if st.form_submit_button("Add Goal"):
            try:
                database.add_goal(goal_name, float(target_hours), float(completed_hours))
                st.success(f"Goal '{goal_name.strip()}' added.")
                st.experimental_rerun()
            except ValueError as exc:
                st.error(str(exc))

    goals = database.get_goals()
    if not goals:
        st.info("No study goals set yet. Create one above to track goal completion.")
        return

    for goal in goals:
        gid = goal["goal_id"]
        target = float(goal["target_hours"])
        done = float(goal["completed_hours"])
        pct = min(100, int(round((done / target) * 100))) if target > 0 else 0

        st.markdown(f"**{goal['goal_name']}** — {done:.1f} / {target:.1f} hrs ({pct}%)")
        st.progress(pct)
        with st.expander(f"Update or Delete '{goal['goal_name']}'"):
            with st.form(f"edit_goal_{gid}"):
                c1, c2, c3 = st.columns(3)
                new_name = c1.text_input("Goal Name", value=goal["goal_name"], key=f"g_name_{gid}")
                new_target = c2.number_input(
                    "Target Hours", min_value=0.5, max_value=500.0, value=target, step=0.5, key=f"g_tgt_{gid}"
                )
                new_done = c3.number_input(
                    "Completed Hours", min_value=0.0, max_value=500.0, value=done, step=0.5, key=f"g_done_{gid}"
                )
                if st.form_submit_button("Save Goal"):
                    try:
                        database.update_goal(gid, new_name, float(new_target), float(new_done))
                        st.success("Goal updated.")
                        st.experimental_rerun()
                    except ValueError as exc:
                        st.error(str(exc))
            if st.button("Delete Goal", key=f"del_goal_{gid}"):
                database.delete_goal(gid)
                st.success("Goal deleted.")
                st.experimental_rerun()


def show() -> None:
    """Render the Progress & Reports page."""
    database.init_db()
    st.title("Progress Tracking & Reports")
    st.write("Analyze daily, weekly, and monthly study hours, subject progress, and goals.")
    st.markdown("---")

    subjects = database.get_subjects()
    tasks = database.get_tasks()
    sessions = database.get_study_sessions()

    total_hours = round(sum(_effective_minutes(s) for s in sessions) / 60.0, 1)
    completed_tasks = sum(1 for t in tasks if t["status"] == "Completed")
    pending_tasks = sum(1 for t in tasks if t["status"] == "Pending")
    completion_rate = int(round((completed_tasks / len(tasks)) * 100)) if tasks else 0

    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Total Study Hours", f"{total_hours} hrs")
    c2.metric("Completed Tasks", completed_tasks)
    c3.metric("Pending Tasks", pending_tasks)
    c4.metric("Task Completion", f"{completion_rate}%")

    st.markdown("---")
    reports = compute_study_reports(sessions)

    st.subheader("Study Hours Over Time")
    if sessions:
        tab_daily, tab_weekly, tab_monthly = st.tabs(["Daily", "Weekly", "Monthly"])
        with tab_daily:
            st.bar_chart(reports["daily"])
        with tab_weekly:
            st.bar_chart(reports["weekly"])
        with tab_monthly:
            st.bar_chart(reports["monthly"])
    else:
        st.info("Log study sessions in the Study Schedule page to see daily, weekly, and monthly charts.")

    st.markdown("---")
    st.subheader("Subject-Wise Progress")
    col_left, col_right = st.columns(2)
    with col_left:
        st.markdown("#### Task Progress by Subject")
        subj_df = compute_subject_task_progress(subjects, tasks)
        if not subj_df.empty:
            st.dataframe(subj_df, use_container_width=True)
            st.bar_chart(subj_df.set_index("Subject")[["Completed", "Pending"]])
        else:
            st.info("No subjects available yet.")

    with col_right:
        st.markdown("#### Study Hours by Subject")
        if not reports["by_subject"].empty:
            st.bar_chart(reports["by_subject"])
            st.dataframe(reports["by_subject"], use_container_width=True)
        else:
            st.info("No study sessions logged yet.")

    st.markdown("---")
    _render_goals_section()


if __name__ == "__main__":
    st.set_page_config(
        page_title="Progress & Reports | AI-Powered Study Planner",
        page_icon="📊",
        layout="wide",
    )
    show()
