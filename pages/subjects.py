"""Subject management page: add, view, edit, and delete subjects."""

from pathlib import Path
import sqlite3
import sys

import pandas as pd
import streamlit as st

_ROOT_DIR = str(Path(__file__).resolve().parent.parent)
if _ROOT_DIR not in sys.path:
    sys.path.insert(0, _ROOT_DIR)

import database


def _render_add_subject_form() -> None:
    st.subheader("Add a New Subject")
    with st.form("add_subject_form", clear_on_submit=True):
        name = st.text_input("Subject Name", placeholder="e.g., Artificial Intelligence")
        description = st.text_area(
            "Description",
            placeholder="e.g., Search algorithms, machine learning, and knowledge representation",
        )
        submitted = st.form_submit_button("Add Subject")
        if submitted:
            try:
                database.add_subject(name, description)
                st.success(f"Subject '{name.strip()}' added.")
                st.experimental_rerun()
            except ValueError as exc:
                st.error(str(exc))
            except sqlite3.IntegrityError:
                st.error("A subject with this name already exists.")


def _render_subject_list() -> None:
    st.subheader("Your Subjects")
    subjects = database.get_subjects()
    if not subjects:
        st.info("No subjects added yet. Use the form above to add your first subject.")
        return

    df = pd.DataFrame(subjects)[["subject_id", "subject_name", "description"]]
    df.columns = ["ID", "Subject Name", "Description"]
    st.dataframe(df, use_container_width=True)

    st.markdown("#### Edit or Delete Subjects")
    for subject in subjects:
        sid = subject["subject_id"]
        label = f"{subject['subject_name']} — {subject['description'] or 'No description'}"
        with st.expander(label):
            with st.form(f"edit_subject_form_{sid}"):
                new_name = st.text_input(
                    "Subject Name",
                    value=subject["subject_name"],
                    key=f"sub_name_{sid}",
                )
                new_desc = st.text_area(
                    "Description",
                    value=subject["description"] or "",
                    key=f"sub_desc_{sid}",
                )
                save_clicked = st.form_submit_button("Save Changes")
                if save_clicked:
                    try:
                        database.update_subject(sid, new_name, new_desc)
                        st.success("Subject updated.")
                        st.experimental_rerun()
                    except ValueError as exc:
                        st.error(str(exc))
                    except sqlite3.IntegrityError:
                        st.error("Another subject with this name already exists.")

            st.caption("Deleting a subject also removes its linked tasks and study sessions.")
            if st.button("Delete Subject", key=f"del_sub_{sid}"):
                database.delete_subject(sid)
                st.success(f"Deleted '{subject['subject_name']}'.")
                st.experimental_rerun()


def show() -> None:
    """Render the Subject Management page."""
    database.init_db()
    st.title("Subject Management")
    st.write("Add, view, edit, and remove the subjects you are studying.")
    st.markdown("---")
    _render_add_subject_form()
    st.markdown("---")
    _render_subject_list()


if __name__ == "__main__":
    st.set_page_config(
        page_title="Subjects | AI-Powered Study Planner",
        page_icon="📚",
        layout="wide",
    )
    show()
