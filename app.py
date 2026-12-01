"""Main entry point for the AI-Powered Study Planner Streamlit application."""

import streamlit as st

import database
from pages import dashboard


def main() -> None:
    st.set_page_config(
        page_title="AI-Powered Study Planner",
        page_icon="📚",
        layout="wide",
    )
    database.init_db()
    dashboard.show()


if __name__ == "__main__":
    main()
