"""Task management page: create, edit, complete, and delete tasks and deadlines."""

from datetime import date, datetime
from pathlib import Path
import sys
from typing import Any, Dict, List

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


def _render_add_task_form(subjects: List[Dict[str, Any]]) -> None:
    st.subheader("Add a New Task")
    subject_map = {s["subject_name"]: s["subject_id"] for s in subjects}

    with st.form("add_task_form", clear_on_submit=True):
        col1, col2 = st.columns(2)
        with col1:
            task_name = st.text_input("Task Name", placeholder="e.g., Complete AI assignment")
            subject_name = st.selectbox("Subject", list(subject_map.keys()))
        with col2:
            due_date = st.date_input("Deadline", value=date.today())
            priority = st.selectbox("Priority", list(database.VALID_PRIORITIES), index=1)

        if st.form_submit_button("Add Task"):
            try:
                database.add_task(
                    task_name=task_name,
                    subject_id=subject_map[subject_name],
                    due_date=due_date.isoformat(),
                    priority=priority,
                    status="Pending",
                )
                st.success(f"Task '{task_name.strip()}' added.")
                st.experimental_rerun()
            except ValueError as exc:
                st.error(str(exc))


def _render_task_item(
    task: Dict[str, Any],
    subjects: List[Dict[str, Any]],
    section_key: str,
) -> None:
    tid = task["task_id"]
    is_done = task["status"] == "Completed"
    subject_names = [s["subject_name"] for s in subjects]
    subject_map = {s["subject_name"]: s["subject_id"] for s in subjects}

    col_check, col_info = st.columns([0.08, 0.92])
    with col_check:
        checked = st.checkbox(
            "Done",
            value=is_done,
            key=f"chk_{section_key}_{tid}",
            label_visibility="collapsed",
        )
        if checked != is_done:
            database.update_task_status(tid, "Completed" if checked else "Pending")
            st.experimental_rerun()

    with col_info:
        summary = (
            f"**{task['task_name']}** · {task['subject_name']} · "
            f"Due `{task['due_date']}` · Priority: `{task['priority']}` · `{task['status']}`"
        )
        with st.expander(summary):
            with st.form(f"edit_task_{section_key}_{tid}"):
                new_name = st.text_input("Task Name", value=task["task_name"], key=f"tname_{section_key}_{tid}")
                cur_sub_idx = (
                    subject_names.index(task["subject_name"])
                    if task["subject_name"] in subject_names
                    else 0
                )
                new_sub = st.selectbox(
                    "Subject",
                    subject_names,
                    index=cur_sub_idx,
                    key=f"tsub_{section_key}_{tid}",
                )
                new_due = st.date_input(
                    "Deadline",
                    value=_parse_iso_date(task["due_date"]),
                    key=f"tdue_{section_key}_{tid}",
                )
                pri_list = list(database.VALID_PRIORITIES)
                new_pri = st.selectbox(
                    "Priority",
                    pri_list,
                    index=pri_list.index(task["priority"]),
                    key=f"tpri_{section_key}_{tid}",
                )
                stat_list = list(database.VALID_STATUSES)
                new_stat = st.selectbox(
                    "Status",
                    stat_list,
                    index=stat_list.index(task["status"]),
                    key=f"tstat_{section_key}_{tid}",
                )
                if st.form_submit_button("Save Changes"):
                    try:
                        database.update_task(
                            task_id=tid,
                            task_name=new_name,
                            subject_id=subject_map[new_sub],
                            due_date=new_due.isoformat(),
                            priority=new_pri,
                            status=new_stat,
                        )
                        st.success("Task updated.")
                        st.experimental_rerun()
                    except ValueError as exc:
                        st.error(str(exc))

            if st.button("Delete Task", key=f"del_task_{section_key}_{tid}"):
                database.delete_task(tid)
                st.success("Task deleted.")
                st.experimental_rerun()


def _filter_tasks(tasks: List[Dict[str, Any]], subjects: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    col1, col2, col3 = st.columns(3)
    with col1:
        sub_filter = st.selectbox(
            "Filter by Subject",
            ["All"] + [s["subject_name"] for s in subjects],
        )
    with col2:
        pri_filter = st.selectbox("Filter by Priority", ["All"] + list(database.VALID_PRIORITIES))
    with col3:
        stat_filter = st.selectbox("Filter by Status", ["All"] + list(database.VALID_STATUSES))

    filtered = tasks
    if sub_filter != "All":
        filtered = [t for t in filtered if t["subject_name"] == sub_filter]
    if pri_filter != "All":
        filtered = [t for t in filtered if t["priority"] == pri_filter]
    if stat_filter != "All":
        filtered = [t for t in filtered if t["status"] == stat_filter]
    return filtered


def show() -> None:
    """Render the Task Management page."""
    database.init_db()
    st.title("Task Management")
    st.write("Create assignments, exams, and study tasks, track priorities, and mark tasks completed.")
    st.markdown("---")

    subjects = database.get_subjects()
    if not subjects:
        st.warning("No subjects found. Please add at least one subject on the Subjects page first.")
        return

    _render_add_task_form(subjects)
    st.markdown("---")

    tasks = database.get_tasks()
    if not tasks:
        st.info("No tasks created yet. Add your first study task above.")
        return

    filtered = _filter_tasks(tasks, subjects)
    today_iso = date.today().isoformat()

    overdue = [t for t in filtered if t["status"] == "Pending" and t["due_date"] < today_iso]
    upcoming = [t for t in filtered if t["status"] == "Pending" and t["due_date"] >= today_iso]
    completed = [t for t in filtered if t["status"] == "Completed"]

    st.subheader(f"Overdue Tasks ({len(overdue)})")
    if overdue:
        st.error(f"Attention: {len(overdue)} task(s) are past their deadline.")
        for task in overdue:
            _render_task_item(task, subjects, "overdue")
    else:
        st.success("No overdue tasks.")

    st.markdown("---")
    st.subheader(f"Upcoming & Today's Pending Tasks ({len(upcoming)})")
    if upcoming:
        for task in upcoming:
            _render_task_item(task, subjects, "upcoming")
    else:
        st.info("No pending upcoming tasks matching the current filters.")

    st.markdown("---")
    st.subheader(f"Completed Tasks ({len(completed)})")
    if completed:
        for task in completed:
            _render_task_item(task, subjects, "completed")
    else:
        st.info("No completed tasks matching the current filters.")


if __name__ == "__main__":
    st.set_page_config(
        page_title="Tasks | AI-Powered Study Planner",
        page_icon="📝",
        layout="wide",
    )
    show()
